#!/usr/bin/env python3
"""FBQ-685: Kalshi Exact Ceil-Fee Topology (0.01..0.99): Mapping Effective Fee
Drag (bps) vs Realized Calibration Bias Across 1c Price Bins, All Sports.

Research only. Zero live wiring. Read-only inputs. All outputs under
research/freebuff_runs/. SQLite opened only with URI mode=ro (audit of
odds_hist.db only); raw shadow_quotes.db is NOT opened (offloaded by Backup
Bot); fill-conditional maker simulation uses maker_fill_simulator.py on
fbq404_work/shadow_sim.parquet (diagnostic) AND on the full 20-date Dec-2026
quote_time_log settled panel (15+ ET dates gate).
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import sqlite3
import subprocess
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-685"
STEM = "fbq685_exec_kalshi_fee_cliff_p_band_micro_arbitrage_all_sports"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq685_work"

LEGS = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NFL_DS = HERE / "fs_nfl_dataset.parquet"
NCAAB_GBDT = HERE / "fs_gbdt_ncaab_games_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
ODDS_DB = ROOT / "data/odds_hist.db"
COMBOS_JL = ROOT / "data/real_kalshi_combos.jsonl"

B_BOOT = 2000
SEED = 685001
MIN_N = 50
NOV_EXCL = ("11-28", "11-29")
REAL_PRICE_SOURCES = ("consensus_main", "book_contract", "book_game_contract")
F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS",
             "KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
             "KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"]
NBA_PROPS = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT")
GAME_LINE_TYPES = ("moneyline", "spread", "total")
FEE_BANDS = [
    ("LOW1C_02_17", 2, 17),
    ("MID2C_18_50", 18, 50),
    ("MID2C_51_82", 51, 82),
    ("HIGH1C_83_99", 83, 99),
]
CLIFF_CENTS = (17, 18, 82, 83)


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if isinstance(obj, np.ndarray):
        return sanitize(obj.tolist())
    if obj is pd.NA or obj is pd.NaT:
        return None
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)


def taker_fee_arr(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee_arr(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = q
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
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    adj = np.minimum(1.0, ranked * (m - np.arange(m)))
    adj = np.maximum.accumulate(adj)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _code_clusters(vals):
    codes, uniq = pd.factorize(pd.Series(vals).astype(str), sort=False)
    return np.asarray(codes, int), len(uniq)


def fee_band_from_cents(c):
    out = np.full(len(c), "NA", dtype=object)
    for name, lo, hi in FEE_BANDS:
        out[(c >= lo) & (c <= hi)] = name
    return out


def build_fee_topology():
    rows = []
    prev_t = None
    for c in range(1, 100):
        p = c / 100.0
        tf = float(taker_fee_arr([p])[0])
        mf = float(maker_fee_arr([p])[0])
        tf_c = int(round(tf * 100))
        mf_c = int(round(mf * 100))
        rows.append({
            "cent": c, "p": p,
            "taker_fee_c": tf_c, "maker_fee_c": mf_c,
            "taker_fee_bps": (tf / p) * 1e4,
            "maker_fee_bps": (mf / p) * 1e4,
            "taker_total_cost_c": c + tf_c,
            "taker_drag_frac": tf / p,
            "cliff_jump": bool(prev_t is not None and tf_c > prev_t),
            "cliff_drop": bool(prev_t is not None and tf_c < prev_t),
            "taker_fee_c_delta_vs_prev": (tf_c - prev_t) if prev_t is not None else 0,
        })
        prev_t = tf_c
    cliffs = [r for r in rows if r["cliff_jump"] or r["cliff_drop"]]
    lows = sorted(rows, key=lambda r: r["taker_fee_bps"])
    highs = sorted(rows, key=lambda r: -r["taker_fee_bps"])
    return {
        "rows": rows,
        "cliffs": cliffs,
        "n_bins": len(rows),
        "taker_fee_levels_c": sorted(set(r["taker_fee_c"] for r in rows)),
        "maker_fee_levels_c": sorted(set(r["maker_fee_c"] for r in rows)),
        "highest_drag_bins": [{"cent": r["cent"], "taker_fee_c": r["taker_fee_c"],
                               "taker_fee_bps": r["taker_fee_bps"]} for r in highs[:5]],
        "lowest_drag_bins": [{"cent": r["cent"], "taker_fee_c": r["taker_fee_c"],
                              "taker_fee_bps": r["taker_fee_bps"]} for r in lows[:5]],
        "cliff_bps": {
            "at_17c": next(r["taker_fee_bps"] for r in rows if r["cent"] == 17),
            "at_18c": next(r["taker_fee_bps"] for r in rows if r["cent"] == 18),
            "at_82c": next(r["taker_fee_bps"] for r in rows if r["cent"] == 82),
            "at_83c": next(r["taker_fee_bps"] for r in rows if r["cent"] == 83),
        },
    }


def score_pair(y, p_mod, p_base, gid, date, seed=SEED, B=B_BOOT):
    y = np.asarray(y, float)
    p_mod = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    bm = (y - p_mod) ** 2
    bb = (y - p_base) ** 2
    lm = -(y * np.log(p_mod) + (1 - y) * np.log(1 - p_mod))
    lb = -(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
    bdiff = bm - bb
    ldiff = lm - lb
    out = {
        "n": int(len(y)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "brier_model": float(bm.mean()),
        "brier_base": float(bb.mean()),
        "ll_model": float(lm.mean()),
        "ll_base": float(lb.mean()),
        "delta_brier": float(bdiff.mean()),
        "delta_ll": float(ldiff.mean()),
    }
    for name, codes_raw, off in [("gid", gid, 11), ("date", date, 13)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_brier_{name}"] = [out["delta_brier"], out["delta_brier"]]
            out[f"ci_ll_{name}"] = [out["delta_ll"], out["delta_ll"]]
            out[f"p_brier_{name}"] = 0.5
            out[f"p_ll_{name}"] = 0.5
            continue
        sb = np.bincount(codes, weights=bdiff, minlength=C)
        sl = np.bincount(codes, weights=ldiff, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + off + len(y) % 97)
        idx = rng.integers(0, C, size=(B, C))
        den = np.maximum(cnt[idx].sum(1), 1e-12)
        db = sb[idx].sum(1) / den
        dl = sl[idx].sum(1) / den
        out[f"ci_brier_{name}"] = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
        out[f"ci_ll_{name}"] = [float(np.percentile(dl, 2.5)), float(np.percentile(dl, 97.5))]
        out[f"p_brier_{name}"] = float((np.sum(db >= 0) + 1) / (B + 1))
        out[f"p_ll_{name}"] = float((np.sum(dl >= 0) + 1) / (B + 1))
    out["p_brier"] = float(max(out["p_brier_gid"], out["p_brier_date"]))
    out["p_ll"] = float(max(out["p_ll_gid"], out["p_ll_date"]))
    out["beat_both_brier_ll"] = bool(out["delta_brier"] < 0 and out["delta_ll"] < 0)
    return out


def boot_roi(pnl, cost, gid, date, seed=SEED, B=B_BOOT):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    if len(pnl) == 0 or cost.sum() <= 0:
        return None
    roi = float(pnl.sum() / cost.sum())
    out = {
        "n": int(len(pnl)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "roi": roi,
        "mean_pnl": float(pnl.mean()),
        "total_pnl": float(pnl.sum()),
        "total_cost": float(cost.sum()),
    }
    for name, codes_raw, off in [("gid", gid, 31), ("date", date, 37)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_roi_{name}"] = [roi, roi]
            out[f"p_roi_{name}"] = 0.5
            continue
        sp = np.bincount(codes, weights=pnl, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + off + len(pnl) % 89)
        idx = rng.integers(0, C, size=(B, C))
        draws = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_roi_{name}"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_roi_{name}"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_roi"] = float(max(out["p_roi_gid"], out["p_roi_date"]))
    return out


def boot_mean_pos(values, gid, date, seed=SEED, B=B_BOOT):
    v = np.asarray(values, float)
    if len(v) == 0:
        return None
    mean = float(v.mean())
    out = {"n": int(len(v)), "mean": mean,
           "n_games": int(pd.Series(gid).astype(str).nunique()),
           "n_dates": int(pd.Series(date).astype(str).nunique())}
    for name, codes_raw, off in [("gid", gid, 41), ("date", date, 43)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_{name}"] = [mean, mean]
            out[f"p_{name}"] = 0.5
            continue
        sv = np.bincount(codes, weights=v, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + off + len(v) % 71)
        idx = rng.integers(0, C, size=(B, C))
        draws = sv[idx].sum(1) / np.maximum(cnt[idx].sum(1), 1e-12)
        out[f"ci_{name}"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_{name}"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_pos"] = float(max(out["p_gid"], out["p_date"]))
    return out


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "-")
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p_raw", None)
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


def apply_multiplicity(tests):
    p = np.array([t.get("p_raw") if t.get("p_raw") is not None else np.nan for t in tests], dtype=float)
    qbh = bh_adjust(p)
    pholm = holm_adjust(p)
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["p_holm"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
        try:
            n_ok = t.get("n") is not None and int(t["n"]) >= MIN_N
        except Exception:
            n_ok = False
        ok = (t.get("p_raw") is not None and np.isfinite(float(t["p_raw"])) and n_ok)
        cg, cd = t.get("ci_gid"), t.get("ci_date")
        if t.get("direction") == "+":
            good = bool(cg is not None and cd is not None and cg[0] is not None and
                        cd[0] is not None and cg[0] > 0 and cd[0] > 0)
        else:
            good = bool(cg is not None and cd is not None and cg[1] is not None and
                        cd[1] is not None and cg[1] < 0 and cd[1] < 0)
        t["pass_bh"] = bool(ok and t["q_bh"] is not None and t["q_bh"] <= 0.05 and good)
        t["pass_holm"] = bool(ok and t["p_holm"] is not None and t["p_holm"] <= 0.05 and good)


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    ticker_meta = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rv = r.get("result")
            if rv in ("yes", "no"):
                res[r["ticker"]] = rv
                counts[rv] += 1
                ticker_meta[r["ticker"]] = r
            elif rv not in (None, ""):
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res, counts, ticker_meta


def audit_f3_coverage(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq685", rd)
    q = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT t.game_key) AS games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq685 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    """
    g = con.execute(q).fetchdf().to_dict("records")[0]
    q2 = f"""
    SELECT upper(t.sport) AS sport, t.series,
           count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq685 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1,2 ORDER BY legs DESC
    """
    by = con.execute(q2).fetchdf().to_dict("records")
    series_all = sorted(set(r["series"] for r in by))
    prot_seen = [s for s in series_all if "PROT" in str(s).upper()]
    return {"global": g, "by_series": by,
            "series_seen": len(series_all),
            "prot_series_in_quote_panel": prot_seen,
            "gate_15_dates_23k_legs": bool(g["dates"] >= 15 and g["legs"] >= 23000)}


def audit_combos_prot():
    n = 0
    prot = 0
    prot_legged = 0
    prot_dates = set()
    prot_tickers = set()
    rfq_rows = 0
    nlegs = []
    try:
        with open(COMBOS_JL) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                n += 1
                s = json.dumps(o)
                pl = "PROT" in s
                if pl:
                    prot += 1
                legs = o.get("legs") or []
                if isinstance(legs, list):
                    has_prot = any("PROT" in str(x) for x in legs)
                    if has_prot:
                        prot_legged += 1
                if pl:
                    pa = str(o.get("placed_at", ""))
                    if len(pa) >= 10:
                        prot_dates.add(pa[:10])
                    mt = o.get("market_ticker") or o.get("ticker")
                    if mt:
                        prot_tickers.add(str(mt))
                if o.get("rfq_id") or o.get("quote_id"):
                    rfq_rows += 1
                if "n_legs" in o:
                    try:
                        nlegs.append(int(o["n_legs"]))
                    except Exception:
                        pass
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    return {
        "rows": n,
        "prot_rows": prot,
        "prot_rows_with_prot_legs": prot_legged,
        "prot_distinct_tickers": len(prot_tickers),
        "prot_placed_dates": sorted(prot_dates),
        "prot_n_dates": len(prot_dates),
        "rfq_rows": rfq_rows,
        "n_legs_value_counts": {str(k): int(v) for k, v in pd.Series(nlegs).value_counts().items()}
        if nlegs else {},
        "note": ("PROT legs exist only in local placed real_kalshi_combos rows and are "
                 "absent from the 15+ ET-date quote_time_log settled panel; no combo claim "
                 "is made and no nth-root RFQ smearing is used."),
    }


def build_f3_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq685", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno_fbq685 r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT DISTINCT game_key, upper(sport) AS sport, snapshot_id, snapshot_ts_utc,
             row_number() OVER (PARTITION BY game_key, upper(sport)
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base
    ),
    picks AS (
      SELECT game_key, sport, snapshot_id, snapshot_ts_utc FROM snap WHERE rn=1
    )
    SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.market_type,
           t.line, t.player, t.team, t.game_key, t.game_id, t.event_ticker,
           t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip,
           t.bid, t.ask, 0.5*(t.bid+t.ask) AS mid,
           t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
           t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
           t.model_p, t.model_p_raw, t.yes_p_raw, t.main_line_rank,
           t.model_age_min, t.model_source, t.model_version,
           t.game_start_utc,
           timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date,
           r.result
    FROM base t
    JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
                AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
    JOIN res_yesno_fbq685 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0
    """
    df = con.execute(q).fetchdf()
    df = df.drop_duplicates(subset=["ticker", "side", "snapshot_id"]).reset_index(drop=True)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["series"] = df["series"].fillna("").astype(str)
    df["market_type"] = df["market_type"].fillna("").astype(str)
    df["date"] = df["slate_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["y"] = (df["result"].astype(str).str.lower() == df["side"]).astype(float)
    for c in ["ask", "bid", "mid", "line", "model_p", "minutes_to_tip", "volume", "open_interest",
              "yes_bid", "yes_ask", "no_bid", "no_ask", "yes_bid_size", "yes_ask_size",
              "model_age_min", "main_line_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["half_spread"] = 0.5 * df["spread"]
    df["ask_gap"] = df["ask"] - df["mid"]
    df["side_no"] = (df["side"] == "no").astype(float)
    df["logit_mid"] = logit(df["mid"])
    df["ask_c"] = np.clip(np.rint(df["ask"].to_numpy(float) * 100).astype(int), 1, 99)
    df["mid_c"] = np.clip(np.rint(df["mid"].to_numpy(float) * 100).astype(int), 1, 99)
    df["fee_c_ask"] = taker_fee_arr(df["ask"].to_numpy(float))
    df["fee_c_maker_ask"] = maker_fee_arr(df["ask"].to_numpy(float))
    df["fee_bps_ask"] = df["fee_c_ask"] / df["ask"] * 1e4
    df["taker_cost"] = df["ask"] + df["fee_c_ask"]
    df["taker_pnl"] = df["y"] - df["taker_cost"]
    df["mid_bias"] = df["y"] - df["mid"]
    df["net_edge_mid"] = df["y"] - df["mid"] - df["fee_c_ask"]
    df["market_group"] = np.where(df["market_type"].isin(GAME_LINE_TYPES), "GAME_LINES", "PROPS")
    df["series_group"] = df["series"]
    df["fee_band"] = fee_band_from_cents(df["ask_c"].to_numpy(int))
    df["bin5"] = np.clip(df["ask_c"].to_numpy(int) // 5, 0, 19)
    ybs = df["yes_bid_size"].to_numpy(float)
    yas = df["yes_ask_size"].to_numpy(float)
    tot = ybs + yas
    with np.errstate(divide="ignore", invalid="ignore"):
        df["depth_imb_yes"] = np.where(tot > 0, (ybs - yas) / tot, 0.0)
    df["log_own_bid_size"] = np.log1p(np.clip(np.where(df["side"] == "yes", ybs, yas), 0, None))
    df["log_own_ask_size"] = np.log1p(np.clip(np.where(df["side"] == "yes", yas, ybs), 0, None))
    df["log_tot_size"] = np.log1p(np.clip(tot, 0, None))
    return df


def historical_panel(con):
    tmf_n = int(con.execute(
        f"select count(*) from read_parquet('{LEGS}') where price_source='translated_main_fair'"
    ).fetchone()[0])
    cols = [
        "sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
        "ask", "fair", "hit", "price_source",
        "f_p_model", "f_p_market", "f_mean", "f_sd", "f_z", "f_line_vs_modal",
        "f_alt_line", "f_prior_miss", "f_rest_days", "f_b2b", "f_three_in_four",
        "f_travel", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
        "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr", "f_route", "f_snap",
        "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp",
        "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3",
        "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot", "f_team_gf10",
        "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10", "f_early", "f_min_games",
        "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_home_games",
        "f_away_games", "f_home_cont", "f_away_cont",
    ]
    avail = set(con.execute(f"DESCRIBE SELECT * FROM read_parquet('{LEGS}')").fetchdf()["column_name"])
    cols = [c for c in cols if c in avail]
    collist = ", ".join(cols)
    q = f"""
    SELECT {collist}
    FROM read_parquet('{LEGS}')
    WHERE price_source IN {tuple(REAL_PRICE_SOURCES)}
      AND ask>0 AND ask<1 AND fair>0 AND fair<1 AND hit IN (0,1)
    """
    df = con.execute(q).fetchdf()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["season"] = df["season"].astype(str)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    for c in [c for c in df.columns if c.startswith("f_") or c in ("ask", "fair", "line", "alt_dist")]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[~df["date"].astype(str).str.slice(5, 10).isin(list(NOV_EXCL))].copy()
    df["ask_gap"] = df["ask"] - df["fair"]
    df["eff_spread"] = 2.0 * df["ask_gap"]
    df["logit_fair"] = logit(df["fair"])
    df["side_no"] = (df["side"] == "NO").astype(float)
    df["row_id"] = np.arange(len(df))
    df["ask_c"] = np.clip(np.rint(df["ask"].to_numpy(float) * 100).astype(int), 1, 99)
    df["fee_c_ref"] = taker_fee_arr(df["ask_c"].to_numpy(int) / 100.0)
    df["fee_bps_ref"] = df["fee_c_ref"] / (df["ask_c"].to_numpy(int) / 100.0) * 1e4
    return df, tmf_n


def add_hist_pbp_features(con, hist):
    con.register("hist_base_fbq685", hist[["row_id", "gid", "sport", "market"]])
    feats = []
    try:
        q = f"""
        SELECT h.row_id,
               avg(b.pace_game) AS pbp_pace, avg(b.blowout_proxy) AS pbp_blowout,
               avg(b.rest_adv) AS pbp_rest_adv, avg(b.dvp_stat) AS pbp_dvp_stat,
               avg(b.p_min_lt24) AS pbp_p_min_lt24, avg(b.min_mean) AS pbp_min_mean,
               avg(b.sd_stat) AS pbp_sd_stat, avg(b.prior_over_main) AS pbp_prior_over_main,
               avg(b.nbooks_all) AS pbp_nbooks_all, avg(b.p_pf36) AS pbp_p_pf36
        FROM hist_base_fbq685 h
        JOIN read_parquet('{NBA_BASE}') b ON h.gid = CAST(b.gid AS VARCHAR) AND h.market = b.stat
        WHERE h.sport = 'NBA'
        GROUP BY h.row_id
        """
        feats.append(con.execute(q).fetchdf())
    except Exception as e:
        log(f"NBA pbp features failed: {e}")
    try:
        q = f"""
        SELECT h.row_id,
               avg(d.pp_share) AS pbp_pp_share, avg(d.cur_toi) AS pbp_toi,
               avg(d.close_p_ml) AS pbp_close_ml, avg(d.rest) AS pbp_rest,
               avg(d.backup) AS pbp_backup, avg(d.goal_rate60_prior) AS pbp_goal_rate,
               avg(d.sog_rate60_prior) AS pbp_sog_rate,
               avg(d.point_rate60_prior) AS pbp_point_rate,
               avg(d.opp_rest) AS pbp_opp_rest, avg(d.trip_idx) AS pbp_trip_idx
        FROM hist_base_fbq685 h
        JOIN read_parquet('{NHL_DS}') d ON h.gid = CAST(d.gid AS VARCHAR)
        WHERE h.sport = 'NHL'
        GROUP BY h.row_id
        """
        feats.append(con.execute(q).fetchdf())
    except Exception as e:
        log(f"NHL pbp features failed: {e}")
    try:
        q = f"""
        SELECT h.row_id,
               avg(d.team_spread) AS pbp_team_spread, avg(d.total_line) AS pbp_total_line,
               avg(d.wind_mph) AS pbp_wind, avg(d.temp_f) AS pbp_temp,
               avg(d.snap_pct) AS pbp_snap_pct, avg(d.target_share) AS pbp_target_share,
               avg(d.wopr) AS pbp_wopr, avg(d.target_share_ewm5) AS pbp_target_share_ewm5,
               avg(d.carries_ewm5) AS pbp_carries_ewm5,
               avg(d.receptions_ewm5) AS pbp_receptions_ewm5,
               avg(d.receiving_yards_ewm5) AS pbp_rec_yards_ewm5
        FROM hist_base_fbq685 h
        JOIN read_parquet('{NFL_DS}') d ON h.gid = CAST(d.gid AS VARCHAR)
        WHERE h.sport = 'NFL'
        GROUP BY h.row_id
        """
        feats.append(con.execute(q).fetchdf())
    except Exception as e:
        log(f"NFL pbp features failed: {e}")
    try:
        q = f"""
        SELECT h.row_id,
               avg(g.net_diff) AS pbp_net_diff, avg(g.pace_avg) AS pbp_pace_avg,
               avg(g.rest_diff) AS pbp_rest_diff, avg(g.home_b2b) AS pbp_home_b2b,
               avg(g.early) AS pbp_early, avg(g.neutral) AS pbp_neutral
        FROM hist_base_fbq685 h
        JOIN read_parquet('{NCAAB_GBDT}') g ON h.gid = CAST(g.game_id AS VARCHAR)
        WHERE h.sport = 'NCAAB'
        GROUP BY h.row_id
        """
        feats.append(con.execute(q).fetchdf())
    except Exception as e:
        log(f"NCAAB pbp features failed: {e}")
    if feats:
        ff = pd.concat(feats, ignore_index=True).drop_duplicates("row_id")
        hist = hist.merge(ff, on="row_id", how="left")
    else:
        hist = hist.copy()
    pbp_cols = [c for c in hist.columns if c.startswith("pbp_")]
    for c in pbp_cols:
        hist[c] = pd.to_numeric(hist[c], errors="coerce")
    return hist, pbp_cols


# ---------------------------------------------------------------------------
# Historical F1/F2 eval
# ---------------------------------------------------------------------------
HIST_CAND = {
    "NBA": ["f_mean", "f_sd", "f_z", "f_rest_days", "f_b2b", "f_three_in_four",
            "f_travel", "f_dvp", "f_blowout", "f_prior_over", "f_pct_min24",
            "f_ewm5_stat", "f_ewm5_usage", "f_line_vs_modal",
            "pbp_pace", "pbp_blowout", "pbp_rest_adv", "pbp_dvp_stat", "pbp_p_min_lt24"],
    "NHL": ["f_mean", "f_sd", "f_z", "f_toi", "f_pp_share", "f_shifts", "f_backup",
            "f_close_ml", "f_team_gf10", "f_team_ga10", "f_rest_days", "f_prior_over",
            "f_ewm5_stat", "f_line_vs_modal", "pbp_pp_share", "pbp_toi", "pbp_close_ml",
            "pbp_rest", "pbp_backup"],
    "NFL": ["f_mean", "f_sd", "f_z", "f_target_share", "f_wopr", "f_route", "f_snap",
            "f_spread", "f_total", "f_wind", "f_temp", "f_rest", "f_prior_over",
            "f_ewm5_stat", "f_line_vs_modal", "pbp_team_spread", "pbp_total_line",
            "pbp_wind", "pbp_temp", "pbp_snap_pct", "pbp_target_share", "pbp_wopr"],
    "NCAAB": ["f_mean", "f_sd", "f_z", "f_tempo", "f_pred_tempo", "f_neutral",
              "f_is_conf", "f_home_cont", "f_away_cont", "f_rest_days", "f_prior_over",
              "f_ewm5_stat", "f_line_vs_modal", "pbp_net_diff", "pbp_pace_avg",
              "pbp_rest_diff", "pbp_home_b2b", "pbp_early", "pbp_neutral"],
}


def _hist_base_design(df, markets):
    num = np.column_stack([
        logit(df["fair"].to_numpy(float)),
        df["side_no"].to_numpy(float),
        df["ask_gap"].to_numpy(float),
        logit(df["fair"].to_numpy(float)) * df["side_no"].to_numpy(float),
    ])
    cols = [num]
    for m in markets:
        cols.append((df["market"].astype(str).to_numpy() == m).astype(float).reshape(-1, 1))
    return np.hstack(cols)


def _hist_fee_design(df):
    ask_c = np.clip(df["ask_c"].to_numpy(int), 1, 99)
    p = ask_c / 100.0
    fee_c = taker_fee_arr(p)
    fee_bps = fee_c / p * 1e4
    lf = logit(df["fair"].to_numpy(float))
    c17 = (ask_c == 17).astype(float)
    c18 = (ask_c == 18).astype(float)
    c82 = (ask_c == 82).astype(float)
    c83 = (ask_c == 83).astype(float)
    bins5 = np.clip(ask_c // 5, 0, 19)
    oh = np.zeros((len(df), 20))
    oh[np.arange(len(df)), bins5] = 1.0
    lf_oh = oh * lf[:, None]
    base_feats = np.column_stack([
        fee_c, fee_bps, np.log1p(fee_bps),
        c17, c18, c82, c83,
        lf * c17, lf * c18, lf * c82, lf * c83,
        fee_bps * c17, fee_bps * c18, fee_bps * c82, fee_bps * c83,
    ])
    return np.hstack([base_feats, oh, lf_oh])


def _fit_hist_predict(train, test, mode, pbp_cols, cutpoints):
    markets = sorted(train["market"].astype(str).unique())[1:]
    base_tr = _hist_base_design(train, markets)
    base_te = _hist_base_design(test, markets)
    if mode == "RECAL_FAIR":
        Xtr, Xte = base_tr, base_te
    elif mode == "FEE_BIN_RECAL":
        Xtr = np.hstack([base_tr, _hist_fee_design(train)])
        Xte = np.hstack([base_te, _hist_fee_design(test)])
    elif mode == "PBP_CAND":
        cols = [c for c in pbp_cols if c in train.columns]
        def _pbp(df):
            ex = df[cols].to_numpy(float)
            ex[~np.isfinite(ex)] = np.nan
            return np.hstack([_hist_base_design(df, markets), ex])
        Xtr, Xte = _pbp(train), _pbp(test)
    elif mode == "FEE_PBP":
        cols = [c for c in pbp_cols if c in train.columns]
        def _fp(df):
            ex = df[cols].to_numpy(float)
            ex[~np.isfinite(ex)] = np.nan
            return np.hstack([_hist_base_design(df, markets), _hist_fee_design(df), ex])
        Xtr, Xte = _fp(train), _fp(test)
    else:
        raise ValueError(mode)
    imp = SimpleImputer(strategy="median", add_indicator=(mode in ("PBP_CAND", "FEE_PBP")),
                        keep_empty_features=True)
    sc = StandardScaler()
    Xtr = sc.fit_transform(imp.fit_transform(Xtr))
    Xte = sc.transform(imp.transform(Xte))
    clf = LogisticRegression(C=0.5, max_iter=1000)
    clf.fit(Xtr, train["y"].to_numpy(int))
    return np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)


def eval_historical(hist, pbp_cols, tests, out):
    sport_folds = {
        "NBA": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NHL": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NFL": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NCAAB": [("F1", [], ["2024-25"]), ("F2", ["2024-25"], ["2025-26"])],
    }
    modes = ["RECAL_FAIR", "FEE_BIN_RECAL", "PBP_CAND", "FEE_PBP"]
    result = {}
    for sp, df in hist.groupby("sport", sort=True):
        sp = str(sp)
        pbp_sp = [c for c in HIST_CAND.get(sp, []) if c in df.columns]
        sec = {
            "n": int(len(df)),
            "seasons": sorted(df["season"].unique().tolist()),
            "price_sources": {str(k): int(v) for k, v in df["price_source"].value_counts().items()},
            "pbp_candidate_cols": pbp_sp,
            "pbp_candidate_coverage": {c: float(np.isfinite(df[c]).mean()) for c in pbp_sp},
            "folds": {},
        }
        for fname, train_s, test_s in sport_folds.get(sp, []):
            tr = df[df["season"].isin(train_s)].copy()
            te = df[df["season"].isin(test_s)].copy()
            if len(tr) < MIN_N or len(te) < MIN_N:
                sec["folds"][fname] = {
                    "available": False, "reason": "train or test season absent locally",
                    "train_seasons": train_s, "test_seasons": test_s,
                    "train_n": int(len(tr)), "test_n": int(len(te)),
                }
                continue
            ef = tr["eff_spread"].to_numpy(float)
            ef = ef[np.isfinite(ef)]
            cuts = (float(np.quantile(ef, 1 / 3)), float(np.quantile(ef, 2 / 3))) if len(ef) else (0.0, 0.0)
            fold = {
                "available": True, "train_seasons": train_s, "test_seasons": test_s,
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "test_games": int(te["gid"].nunique()),
                "test_dates": int(te["date"].nunique()),
                "baseline_brier_fair": float(np.mean((te["y"] - te["fair"]) ** 2)),
                "baseline_ll_fair": float(np.mean(
                    -(te["y"] * np.log(np.clip(te["fair"], 1e-6, 1 - 1e-6)) +
                      (1 - te["y"]) * np.log(np.clip(1 - te["fair"], 1e-6, 1 - 1e-6))))),
                "models": {},
                "spread_bucket_scores": [],
            }
            for mode in modes:
                try:
                    p = _fit_hist_predict(tr, te, mode, pbp_sp, cuts)
                except Exception as e:
                    fold["models"][mode] = {"error": str(e)}
                    continue
                m = score_pair(te["y"], p, te["fair"], te["gid"], te["date"],
                               seed=SEED + 100 + len(tests))
                fold["models"][mode] = m
                for metric, key_p, ci_key in [
                    ("brier", "p_brier", "ci_brier"),
                    ("logloss", "p_ll", "ci_ll"),
                ]:
                    add_test(
                        tests, id=f"HIST|{sp}|{fname}|{mode}|{metric}", family="hist_score",
                        hypothesis=f"{mode} beats B1_market_close OOS {metric} ({sp} {fname})",
                        metric=metric, direction="-", n=m["n"], p_raw=m[key_p],
                        ci_gid=m[ci_key + "_gid"], ci_date=m[ci_key + "_date"],
                        extra={"sport": sp, "fold": fname, "model": mode,
                               "baseline": "B1_market_close", "delta_brier": m["delta_brier"],
                               "delta_ll": m["delta_ll"]},
                    )
            sec["folds"][fname] = fold
        result[sp] = sec
    out["historical"] = result


def hist_bin_audit(hist):
    rows = []
    for c in range(1, 100):
        sub = hist[hist["ask_c"] == c]
        if len(sub) == 0:
            continue
        p = c / 100.0
        fee_c = float(taker_fee_arr([p])[0])
        rows.append({
            "cent": c, "n": int(len(sub)),
            "hit_rate": float(sub["y"].mean()),
            "mean_ask": float(sub["ask"].mean()),
            "mean_fair": float(sub["fair"].mean()),
            "bias_hit_minus_fair": float((sub["y"] - sub["fair"]).mean()),
            "bias_hit_minus_ask": float((sub["y"] - sub["ask"]).mean()),
            "taker_fee_c_ref": int(round(fee_c * 100)),
            "taker_fee_bps_ref": (fee_c / p) * 1e4,
            "net_edge_ask_minus_fee_ref": float((sub["y"] - sub["ask"] - fee_c).mean()),
        })
    return rows


# ---------------------------------------------------------------------------
# F3 audit + eval
# ---------------------------------------------------------------------------
def f3_bin_audit(f3, tests, out):
    rows = []
    aud_yes = f3[f3["side"] == "yes"]
    for c in range(1, 100):
        sub = f3[f3["ask_c"] == c]
        if len(sub) == 0:
            continue
        sub_yes = aud_yes[aud_yes["ask_c"] == c]
        p = c / 100.0
        fee_c = float(taker_fee_arr([p])[0])
        rec = {
            "cent": c, "p": p, "n": int(len(sub)),
            "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "hit_rate": float(sub["y"].mean()),
            "mean_ask": float(sub["ask"].mean()),
            "mean_mid": float(sub["mid"].mean()),
            "mean_spread": float(sub["spread"].mean()),
            "taker_fee_c": int(round(fee_c * 100)),
            "taker_fee_bps": (fee_c / p) * 1e4,
            "mid_bias": float((sub["y"] - sub["mid"]).mean()),
            "net_edge_mid": float((sub["y"] - sub["mid"] - sub["fee_c_ask"]).mean()),
            "net_edge_taker": float((sub["y"] - sub["ask"] - sub["fee_c_ask"]).mean()),
            "roi_taker": float(sub["taker_pnl"].sum() / sub["taker_cost"].sum())
            if sub["taker_cost"].sum() > 0 else None,
            "n_yes": int(len(sub_yes)),
            "hit_rate_yes": float(sub_yes["y"].mean()) if len(sub_yes) else None,
        }
        rows.append(rec)
        if len(sub) >= MIN_N:
            r_roi = boot_roi(sub["taker_pnl"].to_numpy(float),
                             sub["taker_cost"].to_numpy(float),
                             sub["gid"].to_numpy(), sub["date"].to_numpy(),
                             seed=SEED + 700 + c * 13)
            rec["roi_ci_gid"] = r_roi["ci_roi_gid"]
            rec["roi_ci_date"] = r_roi["ci_roi_date"]
            rec["roi_p"] = r_roi["p_roi"]
            add_test(
                tests, id=f"BINAUDIT|BIN{c:02d}|taker_roi", family="f3_bin_roi",
                hypothesis=f"taker ROI > 0 in ask bin {c}c (all sides, exact ceil fee)",
                metric="roi", direction="+", n=int(len(sub)), p_raw=r_roi["p_roi"],
                ci_gid=r_roi["ci_roi_gid"], ci_date=r_roi["ci_roi_date"],
                extra={"cent": c, "dates": rec["n_dates"], "roi": rec["roi_taker"],
                       "fee_c": rec["taker_fee_c"], "fee_bps": rec["taker_fee_bps"]},
            )
            mb = boot_mean_pos(sub["mid_bias"].to_numpy(float),
                               sub["gid"].to_numpy(), sub["date"].to_numpy(),
                               seed=SEED + 800 + c * 17)
            rec["mid_bias_ci_gid"] = mb["ci_gid"]
            rec["mid_bias_ci_date"] = mb["ci_date"]
            rec["mid_bias_p"] = mb["p_pos"]
            add_test(
                tests, id=f"BINAUDIT|BIN{c:02d}|mid_bias", family="f3_bin_calib",
                hypothesis=f"realized hit rate > Kalshi mid in ask bin {c}c",
                metric="mid_bias", direction="+", n=int(len(sub)), p_raw=mb["p_pos"],
                ci_gid=mb["ci_gid"], ci_date=mb["ci_date"],
                extra={"cent": c, "dates": rec["n_dates"], "mid_bias": rec["mid_bias"]},
            )
            nm = boot_mean_pos(sub["net_edge_mid"].to_numpy(float),
                               sub["gid"].to_numpy(), sub["date"].to_numpy(),
                               seed=SEED + 900 + c * 19)
            rec["net_edge_mid_ci_gid"] = nm["ci_gid"]
            rec["net_edge_mid_ci_date"] = nm["ci_date"]
            rec["net_edge_mid_p"] = nm["p_pos"]
            add_test(
                tests, id=f"BINAUDIT|BIN{c:02d}|net_edge_mid", family="f3_bin_mid_edge",
                hypothesis=f"realized hit minus mid minus ceil fee > 0 in ask bin {c}c",
                metric="net_edge_mid", direction="+", n=int(len(sub)), p_raw=nm["p_pos"],
                ci_gid=nm["ci_gid"], ci_date=nm["ci_date"],
                extra={"cent": c, "dates": rec["n_dates"], "net_edge_mid": rec["net_edge_mid"]},
            )
    out["f3_bin_audit_1c"] = rows
    # summary of cliff bins
    out["f3_fee_cliffs"] = {
        f"bin_{c:02d}c": next((r for r in rows if r["cent"] == c), None)
        for c in CLIFF_CENTS
    }


def _f3_features(df, kind):
    cols = {}
    lmid = logit(df["mid"].to_numpy(float))
    cols["logit_mid"] = lmid
    cols["side_no"] = df["side_no"].to_numpy(float)
    cols["spread"] = df["spread"].to_numpy(float)
    cols["half_spread"] = df["half_spread"].to_numpy(float)
    cols["ask_gap"] = df["ask_gap"].to_numpy(float)
    cols["depth_imb"] = pd.to_numeric(df["depth_imb_yes"], errors="coerce").fillna(0.0).to_numpy(float)
    cols["log_own_bid"] = pd.to_numeric(df["log_own_bid_size"], errors="coerce").fillna(0.0).to_numpy(float)
    cols["log_own_ask"] = pd.to_numeric(df["log_own_ask_size"], errors="coerce").fillna(0.0).to_numpy(float)
    cols["log_tot_size"] = pd.to_numeric(df["log_tot_size"], errors="coerce").fillna(0.0).to_numpy(float)
    cols["log_volume"] = np.log1p(pd.to_numeric(df.get("volume"), errors="coerce").fillna(0).clip(lower=0).to_numpy(float))
    cols["log_oi"] = np.log1p(pd.to_numeric(df.get("open_interest"), errors="coerce").fillna(0).clip(lower=0).to_numpy(float))
    cols["minutes_to_tip"] = pd.to_numeric(df["minutes_to_tip"], errors="coerce").to_numpy(float)
    cols["log_lines"] = np.log1p(pd.to_numeric(df.get("line"), errors="coerce").abs().fillna(0).to_numpy(float))
    if kind == "MP_MID":
        p = pd.to_numeric(df["model_p"], errors="coerce").to_numpy(float)
        cols["logit_model"] = logit(np.clip(p, 1e-6, 1 - 1e-6))
        cols["model_minus_mid"] = np.clip(p, 0, 1) - df["mid"].to_numpy(float)
    if kind == "FEE_BIN":
        ask_c = np.clip(np.rint(df["ask"].to_numpy(float) * 100).astype(int), 1, 99)
        p = ask_c / 100.0
        fee_c = taker_fee_arr(p)
        fee_bps = fee_c / p * 1e4
        c17 = (ask_c == 17).astype(float)
        c18 = (ask_c == 18).astype(float)
        c82 = (ask_c == 82).astype(float)
        c83 = (ask_c == 83).astype(float)
        bins5 = np.clip(ask_c // 5, 0, 19)
        oh = np.zeros((len(df), 20))
        oh[np.arange(len(df)), bins5] = 1.0
        cols["fee_c"] = fee_c
        cols["fee_bps"] = fee_bps
        cols["log_fee_bps"] = np.log1p(fee_bps)
        cols["cliff17"] = c17
        cols["cliff18"] = c18
        cols["cliff82"] = c82
        cols["cliff83"] = c83
        cols["mid_x_fee_bps"] = lmid * fee_bps
        cols["mid_x_cliff17"] = lmid * c17
        cols["mid_x_cliff18"] = lmid * c18
        cols["mid_x_cliff82"] = lmid * c82
        cols["mid_x_cliff83"] = lmid * c83
        for j in range(20):
            cols[f"bin5_{j}"] = oh[:, j]
            cols[f"mid_x_bin5_{j}"] = lmid * oh[:, j]
    keys = list(cols.keys())
    return np.column_stack([cols[k] for k in keys]), keys


def _wf_predict(f3, kind, require_mp, model_name, C=0.3):
    dates = sorted(f3["date"].astype(str).unique())
    parts = []
    for i, dt in enumerate(dates):
        if i == 0:
            continue
        train = f3[f3["date"].astype(str) < dt].copy()
        test = f3[f3["date"].astype(str) == dt].copy()
        if require_mp:
            train = train[train["model_p"].notna() & train["model_p"].between(1e-6, 1 - 1e-6) &
                          train["mid"].between(1e-6, 1 - 1e-6)]
            test = test[test["model_p"].notna() & test["model_p"].between(1e-6, 1 - 1e-6) &
                        test["mid"].between(1e-6, 1 - 1e-6)]
        if len(train) < 200 or len(test) < 20:
            continue
        Xtr, names = _f3_features(train, kind)
        Xte, _ = _f3_features(test, kind)
        imp = SimpleImputer(strategy="median")
        sc = StandardScaler()
        Xtr = sc.fit_transform(imp.fit_transform(Xtr))
        Xte = sc.transform(imp.transform(Xte))
        clf = LogisticRegression(C=C, max_iter=1000)
        clf.fit(Xtr, train["y"].to_numpy(int))
        p = np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)
        part = test[[
            "ticker", "side", "date", "gid", "sport", "series", "market_type",
            "market_group", "fee_band", "y", "mid", "ask", "ask_c",
            "model_p", "bid", "spread",
        ]].copy()
        part["p_model"] = p
        part["model_name"] = model_name
        parts.append(part)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def eval_f3(f3, tickers, tests, out):
    # ---- head-to-head MODEL_P vs Kalshi mid/ask ----
    f3m = f3[f3["model_p"].notna() & f3["model_p"].between(1e-6, 1 - 1e-6) &
             f3["mid"].between(1e-6, 1 - 1e-6) & f3["ask"].between(1e-6, 1 - 1e-6)].copy()
    out["_f3m_primary"] = f3m
    h2h = {"MODEL_P": {}}
    scopes = [("ALL", f3m),
              ("NBA", f3m[f3m["sport"] == "NBA"]),
              ("NBA_PROPS", f3m[f3m["series"].isin(NBA_PROPS)]),
              ("NHL", f3m[f3m["sport"] == "NHL"]),
              ("NHL_PTS", f3m[f3m["series"] == "KXNHLPTS"]),
              ("NCAAB", f3m[f3m["sport"] == "NCAAB"]),
              ("NCAAB_GAME", f3m[f3m["market_group"] == "GAME_LINES"]),
              ("NCAAB_SPREAD", f3m[f3m["series"] == "KXNCAAMBSPREAD"]),
              ("NCAAB_TOTAL", f3m[f3m["series"] == "KXNCAAMBTOTAL"]),
              ("GAME_LINES", f3m[f3m["market_group"] == "GAME_LINES"]),
              ("PROPS", f3m[f3m["market_group"] == "PROPS"])]
    for bn, lo, hi in FEE_BANDS:
        scopes.append((f"BAND_{bn}", f3m[f3m["ask_c"].between(lo, hi)]))
    for c in CLIFF_CENTS:
        scopes.append((f"CLIFF_{c}C", f3m[f3m["ask_c"] == c]))
    for scope, sub in scopes:
        if len(sub) < MIN_N:
            continue
        m_mid = score_pair(sub["y"], sub["model_p"], sub["mid"], sub["gid"], sub["date"],
                           seed=SEED + 200 + len(tests))
        m_ask = score_pair(sub["y"], sub["model_p"], sub["ask"], sub["gid"], sub["date"],
                           seed=SEED + 220 + len(tests))
        h2h["MODEL_P"][scope] = {
            "n": int(len(sub)), "dates": int(sub["date"].nunique()),
            "vs_Kalshi_mid": m_mid, "vs_Kalshi_ask": m_ask,
        }
        for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"),
                                      ("logloss", "p_ll", "ci_ll")]:
            add_test(
                tests, id=f"F3|{scope}|MODEL_P|Kalshi_mid|{metric}", family="f3_score",
                hypothesis=f"MODEL_P beats Kalshi mid OOS {metric} ({scope})",
                metric=metric, direction="-", n=m_mid["n"], p_raw=m_mid[key_p],
                ci_gid=m_mid[ci_key + "_gid"], ci_date=m_mid[ci_key + "_date"],
                extra={"scope": scope, "model": "MODEL_P", "baseline": "Kalshi_mid",
                       "delta_brier": m_mid["delta_brier"], "delta_ll": m_mid["delta_ll"]},
            )
    out["f3_head_to_head"] = h2h
    out["f3_modeled_panel"] = {
        "n": int(len(f3m)), "tickers": int(f3m["ticker"].nunique()),
        "games": int(f3m["gid"].nunique()), "dates": int(f3m["date"].nunique()),
        "by_fee_band": {str(k): int(v) for k, v in f3m["fee_band"].value_counts().items()},
    }

    # ---- WF models conditioned on fee-cliff topology ----
    wf_specs = [("WF_MID_RECAL", "MID", False, 0.2),
                ("WF_FEE_BIN", "FEE_BIN", False, 0.2)]
    wf_res = {}
    for name, kind, req_mp, C in wf_specs:
        wf = _wf_predict(f3, kind, req_mp, name, C=C)
        if len(wf) == 0:
            wf_res[name] = {"available": False}
            continue
        rec = {"available": True, "n": int(len(wf)), "dates": int(wf["date"].nunique()),
               "overall": {}, "by_sport": {}, "by_group": {}, "by_band": {}, "by_cliff": {}}
        score_defs = [("ALL", wf)]
        for sp in ["NBA", "NHL", "NCAAB"]:
            g = wf[wf["sport"] == sp]
            if len(g) >= MIN_N:
                score_defs.append((f"{sp}", g))
        for grp in ["PROPS", "GAME_LINES"]:
            g = wf[wf["market_group"] == grp]
            if len(g) >= MIN_N:
                score_defs.append((f"GROUP_{grp}", g))
        for bn, lo, hi in FEE_BANDS:
            g = wf[wf["ask_c"].between(lo, hi)]
            if len(g) >= MIN_N:
                score_defs.append((f"BAND_{bn}", g))
        for c in CLIFF_CENTS:
            g = wf[wf["ask_c"] == c]
            if len(g) >= MIN_N:
                score_defs.append((f"CLIFF_{c}C", g))
        for scope, sub in score_defs:
            m = score_pair(sub["y"], sub["p_model"], sub["mid"], sub["gid"], sub["date"],
                           seed=SEED + 240 + len(tests))
            if scope == "ALL":
                rec["overall"]["Kalshi_mid"] = m
            elif scope.startswith("GROUP_"):
                rec["by_group"][scope.replace("GROUP_", "")] = m
            elif scope.startswith("BAND_"):
                rec["by_band"][scope.replace("BAND_", "")] = m
            elif scope.startswith("CLIFF_"):
                rec["by_cliff"][scope.replace("CLIFF_", "")] = m
            else:
                rec["by_sport"][scope] = m
            for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"),
                                          ("logloss", "p_ll", "ci_ll")]:
                add_test(
                    tests, id=f"F3|{scope}|{name}|Kalshi_mid|{metric}", family="f3_score",
                    hypothesis=f"{name} beats Kalshi mid OOS {metric} ({scope})",
                    metric=metric, direction="-", n=m["n"], p_raw=m[key_p],
                    ci_gid=m[ci_key + "_gid"], ci_date=m[ci_key + "_date"],
                    extra={"scope": scope, "model": name, "baseline": "Kalshi_mid",
                           "delta_brier": m["delta_brier"], "delta_ll": m["delta_ll"]},
                )
        wf_res[name] = rec
    out["f3_wf_models"] = wf_res

    # ---- F3 real-ask taker ROI arms (exact ceil taker fees) ----
    roi_scopes = [
        ("ALL", f3),
        ("YES_ONLY", f3[f3["side"] == "yes"]),
        ("NO_ONLY", f3[f3["side"] == "no"]),
        ("NBA", f3[f3["sport"] == "NBA"]),
        ("NBA_PROPS", f3[f3["series"].isin(NBA_PROPS)]),
        ("NHL", f3[f3["sport"] == "NHL"]),
        ("NHL_PTS", f3[f3["series"] == "KXNHLPTS"]),
        ("NCAAB", f3[f3["sport"] == "NCAAB"]),
        ("NCAAB_GAME", f3[f3["market_group"] == "GAME_LINES"]),
        ("NCAAB_SPREAD", f3[f3["series"] == "KXNCAAMBSPREAD"]),
        ("NCAAB_TOTAL", f3[f3["series"] == "KXNCAAMBTOTAL"]),
        ("GAME_LINES", f3[f3["market_group"] == "GAME_LINES"]),
        ("PROPS", f3[f3["market_group"] == "PROPS"]),
    ]
    roi_arms = []
    for scope, base in roi_scopes:
        if len(base) < MIN_N:
            continue
        cells = []
        if scope in ("ALL", "YES_ONLY", "NO_ONLY"):
            for c in sorted(base["ask_c"].unique().tolist()):
                g = base[base["ask_c"] == c]
                if len(g) >= MIN_N:
                    cells.append((f"BIN{c:02d}", g))
        for bn, lo, hi in FEE_BANDS:
            g = base[base["ask_c"].between(lo, hi)]
            if len(g) >= MIN_N:
                cells.append((bn, g))
        if scope in ("ALL", "YES_ONLY", "NO_ONLY"):
            for c in CLIFF_CENTS:
                g = base[base["ask_c"] == c]
                if len(g) >= MIN_N:
                    cells.append((f"CLIFF{c:02d}", g))
        for bname, ss in cells:
            br = boot_roi(ss["taker_pnl"].to_numpy(float),
                          ss["taker_cost"].to_numpy(float),
                          ss["gid"].to_numpy(), ss["date"].to_numpy(),
                          seed=SEED + 400 + len(roi_arms) * 17)
            if br is None:
                continue
            rec = {
                "arm": f"TAKER|{scope}|{bname}|ALL_SIDES",
                "scope": scope, "price_cell": bname,
                "n": int(len(ss)), "dates": int(ss["date"].nunique()),
                "games": int(ss["gid"].nunique()),
                "hit_rate": float(ss["y"].mean()),
                "mean_ask": float(ss["ask"].mean()),
                "mean_fee_c": float(ss["fee_c_ask"].mean()),
                "mean_fee_bps": float(ss["fee_bps_ask"].mean()),
                "n_dates": int(ss["date"].nunique()),
                "roi": br["roi"],
                "ci_roi_gid": br["ci_roi_gid"],
                "ci_roi_date": br["ci_roi_date"],
                "p_roi": br["p_roi"],
            }
            roi_arms.append(rec)
            add_test(
                tests, id=f"TAKER|{scope}|{bname}|ROI", family="f3_roi",
                hypothesis=f"real-ask taker ROI > 0 with exact ceil fee ({scope}/{bname})",
                metric="roi", direction="+", n=int(len(ss)), p_raw=br["p_roi"],
                ci_gid=br["ci_roi_gid"], ci_date=br["ci_roi_date"],
                extra={"scope": scope, "price_cell": bname,
                       "dates": int(ss["date"].nunique()), "roi": br["roi"],
                       "mean_fee_bps": rec["mean_fee_bps"]},
            )
    out["f3_taker_roi_arms"] = roi_arms

    # ---- by sport/series x fee band descriptive audit table ----
    band_rows = []
    for scope, base in roi_scopes:
        if len(base) < MIN_N:
            continue
        for bn, lo, hi in FEE_BANDS:
            ss = base[base["ask_c"].between(lo, hi)]
            if len(ss) == 0:
                continue
            band_rows.append({
                "scope": scope, "fee_band": bn, "n": int(len(ss)),
                "dates": int(ss["date"].nunique()),
                "hit_rate": float(ss["y"].mean()),
                "mean_ask": float(ss["ask"].mean()),
                "mean_mid": float(ss["mid"].mean()),
                "mean_fee_bps": float(ss["fee_bps_ask"].mean()),
                "mid_bias": float((ss["y"] - ss["mid"]).mean()),
                "net_edge_taker": float((ss["y"] - ss["ask"] - ss["fee_c_ask"]).mean()),
                "roi": float(ss["taker_pnl"].sum() / ss["taker_cost"].sum())
                if ss["taker_cost"].sum() > 0 else None,
            })
    out["f3_band_audit"] = band_rows


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation
# ---------------------------------------------------------------------------
def _maker_extra_boot(sub, lim_col, fill_col, B=B_BOOT, seed=SEED):
    L = sub[lim_col].to_numpy(float)
    f = sub[fill_col].to_numpy(bool).astype(float)
    y = sub["hit"].to_numpy(float)
    mid = pd.to_numeric(sub["mid"], errors="coerce").to_numpy(float)
    fee_m = maker_fee_arr(L)
    cost = L + fee_m
    pnl_f = f * (y - cost)
    cost_f = f * cost
    edge_row = f * (y - mid - fee_m)
    ok_edge = f * np.isfinite(mid)
    adv_row_fill = f * y
    n_fill = float(f.sum())
    if n_fill <= 0:
        return {"n_fill": 0}
    point = {
        "adverse_vs_all": float(adv_row_fill.sum() / n_fill - y.mean()),
        "roi_fill_ceil": float(pnl_f.sum() / cost_f.sum()) if cost_f.sum() > 0 else None,
        "edge_vs_mid_fill": float(edge_row.sum() / ok_edge.sum()) if ok_edge.sum() > 0 else None,
    }
    out = {"point": point}
    for name, codes_raw, off in [("gid", sub["gid"].to_numpy(), 51),
                                  ("date", sub["slate_date"].to_numpy(), 57)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_{name}"] = {
                "adverse_vs_all": [point["adverse_vs_all"], point["adverse_vs_all"]],
                "roi_fill_ceil": [point["roi_fill_ceil"], point["roi_fill_ceil"]],
                "edge_vs_mid_fill": [point["edge_vs_mid_fill"], point["edge_vs_mid_fill"]],
                "p_adv_neg": 0.5, "p_roi_pos": 0.5, "p_edge_pos": 0.5,
            }
            continue
        vals = [np.ones(len(L)), f, y, adv_row_fill, pnl_f, cost_f, edge_row, ok_edge]
        M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
        rng = np.random.default_rng(seed + off + len(L) % 83)
        idx = rng.integers(0, C, size=(B, C))
        S = np.empty((B, M.shape[1]), dtype=float)
        for k in range(M.shape[1]):
            S[:, k] = M[:, k][idx].sum(1)
        n = np.maximum(S[:, 0], 1e-12)
        nf = S[:, 1]
        ysum = S[:, 2]
        yf = S[:, 3]
        pnlf = S[:, 4]
        costf = S[:, 5]
        edges = S[:, 6]
        okedge = S[:, 7]
        with np.errstate(divide="ignore", invalid="ignore"):
            y_all = ysum / n
            y_fill = np.where(nf > 0, yf / nf, np.nan)
            adv = y_fill - y_all
            roi_f = np.where(costf > 0, pnlf / costf, np.nan)
            edge = np.where(okedge > 0, edges / okedge, np.nan)
        def _ci(a):
            a = a[np.isfinite(a)]
            if len(a) < 2:
                return [None, None]
            return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]
        def _p_ge0(a):
            a = a[np.isfinite(a)]
            return float((np.sum(a >= 0) + 1) / (len(a) + 1)) if len(a) else None
        def _p_le0(a):
            a = a[np.isfinite(a)]
            return float((np.sum(a <= 0) + 1) / (len(a) + 1)) if len(a) else None
        out[f"ci_{name}"] = {
            "adverse_vs_all": _ci(adv),
            "roi_fill_ceil": _ci(roi_f),
            "edge_vs_mid_fill": _ci(edge),
            "p_adv_neg": _p_ge0(adv),
            "p_roi_pos": _p_le0(roi_f),
            "p_edge_pos": _p_le0(edge),
        }
    cg, cd = out["ci_gid"], out["ci_date"]
    out["p_adv_neg"] = max([x for x in [cg.get("p_adv_neg"), cd.get("p_adv_neg")] if x is not None], default=None)
    out["p_roi_pos"] = max([x for x in [cg.get("p_roi_pos"), cd.get("p_roi_pos")] if x is not None], default=None)
    out["p_edge_pos"] = max([x for x in [cg.get("p_edge_pos"), cd.get("p_edge_pos")] if x is not None], default=None)
    return out


def run_maker_sim(mfs, tests, out):
    res = {"available": False}
    try:
        log("maker sim: loading full quote_time_log settled panel via maker_fill_simulator")
        quotes = mfs.load_quote_panel(QUOTE_GLOB, str(RESULTS_JL), F3_SERIES,
                                      spread_max=0.05, bad_mmdd=("11-28", "11-29"))
        if len(quotes) == 0:
            res["error"] = "empty quote panel"
            return res
        con = duckdb.connect()
        con.execute("set threads=2")
        qsz = f"""
        SELECT ticker, snapshot_ts_utc, yes_bid_size, yes_ask_size, main_line_rank
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE side='yes' AND pregame AND ask_valid AND bid>0 AND ask>0 AND ask<1
          AND (ask-bid)>=0 AND (ask-bid)<=0.05 AND minutes_to_tip>0
        """
        sz = con.execute(qsz).fetchdf()
        con.close()
        sz = sz.drop_duplicates(["ticker", "snapshot_ts_utc"]).copy()
        sz["snapshot_ts_utc"] = pd.to_datetime(sz["snapshot_ts_utc"], utc=True)
        for c in ["yes_bid_size", "yes_ask_size", "main_line_rank"]:
            sz[c] = pd.to_numeric(sz[c], errors="coerce")
        quotes = quotes.merge(sz, on=["ticker", "snapshot_ts_utc"], how="left")
        quotes = mfs.add_future_min_ask(quotes)
        entries = mfs.add_resting_orders(quotes, require_future=True)
        if len(entries) == 0:
            res["error"] = "no resting-order entries"
            return res
        entries["spread_bucket"] = np.where(
            entries["spread"] <= 0.011, "1c",
            np.where(entries["spread"] <= 0.021, "2c", "3-5c"))
        entries["mid"] = 0.5 * (entries["bid"] + entries["ask"])
        entries["ask_c"] = np.clip(np.rint(entries["ask"].to_numpy(float) * 100).astype(int), 1, 99)
        entries["fee_band"] = fee_band_from_cents(entries["ask_c"].to_numpy(int))
        ndates = int(entries["slate_date"].nunique())
        log(f"maker sim: entries={len(entries)} dates={ndates} tickers={entries['ticker'].nunique()}")

        scopes = [
            ("ALL", entries),
            ("NBA_PROPS", entries[entries["series"].isin(NBA_PROPS)]),
            ("NHL", entries[entries["sport"] == "NHL"]),
            ("NCAAB", entries[entries["sport"] == "NCAAB"]),
            ("NCAAB_GAME", entries[entries["series"].isin(
                ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"])]),
        ]
        arms = []
        for scope, base in scopes:
            if len(base) == 0:
                continue
            cells = []
            for bn, lo, hi in FEE_BANDS:
                g = base[base["ask_c"].between(lo, hi)]
                if len(g) >= MIN_N:
                    cells.append((bn, g))
            if scope == "ALL":
                for c in CLIFF_CENTS:
                    g = base[base["ask_c"] == c]
                    if len(g) >= MIN_N:
                        cells.append((f"CLIFF{c:02d}", g))
            for bname, sub in cells:
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    st = mfs.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                        seed=SEED + len(arms) * 29, include_date=True)
                    if st is None:
                        continue
                    pt = st.get("point", {})
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    extra = _maker_extra_boot(sub, lim_col, fill_col, B=B_BOOT,
                                              seed=SEED + 900 + len(arms) * 29)
                    ex_g = extra.get("ci_gid", {}) if isinstance(extra, dict) else {}
                    ex_d = extra.get("ci_date", {}) if isinstance(extra, dict) else {}
                    ex_pt = extra.get("point", {}) if isinstance(extra, dict) else {}
                    arm_name = f"MAKER|{scope}|{bname}|{tag}"
                    rec = {
                        "arm": arm_name, "scope": scope, "price_cell": bname, "limit": tag,
                        "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                        "n_dates": pt.get("n_dates"), "n_games": pt.get("n_games"),
                        "fill_rate": pt.get("fill_rate"),
                        "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                        "mean_ask": pt.get("mean_ask"),
                        "adverse_vs_all": pt.get("adverse_vs_all"),
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "edge_vs_mid_fill": ex_pt.get("edge_vs_mid_fill"),
                        "edge_vs_mid_ci_gid": ex_g.get("edge_vs_mid_fill"),
                        "edge_vs_mid_ci_date": ex_d.get("edge_vs_mid_fill"),
                        "p_adv_neg": extra.get("p_adv_neg"),
                        "p_roi_pos": extra.get("p_roi_pos"),
                        "p_edge_pos": extra.get("p_edge_pos"),
                    }
                    arms.append(rec)
                    add_test(
                        tests, id=f"{arm_name}|AS", family="maker_as",
                        hypothesis=f"fill adverse selection < 0 {scope}/{bname}/{tag}",
                        metric="adverse_vs_all", direction="-",
                        n=pt.get("n_fill"), p_raw=extra.get("p_adv_neg"),
                        ci_gid=bg.get("adverse_vs_all"), ci_date=bd.get("adverse_vs_all"),
                        extra={"scope": scope, "price_cell": bname, "limit": tag,
                               "dates": pt.get("n_dates"),
                               "adverse_vs_all": pt.get("adverse_vs_all")},
                    )
                    add_test(
                        tests, id=f"{arm_name}|ROI", family="maker_roi",
                        hypothesis=f"fill-conditional maker ROI > 0 {scope}/{bname}/{tag}",
                        metric="roi_fill", direction="+",
                        n=pt.get("n_fill"), p_raw=extra.get("p_roi_pos"),
                        ci_gid=bg.get("roi_fill_ceil"), ci_date=bd.get("roi_fill_ceil"),
                        extra={"scope": scope, "price_cell": bname, "limit": tag,
                               "dates": pt.get("n_dates"),
                               "roi_fill_ceil": pt.get("roi_fill_ceil")},
                    )
                    add_test(
                        tests, id=f"{arm_name}|EDGE", family="maker_edge",
                        hypothesis=f"fill-conditional net edge vs mid > 0 {scope}/{bname}/{tag}",
                        metric="edge_vs_mid", direction="+",
                        n=pt.get("n_fill"), p_raw=extra.get("p_edge_pos"),
                        ci_gid=ex_g.get("edge_vs_mid_fill"), ci_date=ex_d.get("edge_vs_mid_fill"),
                        extra={"scope": scope, "price_cell": bname, "limit": tag,
                               "dates": pt.get("n_dates"),
                               "edge_vs_mid_fill": ex_pt.get("edge_vs_mid_fill")},
                    )
        res = {
            "available": True,
            "source": "quote_time_log + results.jsonl settled (full 15+ ET date panel)",
            "panel_rows_all_snapshots": int(len(quotes)),
            "entry_rows": int(len(entries)),
            "n_unique_tickers": int(entries["ticker"].nunique()),
            "n_dates": ndates,
            "dates": sorted(entries["slate_date"].astype(str).unique().tolist()),
            "date_min": str(entries["slate_date"].min()),
            "date_max": str(entries["slate_date"].max()),
            "maker_claim_allowed": bool(ndates >= 15),
            "arms": arms,
        }
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"

    # ---- shadow_sim.parquet diagnostic ----
    sh_res = {"available": False}
    try:
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        dates = sorted(sh["slate_date"].astype(str).unique().tolist())
        sh["ask_c"] = np.clip(np.rint(sh["ask"].to_numpy(float) * 100).astype(int), 1, 99)
        sh["fee_band"] = fee_band_from_cents(sh["ask_c"].to_numpy(int))
        sh["mid"] = 0.5 * (sh["bid"].to_numpy(float) + sh["ask"].to_numpy(float))
        sh_arms = []
        for scope, base in [("ALL", sh), ("NBA", sh[sh["sport"] == "NBA"]),
                            ("NHL", sh[sh["sport"] == "NHL"]),
                            ("NCAAB", sh[sh["sport"] == "NCAAB"])]:
            if len(base) == 0:
                continue
            cells = []
            for bn, lo, hi in FEE_BANDS:
                g = base[base["ask_c"].between(lo, hi)]
                if len(g) >= 30:
                    cells.append((bn, g))
            for bname, sub in cells:
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    st = mfs.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                        seed=SEED + 6000 + len(sh_arms) * 19, include_date=True)
                    if st is None:
                        continue
                    pt = st.get("point", {})
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    sh_arms.append({
                        "arm": f"SHADOW|{scope}|{bname}|{tag}",
                        "scope": scope, "price_cell": bname, "limit": tag,
                        "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                        "fill_rate": pt.get("fill_rate"),
                        "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                        "adverse_vs_all": pt.get("adverse_vs_all"),
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                    })
        sh_res = {
            "available": True,
            "source": "fbq404_work/shadow_sim.parquet via maker_fill_simulator.standardize_shadow_cache",
            "rows": int(len(sh)), "n_dates": len(dates), "dates": dates,
            "date_min": dates[0] if dates else None, "date_max": dates[-1] if dates else None,
            "arms": sh_arms,
            "maker_claim_allowed": False,
            "diagnostic_only_lt15_dates": len(dates) < 15,
            "note": "shadow_sim covers 10 ET dates (<15): diagnostic only, not claim-eligible.",
        }
    except Exception as e:
        sh_res["error"] = f"{type(e).__name__}: {e}"
    out["maker_sim"] = res
    out["maker_sim_shadow_diagnostic"] = sh_res
    return res


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp files only, deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(f3m):
    fsum = {"ran": False}
    blind = None
    try:
        WORK.mkdir(exist_ok=True)
        te = f3m[np.isfinite(f3m["y"]) & np.isfinite(f3m["model_p"]) &
                 np.isfinite(f3m["mid"]) & (f3m["model_p"] > 0) & (f3m["model_p"] < 1) &
                 (f3m["mid"] > 0) & (f3m["mid"] < 1)].copy()
        if len(te) < 50:
            fsum["reason"] = "primary slice <50"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": te["y"].astype(int).to_numpy(),
            "p_market": te["mid"].astype(float).to_numpy(),
            "p_model": te["model_p"].astype(float).to_numpy(),
            "date": te["date"].astype(str).to_numpy(),
            "gid": te["gid"].astype(str).to_numpy(),
            "split": "F3",
        })
        tmp_csv = WORK / "fbq685_f3_preds.csv"
        pdf.to_csv(tmp_csv, index=False)
        outj = WORK / "fbq685_frozen_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "MODEL_P_VS_KALSHI_MID",
               "--family", "fbq685_fee_cliff", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj), "--bootstrap", str(B_BOOT)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        fsum = {"ran": True, "primary_slice": "F3 all modeled sides nearest-T60 vs Kalshi mid",
                "n": int(len(pdf)), "dates": int(te["date"].nunique()),
                "games": int(te["gid"].nunique()),
                "frozen_eval_returncode": int(r.returncode)}
        if outj.exists():
            raw = json.loads(outj.read_text())
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "log_loss", "brier_market", "brier_skill_vs_market",
                    "ece_10bin", "roi_post_fee", "roi_post_fee_boot95_cluster",
                    "p_value_roi_post_fee_le0", "hit_rate", "date_min", "date_max"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if met.get(k) is not None}
            cpath = WORK / "fbq685_claimed.json"
            with open(cpath, "w") as fh:
                json.dump(claimed, fh)
            bcmd = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "code": br.returncode,
                    "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            for k in list(bj.keys()):
                if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                    bj.pop(k, None)
            blind = bj
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = f"{type(e).__name__}: {e}"
    finally:
        try:
            if WORK.exists():
                for p in WORK.iterdir():
                    try:
                        p.unlink()
                    except Exception:
                        pass
                WORK.rmdir()
        except Exception:
            pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def _fmt(x, nd=5, pct=False, plus=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v*100:.2f}%"
    return (f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}")


def _ci_str(ci, pct=False, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{ci[0]*100:.2f}%, {ci[1]*100:.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def build_markdown(o):
    g = o["gates"]
    cov = o["coverage"]
    f3q = cov["f3_quote_time_log"]
    f3c = f3q["global"]
    f3p = o["f3_panel"]
    topo = o["fee_topology"]
    maker = o.get("maker_sim", {})
    shd = o.get("maker_sim_shadow_diagnostic", {})
    fe = o.get("frozen_evaluator", {})
    bl = o.get("blind_recompute") or {}
    mult = o.get("multiplicity", {})
    combos = o.get("prot_combo_audit", {})
    L = []
    A = L.append
    A(f"# {STUDY}: Kalshi Exact Ceil-Fee Topology (0.01..0.99) & 1c-Bin Calibration Bias")
    A("")
    A(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
      f"strict dual-baseline F1/F2 pass={g['strict_f1f2_dual_baseline_certifiable']}; "
      f"maker claim allowed (15+ ET dates)={g['maker_claim_allowed']})")
    A("")
    A("## Summary")
    A("- Objective: map exact Kalshi ceil taker fee topology `ceil(0.07*p*(1-p)*100)/100` across "
      "0.01..0.99, measure effective fee drag (bps), and audit realized calibration bias "
      "(hit rate minus Kalshi mid / ask) across 1c price bins on F3 Dec-2026 real asks, by sport, "
      "series, game-lines vs props, and STD vs PROT.")
    A(f"- Fee topology: taker fee is {topo['taker_fee_levels_c']} cents; cliffs at cents "
      + ", ".join(f"{c['cent']}c ({'jump' if c['cliff_jump'] else 'drop'} "
                  f"{c['taker_fee_c_delta_vs_prev']:+d}c)"
                  for c in topo["cliffs"])
      + f"; 17c drag={_fmt(topo['cliff_bps']['at_17c'], 1)} bps vs 18c drag="
        f"{_fmt(topo['cliff_bps']['at_18c'], 1)} bps; 82c drag={_fmt(topo['cliff_bps']['at_82c'], 1)} bps "
        f"vs 83c drag={_fmt(topo['cliff_bps']['at_83c'], 1)} bps. Maker ceil fee is "
        f"{topo['maker_fee_levels_c']} cent at every price.")
    A(f"- Result: no pocket clears zero net of exact ceil taker fee with clustered 95% CI > 0 "
      f"and BH q <= 0.05 (F3 taker ROI pass BH 15+ dates={g['f3_roi_pass_bh_ge15dates']}, "
      f"any dates={g['f3_roi_pass_bh_any_dates']}); F3 model vs Kalshi mid pass BH="
      f"{g['f3_score_beats_kalshi_mid_bh'] if g['f3_score_beats_kalshi_mid_bh'] else 'none'}.")
    A("")
    A("## Coverage & Guardrails")
    A(f"- F3 real Kalshi settled coverage: {f3c['legs']:,} ticker-sides, {f3c['tickers']:,} tickers, "
      f"{f3c['games']:,} games, {f3c['dates']} ET slate dates "
      f"({str(f3c['date_min'])[:10]}..{str(f3c['date_max'])[:10]}); 15+ date / 23k+ leg gate="
      f"{g['f3_coverage_gate']}.")
    A(f"- F3 nearest-T60 dedup side panel: {f3p['rows']:,} rows / {f3p['tickers']:,} tickers / "
      f"{f3p['games']:,} games / {f3p['dates']} ET dates; modeled rows={f3p['rows_with_model_p']:,}; "
      f"all asks are exact cent ticks; by sport={f3p['by_sport']}; by series={f3p['by_series']}.")
    A(f"- ET slate_date via America/New_York from `game_start_utc`; Nov 28-29 excluded; "
      f"spread <= 0.05; exact ceil taker fees in ROI arms; DNP/scalar excluded "
      f"(results scalar rows={cov['results_counts'].get('scalar', 0)}).")
    A(f"- `translated_main_fair` (synthetic zero-vig) rows audited={cov['translated_main_fair_rows_audited']:,}, "
      f"used=0; historical F1/F2 use real-vig sources only ({o['historical_coverage']}).")
    A(f"- STD vs PROT: `quote_time_log` F3 settled series are STD only (PROT series seen in panel="
      f"{f3q.get('prot_series_in_quote_panel') if f3q.get('prot_series_in_quote_panel') else 'none'}); "
      f"local `data/real_kalshi_combos.jsonl` has {combos.get('rows', 0):,} rows of which "
      f"{combos.get('prot_rows', 0):,} mention PROT across {combos.get('prot_n_dates', 0)} placed dates "
      f"(<15 dates, not claim-eligible). No combo/RFQ claim is made; no nth-root smearing is used.")
    A(f"- Maker simulation: full quote_time_log settled panel via `maker_fill_simulator.py` "
      f"({maker.get('n_dates')} ET dates, claim_allowed={g['maker_claim_allowed']}); "
      f"`shadow_sim.parquet` diagnostic ({shd.get('n_dates')} ET dates < 15, not claim-eligible). "
      f"Raw `shadow_quotes.db` not opened (offloaded); `data/odds_hist.db` opened read-only for audit only.")
    A("")
    A("## Exact Kalshi Ceil-Fee Topology (1c price bins 0.01..0.99)")
    A("")
    A(f"- Taker fee = ceil(0.07*p*(1-p)*100)/100; maker fee = ceil(0.0175*p*(1-p)*100)/100.")
    A(f"- Cliffs: " + "; ".join(
        f"{c['cent']}c: {c['taker_fee_c']}c fee, delta {c['taker_fee_c_delta_vs_prev']:+d}c vs prev, "
        f"drag {_fmt(c['taker_fee_bps'], 1)} bps" for c in topo["cliffs"]) + ".")
    A(f"- Highest drag bins: " + ", ".join(
        f"{r['cent']}c={_fmt(r['taker_fee_bps'], 1)} bps" for r in topo["highest_drag_bins"]) + ".")
    A("")
    A("| cent | taker fee c | maker fee c | taker drag bps | maker drag bps | cliff |")
    A("|---:|---:|---:|---:|---:|---|")
    for r in topo["rows"]:
        cl = "jump" if r["cliff_jump"] else ("drop" if r["cliff_drop"] else "")
        A(f"| {r['cent']} | {r['taker_fee_c']} | {r['maker_fee_c']} | "
          f"{_fmt(r['taker_fee_bps'], 1)} | {_fmt(r['maker_fee_bps'], 1)} | {cl} |")
    A("")
    A("## F3 Realized Calibration Bias & Net Edge Across 1c Ask Bins (pooled sides)")
    A("")
    A("| cent | n | hit | ask | mid | fee c | fee bps | hit-mid | hit-mid-fee | hit-ask-fee | taker ROI | ROI CI gid |")
    A("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in o.get("f3_bin_audit_1c", []):
        if r["n"] < 30:
            continue
        A(f"| {r['cent']} | {r['n']:,} | {_fmt(r['hit_rate'], 4)} | {_fmt(r['mean_ask'], 3)} | "
          f"{_fmt(r['mean_mid'], 3)} | {r['taker_fee_c']} | {_fmt(r['taker_fee_bps'], 1)} | "
          f"{_fmt(r['mid_bias'], 5, plus=True)} | {_fmt(r['net_edge_mid'], 5, plus=True)} | "
          f"{_fmt(r['net_edge_taker'], 5, plus=True)} | {_fmt(r['roi_taker'], 4, pct=True)} | "
          f"{_ci_str(r.get('roi_ci_gid', None), pct=True)} |")
    A("")
    A("## F3 By Sport / Market Group x Fee Band (descriptive audit)")
    A("")
    A("| scope | fee band | n | dates | hit | ask | fee bps | hit-mid | hit-ask-fee | taker ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in o.get("f3_band_audit", []):
        if r["scope"] in ("ALL", "YES_ONLY", "NO_ONLY", "NBA", "NBA_PROPS", "NHL", "NHL_PTS",
                          "NCAAB", "NCAAB_GAME", "NCAAB_SPREAD", "NCAAB_TOTAL", "GAME_LINES", "PROPS"):
            A(f"| {r['scope']} | {r['fee_band']} | {r['n']:,} | {r['dates']} | "
              f"{_fmt(r['hit_rate'], 4)} | {_fmt(r['mean_ask'], 3)} | {_fmt(r['mean_fee_bps'], 1)} | "
              f"{_fmt(r['mid_bias'], 5, plus=True)} | {_fmt(r['net_edge_taker'], 5, plus=True)} | "
              f"{_fmt(r['roi'], 4, pct=True)} |")
    A("")
    A("## Historical F1/F2 Walk-Forward vs B1_market_close (real-vig only)")
    A("")
    A("| Sport | Fold | Model | n OOS | dBrier | CI gid | pBrier | dLL | pLL | Beat B1 |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|---|")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in o["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                A(f"| {sp} | {fname} | NA (not estimable) | 0 | NA | NA | NA | NA | NA | NA |")
                continue
            for mn, m in fd.get("models", {}).items():
                if not isinstance(m, dict) or "delta_brier" not in m:
                    continue
                bt = next((t for t in o["formal_tests"]
                           if t.get("id") == f"HIST|{sp}|{fname}|{mn}|brier"), None)
                blg = next((t for t in o["formal_tests"]
                            if t.get("id") == f"HIST|{sp}|{fname}|{mn}|logloss"), None)
                beat = bool(bt and blg and bt.get("pass_bh") and blg.get("pass_bh"))
                A(f"| {sp} | {fname} | {mn} | {m['n']:,} | {_fmt(m['delta_brier'], 5, plus=True)} | "
                  f"{_ci_str(m['ci_brier_gid'])} | {_fmt(m['p_brier'], 4)} | "
                  f"{_fmt(m['delta_ll'], 5, plus=True)} | {_fmt(m['p_ll'], 4)} | "
                  f"{'YES' if beat else 'NO'} |")
    A("")
    A("- Historical Kalshi mid is absent locally (quote_time_log starts 2026-12-03), so the "
      "strict dual-baseline (BOTH B1_market_close AND Kalshi mid) cannot be certified on F1/F2; "
      f"historical B1_market_close BH pass cells={g['hist_b1_beats_cells'] or 'none'}.")
    A("")
    A("## F3 Dec-2026 Score vs Kalshi Mid (real Kalshi quotes)")
    A("")
    A("| Model | Scope | n | Brier model | Brier mid | dBrier | CI gid | dLL | pBrier | pLL |")
    A("|---|---|---:|---:|---:|---:|---|---:|---:|---:|")
    h2h = o.get("f3_head_to_head", {}).get("MODEL_P", {})
    for scope in ["ALL", "NBA", "NBA_PROPS", "NHL", "NHL_PTS", "NCAAB", "NCAAB_GAME",
                  "NCAAB_SPREAD", "NCAAB_TOTAL", "GAME_LINES", "PROPS"]:
        if scope in h2h:
            m = h2h[scope]["vs_Kalshi_mid"]
            A(f"| MODEL_P | {scope} | {m['n']:,} | {_fmt(m['brier_model'])} | "
              f"{_fmt(m['brier_base'])} | {_fmt(m['delta_brier'], 5, plus=True)} | "
              f"{_ci_str(m['ci_brier_gid'])} | {_fmt(m['delta_ll'], 5, plus=True)} | "
              f"{_fmt(m['p_brier'], 4)} | {_fmt(m['p_ll'], 4)} |")
    for name in ["WF_MID_RECAL", "WF_FEE_BIN"]:
        rec = o.get("f3_wf_models", {}).get(name, {})
        if not rec.get("available"):
            continue
        m = rec["overall"]["Kalshi_mid"]
        A(f"| {name} | ALL | {m['n']:,} | {_fmt(m['brier_model'])} | {_fmt(m['brier_base'])} | "
          f"{_fmt(m['delta_brier'], 5, plus=True)} | {_ci_str(m['ci_brier_gid'])} | "
          f"{_fmt(m['delta_ll'], 5, plus=True)} | {_fmt(m['p_brier'], 4)} | {_fmt(m['p_ll'], 4)} |")
        for sc in ["NBA", "NHL", "NCAAB"]:
            if sc in rec.get("by_sport", {}):
                mm = rec["by_sport"][sc]
                A(f"| {name} | {sc} | {mm['n']:,} | {_fmt(mm['brier_model'])} | "
                  f"{_fmt(mm['brier_base'])} | {_fmt(mm['delta_brier'], 5, plus=True)} | "
                  f"{_ci_str(mm['ci_brier_gid'])} | {_fmt(mm['delta_ll'], 5, plus=True)} | "
                  f"{_fmt(mm['p_brier'], 4)} | {_fmt(mm['p_ll'], 4)} |")
    A("")
    A("## F3 Real-Ask Taker ROI Arms (exact ceil taker fee)")
    A("")
    A("| Arm | n | dates | hit | ask | fee bps | ROI | ROI CI gid | ROI CI date |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for r in o.get("f3_taker_roi_arms", []):
        if r["price_cell"].startswith("BIN") and r["n"] < MIN_N:
            continue
        A(f"| {r['arm']} | {r['n']:,} | {r['dates']} | {_fmt(r['hit_rate'], 4)} | "
          f"{_fmt(r['mean_ask'], 3)} | {_fmt(r['mean_fee_bps'], 1)} | "
          f"{_fmt(r['roi'], 4, pct=True)} | {_ci_str(r['ci_roi_gid'], pct=True)} | "
          f"{_ci_str(r['ci_roi_date'], pct=True)} |")
    A(f"\n- F3 real-ask taker ROI arms passing BH q<=0.05 with 15+ ET dates: "
      f"{g['f3_roi_pass_bh_ge15dates']}; any dates: {g['f3_roi_pass_bh_any_dates']}.")
    A("")
    A("## Maker Fill-Conditional Simulation & Adverse Selection (full quote_time_log panel)")
    A("")
    A(f"- Panel: {maker.get('entry_rows', 0):,} resting-order entries, "
      f"{maker.get('n_unique_tickers', 0):,} tickers, {maker.get('n_dates')} ET dates "
      f"({maker.get('date_min')}..{maker.get('date_max')}); strict fill rule `min future ask <= L` "
      f"strictly later pre-tip; maker fee ceil 0.0175 rate.")
    A("")
    A("| Arm | n | fill | fill rate | y_fill | Delta_AS | CI gid | fill ROI | ROI CI gid | ROI CI date | edge vs mid |")
    A("|---|---:|---:|---:|---:|---:|---|---:|---|---|---:|")
    for r in maker.get("arms", []):
        A(f"| {r['arm']} | {r['n']:,} | {r['n_fill']:,} | {_fmt(r['fill_rate'], 4)} | "
          f"{_fmt(r['y_fill'], 4)} | {_fmt(r['adverse_vs_all'], 5, plus=True)} | "
          f"{_ci_str(r['adverse_vs_all_ci_gid'])} | {_fmt(r['roi_fill_ceil'], 4, pct=True)} | "
          f"{_ci_str(r['roi_fill_ceil_ci_gid'], pct=True)} | "
          f"{_ci_str(r['roi_fill_ceil_ci_date'], pct=True)} | "
          f"{_fmt(r['edge_vs_mid_fill'], 5, plus=True)} |")
    A("")
    A("### shadow_sim parquet diagnostic (10 ET dates < 15; not claim-eligible)")
    A("")
    A("| Arm | n | fill | fill rate | Delta_AS | CI gid | fill ROI | ROI CI gid |")
    A("|---|---:|---:|---:|---:|---|---:|---|")
    for r in shd.get("arms", []):
        A(f"| {r['arm']} | {r['n']:,} | {r['n_fill']:,} | {_fmt(r['fill_rate'], 4)} | "
          f"{_fmt(r['adverse_vs_all'], 5, plus=True)} | {_ci_str(r['adverse_vs_all_ci_gid'])} | "
          f"{_fmt(r['roi_fill_ceil'], 4, pct=True)} | {_ci_str(r['roi_fill_ceil_ci_gid'], pct=True)} |")
    A("")
    A("## Multiplicity, Verification & Gates")
    A(f"- Formal tests={mult.get('n_tests')}, tested={mult.get('n_tested')}, "
      f"BH q<=0.05={mult.get('n_pass_bh')}, Holm p<=0.05={mult.get('n_pass_holm')}.")
    A(f"- BH passes by family: {mult.get('by_family_bh')}.")
    A(f"- F3 real-ask taker ROI BH pass with 15+ ET dates: {g['f3_roi_pass_bh_ge15dates']}; "
      f"any dates: {g['f3_roi_pass_bh_any_dates']}.")
    A(f"- Maker claim allowed={g['maker_claim_allowed']}; maker BH pass arms: "
      f"{g['maker_bh_pass_arms'] or 'none'}.")
    A(f"- frozen_evaluator ran={fe.get('ran')} rc={fe.get('frozen_eval_returncode')} "
      f"n={fe.get('n')} metrics={json.dumps(sanitize(fe.get('metrics', {})), sort_keys=True)}.")
    A(f"- blind_recompute result={(bl or {}).get('result')} (numeric reproduction check only); "
      f"temp prediction dumps deleted.")
    A("- Reasons: " + "; ".join(g.get("reasons", [])))
    A("")
    A("## Artifacts & Limits")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics: `research/freebuff_runs/{STEM}.json`; "
      f"report: `research/freebuff_runs/{STEM}.md`; shared inputs read-only: "
      f"`research/freebuff_runs/maker_fill_simulator.py`, "
      f"`research/freebuff_runs/fbq404_work/shadow_sim.parquet`, "
      f"`research/freebuff_runs/fs_parlay_legs.parquet`.")
    A("- Limits: historical F1/F2 legs carry real-vig closing fair only (no historical Kalshi "
      "mid/ask or quoted spread); historical fee-cliff features use a 1c-quantized ask proxy and "
      "are reported against B1_market_close only. F3 uses real Kalshi asks/mids (exact cent ticks, "
      "spread <= 0.05) and exact ceil fees. Maker fills are simulated with the strict pre-tip "
      "ask-crossing rule, not queue-position or partial-fill data. F3 settled series are STD only; "
      "PROT legs exist only in local placed combos (4 dates). No live wiring, no bets, no trading "
      "API calls, no credential reads, no git push.")
    A("")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"starting {STUDY}")
    for p in [OUT_JSON, OUT_MD, HERE / (STEM + ".py")]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")

    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)

    con = duckdb.connect()
    con.execute("set threads=2")
    con.execute("set memory_limit='2GB'")

    topo = build_fee_topology()
    log(f"fee topology: bins={topo['n_bins']} cliffs={[c['cent'] for c in topo['cliffs']]} "
        f"levels={topo['taker_fee_levels_c']}c")

    res_map, res_counts, ticker_meta = load_results_map()
    log(f"results map: {res_counts}")
    f3_cov = audit_f3_coverage(con, res_map)
    log(f"F3 coverage: {f3_cov['global']} gate={f3_cov['gate_15_dates_23k_legs']}")
    combos = audit_combos_prot()
    log(f"PROT combos audit: rows={combos.get('rows')} prot_rows={combos.get('prot_rows')} "
        f"dates={combos.get('prot_n_dates')}")

    scalar_info = {"results_scalar_rows": res_counts.get("scalar", 0)}
    try:
        sv = [json.loads(l) for l in open(RESULTS_SV) if l.strip()]
        scalar_info["results_scalar_sv_rows"] = len(sv)
        scalar_info["dnp_confirmed"] = sum(
            1 for r in sv if "dnp" in json.dumps(r).lower() or "did not play" in json.dumps(r).lower())
    except Exception as e:
        scalar_info["err"] = str(e)

    odds_audit = {}
    try:
        oc = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        odds_audit["events_max_commence"] = oc.execute("select max(commence_time) from events").fetchone()[0]
        odds_audit["prop_lines_max_snapshot"] = oc.execute("select max(snapshot_ts) from prop_lines").fetchone()[0]
        odds_audit["prop_lines_rows"] = oc.execute("select count(*) from prop_lines").fetchone()[0]
        oc.close()
    except Exception as e:
        odds_audit["error"] = str(e)

    hist, tmf_n = historical_panel(con)
    hist, pbp_cols = add_hist_pbp_features(con, hist)
    hist_cov = {str(k): int(v) for k, v in hist["sport"].value_counts().items()}
    pbp_cov = {c: float(np.isfinite(hist[c]).mean()) for c in pbp_cols}
    log(f"historical real-vig rows: {hist_cov}; translated_main_fair audited={tmf_n}; "
        f"pbp cols={len(pbp_cols)}")

    tests = []
    out = {
        "study_id": STUDY,
        "fee_topology": topo,
        "coverage": {
            "results_counts": res_counts,
            "scalar_dnp": scalar_info,
            "translated_main_fair_rows_audited": int(tmf_n),
            "translated_main_fair_rows_used": 0,
            "f3_quote_time_log": f3_cov,
        },
        "prot_combo_audit": combos,
        "historical_coverage": hist_cov,
        "historical_pbp_feature_coverage": pbp_cov,
        "historical_bin_audit_1c": hist_bin_audit(hist),
        "data_limits": {
            "odds_hist_max_prop_snapshot": odds_audit.get("prop_lines_max_snapshot"),
            "odds_hist_max_event_commence": odds_audit.get("events_max_commence"),
            "odds_hist_rows": odds_audit.get("prop_lines_rows"),
            "raw_shadow_quotes_db_exists": (ROOT / "research/strategy_lab/shadow_quotes.db").exists(),
            "raw_shadow_quotes_db_opened": False,
            "shadow_sim_used": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        },
    }

    eval_historical(hist, pbp_cols, tests, out)
    log("historical eval done")

    f3 = build_f3_panel(con, res_map)
    f3["line_f"] = pd.to_numeric(f3["line"], errors="coerce")
    f3["player"] = f3["player"].fillna("").astype(str)
    f3["series"] = f3["series"].fillna("").astype(str)
    tickers = f3[f3["side"] == "yes"].drop_duplicates("ticker").copy()
    out["f3_panel"] = {
        "rows": int(len(f3)), "tickers": int(f3["ticker"].nunique()),
        "games": int(f3["gid"].nunique()), "dates": int(f3["date"].nunique()),
        "rows_with_model_p": int(f3["model_p"].notna().sum()),
        "tickers_with_model_p": int(tickers["model_p"].notna().sum()),
        "series_count": int(f3["series"].nunique()),
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "by_series": {str(k): int(v) for k, v in f3["series"].value_counts().items()},
        "by_market_group": {str(k): int(v) for k, v in f3["market_group"].value_counts().items()},
        "by_fee_band": {str(k): int(v) for k, v in f3["fee_band"].value_counts().items()},
        "date_list": sorted(f3["date"].unique().tolist()),
    }
    log(f"F3 panel: rows={out['f3_panel']['rows']} tickers={out['f3_panel']['tickers']} "
        f"dates={out['f3_panel']['dates']} groups={out['f3_panel']['by_market_group']}")

    f3_bin_audit(f3, tests, out)
    log("F3 bin audit done")
    eval_f3(f3, tickers, tests, out)
    f3m_primary = out.pop("_f3m_primary")
    log("F3 eval done")

    run_maker_sim(mfs, tests, out)
    log("maker sim done")

    fe, blind = run_frozen_eval(f3m_primary)
    out["frozen_evaluator"] = fe
    out["blind_recompute"] = blind

    apply_multiplicity(tests)
    out["formal_tests"] = tests
    valid = [t for t in tests if t.get("p_raw") is not None and np.isfinite(float(t["p_raw"]))]
    fams = sorted(set(t.get("family", "") for t in tests))
    out["multiplicity"] = {
        "n_tests": len(tests), "n_tested": len(valid),
        "n_pass_bh": sum(1 for t in valid if t.get("pass_bh")),
        "n_pass_holm": sum(1 for t in valid if t.get("pass_holm")),
        "families": fams,
        "by_family_bh": {
            fam: sum(1 for t in valid if t.get("family") == fam and t.get("pass_bh"))
            for fam in fams
        },
    }

    def model_beats_b1(sp, fold, model):
        b = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|brier"), None)
        l = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|logloss"), None)
        return bool(b and l and b.get("pass_bh") and l.get("pass_bh"))

    hist_b1_pass = {}
    hist_b1_any = False
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname in fd.get("models", {}):
                if mname in ("RECAL_FAIR", "FEE_BIN_RECAL", "PBP_CAND", "FEE_PBP") and \
                        model_beats_b1(sp, fname, mname):
                    hist_b1_pass[f"{sp}|{fname}|{mname}"] = True
                    hist_b1_any = True

    f3_mid_pass = []
    for mname in ["MODEL_P", "WF_MID_RECAL", "WF_FEE_BIN"]:
        b = next((t for t in valid if t.get("id") == f"F3|ALL|{mname}|Kalshi_mid|brier"), None)
        l = next((t for t in valid if t.get("id") == f"F3|ALL|{mname}|Kalshi_mid|logloss"), None)
        if b and l and b.get("pass_bh") and l.get("pass_bh"):
            f3_mid_pass.append(f"ALL|{mname}")
    for sp in ["NBA", "NHL", "NCAAB", "NBA_PROPS", "NHL_PTS", "NCAAB_GAME",
               "NCAAB_SPREAD", "NCAAB_TOTAL", "GAME_LINES", "PROPS"]:
        b = next((t for t in valid if t.get("id") == f"F3|{sp}|MODEL_P|Kalshi_mid|brier"), None)
        l = next((t for t in valid if t.get("id") == f"F3|{sp}|MODEL_P|Kalshi_mid|logloss"), None)
        if b and l and b.get("pass_bh") and l.get("pass_bh"):
            f3_mid_pass.append(f"{sp}|MODEL_P")

    f3_roi_pass = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh") and
                   (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    f3_roi_pass_any = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh")]
    bin_roi_pass = [t for t in valid if t.get("family") == "f3_bin_roi" and t.get("pass_bh")]

    maker = out.get("maker_sim", {})
    maker_bh_arms = sorted(set(
        t.get("id", "").rsplit("|", 1)[0] + "|" + t.get("id", "").rsplit("|", 1)[-1]
        for t in valid if t.get("family") in ("maker_as", "maker_roi", "maker_edge") and t.get("pass_bh")))
    maker_roi_pass_15 = [t for t in valid if t.get("family") in ("maker_roi", "maker_edge")
                         and t.get("pass_bh") and (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    maker_as_pass = [t for t in valid if t.get("family") == "maker_as" and t.get("pass_bh")
                     and (t.get("extra", {}).get("dates", 0) or 0) >= 15]

    strict_f1f2 = False
    maker_claim_allowed = bool(maker.get("maker_claim_allowed"))
    edge = bool(strict_f1f2 and len(f3_roi_pass) > 0)
    deployable_fix = bool(strict_f1f2 and (
        len(f3_mid_pass) > 0 or len(maker_as_pass) > 0 or len(maker_roi_pass_15) > 0))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    gates = {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix, "NO_EDGE": verdict == "NO EDGE",
        "verdict": verdict,
        "hist_kalshi_mid_available_f1f2": False,
        "strict_f1f2_dual_baseline_certifiable": strict_f1f2,
        "hist_b1_beats_any_recal_bh": bool(hist_b1_any),
        "hist_b1_beats_cells": sorted(hist_b1_pass.keys()),
        "f3_score_beats_kalshi_mid_bh": f3_mid_pass,
        "f3_roi_pass_bh_ge15dates": len(f3_roi_pass),
        "f3_roi_pass_bh_any_dates": len(f3_roi_pass_any),
        "f3_bin_roi_pass_bh": len(bin_roi_pass),
        "maker_claim_allowed": maker_claim_allowed,
        "maker_bh_pass_arms": maker_bh_arms,
        "maker_roi_pass_bh_ge15dates": len(maker_roi_pass_15),
        "maker_as_pass_bh_ge15dates": len(maker_as_pass),
        "f3_coverage_gate": bool(f3_cov.get("gate_15_dates_23k_legs")),
        "reasons": [
            ("Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be "
             "certified: local historical 2023-26 real-vig legs carry close fair only; Kalshi "
             "quote_time_log starts 2026-12-03 (same structural gap as prior FBQ studies)."),
            (f"Against B1_market_close alone, historical models passing BH q<=0.05 on both "
             f"Brier and log-loss: {sorted(hist_b1_pass.keys()) if hist_b1_pass else 'none'}."),
            (f"F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): "
             f"{f3_mid_pass if f3_mid_pass else 'none'}; F3 taker ROI pass BH with 15+ ET dates: "
             f"{len(f3_roi_pass)}; any dates: {len(f3_roi_pass_any)}; 1c-bin ROI pass BH: "
             f"{len(bin_roi_pass)}."),
            (f"Maker fill-conditional sim on full quote_time_log panel (dates="
             f"{maker.get('n_dates')}, claim_eligible={maker_claim_allowed}): maker BH pass arms="
             f"{maker_bh_arms if maker_bh_arms else 'none'}; ROI/edge pass BH with 15+ dates="
             f"{len(maker_roi_pass_15)}; AS<0 pass BH with 15+ dates={len(maker_as_pass)}."),
        ],
    }
    out["gates"] = gates
    log(f"gates: {gates['verdict']} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} "
        f"tests={len(tests)} BH={out['multiplicity']['n_pass_bh']}")

    OUT_JSON.write_text(json.dumps(sanitize(out), indent=2))
    OUT_MD.write_text(build_markdown(out))
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

    ver = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                         capture_output=True, text=True, timeout=120)
    log(f"verify_study_evidence rc={ver.returncode}")
    if ver.returncode == 0:
        f3c = f3_cov["global"]
        shd = out.get("maker_sim_shadow_diagnostic", {})
        marker = "## FBQ-685 verified summary"
        text = MASTER.read_text() if MASTER.exists() else ""
        if marker not in text:
            best_hist = None
            for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
                for fname, fd in out["historical"].get(sp, {}).get("folds", {}).items():
                    if not fd.get("available"):
                        continue
                    for mn, m in fd.get("models", {}).items():
                        if isinstance(m, dict) and "delta_brier" in m:
                            key = (m["delta_brier"], m["delta_ll"])
                            if best_hist is None or key < best_hist[1]:
                                best_hist = (f"{sp}|{fname}|{mn}", key, m["p_brier"], m["p_ll"])
            def find_arm(arm_name):
                return next((a for a in maker.get("arms", []) if a["arm"] == arm_name), None)
            a_all = find_arm("MAKER|ALL|LOW1C_02_17|bid1c")
            a_cl18 = find_arm("MAKER|ALL|CLIFF18|bid1c")
            a_hi = find_arm("MAKER|ALL|HIGH1C_83_99|bid1c")
            t_cl = next((r for r in out.get("f3_bin_audit_1c", []) if r["cent"] == 18), None)
            t_17 = next((r for r in out.get("f3_bin_audit_1c", []) if r["cent"] == 17), None)
            summary = [
                marker,
                (f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); "
                 f"exact Kalshi ceil-fee topology mapped across 1c bins 0.01..0.99 "
                 f"(taker fee levels={topo['taker_fee_levels_c']}c; cliffs at 17->18c 1c->2c and "
                 f"82->83c 2c->1c; 18c drag={_fmt(topo['cliff_bps']['at_18c'], 1)} bps vs 17c "
                 f"{_fmt(topo['cliff_bps']['at_17c'], 1)} bps; 83c drag="
                 f"{_fmt(topo['cliff_bps']['at_83c'], 1)} bps vs 82c "
                 f"{_fmt(topo['cliff_bps']['at_82c'], 1)} bps) and F3 realized calibration bias / "
                 f"net edge audited by sport, series, and game-lines vs props."),
                (f"2. **Coverage/guardrails:** F3 real Kalshi settled={f3c['legs']:,} legs / "
                 f"{f3c['tickers']:,} tickers / {f3c['games']:,} games across {f3c['dates']} ET dates "
                 f"(gate15/23k={gates['f3_coverage_gate']}); T-60 panel={out['f3_panel']['rows']:,} "
                 f"side rows; translated_main_fair audited={tmf_n:,} used=0; ET slate_date joins, "
                 f"spread<=0.05, exact ceil fees, DNP/scalar excluded; PROT absent from F3 quote "
                 f"panel (only local combos {combos.get('prot_rows', 0):,} rows), no RFQ smearing."),
                (f"3. **Historical F1/F2 vs B1_market_close:** best OOS cell="
                 + (f"{best_hist[0]} dBrier={best_hist[1][0]:+.5f}, dLL={best_hist[1][1]:+.5f}, "
                    f"pBrier={best_hist[2]:.4f}, pLL={best_hist[3]:.4f}" if best_hist else "NA")
                 + f"; strict dual-baseline F1/F2 pass=False (historical Kalshi mid absent); "
                   f"formal tests={len(tests)}, BH<=0.05={out['multiplicity']['n_pass_bh']}, "
                   f"Holm<=0.05={out['multiplicity']['n_pass_holm']}."),
                (f"4. **F3 1c-bin pockets & maker sim:** 17c hit-mid={_fmt(t_17.get('mid_bias') if t_17 else None, 5, plus=True)} "
                 f"hit-ask-fee={_fmt(t_17.get('net_edge_taker') if t_17 else None, 5, plus=True)} ROI="
                 f"{_fmt(t_17.get('roi_taker') if t_17 else None, 4, pct=True)}; 18c hit-mid="
                 f"{_fmt(t_cl.get('mid_bias') if t_cl else None, 5, plus=True)} hit-ask-fee="
                 f"{_fmt(t_cl.get('net_edge_taker') if t_cl else None, 5, plus=True)} ROI="
                 f"{_fmt(t_cl.get('roi_taker') if t_cl else None, 4, pct=True)}; F3 taker ROI pass BH "
                 f"(15+ dates)={len(f3_roi_pass)}, 1c-bin ROI pass BH={len(bin_roi_pass)}; maker workset "
                 f"entries={maker.get('entry_rows', 0):,} dates={maker.get('n_dates')} "
                 f"claim_allowed={maker_claim_allowed}, shadow_sim dates={shd.get('n_dates')} (<15 "
                 f"diagnostic); maker ALL LOW1C bid1c Delta_AS="
                 f"{_fmt(a_all.get('adverse_vs_all') if a_all else None, 5, plus=True)} ROI="
                 f"{_fmt(a_all.get('roi_fill_ceil') if a_all else None, 4, pct=True)}, "
                 f"CLIFF18 bid1c Delta_AS="
                 f"{_fmt(a_cl18.get('adverse_vs_all') if a_cl18 else None, 5, plus=True)} ROI="
                 f"{_fmt(a_cl18.get('roi_fill_ceil') if a_cl18 else None, 4, pct=True)}, "
                 f"HIGH1C bid1c Delta_AS="
                 f"{_fmt(a_hi.get('adverse_vs_all') if a_hi else None, 5, plus=True)} ROI="
                 f"{_fmt(a_hi.get('roi_fill_ceil') if a_hi else None, 4, pct=True)}."),
                (f"5. **Verification/artifacts:** frozen_evaluator ran={fe.get('ran')} n={fe.get('n')}; "
                 f"blind_recompute={((blind or {}).get('result'))} (reproduction check only); "
                 f"`research/freebuff_runs/{STEM}.py/.json/.md`; intermediate pred dumps deleted; "
                 f"read-only odds_hist.db ?mode=ro audit only; zero SQLite writes/live wiring/bets/"
                 f"APIs/secrets/git push."),
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(summary) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS already contains FBQ-685 summary; skipped append")
    else:
        log("verify_study_evidence FAILED; MASTER_FINDINGS append skipped")
        log((ver.stdout or "")[-600:])
    log("done")


if __name__ == "__main__":
    main()
