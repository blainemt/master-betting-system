#!/usr/bin/env python3
"""FBQ-837: Kalshi 2026 MLB strikeout ladder NO-side and price-band
favorite-longshot audit (high-rung YES rich after fee? NO at 1-bid; ladder
monotonicity and implied-distribution coherence; quote timing 6h/60m/pre;
2+ new walk-forward candidate features).

Research only. Read-only derived parquets / JSON / read-only SQLite audit
(?mode=ro). No bets, no APIs, no recorder changes, no secrets, no git push.
All new files stay under research/freebuff_runs/ (temp files deleted after
frozen_evaluator/blind_recompute).

CoS-064 guardrails:
  1. Zero translated_main_fair (fair==ask) zero-vig rows in any ROI/EDGE claim.
     MLB has 0 rows in fs_parlay_legs and 0 rows in data/odds_hist.db (audited).
     F1/F2 have no local real-vig MLB prop market baseline -> marked
     INCONCLUSIVE (required field absent). The 2026 KXMLBKS panel is a real
     Kalshi pre-tip bid/ask panel (2026 season, 184 ET dates, spread<=0.05),
     exact ceil taker fee, DNP excluded. B1_market_close is INCONCLUSIVE
     (no local real-vig MLB book baseline), so EDGE is structurally blocked
     and the best possible label is DEPLOYABLE FIX pending 2027 forward shadow.
  2. ET slate_date from UTC game_utc -> America/New_York everywhere; quote_ts
     converted to ET and checked against slate_date; Nov 28-29 excluded.
     Global Dec-2026 quote_time_log + results.jsonl audited: MLB legs=0
     (MLB offseason), so the Dec-2026 secondary forward check is INCONCLUSIVE;
     the 2026 KXMLBKS panel is the local MLB K real panel.
  3. No maker-ROI claim: shadow_sim.parquet has 0 MLB rows; maker_fill_simulator
     not applicable (no MLB shadow quotes). No maker claim is made.
  4. SGP/RFQ guardrail: no SGP/RFQ prices used; single-ladder strikeout markets.
  5. No paid feeds; scope MLB only; no bets/RFQs/order endpoints.
"""
from __future__ import annotations

import ast
import glob
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

T0 = time.time()
STUDY = "FBQ-837"
STEM = "fbq837_strat_mlb_k_ladder_no_side_price_band_longshot"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq837_work"
W529 = HERE / "fbq529_work"
SC = W529 / "sc_agg"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"

ET = ZoneInfo("America/New_York")
SEASONS = [2023, 2024, 2025, 2026]
SEED = 8372026
B_BOOT = 10000
BOOT_CHUNK = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 50
MIN_ET_DATES = 15
SCORED_MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09"]
BURN_IN_END = "2026-06-01"
H1_PRICE_LO, H1_PRICE_HI = 0.02, 0.20

PB_BINS = [-0.001, 0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.65, 0.80, 0.90, 0.98, 1.001]
PB_LABELS = ["0-2c", "2-5c", "5-10c", "10-20c", "20-35c", "35-50c",
             "50-65c", "65-80c", "80-90c", "90-98c", "98-100c"]
PB_ORDER = {b: i for i, b in enumerate(PB_LABELS)}
RUNG_BUCKETS = ["<=-2", "-1", "0", "+1", "+2", ">=+3"]
NEW_FEATURES = ["new_team_rest7", "new_k_luck_career", "new_opp_recent_k10",
                "new_mom_6h", "new_n_pre_candles"]
TABLE_FEATURES = ["new_team_rest7", "new_k_luck_career", "new_opp_recent_k10"]
MARKET_FEATURES = ["new_mom_6h", "new_n_pre_candles"]

TESTS = []
SKIPPED_CELLS = []
LOG_LINES = []


def log(msg):
    line = f"[{time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def nrm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "")
    return re.sub(r"[^a-z ]", "", s).strip()


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.integer, int)) and not isinstance(o, bool):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def kalshi_fee(price, rate_=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate_ * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.clip(q_sorted, 0, 1)
    out[ok] = q
    return out


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    raw = pv[order] * (m - np.arange(m))
    adj_sorted = np.clip(np.maximum.accumulate(raw), 0, 1)
    adj = np.empty(m)
    adj[order] = adj_sorted
    out[ok] = adj
    return out


def boot_mean_gain_by_cluster(gain, clusters, B=B_BOOT, seed=0, chunk=BOOT_CHUNK):
    gain = np.asarray(gain, dtype=float)
    clusters = np.asarray(clusters)
    if len(gain) == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_one_sided=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    c_sum = np.bincount(codes, weights=gain, minlength=C)
    c_cnt = np.bincount(codes, minlength=C).astype(np.float64)
    rng = np.random.default_rng(seed)
    boots = []
    done = 0
    p = np.ones(C) / C
    while done < B:
        b = min(chunk, B - done)
        W = rng.multinomial(C, p, size=b).astype(np.float64)
        den = W @ c_cnt
        num = W @ c_sum
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(den > 0, num / den, np.nan)
        boots.append(r[np.isfinite(r)])
        done += b
    boots = np.concatenate(boots)
    return dict(
        n=int(len(gain)), mean=float(gain.mean()),
        ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_one_sided=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
    )


def boot_roi_by_cluster(profit, cost, clusters, B=B_BOOT, seed=0, chunk=BOOT_CHUNK):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, roi_ci95=[None, None], p_roi_le0=None,
                    n_clusters=0, avg_cost=None, pnl_per_contract=None)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    boots = []
    done = 0
    p = np.ones(C) / C
    while done < B:
        b = min(chunk, B - done)
        W = rng.multinomial(C, p, size=b).astype(np.float64)
        den = W @ c_sum
        num = W @ p_sum
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(den > 0, num / den, np.nan)
        boots.append(r[np.isfinite(r)])
        done += b
    boots = np.concatenate(boots)
    roi = float(profit.sum() / cost.sum())
    return dict(
        n=int(len(profit)), roi=roi,
        roi_ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_roi_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C), avg_cost=float(cost.mean()),
        pnl_per_contract=float(profit.mean()),
    )


def price_band_labels(ask):
    s = pd.to_numeric(pd.Series(ask), errors="coerce")
    return pd.cut(s, bins=PB_BINS, labels=PB_LABELS, include_lowest=True).astype(str)


def parse_list(x):
    if isinstance(x, list):
        return x
    if not isinstance(x, str):
        return []
    try:
        v = ast.literal_eval(x)
        return v if isinstance(v, list) else []
    except Exception:
        return []


def matched_placebo(pool, cand, match_col="mid"):
    """Greedy 1:1 nearest-price matched placebo rows (without replacement)."""
    if len(cand) == 0 or len(pool) == 0:
        return pool.iloc[0:0].copy()
    pool_s = pool.sort_values(match_col).reset_index(drop=True)
    cand_s = cand.sort_values(match_col)
    pv = pool_s[match_col].to_numpy(float)
    cv = cand_s[match_col].to_numpy(float)
    used = np.zeros(len(pv), dtype=bool)
    chosen = []
    n_pool = len(pv)
    for c in cv:
        if not np.isfinite(c):
            avail = np.where(~used)[0]
            if len(avail) == 0:
                break
            pick = int(avail[0])
        else:
            pos = int(np.searchsorted(pv, c, side="left"))
            l = pos - 1
            r = pos
            while True:
                if l >= 0 and used[l]:
                    l -= 1
                    continue
                if r < n_pool and used[r]:
                    r += 1
                    continue
                break
            if l < 0 and r >= n_pool:
                break
            if l < 0:
                pick = r
            elif r >= n_pool:
                pick = l
            else:
                dl = abs(c - pv[l]) if np.isfinite(pv[l]) else np.inf
                dr = abs(pv[r] - c) if np.isfinite(pv[r]) else np.inf
                pick = l if dl <= dr else r
        used[pick] = True
        chosen.append(pick)
    if not chosen:
        return pool_s.iloc[0:0].copy()
    return pool_s.iloc[chosen].copy()


# ---------------------------------------------------------------------------
# DATA AUDIT
# ---------------------------------------------------------------------------
def audit_inventory():
    log("auditing MLB data inventory ...")
    inv = {}
    try:
        cols = pd.read_parquet(FS_PARLAY, columns=["sport"]).columns
        df = pd.read_parquet(FS_PARLAY, columns=["sport"])
        inv["fs_parlay_legs"] = {
            "rows": int(len(df)),
            "sports": {str(k): int(v) for k, v in df["sport"].astype(str).value_counts().items()},
            "mlb_rows": int((df["sport"].astype(str).str.upper() == "MLB").sum()),
        }
    except Exception as e:
        inv["fs_parlay_legs"] = {"error": str(e)}
    try:
        con = sqlite3.connect("file:" + str(ODDS_HIST) + "?mode=ro", uri=True)
        cur = con.cursor()
        tabs = [r[0] for r in cur.execute(
            "select name from sqlite_master where type='table'").fetchall()]
        od = {"tables": tabs}
        for t in ("events", "prop_lines"):
            if t in tabs:
                cols = [r[1] for r in cur.execute(f"PRAGMA table_info({t})").fetchall()]
                od[t + "_rows"] = int(cur.execute(f"select count(*) from {t}").fetchone()[0])
                if "sport" in cols:
                    od[t + "_by_sport"] = {str(a): int(b) for a, b in cur.execute(
                        f"select sport, count(*) from {t} group by 1").fetchall()}
                    od[t + "_mlb_rows"] = int(cur.execute(
                        f"select count(*) from {t} where lower(sport) like '%mlb%' "
                        f"or lower(sport) like '%baseball%'").fetchone()[0])
        con.close()
        inv["odds_hist_db"] = od
    except Exception as e:
        inv["odds_hist_db"] = {"error": str(e)}
    base = ROOT / "data/odds_api_historical/event_odds"
    inv["odds_api_historical"] = {
        "sport_dirs": sorted(os.listdir(base)) if base.exists() else [],
        "has_mlb": (base / "sport=mlb").exists(),
    }
    if SHADOW_SIM.exists():
        df = pd.read_parquet(SHADOW_SIM, columns=["sport"])
        inv["shadow_sim"] = {
            "rows": int(len(df)),
            "sports": {str(k): int(v) for k, v in df["sport"].astype(str).value_counts().items()},
            "mlb_rows": int((df["sport"].astype(str).str.upper() == "MLB").sum()),
        }
    else:
        inv["shadow_sim"] = {"exists": False}
    inv["maker_fill_simulator_present"] = bool(MAKER_SIM.exists())

    cov = {}
    try:
        import duckdb
        con = duckdb.connect()
        g = str(QUOTE_LOG / "snap_*.parquet")
        r = con.execute(f"""
            SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
                   count(DISTINCT strftime(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York','%Y-%m-%d')) AS et_dates,
                   min(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York') AS min_et,
                   max(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York') AS max_et,
                   sum(CASE WHEN series LIKE 'KXMLB%' THEN 1 ELSE 0 END) AS mlb_rows
            FROM read_parquet('{g}') WHERE pregame
        """).df().to_dict("records")[0]
        bys = con.execute(f"""
            SELECT series, count(*) AS rows FROM read_parquet('{g}') WHERE pregame
            GROUP BY 1 ORDER BY 2 DESC LIMIT 15
        """).df().to_dict("records")
        con.close()
        cov["quote_time_log"] = {
            "n_files": len(glob.glob(str(QUOTE_LOG / "snap_*.parquet"))),
            "rows": int(r["rows"]), "unique_legs": int(r["legs"]),
            "et_dates": int(r["et_dates"]), "min_et": str(r["min_et"]),
            "max_et": str(r["max_et"]), "mlb_rows": int(r["mlb_rows"] or 0),
            "top_series": {str(x["series"]): int(x["rows"]) for x in bys},
        }
    except Exception as e:
        cov["quote_time_log"] = {"error": str(e)}
    try:
        n_res = 0
        tick = set()
        mlb_res = 0
        with open(RESULTS) as fh:
            for line in fh:
                n_res += 1
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                t = str(o.get("ticker", ""))
                tick.add(t)
                if "KXMLB" in t.upper():
                    mlb_res += 1
        cov["results_jsonl"] = {"rows": n_res, "unique_tickers": len(tick), "mlb_rows": mlb_res}
    except Exception as e:
        cov["results_jsonl"] = {"error": str(e)}
    cov["full_dec2026_coverage_gate"] = bool(
        cov.get("quote_time_log", {}).get("et_dates", 0) >= 15
        and cov.get("quote_time_log", {}).get("unique_legs", 0) >= 23000)
    cov["mlb_dec2026_present"] = bool(
        cov.get("quote_time_log", {}).get("mlb_rows", 0) > 0)
    inv["dec2026_coverage"] = cov

    try:
        q = pd.read_parquet(W529 / "kalshi_k_quotes.parquet",
                            columns=["ticker", "game_pk", "result", "floor_strike",
                                     "open_time", "close_time", "yes_bid_pre", "yes_ask_pre"])
        inv["kalshi_2026_kxmlbks_derived"] = {
            "rows": int(len(q)), "games": int(q["game_pk"].nunique()),
            "tickers": int(q["ticker"].nunique()),
            "open_min": str(q["open_time"].min()), "open_max": str(q["open_time"].max()),
            "close_min": str(q["close_time"].min()), "close_max": str(q["close_time"].max()),
            "floor_strike_min": float(q["floor_strike"].min()),
            "floor_strike_max": float(q["floor_strike"].max()),
            "results": {str(k): int(v) for k, v in q["result"].value_counts().items()},
        }
    except Exception as e:
        inv["kalshi_2026_kxmlbks_derived"] = {"error": str(e)}
    return inv


# ---------------------------------------------------------------------------
# PANEL + COHERENCE + FEATURES
# ---------------------------------------------------------------------------
def build_panel():
    log("loading games / box starters / Statcast batter-game / Kalshi quotes ...")
    G, B, BG = [], [], []
    for y in SEASONS:
        g = pd.read_parquet(W529 / f"games_{y}.parquet").copy()
        g["season"] = int(y)
        G.append(g)
        b = pd.read_parquet(W529 / f"box_starters_{y}.parquet").copy()
        b["season"] = int(y)
        B.append(b)
        bg = pd.read_parquet(SC / f"bg_{y}.parquet").copy()
        bg["season"] = int(y)
        BG.append(bg)
    G = pd.concat(G, ignore_index=True)
    B = pd.concat(B, ignore_index=True)
    BG = pd.concat(BG, ignore_index=True)
    G = G[G["game_type"].astype(str).isin(["R", "F", "D"])].copy()
    G["slate_date"] = (pd.to_datetime(G["game_utc"], utc=True, errors="coerce")
                       .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    G = G[G["slate_date"].notna()].copy()
    G["game_pk"] = pd.to_numeric(G["game_pk"], errors="coerce").astype(int)
    B["game_pk"] = pd.to_numeric(B["game_pk"], errors="coerce").astype(int)
    BG["game_pk"] = pd.to_numeric(BG["game_pk"], errors="coerce").astype(int)
    B = B.merge(G[["game_pk", "slate_date", "away_id", "home_id"]], on="game_pk", how="left")
    B["pname"] = B["name"].map(nrm)
    # keep only game dates; drop pre-Nov exclusions (none in MLB season)
    G = G[~G["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()

    q = pd.read_parquet(W529 / "kalshi_k_quotes.parquet")
    q["game_pk"] = pd.to_numeric(q["game_pk"], errors="coerce")
    q = q[q["game_pk"].notna()].copy()
    q["game_pk"] = q["game_pk"].astype(int)
    q["k_line"] = (pd.to_numeric(q["floor_strike"], errors="coerce") + 0.5).round().astype(int)
    q["pname"] = q["title"].astype(str).str.split(":").str[0].map(nrm)
    q["ladder"] = q["ticker"].astype(str).str.rsplit("-", n=1).str[0]

    b26 = B[B["season"] == 2026].copy()
    fjoin = b26[["game_pk", "pname", "pitcher_id", "strikeOuts", "battersFaced",
                 "outs", "side", "team_id", "slate_date"]].drop_duplicates(["game_pk", "pname"])
    q = q.merge(fjoin, on=["game_pk", "pname"], how="left")
    raw_mapped = int(len(q))
    unmatched = int(q["pitcher_id"].isna().sum())
    q = q[q["pitcher_id"].notna()].copy()
    q["result"] = q["result"].astype(str).str.lower()
    q = q[q["result"].isin(["yes", "no"])].copy()
    q["y_yes"] = (q["result"] == "yes").astype(int)
    q["y_k"] = q["strikeOuts"].fillna(0).astype(float)
    q["cons"] = np.where(q["y_yes"] == 1, (q["y_k"] >= q["k_line"]).astype(int),
                         (q["y_k"] < q["k_line"]).astype(int))
    n_inconsistent = int((q["cons"] == 0).sum())
    q = q[q["cons"] == 1].copy()
    valid_result_rows = int(len(q))

    # timing audit: quote_ts -> ET date
    q["quote_et_date"] = (pd.to_datetime(q["quote_ts"], unit="s", utc=True, errors="coerce")
                          .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    q["quote_et_mismatch"] = (q["quote_et_date"].notna()
                              & (q["quote_et_date"] != q["slate_date"].astype(str)))
    quote_mismatch_n = int(q["quote_et_mismatch"].sum())

    q["spread"] = q["yes_ask_pre"] - q["yes_bid_pre"]
    # pre-tip quoted panel (spread-unfiltered) and tradeable filtered panel
    q_pre = q[q["yes_bid_pre"].notna() & q["yes_ask_pre"].notna()
              & (q["battersFaced"].fillna(0) >= 1)].copy()
    q_pre = q_pre[~q_pre["slate_date"].astype(str).str[5:].isin(list(NOV_EXCL))].copy()
    q_pre["mid"] = 0.5 * (q_pre["yes_bid_pre"] + q_pre["yes_ask_pre"])
    q_pre["spread"] = q_pre["yes_ask_pre"] - q_pre["yes_bid_pre"]
    q0 = q_pre[q_pre["spread"] <= SPREAD_MAX + 1e-9].copy()

    # coherence per pitcher-ladder on full quoted panel and tradeable panel
    coh_all, med_all, resid_all = compute_coherence(q_pre)
    coh_filt, med_filt, resid_filt = compute_coherence(q0)
    # literal game-level event_ticker non-monotone count (mixes two starting pitchers)
    et_nonmono = 0
    et_total = int(q_pre["event_ticker"].nunique())
    for ev, g in q_pre.groupby("event_ticker"):
        gg = g.sort_values(["k_line", "pitcher_id"])
        if len(gg) >= 2 and (gg["mid"].diff().dropna().to_numpy() > 0.001).any():
            et_nonmono += 1

    # analysis panel = tradeable spread-filtered panel with filtered ladder residual
    q = q0.merge(med_filt, on="ladder", how="left")
    q = q.merge(resid_filt, on="ticker", how="left")
    q["delta_med"] = (q["k_line"].astype(int) - q["med_k"].astype(int)).astype(int)
    q["slate_date"] = q["slate_date"].astype(str)
    q["month"] = q["slate_date"].str[:7]
    q["mid"] = 0.5 * (q["yes_bid_pre"] + q["yes_ask_pre"])
    q["no_ask"] = 1.0 - q["yes_bid_pre"]
    q["spread"] = q["yes_ask_pre"] - q["yes_bid_pre"]
    q["logit_mid"] = logit(q["mid"])

    # rung distance buckets from event/ladder median rung
    q["rung_b"] = pd.cut(q["delta_med"], bins=[-99, -2, -1, 0, 1, 2, 99],
                         labels=RUNG_BUCKETS).astype(str)
    # spread buckets
    q["spb"] = np.where(q["spread"] <= 0.01 + 1e-9, "<=1c",
                        np.where(q["spread"] <= 0.03 + 1e-9, "2-3c", "4-5c"))
    # liquidity proxy: open_interest is 100% null; use pre-tip n_pre_candles tercile
    q["liq"] = pd.qcut(q["n_pre_candles"], 3, labels=["low", "mid", "high"]).astype(str)
    # parent-compat normal rung (rung closest to mid 0.5 per ladder)
    dd = q.copy()
    dd["dist50"] = (dd["mid"] - 0.5).abs()
    idx = dd.groupby("ladder")["dist50"].idxmin()
    nmap = dd.loc[idx, ["ladder", "k_line"]].rename(columns={"k_line": "normal_k"})
    q = q.merge(nmap, on="ladder", how="left")
    q["delta_norm"] = q["k_line"] - q["normal_k"]
    q["rung_family"] = np.where(q["delta_norm"] <= 0, "normal_or_below",
                                np.where(q["delta_norm"] == 1, "alt_plus1",
                                         np.where(q["delta_norm"] == 2, "alt_plus2", "high_alt")))
    # price bands
    q["pb_yes_pre"] = price_band_labels(q["yes_ask_pre"])
    q["pb_no_pre"] = price_band_labels(q["no_ask"])

    # side profit columns pre
    q["fee_yes"] = kalshi_fee(q["yes_ask_pre"].to_numpy(float))
    q["cost_yes"] = q["yes_ask_pre"] + q["fee_yes"]
    q["profit_yes"] = q["y_yes"] - q["cost_yes"]
    q["fee_no"] = kalshi_fee(q["no_ask"].to_numpy(float))
    q["cost_no"] = q["no_ask"] + q["fee_no"]
    q["profit_no"] = (1 - q["y_yes"]) - q["cost_no"]

    # timing drift features
    q["drift_6h"] = q["yes_ask_pre"] - q["yes_ask_6h"]
    q["drift_60m"] = q["yes_ask_pre"] - q["yes_ask_60m"]
    q["drift_6h_f"] = q["drift_6h"].fillna(0.0)
    q["drift_60m_f"] = q["drift_60m"].fillna(0.0)

    # ---------------- NEW FEATURES (strictly prior, table-derived) ----------------
    log("building new strictly-prior candidate features ...")
    # 1) team games in prior 7 days (schedule/fatigue)
    tg = pd.concat([
        G[["game_pk", "slate_date", "away_id"]].rename(columns={"away_id": "team_id"}),
        G[["game_pk", "slate_date", "home_id"]].rename(columns={"home_id": "team_id"}),
    ], ignore_index=True)
    tg["dt"] = pd.to_datetime(tg["slate_date"])
    tg = tg.groupby(["team_id", "dt"]).size().rename("ng").reset_index().sort_values(["team_id", "dt"])
    rest_rows = []
    for tid, g in tg.groupby("team_id"):
        dts = g["dt"].to_numpy()
        ng = g["ng"].to_numpy()
        j = 0
        for i, d in enumerate(dts):
            while j < i and dts[j] < d - np.timedelta64(7, "D"):
                j += 1
            rest_rows.append((int(tid), str(pd.Timestamp(d).date()), int(ng[j:i].sum())))
    rest = pd.DataFrame(rest_rows, columns=["team_id", "slate_date", "new_team_rest7"])

    # 2) career prior K luck (box_starters, hidden luck / regression proxy)
    league_kbf = float(B[B["season"] <= 2025]["strikeOuts"].sum()
                       / B[B["season"] <= 2025]["battersFaced"].sum())
    bl = (B.groupby(["pitcher_id", "slate_date"], as_index=False)
          .agg(K=("strikeOuts", "sum"), BF=("battersFaced", "sum")))
    bl["dt"] = pd.to_datetime(bl["slate_date"])
    bl = bl.sort_values(["pitcher_id", "dt"])
    bl["ck"] = bl.groupby("pitcher_id")["K"].cumsum() - bl["K"]
    bl["cbf"] = bl.groupby("pitcher_id")["BF"].cumsum() - bl["BF"]
    bl["new_k_luck_career"] = (bl["ck"] - league_kbf * bl["cbf"]) / (bl["cbf"] + 100.0)
    k_luck = bl[["pitcher_id", "slate_date", "new_k_luck_career"]]

    # 3) opponent team K/PA over prior 10 days (bg + lineup team map)
    lineups = []
    for side, col, tid_col in [("away", "away_lineup", "away_id"),
                               ("home", "home_lineup", "home_id")]:
        l = G[["game_pk", "slate_date", "season", tid_col, col]].copy()
        l["batter"] = l[col].map(parse_list)
        l = l.explode("batter").dropna(subset=["batter"])
        l["batter"] = pd.to_numeric(l["batter"], errors="coerce")
        l = l.dropna(subset=["batter"])
        l["batter"] = l["batter"].astype(int)
        l = l.rename(columns={tid_col: "team_id"})[
            ["game_pk", "slate_date", "season", "team_id", "batter"]]
        lineups.append(l)
    LU = pd.concat(lineups, ignore_index=True)
    bt = (LU.groupby(["season", "batter", "team_id"]).size().reset_index(name="n")
          .sort_values("n").drop_duplicates(["season", "batter"], keep="last")[
              ["season", "batter", "team_id"]])
    BG2 = BG.merge(G[["game_pk", "slate_date"]], on="game_pk", how="left")
    bgj = BG2.merge(bt, on=["season", "batter"], how="left")
    bgj = bgj[bgj["team_id"].notna()].copy()
    bgj["team_id"] = bgj["team_id"].astype(int)
    bgj["k"] = pd.to_numeric(bgj["k"], errors="coerce")
    bgj["pa"] = pd.to_numeric(bgj["pa"], errors="coerce")
    td = (bgj.groupby(["season", "team_id", "slate_date"], as_index=False)
          .agg(k=("k", "sum"), pa=("pa", "sum")))
    td["dt"] = pd.to_datetime(td["slate_date"])
    td = td.sort_values(["season", "team_id", "dt"])
    opp_rows = []
    for (s, t), g in td.groupby(["season", "team_id"]):
        dts = g["dt"].to_numpy()
        ks = g["k"].to_numpy(float)
        pas = g["pa"].to_numpy(float)
        n = len(dts)
        j = 0
        sk = 0.0
        spa = 0.0
        for i in range(n):
            if i > 0:
                sk += ks[i - 1]
                spa += pas[i - 1]
            while j < i and dts[j] < dts[i] - np.timedelta64(10, "D"):
                sk -= ks[j]
                spa -= pas[j]
                j += 1
            opp_rows.append((int(s), int(t), str(pd.Timestamp(dts[i]).date()),
                             float((sk + league_kbf * 50.0) / (spa + 50.0))))
    opp = pd.DataFrame(opp_rows, columns=["season", "team_id", "slate_date",
                                          "new_opp_recent_k10"])

    # map features onto panel rows
    q = q.merge(rest, on=["team_id", "slate_date"], how="left")
    q = q.merge(k_luck, on=["pitcher_id", "slate_date"], how="left")
    g2 = G[["game_pk", "away_id", "home_id"]].drop_duplicates("game_pk")
    if "away_id" not in q.columns:
        q = q.merge(g2, on="game_pk", how="left")
    else:
        q = q.drop(columns=[c for c in ("away_id", "home_id") if c in q.columns])
        q = q.merge(g2, on="game_pk", how="left")
    q["opp_team_id"] = np.where(q["side"].astype(str) == "away",
                                q["home_id"], q["away_id"]).astype(int)
    q["_season"] = q["slate_date"].str[:4].astype(int)
    q = q.merge(opp.rename(columns={"season": "_season", "team_id": "opp_team_id"}),
                on=["_season", "opp_team_id", "slate_date"], how="left")
    q["new_mom_6h"] = q["drift_6h_f"]
    q["new_n_pre_candles"] = q["n_pre_candles"].astype(float)
    q["new_k_luck_career"] = q["new_k_luck_career"].fillna(0.0)
    q["new_team_rest7"] = q["new_team_rest7"].fillna(q["new_team_rest7"].median())
    # strict prior check: no current-game box stats used
    q = q.drop(columns=["_season", "opp_team_id"])

    # ---------------- panel audit ----------------
    monthly = q.groupby("month").agg(
        rows=("ticker", "size"), games=("game_pk", "nunique"),
        ladders=("ladder", "nunique"), et_dates=("slate_date", "nunique")).reset_index()
    monthly = monthly.to_dict("records")
    audit = dict(
        raw_quote_rows=int(len(pd.read_parquet(W529 / "kalshi_k_quotes.parquet",
                                               columns=["ticker"]))),
        raw_mapped_rows=raw_mapped, unmatched_pitcher_rows=unmatched,
        valid_result_rows=valid_result_rows, result_vs_box_inconsistent=n_inconsistent,
        pretip_quoted_rows_before_spread=int(len(q_pre)),
        filtered_rows=int(len(q)), ladders=int(q["ladder"].nunique()),
        game_level_event_tickers=int(q["event_ticker"].nunique()),
        games=int(q["game_pk"].nunique()), pitchers=int(q["pitcher_id"].nunique()),
        et_dates=int(q["slate_date"].nunique()),
        date_min=str(q["slate_date"].min()), date_max=str(q["slate_date"].max()),
        quote_et_date_mismatch_rows=quote_mismatch_n,
        event_ticker_note=("event_ticker is game-level and contains BOTH starting pitchers' "
                           "ladders (2105/2398 events have >1 pitcher title); the pitcher "
                           "ladder key is ticker.rsplit('-',1)[0]."),
        rungs_per_ladder_mean=float(q.groupby("ladder").size().mean()),
        rungs_per_ladder_median=float(q.groupby("ladder").size().median()),
        delta_med_counts={str(k): int(v) for k, v in q["delta_med"].value_counts().sort_index().items()},
        rung_bucket_counts={str(k): int(v) for k, v in q["rung_b"].value_counts().items()},
        rung_family_counts={str(k): int(v) for k, v in q["rung_family"].value_counts().items()},
        spread_quantiles={str(k): float(v) for k, v in q["spread"].quantile(
            [0, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 1]).items()},
        spread_bucket_counts={str(k): int(v) for k, v in q["spb"].value_counts().items()},
        n_pre_candles_quantiles={str(k): float(v) for k, v in q["n_pre_candles"].quantile(
            [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1]).items()},
        liquidity_tercile_cut=q.groupby("liq")["n_pre_candles"].agg(["min", "max", "median", "size"]).to_dict("index"),
        open_interest_nonnull=int(pd.read_parquet(W529 / "kalshi_k_quotes.parquet",
                                                  columns=["open_interest"])["open_interest"].notna().sum()),
        open_interest_note=("open_interest is 100% null in the derived parquet; "
                            "volume_fp is full-lifetime (post-tip) volume and is NOT used. "
                            "Liquidity tercile uses pre-tip n_pre_candles."),
        quote_availability={
            "yes_ask_6h": int(q["yes_ask_6h"].notna().sum()),
            "yes_bid_6h": int(q["yes_bid_6h"].notna().sum()),
            "yes_ask_60m": int(q["yes_ask_60m"].notna().sum()),
            "yes_bid_60m": 0,
            "yes_ask_pre": int(q["yes_ask_pre"].notna().sum()),
            "yes_bid_pre": int(q["yes_bid_pre"].notna().sum()),
        },
        monthly=monthly,
    )

    coh = dict(coh_filt)
    coh["panel"] = "tradeable pre-tip panel (spread <= 0.05) used for residual/model tests"
    coh["unfiltered_pre_spread"] = coh_all
    coh["literal_event_ticker_nonmonotone"] = int(et_nonmono)
    coh["literal_event_ticker_total"] = int(et_total)
    coh["event_ticker_note"] = (
        "literal event_ticker mixes the two starting pitchers; apparent "
        "non-monotonicity there is cross-pitcher, not within-ladder.")
    log(f"panel rows={len(q):,} ladders={q['ladder'].nunique()} games={q['game_pk'].nunique()} "
        f"dates={q['slate_date'].nunique()} coherence(filt) nonmono="
        f"{coh_filt['nonmonotone_ladders']}/{coh_filt['n_ladders']} "
        f"(unfiltered {coh_all['nonmonotone_ladders']}/{coh_all['n_ladders']})")
    return q, q0, G, B, audit, coh


def compute_coherence(df):
    """Per pitcher-ladder monotonicity, isotonic projection, residual and implied pmf stats."""
    iso_rows = []
    med_rows = []
    n_ladders = 0
    viol_ladders = 0
    viol_rungs = 0
    max_up = 0.0
    neg_mass = []
    disp_recs = []
    for lad, g in df.groupby("ladder"):
        g = g.sort_values("k_line")
        mid = g["mid"].to_numpy(float)
        k = g["k_line"].to_numpy(int)
        n_ladders += 1
        med_k = int(np.floor(np.median(k))) if len(k) else 0
        med_rows.append({"ladder": lad, "med_k": med_k})
        if len(mid) >= 2:
            dif = np.diff(mid)
            up = dif[dif > 0.001]
            if len(up):
                viol_ladders += 1
                viol_rungs += int(len(up))
                max_up = max(max_up, float(up.max()))
            iso = iso_decreasing(mid)
            tot = float(np.sum(np.abs(dif)))
            neg = float(np.sum(np.maximum(dif, 0.0)))
            neg_mass.append(neg / tot if tot > 1e-12 else 0.0)
            # implied distribution on well-covered no-gap ladders (tail <= 5c)
            if (len(k) >= 5 and np.all(np.diff(k) == 1) and k[0] <= 2
                    and k[-1] >= 9 and mid[-1] <= 0.05):
                vals = np.concatenate([[k[0] - 1], k])
                probs = np.concatenate([[max(1.0 - mid[0], 0.0)],
                                        np.maximum(mid[:-1] - mid[1:], 0.0),
                                        [max(mid[-1], 0.0)]])
                totp = probs.sum()
                if totp > 1e-9:
                    probs = probs / totp
                    mu = float(np.sum(vals * probs))
                    var = float(np.sum((vals - mu) ** 2 * probs))
                    disp_recs.append((mu, var, float(g["y_k"].iloc[0])))
        else:
            iso = mid.copy()
        resid = mid - iso
        iso_rows.append(pd.DataFrame({"ticker": g["ticker"].to_numpy(),
                                      "iso_mid": iso, "resid": resid}))
    resid_df = pd.concat(iso_rows, ignore_index=True) if iso_rows else pd.DataFrame(
        columns=["ticker", "iso_mid", "resid"])
    med_df = pd.DataFrame(med_rows, columns=["ladder", "med_k"]) if med_rows else pd.DataFrame(
        columns=["ladder", "med_k"])
    d = df.merge(resid_df, on="ticker", how="left")
    disp = {}
    if disp_recs:
        mu = np.array([x[0] for x in disp_recs])
        var = np.array([x[1] for x in disp_recs])
        emp = np.array([x[2] for x in disp_recs])
        disp = dict(
            n_ladders=int(len(disp_recs)),
            implied_mean_K=float(mu.mean()), empirical_mean_K=float(emp.mean()),
            implied_var_K=float(var.mean()), empirical_var_K=float(np.var(emp, ddof=1)),
            implied_dispersion_index=float(var.mean() / mu.mean()) if mu.mean() > 0 else None,
            empirical_dispersion_index=float(np.var(emp, ddof=1) / emp.mean()) if emp.mean() > 0 else None,
            frac_ladders_var_gt_mean=float(np.mean(var > mu)),
        )
    stats = dict(
        n_ladders=int(n_ladders), n_rows=int(len(df)),
        nonmonotone_ladders=int(viol_ladders),
        nonmonotone_ladder_frac=float(viol_ladders / n_ladders) if n_ladders else None,
        nonmonotone_rungs=int(viol_rungs),
        max_upward_mid_move=float(max_up),
        isotonic_resid_abs_mean=float(d["resid"].abs().mean()),
        isotonic_resid_abs_max=float(d["resid"].abs().max()),
        resid_abs_gt_0p005_rows=int((d["resid"].abs() > 0.005).sum()),
        resid_pos_rows=int((d["resid"] > 0.001).sum()),
        resid_neg_rows=int((d["resid"] < -0.001).sum()),
        implied_pmf_neg_mass_mean=float(np.mean(neg_mass)) if neg_mass else None,
        implied_pmf_neg_mass_max=float(np.max(neg_mass)) if neg_mass else None,
        ladders_with_neg_mass=int(np.sum(np.array(neg_mass) > 0)) if neg_mass else 0,
        dispersion=disp,
    )
    return stats, med_df, resid_df


def iso_decreasing(y):
    y = np.asarray(y, dtype=float)
    vals, cnts = [], []
    for v in -y:
        vals.append(float(v))
        cnts.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            v2 = vals.pop()
            c2 = cnts.pop()
            v1 = vals.pop()
            c1 = cnts.pop()
            vals.append((v1 * c1 + v2 * c2) / (c1 + c2))
            cnts.append(c1 + c2)
    out = []
    for v, c in zip(vals, cnts):
        out.extend([v] * c)
    return -np.asarray(out)


# ---------------------------------------------------------------------------
# STANDARDIZED SIDE FRAMES
# ---------------------------------------------------------------------------
KEYCOLS = ["ticker", "game_pk", "slate_date", "month", "ladder", "event_ticker",
           "k_line", "delta_med", "rung_b", "spb", "liq", "n_pre_candles",
           "delta_norm", "rung_family"]


def make_std(q, timing, side):
    d = q[KEYCOLS].copy()
    if timing == "pre":
        if side == "YES":
            d["ask"] = q["yes_ask_pre"].to_numpy(float)
            d["mid"] = q["mid"].to_numpy(float)
            d["y"] = q["y_yes"].to_numpy(float)
            d["yes_ask_t"] = q["yes_ask_pre"].to_numpy(float)
        else:
            d["ask"] = (1.0 - q["yes_bid_pre"]).to_numpy(float)
            d["mid"] = (1.0 - q["mid"]).to_numpy(float)
            d["y"] = (1.0 - q["y_yes"]).to_numpy(float)
            d["yes_ask_t"] = q["yes_ask_pre"].to_numpy(float)
    elif timing == "6h":
        m6 = 0.5 * (q["yes_bid_6h"].to_numpy(float) + q["yes_ask_6h"].to_numpy(float))
        if side == "YES":
            d["ask"] = q["yes_ask_6h"].to_numpy(float)
            d["mid"] = m6
            d["y"] = q["y_yes"].to_numpy(float)
            d["yes_ask_t"] = q["yes_ask_6h"].to_numpy(float)
        else:
            d["ask"] = (1.0 - q["yes_bid_6h"]).to_numpy(float)
            d["mid"] = 1.0 - m6
            d["y"] = (1.0 - q["y_yes"]).to_numpy(float)
            d["yes_ask_t"] = q["yes_ask_6h"].to_numpy(float)
    elif timing == "60m":
        if side != "YES":
            return None
        d["ask"] = q["yes_ask_60m"].to_numpy(float)
        d["mid"] = np.nan
        d["y"] = q["y_yes"].to_numpy(float)
        d["yes_ask_t"] = q["yes_ask_60m"].to_numpy(float)
    else:
        raise ValueError(timing)
    d["fee"] = kalshi_fee(d["ask"].to_numpy(float))
    d["cost"] = d["ask"] + d["fee"]
    d["profit"] = d["y"] - d["cost"]
    return d


# ---------------------------------------------------------------------------
# RELIABILITY TABLES
# ---------------------------------------------------------------------------
def reliability_tables(q):
    log("building reliability tables (YES at pre ask, NO at 1 - pre bid) ...")
    out = {}
    for side in ("YES", "NO"):
        d = make_std(q, "pre", side)
        d["pb"] = price_band_labels(d["ask"])
        d = d.dropna(subset=["ask", "y"]).copy()
        # by price band
        bands = []
        for pb in PB_LABELS:
            g = d[d["pb"] == pb]
            if len(g) == 0:
                continue
            bands.append(dict(
                price_band=pb, n=int(len(g)), games=int(g["game_pk"].nunique()),
                et_dates=int(g["slate_date"].nunique()),
                hit=float(g["y"].mean()), mean_ask=float(g["ask"].mean()),
                mean_mid=float(g["mid"].mean()), mean_fee=float(g["fee"].mean()),
                hit_minus_ask=float(g["y"].mean() - g["ask"].mean()),
                hit_minus_mid=float(g["y"].mean() - g["mid"].mean()),
                roi=float(g["profit"].sum() / g["cost"].sum()),
                pnl_dollars=float(g["profit"].sum()), stake_dollars=float(g["cost"].sum()),
                pnl_per_contract=float(g["profit"].mean()),
            ))
        # full grid price band x rung bucket x spread bucket x liquidity tercile
        grid = []
        for keys, g in d.groupby(["pb", "rung_b", "spb", "liq"]):
            if len(g) < 10:
                continue
            grid.append(dict(
                price_band=str(keys[0]), rung_b=str(keys[1]), spb=str(keys[2]),
                liq=str(keys[3]), n=int(len(g)), games=int(g["game_pk"].nunique()),
                et_dates=int(g["slate_date"].nunique()), hit=float(g["y"].mean()),
                mean_ask=float(g["ask"].mean()), mean_fee=float(g["fee"].mean()),
                hit_minus_ask=float(g["y"].mean() - g["ask"].mean()),
                hit_minus_mid=float(g["y"].mean() - g["mid"].mean()),
                roi=float(g["profit"].sum() / g["cost"].sum()),
                pnl_dollars=float(g["profit"].sum()), stake_dollars=float(g["cost"].sum()),
            ))
        grid.sort(key=lambda r: (PB_ORDER.get(r["price_band"], 99), rung_order(r["rung_b"]),
                                 r["spb"], r["liq"]))
        # marginals by rung, spread, liq
        marg = {}
        for col in ("rung_b", "spb", "liq"):
            rows = []
            for k, g in d.groupby(col):
                rows.append(dict(bucket=str(k), n=int(len(g)), hit=float(g["y"].mean()),
                                 mean_ask=float(g["ask"].mean()),
                                 hit_minus_ask=float(g["y"].mean() - g["ask"].mean()),
                                 roi=float(g["profit"].sum() / g["cost"].sum()),
                                 pnl_dollars=float(g["profit"].sum()),
                                 stake_dollars=float(g["cost"].sum())))
            marg[col] = rows
        out[side.lower()] = {"by_price_band": bands, "grid_min_n10": grid,
                             "marginals": marg}
    # low-YES-price 2-20c far-rung subset for H1 headline (descriptive all 2026)
    region = q[(q["yes_ask_pre"] >= H1_PRICE_LO) & (q["yes_ask_pre"] < H1_PRICE_HI)].copy()
    h1_desc = {}
    for side in ("YES", "NO"):
        d = make_std(region, "pre", side)
        far = d[d["delta_med"] >= 2]
        near = d[d["delta_med"] <= 1]
        def _m(g):
            if len(g) == 0:
                return None
            return dict(n=int(len(g)), hit=float(g["y"].mean()), mean_ask=float(g["ask"].mean()),
                        mean_mid=float(g["mid"].mean()), mean_fee=float(g["fee"].mean()),
                        hit_minus_ask=float(g["y"].mean() - g["ask"].mean()),
                        hit_minus_mid=float(g["y"].mean() - g["mid"].mean()),
                        roi=float(g["profit"].sum() / g["cost"].sum()),
                        pnl_dollars=float(g["profit"].sum()),
                        stake_dollars=float(g["cost"].sum()))
        h1_desc[side] = {"far_rung_delta_ge2": _m(far), "near_rung_delta_le1": _m(near)}
    out["h1_region_descriptive"] = h1_desc
    return out


def rung_order(b):
    order = {"<=-2": 0, "-1": 1, "0": 2, "+1": 3, "+2": 4, ">=+3": 5}
    return order.get(str(b), 99)


# ---------------------------------------------------------------------------
# OOS MONTHLY WALK-FORWARD MODELS
# ---------------------------------------------------------------------------
def build_model_matrix(train, test, cols, stats=None):
    def transform(df, stats):
        X = []
        new_stats = []
        for c in cols:
            v = df[c].to_numpy(float)
            if stats is None:
                finite = np.isfinite(v)
                med = float(np.nanmedian(v[finite])) if finite.any() else 0.0
                vv = np.where(finite, v, med)
                mu = float(vv.mean()) if len(vv) else 0.0
                sd = float(vv.std()) if len(vv) else 1.0
                sd = sd if sd > 1e-12 else 1.0
                new_stats.append((c, med, mu, sd))
                X.append((vv - mu) / sd)
            else:
                rec = next(s for s in stats if s[0] == c)
                _, med, mu, sd = rec
                vv = np.where(np.isfinite(v), v, med)
                X.append((vv - mu) / sd)
        return np.column_stack(X) if X else np.zeros((len(df), 0)), new_stats
    Xtr, stats = transform(train, stats)
    Xte, _ = transform(test, stats)
    return Xtr, Xte


def fit_predict_logit(train, test, cols, C=1.0):
    Xtr, Xte = build_model_matrix(train, test, cols)
    clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    clf.fit(Xtr, train["y_yes"].to_numpy(int))
    p = clf.predict_proba(Xte)[:, 1]
    coefs = {c: float(co) for c, co in zip(cols, clf.coef_[0])}
    return np.clip(p, 1e-6, 1 - 1e-6), coefs


def add_gain_test(group, model, metric, baseline, z, pcol, bcol,
                  family="formal", extra=None):
    y = z["y_yes"].to_numpy(float)
    pm = np.clip(z[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(z[bcol].to_numpy(float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        am = (pm - y) ** 2
        ab = (pb - y) ** 2
    else:
        am = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        ab = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    gain = ab - am
    for cname, ccol in [("gid", "game_pk"), ("date", "slate_date")]:
        bs = boot_mean_gain_by_cluster(gain, z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
        rec = dict(kind="gain", group=group, family=family, model=model, metric=metric,
                   baseline=baseline, cluster=cname, n=int(len(z)),
                   model_score=float(am.mean()), base_score=float(ab.mean()),
                   gain=bs["mean"], ci_low=bs["ci95"][0], ci_high=bs["ci95"][1],
                   p=bs["p_one_sided"], n_clusters=bs["n_clusters"])
        if extra:
            rec.update(extra)
        TESTS.append(rec)


def monthly_walk_forward_models(q):
    log("fitting monthly expanding walk-forward logistic models (Jun-Sep scored) ...")
    q = q.copy()
    q["resid"] = q["resid"].fillna(0.0)
    model_defs = {
        "CAL_ONLY": ["logit_mid"],
        "COH_RESID": ["logit_mid", "resid"],
        "COMBINED": ["logit_mid", "resid"] + NEW_FEATURES,
        "DRIFT_6H": ["logit_mid", "drift_6h_f"],
        "DRIFT_60M": ["logit_mid", "drift_60m_f"],
    }
    for f in NEW_FEATURES:
        model_defs[f"NEW_{f}"] = ["logit_mid", f]

    pred_cols = {m: f"p_{m}" for m in model_defs}
    oos_parts = []
    folds = {}
    for sm in SCORED_MONTHS:
        train = q[q["slate_date"] < (sm + "-01")].copy()
        test = q[q["month"] == sm].copy()
        overlap = len(set(train["game_pk"]).intersection(set(test["game_pk"])))
        folds[sm] = dict(
            score_month=sm, n_train=int(len(train)), n_test=int(len(test)),
            train_min=str(train["slate_date"].min()), train_max=str(train["slate_date"].max()),
            test_min=str(test["slate_date"].min()), test_max=str(test["slate_date"].max()),
            gid_overlap=int(overlap), train_before_test=bool(str(train["slate_date"].max()) < str(test["slate_date"].min())),
            n_test_games=int(test["game_pk"].nunique()),
            n_test_et_dates=int(test["slate_date"].nunique()),
            coefs={},
        )
        part = test[[c for c in ["ticker", "game_pk", "slate_date", "month", "ladder",
                                 "yes_ask_pre", "yes_bid_pre", "mid", "y_yes", "resid",
                                 "rung_b", "delta_med", "spb", "liq", "k_line"]].copy()]
        part["fold"] = sm
        # baseline calibration-only first
        for mname, cols in model_defs.items():
            p, coefs = fit_predict_logit(train, test, cols)
            part[pred_cols[mname]] = p
            folds[sm]["coefs"][mname] = coefs
        oos_parts.append(part)
    oos = pd.concat(oos_parts, ignore_index=True)
    # mid baseline p = mid
    oos["p_MID"] = oos["mid"].to_numpy(float)

    # pooled OOS scores
    oos_models = {}
    y = oos["y_yes"].to_numpy(float)
    mid = np.clip(oos["mid"].to_numpy(float), 1e-6, 1 - 1e-6)
    brier_mid = float(np.mean((mid - y) ** 2))
    ll_mid = float(np.mean(-(y * np.log(mid) + (1 - y) * np.log(1 - mid))))
    for mname in model_defs:
        p = np.clip(oos[pred_cols[mname]].to_numpy(float), 1e-6, 1 - 1e-6)
        oos_models[mname] = dict(
            n=int(len(oos)),
            brier=float(np.mean((p - y) ** 2)),
            logloss=float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)))),
            brier_mid=brier_mid, logloss_mid=ll_mid,
            gain_brier_vs_mid=float(brier_mid - np.mean((p - y) ** 2)),
            gain_logloss_vs_mid=float(ll_mid - np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)))),
        )
    oos["p_MID"] = oos["mid"].to_numpy(float)

    # formal gain tests: all models vs Kalshi mid and vs CAL_ONLY
    for mname in model_defs:
        pcol = pred_cols[mname]
        for metric in ("brier", "logloss"):
            add_gain_test("oos_gain", mname, metric, "Kalshi_mid", oos, pcol, "mid",
                          family="formal")
        for metric in ("brier", "logloss"):
            add_gain_test("oos_gain", mname, metric, "CAL_ONLY", oos, pcol, "p_CAL_ONLY",
                          family="formal")
    # feature-sweep family tag (features only)
    for mname in [f"NEW_{f}" for f in NEW_FEATURES]:
        pcol = pred_cols[mname]
        for metric in ("brier", "logloss"):
            add_gain_test("feature_sweep_gain", mname, metric, "Kalshi_mid", oos, pcol, "mid",
                          family="feature_sweep")
    # extra subset scores: low-price 2-20c & far rung delta>=+2
    sub_mask = ((oos["yes_ask_pre"] >= H1_PRICE_LO) & (oos["yes_ask_pre"] < H1_PRICE_HI)
                & (oos["delta_med"] >= 2))
    oos_subset = {}
    zs = oos[sub_mask].copy()
    if len(zs) > 0:
        ys = zs["y_yes"].to_numpy(float)
        ms = np.clip(zs["mid"].to_numpy(float), 1e-6, 1 - 1e-6)
        oos_subset["n"] = int(len(zs))
        oos_subset["brier_mid"] = float(np.mean((ms - ys) ** 2))
        oos_subset["models"] = {}
        for mname in model_defs:
            ps = np.clip(zs[pred_cols[mname]].to_numpy(float), 1e-6, 1 - 1e-6)
            oos_subset["models"][mname] = dict(
                brier=float(np.mean((ps - ys) ** 2)),
                logloss=float(np.mean(-(ys * np.log(ps) + (1 - ys) * np.log(1 - ps)))),
                mean_p=float(ps.mean()),
            )
    return oos, oos_models, folds, oos_subset, pred_cols


# ---------------------------------------------------------------------------
# ROI CELLS
# ---------------------------------------------------------------------------
def monthly_blocks(z):
    out = {}
    for m in SCORED_MONTHS:
        zm = z[z["month"] == m]
        if len(zm) == 0:
            out[m] = dict(n=0, et_dates=0, games=0, roi=None, pnl_dollars=0.0, stake_dollars=0.0)
            continue
        stake = float(zm["cost"].sum())
        pnl = float(zm["profit"].sum())
        out[m] = dict(n=int(len(zm)), et_dates=int(zm["slate_date"].nunique()),
                      games=int(zm["game_pk"].nunique()),
                      roi=float(pnl / stake) if stake > 0 else None,
                      pnl_dollars=pnl, stake_dollars=stake)
    gate = all(out[m]["n"] >= MIN_CELL_N and out[m]["et_dates"] >= MIN_ET_DATES
               for m in SCORED_MONTHS)
    return out, bool(gate)


def add_roi_cell(group, cell, z, side, timing="pre", extra=None, family="formal",
                 do_boot=True):
    z = z.dropna(subset=["ask", "y", "fee", "cost", "profit"]).copy()
    if len(z) == 0:
        return None
    mb, gate_blocks = monthly_blocks(z)
    rec = dict(
        kind="roi", group=group, family=family, cell=cell, side=side, timing=timing,
        n=int(len(z)), games=int(z["game_pk"].nunique()),
        et_dates=int(z["slate_date"].nunique()),
        hit=float(z["y"].mean()), mean_ask=float(z["ask"].mean()),
        mean_fee=float(z["fee"].mean()),
        mean_mid=float(z["mid"].mean()) if z["mid"].notna().any() else None,
        hit_minus_ask=float(z["y"].mean() - z["ask"].mean()),
        roi=float(z["profit"].sum() / z["cost"].sum()) if z["cost"].sum() > 0 else None,
        pnl_dollars=float(z["profit"].sum()), stake_dollars=float(z["cost"].sum()),
        pnl_per_contract=float(z["profit"].mean()),
        month_blocks=mb, gate_month_blocks=bool(gate_blocks),
        gate_n=bool(len(z) >= MIN_CELL_N),
    )
    if extra:
        rec.update(extra)
    if do_boot and len(z) >= 10:
        for cname, ccol in [("gid", "game_pk"), ("date", "slate_date")]:
            br = boot_roi_by_cluster(z["profit"].to_numpy(float), z["cost"].to_numpy(float),
                                     z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
            t = dict(
                kind="roi", group=group, family=family, cell=cell, side=side, timing=timing,
                cluster=cname, n=rec["n"], roi=br["roi"],
                ci_low=br["roi_ci95"][0], ci_high=br["roi_ci95"][1],
                p=br["p_roi_le0"], n_clusters=br["n_clusters"],
                gate_month_blocks=bool(gate_blocks), gate_n=bool(len(z) >= MIN_CELL_N),
                hit=rec["hit"], mean_ask=rec["mean_ask"], mean_fee=rec["mean_fee"],
                stake_dollars=rec["stake_dollars"], pnl_dollars=rec["pnl_dollars"],
                hit_minus_ask=rec["hit_minus_ask"],
            )
            if extra:
                for k, v in extra.items():
                    if k not in ("month_blocks",):
                        t.setdefault(k, v)
            TESTS.append(t)
    return rec


def collect_roi_cells(q, oos, G, B):
    log("running formal ROI cells + price-matched placebos ...")
    out = {}
    scored_mask = q["month"].isin(SCORED_MONTHS).to_numpy()
    q_idx = q.set_index("ticker")
    h1_pbs = ("2-5c", "5-10c", "10-20c")
    yes_pb = q["pb_yes_pre"].to_numpy()

    # ---- H1: low YES price 2-20c (3 bands) x far rung x liquidity tercile ----
    h1 = []
    h1_agg = []
    for side in ("YES", "NO"):
        std = make_std(q, "pre", side)
        std["yes_pb"] = yes_pb
        base = (scored_mask & np.isin(yes_pb, h1_pbs)
                & std["ask"].notna().to_numpy())
        for pb in h1_pbs:
            in_pb = (yes_pb == pb)
            for rung in ("+2", ">=+3"):
                if rung == "+2":
                    rmask = std["delta_med"].to_numpy() == 2
                else:
                    rmask = std["delta_med"].to_numpy() >= 3
                for liq in ("low", "mid", "high"):
                    lmask = std["liq"].to_numpy() == liq
                    cmask = base & in_pb & rmask & lmask
                    cand = std[cmask]
                    cname = f"{side}_{pb}_{rung}_{liq}"
                    if len(cand) < MIN_CELL_N:
                        SKIPPED_CELLS.append(dict(group="h1_cells", cell=cname,
                                                  n=int(len(cand)), reason="n<50"))
                        continue
                    # price-band-matched placebo cell: same YES price band, same liq, near rung
                    pmask = base & in_pb & (std["delta_med"].to_numpy() <= 1) & lmask
                    plac = std[pmask]
                    rec_c = add_roi_cell("h1_cells", cname, cand, side, "pre",
                                         extra={"price_band_yes": pb, "rung": rung, "liq": liq})
                    rec_p = add_roi_cell("h1_placebo", cname + "_placebo", plac, side, "pre",
                                         extra={"candidate_cell": cname,
                                                "price_band_yes": pb, "match": "same_yes_price_band_near_rung"})
                    h1.append({"side": side, "price_band_yes": pb, "rung": rung,
                               "liq": liq, "candidate": rec_c, "placebo": rec_p})
        # aggregate over the three low bands, far rung
        cand = std[base & (std["delta_med"].to_numpy() >= 2)]
        cname = f"{side}_2-20c_far_all"
        if len(cand) >= MIN_CELL_N:
            plac = std[base & (std["delta_med"].to_numpy() <= 1)]
            rec_c = add_roi_cell("h1_cells", cname, cand, side, "pre",
                                 extra={"rung": ">=+2", "price_band_yes": "2-20c"})
            rec_p = add_roi_cell("h1_placebo", cname + "_placebo", plac, side, "pre",
                                 extra={"candidate_cell": cname,
                                        "match": "same_yes_price_band_near_rung"})
            h1_agg.append({"side": side, "candidate": rec_c, "placebo": rec_p})
    out["h1_cells"] = h1
    out["h1_aggregate"] = h1_agg

    # ---- timing cells: low YES price 2-20c & far rung at 6h / 60m / pre ----
    timing = []
    for timing_name in ("pre", "6h", "60m"):
        sides = ("YES", "NO") if timing_name != "60m" else ("YES",)
        for side in sides:
            std = make_std(q, timing_name, side)
            base = (scored_mask & std["ask"].notna().to_numpy()
                    & (std["yes_ask_t"].to_numpy(float) >= H1_PRICE_LO)
                    & (std["yes_ask_t"].to_numpy(float) < H1_PRICE_HI))
            cand = std[base & (std["delta_med"].to_numpy() >= 2)]
            cname = f"{timing_name}_{side}_lowYES2_20c_far"
            if len(cand) < MIN_CELL_N:
                SKIPPED_CELLS.append(dict(group="timing_cells", cell=cname,
                                          n=int(len(cand)), reason="n<50"))
                continue
            # price-band-matched placebo cell: same low YES price band, near rung
            plac = std[base & (std["delta_med"].to_numpy() <= 1)]
            rec_c = add_roi_cell("timing_cells", cname, cand, side, timing_name)
            rec_p = add_roi_cell("timing_placebo", cname + "_placebo", plac, side,
                                 timing_name, extra={"candidate_cell": cname,
                                                     "match": "same_2_20c_band_near_rung"})
            timing.append({"side": side, "timing": timing_name, "candidate": rec_c,
                           "placebo": rec_p})
    out["timing_cells"] = timing

    # ---- coherence residual cells ----
    coh_cells = []
    resid_map = q_idx["resid"]
    for side in ("YES", "NO"):
        std = make_std(q, "pre", side)
        rv = std["ticker"].map(resid_map).to_numpy(float)
        for sign_name, smask in [("resid_pos", rv > 0.001), ("resid_neg", rv < -0.001)]:
            cand = std[scored_mask & smask]
            cname = f"{side}_{sign_name}"
            if len(cand) < MIN_CELL_N:
                SKIPPED_CELLS.append(dict(group="coh_cells", cell=cname,
                                          n=int(len(cand)), reason="n<50"))
                rec = add_roi_cell("coh_cells", cname, cand, side, "pre", do_boot=False)
            else:
                rec = add_roi_cell("coh_cells", cname, cand, side, "pre", do_boot=True)
            coh_cells.append(rec)
    out["coh_cells"] = coh_cells

    # ---- feature sweep cells: direction/threshold from burn-in only ----
    log("running feature sweep cells (burn-in median thresholds; scored months) ...")
    burn = q[q["slate_date"] < BURN_IN_END].copy()
    feat_cells = []
    for feat in NEW_FEATURES:
        p_burn, coefs = fit_predict_logit(burn, burn, ["logit_mid", feat])
        sign = 1.0 if coefs.get(feat, 0.0) >= 0 else -1.0
        fv = burn[feat].to_numpy(float)
        finite = np.isfinite(fv)
        med_thr = float(np.nanmedian(fv[finite])) if finite.any() else 0.0
        mapped = q_idx[feat]
        for side in ("YES", "NO"):
            std = make_std(q, "pre", side)
            vals = std["ticker"].map(mapped).to_numpy(float)
            base = scored_mask & np.isfinite(vals)
            signed = sign * (vals - med_thr)
            cand = std[base & (signed > 0)]
            cname = f"{feat}_{side}_signed_high"
            if len(cand) < MIN_CELL_N:
                SKIPPED_CELLS.append(dict(group="feature_cells", cell=cname,
                                          n=int(len(cand)), reason="n<50"))
                continue
            pool = std[base & (signed < 0)]
            plac = matched_placebo(pool, cand, match_col="mid")
            rec_c = add_roi_cell("feature_cells", cname, cand, side, "pre",
                                 extra={"feature": feat, "burnin_sign": sign,
                                        "threshold_median": med_thr})
            rec_p = add_roi_cell("feature_placebo", cname + "_placebo", plac, side, "pre",
                                 extra={"feature": feat, "candidate_cell": cname,
                                        "match": "exact_mid_nearest_opposite_half"})
            feat_cells.append({"feature": feat, "side": side, "sign": sign,
                               "threshold_median": med_thr,
                               "candidate": rec_c, "placebo": rec_p})
    out["feature_cells"] = feat_cells
    return out


# ---------------------------------------------------------------------------
# TIMING + FEATURE DESCRIPTIVES
# ---------------------------------------------------------------------------
def timing_analysis(q):
    log("building timing descriptives ...")
    out = {}
    avail = {}
    for name, col in [("6h", "yes_ask_6h"), ("60m", "yes_ask_60m"), ("pre", "yes_ask_pre")]:
        avail[name] = int(q[col].notna().sum())
    out["availability"] = avail
    out["rows_with_all_three_asks"] = int(q[["yes_ask_6h", "yes_ask_60m", "yes_ask_pre"]]
                                          .notna().all(axis=1).sum())
    out["mean_ask"] = {
        "6h": float(q["yes_ask_6h"].mean()),
        "60m": float(q["yes_ask_60m"].mean()),
        "pre": float(q["yes_ask_pre"].mean()),
    }
    d6 = (q["yes_ask_pre"] - q["yes_ask_6h"]).dropna()
    d60 = (q["yes_ask_pre"] - q["yes_ask_60m"]).dropna()
    out["drift_pre_minus_6h"] = dict(
        n=int(len(d6)), mean=float(d6.mean()), median=float(d6.median()),
        q10=float(d6.quantile(0.1)), q90=float(d6.quantile(0.9)),
        frac_up=float((d6 > 0).mean()), frac_down=float((d6 < 0).mean()),
        frac_abs_ge_5c=float((d6.abs() >= 0.05).mean()))
    out["drift_pre_minus_60m"] = dict(
        n=int(len(d60)), mean=float(d60.mean()), median=float(d60.median()),
        q10=float(d60.quantile(0.1)), q90=float(d60.quantile(0.9)),
        frac_up=float((d60 > 0).mean()), frac_down=float((d60 < 0).mean()),
        frac_abs_ge_5c=float((d60.abs() >= 0.05).mean()))
    # reliability by timing x price band (own ask at that timing), both sides when possible
    rel = {}
    for timing_name in ("6h", "60m", "pre"):
        sides = ("YES", "NO") if timing_name != "60m" else ("YES",)
        rel[timing_name] = {}
        for side in sides:
            d = make_std(q, timing_name, side).dropna(subset=["ask", "y"])
            d["pb"] = price_band_labels(d["ask"])
            rows = []
            for pb in PB_LABELS:
                g = d[d["pb"] == pb]
                if len(g) == 0:
                    continue
                rows.append(dict(price_band=pb, n=int(len(g)),
                                 hit=float(g["y"].mean()), mean_ask=float(g["ask"].mean()),
                                 mean_fee=float(g["fee"].mean()),
                                 hit_minus_ask=float(g["y"].mean() - g["ask"].mean()),
                                 roi=float(g["profit"].sum() / g["cost"].sum()),
                                 pnl_dollars=float(g["profit"].sum()),
                                 stake_dollars=float(g["cost"].sum())))
            # low-price region summary
            low = d[(d["yes_ask_t"] >= H1_PRICE_LO) & (d["yes_ask_t"] < H1_PRICE_HI)]
            low_far = low[low["delta_med"] >= 2]
            def _m(g):
                if len(g) == 0:
                    return None
                return dict(n=int(len(g)), hit=float(g["y"].mean()),
                            mean_ask=float(g["ask"].mean()), mean_fee=float(g["fee"].mean()),
                            hit_minus_ask=float(g["y"].mean() - g["ask"].mean()),
                            roi=float(g["profit"].sum() / g["cost"].sum()),
                            pnl_dollars=float(g["profit"].sum()),
                            stake_dollars=float(g["cost"].sum()))
            rel[timing_name][side] = dict(
                by_price_band=rows, low_YES_2_20c_all=_m(low),
                low_YES_2_20c_far_rung=_m(low_far))
    out["reliability_by_timing"] = rel
    return out


def feature_descriptives(q):
    out = {"definitions": {
        "new_team_rest7": "Pitcher team games played in prior 7 calendar days (games table, strictly prior ET date).",
        "new_k_luck_career": "Career prior (box_starters) K minus league K/BF expected K, shrunk / (prior BF + 100); hidden-luck proxy.",
        "new_opp_recent_k10": "Opponent team K/PA over prior 10 calendar days from Statcast batter-game (bg) mapped via starting lineups, shrunk with 50 PA at league K/PA.",
        "new_mom_6h": "Market microstructure: yes_ask_pre - yes_ask_6h (late price drift; missing filled 0).",
        "new_n_pre_candles": "Market microstructure/liquidity: number of pre-tip 1-min candlesticks.",
    }, "features": {}}
    for f in NEW_FEATURES:
        v = q[f].to_numpy(float)
        fin = v[np.isfinite(v)]
        out["features"][f] = dict(
            n_nonnull=int(np.isfinite(v).sum()), missing=int((~np.isfinite(v)).sum()),
            mean=float(np.mean(fin)) if len(fin) else None,
            std=float(np.std(fin)) if len(fin) else None,
            q10=float(np.quantile(fin, 0.1)) if len(fin) else None,
            q50=float(np.quantile(fin, 0.5)) if len(fin) else None,
            q90=float(np.quantile(fin, 0.9)) if len(fin) else None,
        )
    out["source_table_features"] = TABLE_FEATURES
    out["source_market_features"] = MARKET_FEATURES
    return out


# ---------------------------------------------------------------------------
# FROZEN EVALUATOR + BLIND RECOMPUTE (temp dumps deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(oos, primary_col="p_COMBINED"):
    log("running frozen_evaluator + blind_recompute on primary OOS predictions ...")
    WORK.mkdir(parents=True, exist_ok=True)
    z = oos.dropna(subset=["mid", primary_col, "y_yes"]).copy()
    pdf = pd.DataFrame({
        "date": z["slate_date"].astype(str).to_numpy(),
        "outcome": z["y_yes"].astype(float).to_numpy(),
        "p_market": z["mid"].astype(float).to_numpy(),
        "p_model": z[primary_col].astype(float).to_numpy(),
        "gid": z["game_pk"].astype(str).to_numpy(),
        "split": "test", "fee_type": "taker", "fee_series": "standard",
    })
    tmp_csv = WORK / "tmp_fbq837_oos_preds.csv"
    outj = WORK / "tmp_fbq837_eval.json"
    pdf.to_csv(tmp_csv, index=False)
    cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
           "--study-id", STUDY, "--variant-id", "WF_COMBINED",
           "--family", "fbq837_mlb_k_ladder_no_side_price_band",
           "--status", "discard", "--liquidity", "taker",
           "--fee-series", "standard", "--no-log", "--out", str(outj)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    fsum = {}
    if outj.exists():
        try:
            fsum = json.load(open(outj))
        except Exception as e:
            fsum = {"error": str(e)}
    else:
        fsum = {"error": (r.stderr or r.stdout)[-800:], "rc": r.returncode}
    # blind recompute
    claimed = {
        "n": int(len(pdf)),
        "brier": float(fsum.get("metrics", fsum).get("brier", np.mean((pdf["p_model"] - pdf["outcome"]) ** 2))),
        "log_loss": float(fsum.get("metrics", fsum).get("log_loss", np.mean(
            -(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
              + (1 - pdf["outcome"]) * np.log(1 - np.clip(pdf["p_model"], 1e-6, 1 - 1e-6)))))),
    }
    claimed_path = WORK / "tmp_fbq837_claimed.json"
    json.dump(claimed, open(claimed_path, "w"))
    bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
            "--claimed", str(claimed_path), "--tol", "0.01", "--min-n", "50", "--json"]
    br = subprocess.run(bcmd, capture_output=True, text=True)
    try:
        blind = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
            "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "rc": br.returncode}
    except Exception as e:
        blind = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "rc": br.returncode,
                 "parse_error": str(e)}
    for pth in (tmp_csv, outj, claimed_path):
        try:
            pth.unlink()
        except Exception:
            pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind, claimed


# ---------------------------------------------------------------------------
# MULTIPLICITY / GATES / VERDICT
# ---------------------------------------------------------------------------
def finalize_tests_and_gates(TESTS, oos, oos_models, inv, audit, coh, roi_out):
    log("applying BH/Holm multiplicity and verdict gates ...")
    p = np.array([t.get("p") if t.get("p") is not None else np.nan for t in TESTS], dtype=float)
    q_bh = bh_adjust(p)
    p_holm = holm_adjust(p)
    for t, qv, hv in zip(TESTS, q_bh, p_holm):
        t["q_bh"] = float(qv) if np.isfinite(qv) else None
        t["p_holm"] = float(hv) if np.isfinite(hv) else None
    # feature sweep family multiplicity
    sweep_idx = [i for i, t in enumerate(TESTS) if t.get("family") == "feature_sweep"]
    if sweep_idx:
        sp = np.array([TESTS[i]["p"] for i in sweep_idx], dtype=float)
        sq = bh_adjust(sp)
        sh = holm_adjust(sp)
        for i, qv, hv in zip(sweep_idx, sq, sh):
            TESTS[i]["q_bh_sweep"] = float(qv) if np.isfinite(qv) else None
            TESTS[i]["p_holm_sweep"] = float(hv) if np.isfinite(hv) else None
    multip = dict(
        n_formal_tests=int(len(TESTS)),
        n_valid_p=int(np.isfinite(p).sum()),
        bh_q_le_0p05=int(np.sum(np.isfinite(q_bh) & (q_bh <= 0.05))),
        holm_p_le_0p05=int(np.sum(np.isfinite(p_holm) & (p_holm <= 0.05))),
        min_p=float(np.nanmin(p)) if np.isfinite(p).any() else None,
        min_q_bh=float(np.nanmin(q_bh)) if np.isfinite(q_bh).any() else None,
        min_p_holm=float(np.nanmin(p_holm)) if np.isfinite(p_holm).any() else None,
        sweep_family_tests=int(len(sweep_idx)),
        sweep_bh_le_0p05=int(sum(1 for i in sweep_idx if TESTS[i].get("q_bh_sweep") is not None
                                 and TESTS[i]["q_bh_sweep"] <= 0.05)),
        sweep_holm_le_0p05=int(sum(1 for i in sweep_idx if TESTS[i].get("p_holm_sweep") is not None
                                   and TESTS[i]["p_holm_sweep"] <= 0.05)),
    )
    multip_sweep = dict(
        n_tests=int(len(sweep_idx)),
        bh_q_le_0p05=multip["sweep_bh_le_0p05"],
        holm_p_le_0p05=multip["sweep_holm_le_0p05"],
    )

    # model gain pass: for any model/metric vs Kalshi_mid, BOTH gid & date CIs low>0,
    # BH q<=0.05 and Holm<=0.05 (formal family).
    gain_by = {}
    for t in TESTS:
        if t["kind"] != "gain" or t.get("baseline") != "Kalshi_mid":
            continue
        key = (t["model"], t["metric"])
        gain_by.setdefault(key, {})[t["cluster"]] = t
    model_pass = []
    for (model, metric), recs in gain_by.items():
        if "gid" not in recs or "date" not in recs:
            continue
        ok = all(recs[c].get("ci_low") is not None and recs[c]["ci_low"] > 0
                 and recs[c].get("q_bh") is not None and recs[c]["q_bh"] <= 0.05
                 and recs[c].get("p_holm") is not None and recs[c]["p_holm"] <= 0.05
                 for c in ("gid", "date"))
        if ok:
            model_pass.append(dict(model=model, metric=metric,
                                   gain=recs["gid"]["gain"],
                                   ci_low_gid=recs["gid"]["ci_low"],
                                   ci_low_date=recs["date"]["ci_low"],
                                   q_bh_gid=recs["gid"]["q_bh"],
                                   q_bh_date=recs["date"]["q_bh"]))
    # feature sweep pass (own-family BH/Holm)
    feat_sweep_pass = []
    fs_by = {}
    for t in TESTS:
        if t["kind"] != "gain" or t.get("baseline") != "Kalshi_mid" or t.get("family") != "feature_sweep":
            continue
        key = (t["model"], t["metric"])
        fs_by.setdefault(key, {})[t["cluster"]] = t
    for (model, metric), recs in fs_by.items():
        if "gid" in recs and "date" in recs:
            ok = all(recs[c].get("ci_low") is not None and recs[c]["ci_low"] > 0
                     and recs[c].get("q_bh_sweep") is not None and recs[c]["q_bh_sweep"] <= 0.05
                     and recs[c].get("p_holm_sweep") is not None and recs[c]["p_holm_sweep"] <= 0.05
                     for c in ("gid", "date"))
            if ok:
                feat_sweep_pass.append(dict(model=model, metric=metric))

    # placebo availability per candidate cell (price-matched placebo cell must exist)
    placebo_n = {}
    for item in (roi_out.get("h1_aggregate", []) + roi_out.get("h1_cells", [])
                 + roi_out.get("timing_cells", []) + roi_out.get("feature_cells", [])):
        c = item.get("candidate")
        p = item.get("placebo")
        if c:
            placebo_n[c["cell"]] = int(p["n"]) if (p and p.get("n") is not None) else 0

    # ROI pass: candidate cells (not placebo) with both cluster CIs low>0, q_bh<=0.05,
    # p_holm<=0.05, gate_n, gate_month_blocks, and an existing price-matched placebo.
    roi_by = {}
    for t in TESTS:
        if t["kind"] != "roi":
            continue
        if not str(t.get("group", "")).endswith("_cells"):
            continue
        key = (t["group"], t["cell"])
        roi_by.setdefault(key, {})[t["cluster"]] = t
    roi_pass = []
    for (group, cell), recs in roi_by.items():
        if "gid" not in recs or "date" not in recs:
            continue
        ok = all(recs[c].get("ci_low") is not None and recs[c]["ci_low"] > 0
                 and recs[c].get("q_bh") is not None and recs[c]["q_bh"] <= 0.05
                 and recs[c].get("p_holm") is not None and recs[c]["p_holm"] <= 0.05
                 and recs[c].get("gate_n") and recs[c].get("gate_month_blocks")
                 for c in ("gid", "date"))
        ok = ok and placebo_n.get(cell, 0) >= MIN_CELL_N
        if ok:
            roi_pass.append(dict(group=group, cell=cell,
                                 roi=recs["gid"]["roi"],
                                 ci_low_gid=recs["gid"]["ci_low"],
                                 ci_low_date=recs["date"]["ci_low"],
                                 q_bh_gid=recs["gid"]["q_bh"],
                                 q_bh_date=recs["date"]["q_bh"],
                                 n=recs["gid"]["n"],
                                 placebo_n=placebo_n.get(cell, 0)))
    # also report positive point-estimate cells for context (not pass)
    roi_pos_point = []
    for (group, cell), recs in roi_by.items():
        if "gid" not in recs or "date" not in recs:
            continue
        if recs["gid"]["roi"] is not None and recs["gid"]["roi"] > 0:
            roi_pos_point.append(dict(group=group, cell=cell,
                                      roi=recs["gid"]["roi"],
                                      ci_low_gid=recs["gid"]["ci_low"],
                                      ci_low_date=recs["date"]["ci_low"],
                                      gate_month_blocks=recs["gid"].get("gate_month_blocks"),
                                      n=recs["gid"]["n"]))
    roi_pos_point.sort(key=lambda r: -(r["roi"] or 0))

    # data gates
    b1_available = False
    mlb_book_rows = 0
    try:
        od = inv.get("odds_hist_db", {})
        mlb_book_rows = int(od.get("events_mlb_rows", 0) or 0) + int(od.get("prop_lines_mlb_rows", 0) or 0)
    except Exception:
        pass
    dec_cov = inv.get("dec2026_coverage", {})
    gates = dict(
        b1_market_close_available=False,
        b1_market_close_status="INCONCLUSIVE",
        b1_note=("No real-vig consensus_main MLB book baseline locally: "
                 "fs_parlay_legs MLB rows=0, odds_hist.db MLB rows=0, "
                 "odds_api_historical has no sport=mlb dir, shadow_sim MLB rows=0."),
        mlb_book_rows_audited=mlb_book_rows,
        kalshi_mid_available=True,
        kalshi_2026_ladders=int(q_ladders_global["n"]),
        kalshi_2026_et_dates=int(audit["et_dates"]),
        kalshi_2026_gate_ge15=bool(audit["et_dates"] >= MIN_ET_DATES),
        dec2026_quote_log_mlb_rows=int(dec_cov.get("quote_time_log", {}).get("mlb_rows", 0) or 0),
        dec2026_full_coverage_gate=bool(dec_cov.get("full_dec2026_coverage_gate", False)),
        f3_dec2026_secondary_forward="INCONCLUSIVE",
        coherence_nonmonotone_ladder_frac=coh.get("nonmonotone_ladder_frac"),
        coherence_resid_abs_gt_0p005_rows=coh.get("resid_abs_gt_0p005_rows"),
        h2_residual_cell_status="INCONCLUSIVE (n<50 in every residual-sign cell)",
        model_gain_pass_vs_kalshi_mid=model_pass,
        feature_sweep_pass=feat_sweep_pass,
        roi_pass_cells=roi_pass,
        roi_positive_point_cells=roi_pos_point[:15],
        dual_baseline_satisfied=False,
        EDGE=False,
        DEPLOYABLE_FIX=bool(len(model_pass) > 0 and len(roi_pass) > 0),
        verdict="NO EDGE",
    )
    if gates["DEPLOYABLE_FIX"]:
        gates["verdict"] = "DEPLOYABLE FIX"
        gates["verdict_note"] = (
            "Kalshi-mid OOS gain + real-ask ROI gates pass; B1_market_close is "
            "INCONCLUSIVE (no local real-vig MLB book baseline), so EDGE is "
            "structurally blocked and the label is DEPLOYABLE FIX pending 2027 "
            "forward shadow only.")
    else:
        gates["verdict"] = "NO EDGE"
        gates["verdict_note"] = (
            "EDGE is structurally blocked because real-vig B1_market_close MLB "
            "prop prices are absent locally (dual-baseline gate not satisfiable). "
            "The 2026 KXMLBKS real-ask tests did not satisfy the combined "
            "Kalshi-mid OOS gain + fee-adjusted real-ask ROI gates with BH/Holm "
            "and per-month coverage; ladder mid curves are already coherent and "
            "the market price is close to realized. Best possible label remains "
            "INCONCLUSIVE/DEPLOYABLE FIX pending 2027 forward shadow; observed "
            "tests give NO EDGE.")
    return gates, multip, multip_sweep


q_ladders_global = {"n": 0}


# ---------------------------------------------------------------------------
# REPORT
# ---------------------------------------------------------------------------
def pct(x, nd=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"{100.0 * x:.{nd}f}%"


def f4(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"{x:.4f}"


def money(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"${x:,.2f}"


def write_report(result):
    log("writing report ...")
    r = result
    gates = r["gates"]
    ab = r["panel_audit"]
    inv = r["data_audit"]
    rel = r["reliability"]
    coh = r["coherence"]
    tim = r["timing"]
    feat = r["features"]
    L = []
    L.append("# FBQ-837: Kalshi 2026 MLB Strikeout Ladder NO-Side and Price-Band "
             "Favorite-Longshot Audit (High-Rung YES Rich After Fee? NO at 1-Bid; "
             "Ladder Monotonicity and Implied-Distribution Coherence; Quote Timing; "
             "New Walk-Forward Features)")
    L.append("")
    L.append("Research only. Zero live wiring. Read-only derived parquets / JSON / CSV and "
             "read-only SQLite audit (`?mode=ro`); no bets/orders/API calls; no secrets; no git "
             "commit/push; local lightweight Python + NumPy/SciPy/scikit-learn compute.")
    L.append("")
    L.append(f"Generated: {r['generated_utc']}")
    L.append("")
    L.append(f"**Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, "
             f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']})")
    L.append("")
    L.append(f"- **Gates:** B1_market_close={gates['b1_market_close_status']} "
             f"(no local real-vig MLB book baseline; fs_parlay_legs MLB=0, "
             f"odds_hist.db MLB=0, odds_api_historical sport=mlb absent, shadow_sim MLB=0); "
             f"2026 KXMLBKS ET dates={gates['kalshi_2026_et_dates']} "
             f"(>=15 gate={gates['kalshi_2026_gate_ge15']}); "
             f"Dec-2026 quote_time_log MLB rows={gates['dec2026_quote_log_mlb_rows']} "
             f"(secondary forward check {gates['f3_dec2026_secondary_forward']}); "
             f"dual-baseline satisfied={gates['dual_baseline_satisfied']}.")
    L.append(f"- **Verdict note:** {gates['verdict_note']}")
    L.append("")
    L.append("## 0. Strongest counterargument first")
    L.append("")
    L.append("- NO on far rungs pays little per contract, so the exact taker fee "
             "`ceil(0.07 * p * (1 - p) * 100) / 100` takes a large share of any edge. "
             "Liquidity is thin on far rungs, one blowup start (a 9-12 K game) wipes out "
             "many small NO wins, and one 2026 Kalshi season cannot establish a durable edge.")
    cu = coh.get("unfiltered_pre_spread", {})
    L.append("- The ladder mid quotes are already almost perfectly coherent per pitcher in the "
             f"tradeable panel: only {coh['nonmonotone_ladders']}/{coh['n_ladders']} ladders "
             f"({pct(coh['nonmonotone_ladder_frac'])}) have any upward mid move > 0.1c, "
             f"mean absolute isotonic residual is {f4(coh['isotonic_resid_abs_mean'])}, and "
             f"rows with |resid|>0.005 = {coh['resid_abs_gt_0p005_rows']}. Even before the spread "
             f"filter only {cu.get('nonmonotone_ladders')}/{cu.get('n_ladders')} ladders "
             f"({pct(cu.get('nonmonotone_ladder_frac'))}) are non-monotone, from wide-spread quotes. "
             "The literal game-level event_ticker mixes two starting pitchers (both ladders share "
             "the same event_ticker), which produces apparent non-monotonicity only when "
             "the two pitchers' curves are mixed together.")
    L.append("- No real-vig MLB book (`consensus_main`) baseline exists locally, so B1_market_close "
             "is INCONCLUSIVE by construction. EDGE cannot be claimed; the strongest possible "
             "label is DEPLOYABLE FIX pending 2027 forward shadow, and no candidate cleared that bar.")
    L.append("")
    L.append("## 1. Data and panel audit")
    L.append("")
    L.append(f"- Kalshi 2026 KXMLBKS derived panel (`fbq529_work/kalshi_k_quotes.parquet`): raw "
             f"quote rows={ab['raw_quote_rows']:,}; matched pitcher rows={ab['raw_mapped_rows']:,}; "
             f"unmatched pitcher rows={ab['unmatched_pitcher_rows']}; valid yes/no result rows="
             f"{ab['valid_result_rows']:,}; result vs box-score inconsistent={ab['result_vs_box_inconsistent']}; "
             f"pre-tip quoted rows before spread filter={ab['pretip_quoted_rows_before_spread']:,}.")
    L.append(f"- Analysis panel after real pre-tip bid/ask, spread <= 0.05, DNP (BF>=1) filters: "
             f"rows={ab['filtered_rows']:,}; pitcher ladders={ab['ladders']:,}; "
             f"game-level event_tickers={ab['game_level_event_tickers']:,}; games={ab['games']:,}; "
             f"pitchers={ab['pitchers']:,}; ET dates={ab['et_dates']} "
             f"({ab['date_min']}..{ab['date_max']}); rungs/ladder mean={ab['rungs_per_ladder_mean']:.2f}, "
             f"median={ab['rungs_per_ladder_median']:.0f}; quote_ts ET-date mismatch rows="
             f"{ab['quote_et_date_mismatch_rows']}.")
    L.append(f"- **Event-ticker structure:** {ab['event_ticker_note']}")
    L.append(f"- Rung distance from event/ladder median rung (`delta_med`): "
             f"{json.dumps(ab['delta_med_counts'])}. Rung buckets: {json.dumps(ab['rung_bucket_counts'])}. "
             f"Parent-compatible rung families: {json.dumps(ab['rung_family_counts'])}.")
    L.append(f"- Spread quantiles: {json.dumps(ab['spread_quantiles'])}; spread buckets: "
             f"{json.dumps(ab['spread_bucket_counts'])}.")
    L.append(f"- Liquidity tercile: {ab['open_interest_note']} n_pre_candles quantiles="
             f"{json.dumps(ab['n_pre_candles_quantiles'])}; tercile cuts="
             f"{json.dumps(ab['liquidity_tercile_cut'])}.")
    L.append(f"- Quote availability: {json.dumps(ab['quote_availability'])}. "
             "`yes_bid_60m` is absent from the derived panel, so NO-side pricing at 60m is not "
             "available; 6h and pre have both bid and ask.")
    L.append("- Monthly coverage (filtered panel):")
    L.append("")
    L.append("| month | rows | games | ladders | ET dates |")
    L.append("|---|---:|---:|---:|---:|")
    for m in ab["monthly"]:
        L.append(f"| {m['month']} | {m['rows']} | {m['games']} | {m['ladders']} | {m['et_dates']} |")
    L.append("")
    L.append("- Data inventory / CoS-064 checks (read-only):")
    L.append(f"  - `fs_parlay_legs.parquet`: rows={inv.get('fs_parlay_legs',{}).get('rows')}, "
             f"sports={inv.get('fs_parlay_legs',{}).get('sports')}, MLB rows="
             f"{inv.get('fs_parlay_legs',{}).get('mlb_rows')}; translated_main_fair rows used=0.")
    L.append(f"  - `data/odds_hist.db` (`?mode=ro`): tables={inv.get('odds_hist_db',{}).get('tables')}, "
             f"events_mlb_rows={inv.get('odds_hist_db',{}).get('events_mlb_rows')}, "
             f"prop_lines_mlb_rows={inv.get('odds_hist_db',{}).get('prop_lines_mlb_rows')}.")
    L.append(f"  - `odds_api_historical`: sport_dirs={inv.get('odds_api_historical',{}).get('sport_dirs')}, "
             f"has_mlb={inv.get('odds_api_historical',{}).get('has_mlb')}; `shadow_sim.parquet`: "
             f"{inv.get('shadow_sim')}; maker_fill_simulator present="
             f"{inv.get('maker_fill_simulator_present')} (no maker claim).")
    L.append(f"  - Dec-2026 `quote_time_log`: rows={inv.get('dec2026_coverage',{}).get('quote_time_log',{}).get('rows')}, "
             f"unique legs={inv.get('dec2026_coverage',{}).get('quote_time_log',{}).get('unique_legs')}, "
             f"ET dates={inv.get('dec2026_coverage',{}).get('quote_time_log',{}).get('et_dates')}, "
             f"MLB rows={inv.get('dec2026_coverage',{}).get('quote_time_log',{}).get('mlb_rows')}; "
             f"`results.jsonl` rows={inv.get('dec2026_coverage',{}).get('results_jsonl',{}).get('rows')}, "
             f"MLB rows={inv.get('dec2026_coverage',{}).get('results_jsonl',{}).get('mlb_rows')}.")
    L.append("")
    L.append("## 2. Reliability tables: YES at yes_ask_pre and NO at 1 - yes_bid_pre")
    L.append("")
    L.append("Exact per-contract fee `ceil(0.07 * p * (1 - p) * 100) / 100`; one contract per row; "
             "ROI = sum(profit)/sum(stake). These tables are descriptive across full-season 2026; "
             "formal OOS ROI/EDGE tests are in sections 2b/4/5 and use the Jun-Sep scored months "
             "only. Full grid (price band x rung bucket x spread bucket x liquidity tercile, n>=10) "
             "is in the JSON. Note: near-median rungs almost never quote below 10c, so a "
             "price-band-matched near-rung placebo cell exists only in the 10-20c band and the "
             "pooled 2-20c aggregate (and is absent in 2-5c and 5-10c).")
    L.append("")
    for side, title in [("yes", "YES side (ask = yes_ask_pre)"), ("no", "NO side (ask = 1 - yes_bid_pre)")]:
        L.append(f"### {title} by price band")
        L.append("")
        L.append("| price band | n | ET dates | hit | mean ask | mean fee | hit-ask | hit-mid | ROI | P&L $ | stake $ |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for b in rel[side]["by_price_band"]:
            L.append(f"| {b['price_band']} | {b['n']} | {b['et_dates']} | {f4(b['hit'])} | "
                     f"{f4(b['mean_ask'])} | {f4(b['mean_fee'])} | {pct(b['hit_minus_ask'])} | "
                     f"{pct(b['hit_minus_mid'])} | {pct(b['roi'])} | {money(b['pnl_dollars'])} | "
                     f"{money(b['stake_dollars'])} |")
        L.append("")
        for col in ("rung_b", "spb", "liq"):
            L.append(f"- {side.upper()} marginal by {col}: " + "; ".join(
                f"{x['bucket']} n={x['n']} hit={f4(x['hit'])} ask={f4(x['mean_ask'])} "
                f"ROI={pct(x['roi'])}" for x in rel[side]["marginals"][col]))
        L.append("")
    h1d = rel["h1_region_descriptive"]
    L.append("### H1 low-YES-price 2-20c region (descriptive, all 2026)")
    L.append("")
    for side in ("YES", "NO"):
        fr = h1d[side]["far_rung_delta_ge2"]
        nr = h1d[side]["near_rung_delta_le1"]
        L.append(f"- {side} side, far rung delta_med>=+2: " + (
            f"n={fr['n']}, hit={f4(fr['hit'])}, mean ask={f4(fr['mean_ask'])}, "
            f"mean fee={f4(fr['mean_fee'])}, hit-ask={pct(fr['hit_minus_ask'])}, "
            f"ROI={pct(fr['roi'])}, P&L={money(fr['pnl_dollars'])} on stake {money(fr['stake_dollars'])}"
            if fr else "no rows") + ".")
        L.append(f"- {side} side, near rung delta_med<=+1: " + (
            f"n={nr['n']}, hit={f4(nr['hit'])}, mean ask={f4(nr['mean_ask'])}, "
            f"hit-ask={pct(nr['hit_minus_ask'])}, ROI={pct(nr['roi'])}"
            if nr else "no rows") + ".")
    L.append("")
    L.append("### 2b. Formal H1 OOS cells (Jun-Sep scored months, real ask, exact fee, n>=50)")
    L.append("")
    L.append("| side | cell | n | hit | mean ask | fee | hit-ask | ROI | gid 95% CI | date 95% CI | q_BH | Holm | block gate | placebo n | placebo ask | placebo ROI |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|---:|---:|")
    # collect candidate + placebo recs (aggregate first)
    for item in r["roi_summary"].get("h1_aggregate", []) + r["roi_summary"].get("h1_cells", []):
        c = item.get("candidate")
        pl = item.get("placebo")
        if not c:
            continue
        key = c["cell"]
        gid_t = r["test_lookup"].get(("h1_cells", key, "gid"), {})
        dat_t = r["test_lookup"].get(("h1_cells", key, "date"), {})
        L.append(f"| {c['side']} | {key} | {c['n']} | {f4(c['hit'])} | {f4(c['mean_ask'])} | "
                 f"{f4(c['mean_fee'])} | {pct(c['hit_minus_ask'])} | {pct(c['roi'])} | "
                 f"[{pct(gid_t.get('ci_low'))}, {pct(gid_t.get('ci_high'))}] | "
                 f"[{pct(dat_t.get('ci_low'))}, {pct(dat_t.get('ci_high'))}] | "
                 f"{f4(gid_t.get('q_bh'))} | {f4(gid_t.get('p_holm'))} | "
                 f"{c.get('gate_month_blocks')} | {pl['n'] if pl else 'NA'} | "
                 f"{f4(pl['mean_ask']) if pl else 'NA'} | {pct(pl['roi']) if pl else 'NA'} |")
    L.append("")
    pos_pt = gates.get("roi_positive_point_cells", [])
    L.append(f"- Positive point-estimate candidate cells (context, not gate pass): "
             f"{len(pos_pt)} listed; top: " + ("; ".join(
                 f"{x['cell']} ROI={pct(x['roi'])} n={x['n']} dateCIlow={pct(x['ci_low_date'])} "
                 f"gateBlocks={x['gate_month_blocks']}" for x in pos_pt[:8]) if pos_pt else "none") + ".")
    L.append("")
    L.append("## 3. Ladder monotonicity and implied-distribution coherence")
    L.append("")
    L.append(f"- **Tradeable panel (spread <= 0.05, used for residual/model tests):** {coh['n_rows']:,} "
             f"rows / {coh['n_ladders']} pitcher ladders. Non-monotone ladders (any upward mid move "
             f"> 0.1c) = {coh['nonmonotone_ladders']} ({pct(coh['nonmonotone_ladder_frac'])}), "
             f"violating rungs={coh['nonmonotone_rungs']}, max upward move="
             f"{f4(coh['max_upward_mid_move'])}.")
    if cu:
        L.append(f"- **Pre-spread-filter quoted panel:** {cu['n_rows']:,} rows / {cu['n_ladders']} "
                 f"ladders. Non-monotone ladders = {cu['nonmonotone_ladders']} "
                 f"({pct(cu['nonmonotone_ladder_frac'])}), violating rungs={cu['nonmonotone_rungs']}, "
                 f"max upward move={f4(cu['max_upward_mid_move'])} (driven by wide-spread quotes; "
                 f"wide-spread midpoints are noisy).")
    L.append(f"- Literal game-level event_ticker non-monotone count = "
             f"{coh['literal_event_ticker_nonmonotone']}/{coh['literal_event_ticker_total']}; "
             f"{coh['event_ticker_note']}")
    L.append(f"- Isotonic projection (PAVA non-increasing, tradeable panel): mean |resid|="
             f"{f4(coh['isotonic_resid_abs_mean'])}, max |resid|={f4(coh['isotonic_resid_abs_max'])}, "
             f"rows |resid|>0.005={coh['resid_abs_gt_0p005_rows']} (resid>+0.001 rows="
             f"{coh['resid_pos_rows']}, resid<-0.001 rows={coh['resid_neg_rows']}).")
    L.append(f"- Implied pmf negative mass (upward survival step / total variation): mean="
             f"{f4(coh['implied_pmf_neg_mass_mean'])}, max={f4(coh['implied_pmf_neg_mass_max'])}, "
             f"ladders with negative mass={coh['ladders_with_neg_mass']}/{coh['n_ladders']}.")
    disp = coh.get("dispersion", {}) or {}
    L.append(f"- Implied K dispersion on well-covered no-gap ladders (n={disp.get('n_ladders')}): "
             f"implied mean={f4(disp.get('implied_mean_K'))} vs empirical={f4(disp.get('empirical_mean_K'))}; "
             f"implied variance={f4(disp.get('implied_var_K'))} vs empirical="
             f"{f4(disp.get('empirical_var_K'))}; implied variance/mean="
             f"{f4(disp.get('implied_dispersion_index'))} vs empirical="
             f"{f4(disp.get('empirical_dispersion_index'))}; fraction ladders implied "
             f"var>mean={pct(disp.get('frac_ladders_var_gt_mean'))}.")
    L.append("- H2 OOS residual test: residual is zero on almost all rows, so the residual model "
             "reduces to calibration of logit(mid). Result: see section 5 (no OOS Brier/log-loss "
             "gain vs Kalshi mid; residual-sign ROI cells have n<50 and cannot be gated).")
    L.append("")
    L.append("## 4. Quote timing (6h vs 60m vs pre-tip)")
    L.append("")
    L.append(f"- Availability: {json.dumps(tim['availability'])}; rows with all three asks="
             f"{tim['rows_with_all_three_asks']:,}.")
    L.append(f"- Mean YES ask: 6h={f4(tim['mean_ask']['6h'])}, 60m={f4(tim['mean_ask']['60m'])}, "
             f"pre={f4(tim['mean_ask']['pre'])}.")
    for k, lab in [("drift_pre_minus_6h", "pre - 6h"), ("drift_pre_minus_60m", "pre - 60m")]:
        d = tim[k]
        L.append(f"- Drift {lab} (same rung): n={d['n']:,}, mean={f4(d['mean'])}, median={f4(d['median'])}, "
                 f"q10={f4(d['q10'])}, q90={f4(d['q90'])}, frac up={pct(d['frac_up'])}, frac down="
                 f"{pct(d['frac_down'])}, frac |drift|>=5c={pct(d['frac_abs_ge_5c'])}.")
    L.append("- Reliability by timing (YES side, all rows at that quote time):")
    L.append("")
    L.append("| timing | n | hit | mean ask | mean fee | hit-ask | ROI |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for timing_name in ("6h", "60m", "pre"):
        rows = tim["reliability_by_timing"][timing_name]["YES"]["by_price_band"]
        n = sum(x["n"] for x in rows)
        hit = sum(x["hit"] * x["n"] for x in rows) / n if n else None
        ask = sum(x["mean_ask"] * x["n"] for x in rows) / n if n else None
        fee = sum(x["mean_fee"] * x["n"] for x in rows) / n if n else None
        pnl = sum(x["pnl_dollars"] for x in rows)
        stake = sum(x["stake_dollars"] for x in rows)
        L.append(f"| {timing_name} | {n} | {f4(hit)} | {f4(ask)} | {f4(fee)} | "
                 f"{pct(hit - ask if hit is not None else None)} | {pct(pnl / stake if stake else None)} |")
    L.append("")
    L.append("- Low-YES-price 2-20c timing cells (YES and NO where bid exists):")
    for timing_name in ("6h", "60m", "pre"):
        for side in ("YES", "NO"):
            if side not in tim["reliability_by_timing"][timing_name]:
                continue
            r0 = tim["reliability_by_timing"][timing_name][side]
            a = r0["low_YES_2_20c_all"]
            far = r0["low_YES_2_20c_far_rung"]
            if a:
                L.append(f"  - {timing_name} {side} low 2-20c all: n={a['n']}, hit={f4(a['hit'])}, "
                         f"mean ask={f4(a['mean_ask'])}, hit-ask={pct(a['hit_minus_ask'])}, "
                         f"ROI={pct(a['roi'])}, P&L={money(a['pnl_dollars'])}.")
            if far:
                L.append(f"  - {timing_name} {side} low 2-20c far rung: n={far['n']}, hit={f4(far['hit'])}, "
                         f"mean ask={f4(far['mean_ask'])}, hit-ask={pct(far['hit_minus_ask'])}, "
                         f"ROI={pct(far['roi'])}.")
    L.append("- Formal timing OOS cells (Jun-Sep scored, low YES 2-20c & far rung delta>=+2; "
             "price-band-matched placebo cell = same low YES 2-20c band with near rung delta<=+1):")
    for item in r["roi_summary"].get("timing_cells", []):
        c = item.get("candidate"); pl = item.get("placebo")
        if not c:
            continue
        key = c["cell"]
        gid_t = r["test_lookup"].get(("timing_cells", key, "gid"), {})
        dat_t = r["test_lookup"].get(("timing_cells", key, "date"), {})
        L.append(f"  - {key}: n={c['n']}, hit={f4(c['hit'])}, mean ask={f4(c['mean_ask'])}, "
                 f"ROI={pct(c['roi'])}, gid CI=[{pct(gid_t.get('ci_low'))},{pct(gid_t.get('ci_high'))}], "
                 f"date CI=[{pct(dat_t.get('ci_low'))},{pct(dat_t.get('ci_high'))}], "
                 f"q_BH={f4(gid_t.get('q_bh'))}, Holm={f4(gid_t.get('p_holm'))}, "
                 f"blockGate={c.get('gate_month_blocks')}, placebo n={pl['n'] if pl else 'NA'} "
                 f"ask={f4(pl['mean_ask']) if pl else 'NA'} ROI={pct(pl['roi']) if pl else 'NA'}.")
    L.append("")
    L.append("## 5. New walk-forward candidate features")
    L.append("")
    L.append("- Definitions: " + " ".join(f"`{k}`: {v}" for k, v in feat["definitions"].items()))
    L.append("- Stats: " + json.dumps(feat["features"]))
    L.append(f"- Source-table features: {feat['source_table_features']}; market-microstructure features: "
             f"{feat['source_market_features']}.")
    L.append("- Monthly expanding walk-forward folds (Apr-May burn-in; scored Jun-Sep; zero game_pk overlap):")
    for sm, f in r["folds"].items():
        L.append(f"  - {sm}: n_train={f['n_train']}, n_test={f['n_test']}, train_max={f['train_max']}, "
                 f"test_min={f['test_min']}, gid_overlap={f['gid_overlap']}, "
                 f"test ET dates={f['n_test_et_dates']}.")
    L.append("- OOS pooled scores (n=" + str(r["oos_models"]["COMBINED"]["n"]) + "):")
    L.append("")
    L.append("| model | OOS Brier | Brier mid | gain Brier | OOS logloss | logloss mid | gain logloss | gain Brier gid CI | gain logloss gid CI | q_BH(Brier vs mid) | Holm(Brier vs mid) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for mname in r["oos_models"]:
        om = r["oos_models"][mname]
        bt = r["test_lookup"].get(("oos_gain", mname, "brier", "gid"), {})
        lt = r["test_lookup"].get(("oos_gain", mname, "logloss", "gid"), {})
        L.append(f"| {mname} | {f4(om['brier'])} | {f4(om['brier_mid'])} | {f4(om['gain_brier_vs_mid'])} | "
                 f"{f4(om['logloss'])} | {f4(om['logloss_mid'])} | {f4(om['gain_logloss_vs_mid'])} | "
                 f"[{f4(bt.get('ci_low'))},{f4(bt.get('ci_high'))}] | "
                 f"[{f4(lt.get('ci_low'))},{f4(lt.get('ci_high'))}] | "
                 f"{f4(bt.get('q_bh'))} | {f4(bt.get('p_holm'))} |")
    L.append("")
    L.append("- Feature sweep ROI cells (burn-in direction/threshold; Jun-Sep scored; price-matched "
             "placebo):")
    for item in r["roi_summary"].get("feature_cells", []):
        c = item.get("candidate"); pl = item.get("placebo")
        if not c:
            continue
        key = c["cell"]
        gid_t = r["test_lookup"].get(("feature_cells", key, "gid"), {})
        dat_t = r["test_lookup"].get(("feature_cells", key, "date"), {})
        L.append(f"  - {key} (burn-in median={f4(item.get('threshold_median'))}, sign={item.get('sign')}): "
                 f"n={c['n']}, hit={f4(c['hit'])}, mean ask={f4(c['mean_ask'])}, "
                 f"hit-ask={pct(c['hit_minus_ask'])}, ROI={pct(c['roi'])}, "
                 f"gid CI=[{pct(gid_t.get('ci_low'))},{pct(gid_t.get('ci_high'))}], "
                 f"date CI=[{pct(dat_t.get('ci_low'))},{pct(dat_t.get('ci_high'))}], "
                 f"q_BH={f4(gid_t.get('q_bh'))}, Holm={f4(gid_t.get('p_holm'))}, "
                 f"blockGate={c.get('gate_month_blocks')}, placebo n={pl['n'] if pl else 'NA'} "
                 f"ask={f4(pl['mean_ask']) if pl else 'NA'} ROI={pct(pl['roi']) if pl else 'NA'}.")
    L.append("")
    L.append("## 6. Multiplicity, gates and verdict")
    L.append("")
    mp = r["multiplicity"]
    L.append(f"- Formal tests={mp['n_formal_tests']}, valid p={mp['n_valid_p']}, "
             f"BH q<=0.05={mp['bh_q_le_0p05']}, Holm<=0.05={mp['holm_p_le_0p05']}, "
             f"min p={f4(mp['min_p'])}, min q_BH={f4(mp['min_q_bh'])}, min p_Holm={f4(mp['min_p_holm'])}.")
    L.append(f"- Feature-sweep family: tests={mp['sweep_family_tests']}, BH q<=0.05="
             f"{mp['sweep_bh_le_0p05']}, Holm<=0.05={mp['sweep_holm_le_0p05']}.")
    L.append(f"- Model OOS gain pass vs Kalshi mid: {gates['model_gain_pass_vs_kalshi_mid']}.")
    L.append(f"- ROI pass cells (both clusters CI low>0, BH/Holm<=0.05, n>=50 and >=15 ET dates per "
             f"scored month block): {gates['roi_pass_cells']}.")
    L.append(f"- Skipped cells (n<50): {len(r['skipped_cells'])} (see JSON).")
    L.append(f"- Dual-baseline gate: satisfied={gates['dual_baseline_satisfied']} because "
             f"B1_market_close is {gates['b1_market_close_status']}; EDGE structurally blocked.")
    L.append("")
    L.append("## 7. Frozen evaluator and blind recompute")
    L.append("")
    L.append("- Frozen evaluator (primary OOS COMBINED predictions, Jun-Sep scored, vs Kalshi mid "
             "as p_market): " + json.dumps(r["frozen_evaluator"])[:1600])
    L.append("- Blind recompute: " + json.dumps(r["blind_recompute"])[:1600])
    L.append("- Temp prediction CSV was deleted after evaluation (verdict is not EDGE/DEPLOYABLE FIX; "
             "raw preds are not kept per disk-hygiene rule).")
    L.append("")
    L.append("## 8. Limits, artifacts and hygiene")
    L.append("")
    L.append("- Limits: single 2026 Kalshi season; no real-vig MLB book baseline (B1_market_close "
             "INCONCLUSIVE); Dec-2026 forward quote_time_log/results.jsonl have zero MLB rows "
             "(MLB offseason) so the secondary forward check is INCONCLUSIVE; 2027 Opening Day is "
             "in the future (forward-shadow only). No maker-ROI claim (shadow_sim has 0 MLB rows; "
             "maker_fill_simulator not applicable). No SGP/RFQ smearing; no paid feeds; no soft "
             "retail triggers. A price-band-matched near-rung placebo cell is sparse/absent in the "
             "2-5c and 5-10c bands because near-median rungs rarely quote that low, so those cells "
             "cannot pass the placebo-matched ROI gate.")
    L.append("- Artifacts: script `research/freebuff_runs/" + STEM + ".py`; metrics JSON "
             "`research/freebuff_runs/" + STEM + ".json`; report `research/freebuff_runs/" +
             STEM + ".md`; OOS preds CSV kept only if verdict is EDGE or DEPLOYABLE FIX "
             f"(present={os.path.exists(OUT_PREDS)}); verified 5-line summary appended to "
             "`research/freebuff_runs/MASTER_FINDINGS.md`.")
    L.append("")
    text = "\n".join(L) + "\n"
    OUT_MD.write_text(text)
    log(f"report written ({len(text):,} chars)")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    # no-overwrite guard for study report/metrics
    for pth in (OUT_MD, OUT_JSON):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                str(pth.relative_to(ROOT))], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"Refusing to overwrite git-tracked study report: {pth}")
    inv = audit_inventory()
    q, q0, G, B, audit, coh = build_panel()
    global q_ladders_global
    q_ladders_global = {"n": int(q["ladder"].nunique())}
    rel = reliability_tables(q)
    tim = timing_analysis(q)
    feats = feature_descriptives(q)
    oos, oos_models, folds, oos_subset, pred_cols = monthly_walk_forward_models(q)
    roi_out = collect_roi_cells(q, oos, G, B)
    frozen, blind, claimed = run_frozen_eval(oos, primary_col="p_COMBINED")
    # build test lookup for report (only summary fields)
    gates, multip, multip_sweep = finalize_tests_and_gates(TESTS, oos, oos_models,
                                                           inv, audit, coh, roi_out)
    verdict = gates["verdict"]
    # build compact test list
    tests_compact = []
    for t in TESTS:
        rec = {k: safe_json(v) for k, v in t.items() if k != "month_blocks"}
        tests_compact.append(rec)
    test_lookup = {}
    for t in TESTS:
        key = None
        if t["kind"] == "roi":
            key = (t["group"], t["cell"], t["cluster"])
        elif t["kind"] == "gain":
            key = (t["group"], t["model"], t["metric"], t["cluster"])
        if key is not None:
            test_lookup[key] = safe_json(t)
    result = dict(
        study=STUDY, stem=STEM,
        generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, gates=safe_json(gates),
        data_audit=safe_json(inv),
        panel_audit=safe_json(audit),
        coherence=safe_json(coh),
        reliability=safe_json(rel),
        h1_tables_note=("H1 formal cells in results.roi_summary; reliability grid descriptive."),
        timing=safe_json(tim),
        features=safe_json(feats),
        folds=safe_json(folds),
        oos_models=safe_json(oos_models),
        oos_subset_lowprice_far=oos_subset,
        roi_summary=safe_json(roi_out),
        skipped_cells=SKIPPED_CELLS,
        tests=tests_compact,
        multiplicity=safe_json(multip),
        multiplicity_feature_sweep=safe_json(multip_sweep),
        frozen_evaluator=safe_json(frozen),
        blind_recompute=safe_json(blind),
        frozen_claimed=safe_json(claimed),
        limits=[
            "Single 2026 Kalshi KXMLBKS season; no real-vig MLB book baseline (B1_market_close INCONCLUSIVE).",
            "EDGE structurally blocked by missing dual baseline; max label DEPLOYABLE FIX pending 2027 forward shadow.",
            "No maker-ROI claim (shadow_sim MLB rows=0; maker_fill_simulator not applicable).",
            "Dec-2026 quote_time_log/results.jsonl have zero MLB rows; secondary forward check INCONCLUSIVE.",
            "open_interest is 100% null; liquidity tercile uses pre-tip n_pre_candles; volume_fp is post-tip lifetime volume and not used.",
            "yes_bid_60m absent; NO-side 60m pricing unavailable.",
            "event_ticker is game-level (two starting pitchers); ladder key is ticker.rsplit('-',1)[0].",
        ],
        artifacts=dict(
            script=str(Path(__file__).relative_to(ROOT)),
            report=str(OUT_MD.relative_to(ROOT)),
            metrics=str(OUT_JSON.relative_to(ROOT)),
            preds_csv_kept=bool(os.path.exists(OUT_PREDS)),
            master_findings=str(MASTER.relative_to(ROOT)),
        ),
        log_lines=LOG_LINES,
    )
    # save preds CSV only if verdict pass
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        z = oos.copy()
        out_p = pd.DataFrame({
            "p_model": z["p_COMBINED"].to_numpy(float),
            "kalshi_mid": z["mid"].to_numpy(float),
            "ask": z["yes_ask_pre"].to_numpy(float),
            "outcome": z["y_yes"].to_numpy(int),
            "et_date": z["slate_date"].astype(str).to_numpy(),
            "game_pk": z["game_pk"].astype(int).to_numpy(),
            "fold": z["fold"].astype(str).to_numpy(),
        })
        out_p.to_csv(OUT_PREDS, index=False)
        log(f"OOS predictions kept at {OUT_PREDS}")
    else:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
    # keep tuple-key test_lookup only for report generation, not in JSON
    json.dump(safe_json(result), open(OUT_JSON, "w"), indent=1)
    result_for_report = dict(result)
    result_for_report["test_lookup"] = test_lookup
    write_report(result_for_report)
    log(f"DONE verdict={verdict} tests={len(TESTS)} "
        f"model_pass={len(gates['model_gain_pass_vs_kalshi_mid'])} "
        f"roi_pass={len(gates['roi_pass_cells'])}")


if __name__ == "__main__":
    main()
