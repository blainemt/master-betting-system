#!/usr/bin/env python3
"""
AP-2026-12-23-1215 Execution & Window Audit (Strategy Lab)
==========================================================
Track 1: Early Opening-Line (>12h / >6h / 4-6h / 2-6h Pre-Tip) Forward-CLV & Hold-vs-Close Exit
  1A. Real Dec 2026 Kalshi NBA props (>=12h, >=6h, 2-6h vs <1h) via forward_logger/ladder.jsonl + graded_ladder.jsonl
  1B. Real Dec 2026 Kalshi multi-sport (4-6h, 2-6h vs <1h) via shadow_quotes.db?mode=ro + results.jsonl
      - Forward CLV (close_mid - open_ask, close_bid - open_ask) by sport, market type, ask band (35-70c, 70-85c, 85-95c)
      - Hold-to-Settlement vs Close-Exit at Tip vs Wait <1h (exact cent-ceil taker & maker bid+1c ROI)
      - Causal early-open signals: Kalshi OBI & sharp-book open divergence (strictly t_signal <= t_open)
  1C. Multi-season walk-forward OOS opening-vs-closing book lines via data/odds_hist.db?mode=ro (2023-24..2026-27)

Track 2: Live In-Game Discrete State-Transition Cliffs
  2A. NBA Q2 3rd-foul starter truncation (1,237 full PBP games in summary_slim + 79k player-games in player_features.pkl)
  2B. NBA Q3 >=15pt blowout starter pull cliff (1,237 PBP games + Dec 9-13 real live Kalshi KXNBATOTAL asks)
  2C. NHL <4m 1-2 goal lead 6v5 ENG surge (Dec 9-23 live_game capture + fs_nhl_dataset 2023-27 + Dec 9-13 real live Kalshi KXNHLTOTAL/KXNHLSPREAD asks)

Hard limits obeyed strictly:
- Read-only SQLite ONLY on data/odds_hist.db?mode=ro and shadow_quotes.db?mode=ro.
- Never touches master.db, pm.db, snapshots.db, live daemons, Kalshi orders/RFQs, or secrets.
- B=2000 fixed-seed game- & date-clustered 95% bootstrap CIs + BH & Holm multiplicity correction.
"""

import os
import re
import glob
import json
import math
import sqlite3
import datetime
from collections import defaultdict

import numpy as np
import pandas as pd

REPO = "/workspace/master-betting"
OUT_DIR = f"{REPO}/research/strategy_lab"
OUT_JSON = f"{OUT_DIR}/ap1215_early_clv_live_cliffs.json"
OUT_MD = f"{OUT_DIR}/ap1215_early_clv_live_cliffs.md"

SEED = 20261223
B_BOOT = 2000


def kalshi_taker_fee(p: float) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def kalshi_maker_fee(p: float) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_price(bid: float, ask: float) -> float:
    if ask - bid >= 0.02 - 1e-9:
        return round(min(bid + 0.01, ask - 0.01), 4)
    return round(bid, 4)


def american_to_prob(odds: float) -> float:
    if odds is None or np.isnan(odds) or odds == 0:
        return np.nan
    if odds > 0:
        return 100.0 / (odds + 100.0)
    return (-odds) / (-odds + 100.0)


def devig_pair(o_odds: float, u_odds: float):
    po = american_to_prob(o_odds)
    pu = american_to_prob(u_odds)
    if np.isnan(po) or np.isnan(pu) or (po + pu) <= 0:
        return np.nan, np.nan
    s = po + pu
    return po / s, pu / s


def ask_band(a: float) -> str:
    if 0.35 <= a < 0.70:
        return "35-70c"
    if 0.70 <= a < 0.85:
        return "70-85c"
    if 0.85 <= a <= 0.95:
        return "85-95c"
    return "other"


def clustered_boot_ci(values, clusters, b_boot=B_BOOT, seed=SEED):
    """Return (mean, lo95, hi95, p_two_sided, n_clusters) via cluster bootstrap."""
    vals = np.asarray(values, dtype=float)
    cl = np.asarray(clusters)
    mask = ~np.isnan(vals)
    vals = vals[mask]
    cl = cl[mask]
    n = len(vals)
    if n == 0:
        return (None, None, None, 1.0, 0)
    mu = float(np.mean(vals))
    uniq, inv = np.unique(cl, return_inverse=True)
    k = len(uniq)
    if k < 2:
        return (mu, None, None, 1.0, int(k))
    # Pre-aggregate sum and count per cluster for fast exact cluster resampling
    c_sum = np.bincount(inv, weights=vals, minlength=k)
    c_cnt = np.bincount(inv, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(b_boot, k))
    b_sums = c_sum[idx].sum(axis=1)
    b_cnts = c_cnt[idx].sum(axis=1)
    b_means = b_sums / np.maximum(b_cnts, 1.0)
    lo, hi = float(np.percentile(b_means, 2.5)), float(np.percentile(b_means, 97.5))
    # Two-sided bootstrap p-value against 0
    p_le0 = float(np.mean(b_means <= 0.0))
    p_ge0 = float(np.mean(b_means >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le0, p_ge0))
    return (mu, lo, hi, p_two, int(k))


def bh_adjust(pvals):
    m = len(pvals)
    if m == 0:
        return []
    order = np.argsort(pvals)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = pvals[idx] * m / (rank + 1)
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q.tolist()


def holm_adjust(pvals):
    m = len(pvals)
    if m == 0:
        return []
    order = np.argsort(pvals)
    q = np.empty(m, dtype=float)
    prev = 0.0
    for rank in range(m):
        idx = order[rank]
        val = pvals[idx] * (m - rank)
        prev = max(prev, val)
        q[idx] = min(1.0, prev)
    return q.tolist()


def make_cell(cell_id, track, label, vals, games, dates, extra=None, seed_offset=0):
    vals = np.asarray(vals, dtype=float)
    mask = ~np.isnan(vals)
    vals = vals[mask]
    games_m = np.asarray(games)[mask]
    dates_m = np.asarray(dates)[mask]
    n = int(len(vals))
    d_uniq = sorted(set(str(d) for d in dates_m if d is not None and str(d) != ""))
    n_days = len(d_uniq)
    d_min = d_uniq[0] if d_uniq else None
    d_max = d_uniq[-1] if d_uniq else None
    g_mu, g_lo, g_hi, g_p, n_g = clustered_boot_ci(vals, games_m, B_BOOT, SEED + seed_offset)
    d_mu, d_lo, d_hi, d_p, n_d = clustered_boot_ci(vals, dates_m, B_BOOT, SEED + 10000 + seed_offset)
    # Conservative p-value = max(game_p, date_p) when both >=2 clusters, else game_p
    p_cons = max(g_p, d_p) if (n_g >= 2 and n_d >= 2) else g_p
    rec = {
        "cell_id": cell_id,
        "track": track,
        "label": label,
        "n": n,
        "n_games": int(n_g),
        "n_days": int(n_days),
        "date_min": d_min,
        "date_max": d_max,
        "too_short": bool(n_days < 14),
        "mean": round(g_mu, 6) if g_mu is not None else None,
        "game_ci95": [round(g_lo, 6), round(g_hi, 6)] if g_lo is not None else None,
        "date_ci95": [round(d_lo, 6), round(d_hi, 6)] if d_lo is not None else None,
        "p_game": round(g_p, 6),
        "p_date": round(d_p, 6),
        "p_cons": round(p_cons, 6),
    }
    if extra:
        rec.update(extra)
    return rec


def load_results_map():
    res = {}
    scalar_cnt = 0
    path = f"{REPO}/research/forward_tracker/results.jsonl"
    if os.path.exists(path):
        with open(path) as fh:
            for line in fh:
                if not line.strip():
                    continue
                o = json.loads(line)
                tk = o.get("ticker")
                r = str(o.get("result", "")).lower()
                if r == "scalar":
                    scalar_cnt += 1
                    continue
                if tk and r in ("yes", "no"):
                    res[tk] = 1 if r == "yes" else 0
    return res, scalar_cnt


# ==============================================================================
# TRACK 1A: Real Dec 2026 Kalshi NBA Props >=12h / >=6h / 2-6h vs <1h
# ==============================================================================
def run_track1a(results_map, formal_cells):
    print("[Track 1A] Loading nba_specialist forward_logger ladder.jsonl + graded_ladder.jsonl...")
    # Load graded_ladder for settlement & causal cal_p
    graded = {}
    for f in sorted(glob.glob(f"{REPO}/research/nba_specialist/forward_logger/logs/*/graded_ladder.jsonl")):
        with open(f) as fh:
            for line in fh:
                if not line.strip():
                    continue
                o = json.loads(line)
                tk = o.get("ticker")
                side = str(o.get("side", "")).lower()
                kr = str(o.get("kalshi_result", "")).lower()
                if kr not in ("yes", "no"):
                    continue  # exclude scalar / DNP / unsettled
                if tk and side in ("yes", "no"):
                    graded[(tk, side)] = {
                        "kalshi_hit": 1 if ((side == "yes" and kr == "yes") or (side == "no" and kr == "no")) else 0,
                        "kalshi_result": kr,
                        "cal_p": o.get("cal_p"),
                        "pred_generated": o.get("pred_generated"),
                        "close_ask_gl": o.get("ask"),
                        "close_bid_gl": o.get("bid"),
                        "date": o.get("date"),
                        "event_id": o.get("event_id"),
                    }

    # Load all snapshots from ladder.jsonl (Dec 16-22 settled dates)
    snaps_by_tk_side = defaultdict(list)
    spread_by_bucket = defaultdict(list)
    for f in sorted(glob.glob(f"{REPO}/research/nba_specialist/forward_logger/logs/*/ladder.jsonl")):
        d = os.path.basename(os.path.dirname(f))
        if d > "2026-12-22":
            continue
        with open(f) as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                m = o.get("minutes_to_tip")
                if m is None or m < 0:
                    continue
                tk = o.get("ticker")
                side = str(o.get("side", "")).lower()
                ask = o.get("ask")
                bid = o.get("bid")
                if not tk or side not in ("yes", "no") or ask is None or bid is None:
                    continue
                ask = float(ask)
                bid = float(bid)
                if ask <= 0 or ask >= 1 or bid < 0 or bid >= 1 or ask < bid:
                    continue
                sp = ask - bid
                lead_h = float(m) / 60.0
                if lead_h >= 12.0:
                    spread_by_bucket["gt12h"].append(sp)
                elif lead_h >= 6.0:
                    spread_by_bucket["6_12h"].append(sp)
                elif lead_h >= 2.0:
                    spread_by_bucket["2_6h"].append(sp)
                elif lead_h < 1.0:
                    spread_by_bucket["lt1h"].append(sp)

                if (tk, side) in graded:
                    snaps_by_tk_side[(tk, side)].append((lead_h, ask, bid, o.get("captured_at_pt"), o.get("date"), o.get("event_id"), o.get("series")))

    summary = {
        "spread_by_bucket": {
            k: {
                "n": len(v),
                "mean_spread": round(float(np.mean(v)), 5) if v else None,
                "median_spread": round(float(np.median(v)), 5) if v else None,
                "pct_le_5c": round(float(np.mean(np.array(v) <= 0.0501)), 4) if v else None,
            }
            for k, v in spread_by_bucket.items()
        },
        "windows": {},
    }

    for wname, lo_h, hi_h in [("gt12h", 12.0, 999.0), ("gt6h", 6.0, 999.0), ("2_6h", 2.0, 6.0)]:
        rows = []
        for (tk, side), slist in snaps_by_tk_side.items():
            # Earliest snapshot in window, latest snapshot in <1h
            early_cands = [s for s in slist if lo_h <= s[0] < hi_h]
            close_cands = [s for s in slist if 0.0 <= s[0] < 1.0]
            if not early_cands or not close_cands:
                continue
            early = max(early_cands, key=lambda x: x[0])  # earliest (largest lead_h)
            close = min(close_cands, key=lambda x: x[0])  # closest to tip
            g = graded[(tk, side)]
            o_ask, o_bid = early[1], early[2]
            c_ask, c_bid = close[1], close[2]
            if (o_ask - o_bid) > 0.0601:
                continue  # liquidity filter
            if not (0.35 <= o_ask <= 0.95):
                continue
            c_mid = 0.5 * (c_ask + c_bid)
            hit = g["kalshi_hit"]
            # Taker hold ROI on stake (o_ask + fee)
            f_open = kalshi_taker_fee(o_ask)
            f_close_bid = kalshi_taker_fee(c_bid)
            f_close_ask = kalshi_taker_fee(c_ask)
            hold_taker_pnl = (hit - o_ask - f_open) / (o_ask + f_open)
            # Close-exit at tip (buy at o_ask, sell at c_bid, pay taker fees both ways)
            exit_taker_pnl = (c_bid - o_ask - f_open - f_close_bid) / (o_ask + f_open)
            # Wait <1h taker ROI
            wait_taker_pnl = (hit - c_ask - f_close_ask) / (c_ask + f_close_ask)
            # Maker hold (bid+1c)
            mp_open = maker_price(o_bid, o_ask)
            mf_open = kalshi_maker_fee(mp_open)
            hold_maker_pnl = (hit - mp_open - mf_open) / (mp_open + mf_open) if mp_open > 0 else np.nan
            # Maker entry -> taker close exit
            exit_m2t_pnl = (c_bid - mp_open - mf_open - f_close_bid) / (mp_open + mf_open) if mp_open > 0 else np.nan
            # Wait <1h maker
            mp_close = maker_price(c_bid, c_ask)
            mf_close = kalshi_maker_fee(mp_close)
            wait_maker_pnl = (hit - mp_close - mf_close) / (mp_close + mf_close) if mp_close > 0 else np.nan

            # Causal cal_p check: pred_generated <= captured_at_pt
            cal_p = g.get("cal_p")
            causal_ok = False
            if cal_p is not None and g.get("pred_generated") and early[3]:
                if str(g["pred_generated"]) <= str(early[3]):
                    causal_ok = True

            rows.append({
                "ticker": tk, "side": side, "date": early[4], "gid": str(early[5]),
                "band": ask_band(o_ask), "lead_h": early[0],
                "o_ask": o_ask, "o_bid": o_bid, "o_spread": o_ask - o_bid,
                "c_ask": c_ask, "c_bid": c_bid, "c_mid": c_mid, "c_spread": c_ask - c_bid,
                "clv_mid": c_mid - o_ask, "clv_bid": c_bid - o_ask,
                "hit": hit,
                "hold_taker_roi": hold_taker_pnl,
                "exit_taker_roi": exit_taker_pnl,
                "wait_taker_roi": wait_taker_pnl,
                "hold_maker_roi": hold_maker_pnl,
                "exit_m2t_roi": exit_m2t_pnl,
                "wait_maker_roi": wait_maker_pnl,
                "cal_p": cal_p if causal_ok else np.nan,
            })

        df = pd.DataFrame(rows)
        if len(df) == 0:
            summary["windows"][wname] = {"n": 0}
            continue
        wsum = {
            "n": int(len(df)),
            "n_games": int(df["gid"].nunique()),
            "n_days": int(df["date"].nunique()),
            "date_min": str(df["date"].min()),
            "date_max": str(df["date"].max()),
            "mean_lead_h": round(float(df["lead_h"].mean()), 2),
            "mean_o_ask": round(float(df["o_ask"].mean()), 4),
            "mean_o_spread": round(float(df["o_spread"].mean()), 4),
            "mean_c_spread": round(float(df["c_spread"].mean()), 4),
            "mean_hit": round(float(df["hit"].mean()), 4),
            "clv_mid": round(float(df["clv_mid"].mean()), 5),
            "clv_bid": round(float(df["clv_bid"].mean()), 5),
            "hold_taker_roi": round(float(df["hold_taker_roi"].mean()), 5),
            "exit_taker_roi": round(float(df["exit_taker_roi"].mean()), 5),
            "wait_taker_roi": round(float(df["wait_taker_roi"].mean()), 5),
            "hold_maker_roi": round(float(df["hold_maker_roi"].mean()), 5),
            "exit_m2t_roi": round(float(df["exit_m2t_roi"].mean()), 5),
            "wait_maker_roi": round(float(df["wait_maker_roi"].mean()), 5),
            "by_band": {},
        }
        for b in ["35-70c", "70-85c", "85-95c"]:
            sub = df[df["band"] == b]
            if len(sub) > 0:
                wsum["by_band"][b] = {
                    "n": int(len(sub)),
                    "clv_mid": round(float(sub["clv_mid"].mean()), 5),
                    "clv_bid": round(float(sub["clv_bid"].mean()), 5),
                    "hold_taker_roi": round(float(sub["hold_taker_roi"].mean()), 5),
                    "exit_taker_roi": round(float(sub["exit_taker_roi"].mean()), 5),
                    "wait_taker_roi": round(float(sub["wait_taker_roi"].mean()), 5),
                    "hold_maker_roi": round(float(sub["hold_maker_roi"].mean()), 5),
                }
        summary["windows"][wname] = wsum

        # Add formal cells for gt6h and 2_6h
        if wname in ("gt6h", "2_6h") and len(df) >= 20:
            for mkey, mlabel in [
                ("clv_mid", f"T1A NBA ladder {wname}: CLV(close_mid - open_ask)"),
                ("clv_bid", f"T1A NBA ladder {wname}: CLV(close_bid - open_ask)"),
                ("hold_taker_roi", f"T1A NBA ladder {wname}: Hold-to-Settlement Taker ROI"),
                ("exit_taker_roi", f"T1A NBA ladder {wname}: Close-Exit Taker ROI"),
                ("hold_maker_roi", f"T1A NBA ladder {wname}: Hold-to-Settlement Maker(bid+1c) ROI"),
            ]:
                formal_cells.append(
                    make_cell(
                        f"T1A_{wname}_{mkey}",
                        "Track1A_NBA_Ladder",
                        mlabel,
                        df[mkey].values,
                        df["gid"].values,
                        df["date"].values,
                        extra={"mean_o_ask": wsum["mean_o_ask"], "mean_hit": wsum["mean_hit"]},
                        seed_offset=len(formal_cells) + 1,
                    )
                )
    return summary


# ==============================================================================
# TRACK 1B: Real Dec 2026 Kalshi Multi-Sport (shadow_quotes.db?mode=ro)
# ==============================================================================
def run_track1b(results_map, formal_cells):
    print("[Track 1B] Querying shadow_quotes.db?mode=ro (multi-sport 4-6h & 2-6h vs <1h)...")
    sq_path = f"{REPO}/research/line_movement/shadow_logger/shadow_quotes.db"
    con = sqlite3.connect(f"file:{sq_path}?mode=ro", uri=True)
    cur = con.cursor()

    # Exact lead-time coverage audit
    lead_audit = {}
    for h in [12, 6, 5, 4, 2]:
        r = cur.execute(
            "SELECT COUNT(*), COUNT(DISTINCT k.tid), COUNT(DISTINCT m.night) "
            "FROM kalshi_quotes k JOIN meta_ticker m ON k.tid=m.tid "
            "WHERE m.tip_ts IS NOT NULL AND (m.tip_ts - k.ts) >= ?",
            (h * 3600,),
        ).fetchone()
        lead_audit[f"ge_{h}h"] = {"rows": int(r[0]), "tickers": int(r[1]), "nights": int(r[2])}

    # Spread width by lead bucket & sport/kind
    sp_q = """
    SELECT
      m.sport, m.kind,
      CASE
        WHEN (m.tip_ts - k.ts) >= 14400 THEN '4_6h'
        WHEN (m.tip_ts - k.ts) >= 7200  THEN '2_4h'
        WHEN (m.tip_ts - k.ts) >= 3600  THEN '1_2h'
        WHEN (m.tip_ts - k.ts) >= 0     THEN '0_1h'
        ELSE 'other'
      END AS bucket,
      COUNT(*) AS n,
      AVG(k.yes_ask - k.yes_bid) AS mean_spread,
      AVG(CASE WHEN (k.yes_ask - k.yes_bid) <= 0.0501 THEN 1.0 ELSE 0.0 END) AS pct_le_5c
    FROM kalshi_quotes k JOIN meta_ticker m ON k.tid=m.tid
    WHERE m.tip_ts IS NOT NULL AND (m.tip_ts - k.ts) >= 0
      AND k.yes_ask > 0 AND k.yes_ask < 1 AND k.yes_bid >= 0 AND k.yes_ask >= k.yes_bid
    GROUP BY m.sport, m.kind, bucket
    """
    spread_table = [
        {"sport": r[0], "kind": r[1], "bucket": r[2], "n": int(r[3]),
         "mean_spread": round(float(r[4]), 5), "pct_le_5c": round(float(r[5]), 4)}
        for r in cur.execute(sp_q).fetchall()
    ]

    # Pull settled tickers metadata
    meta = {}
    for tid, ticker, series, sport, kind, ev, tip_ts, night in cur.execute(
        "SELECT tid, ticker, series, sport, kind, event_ticker, tip_ts, night FROM meta_ticker WHERE tip_ts IS NOT NULL"
    ).fetchall():
        if ticker in results_map:
            meta[tid] = {
                "ticker": ticker, "series": series, "sport": sport, "kind": kind,
                "event_ticker": ev, "tip_ts": tip_ts, "night": night, "yes_hit": results_map[ticker],
            }

    settled_tids = list(meta.keys())
    print(f"  Settled tickers in shadow_quotes.db: {len(settled_tids)}")

    # For each settled tid, get:
    # - earliest quote in 4-6h (lead >= 14400)
    # - earliest quote in 2-6h (lead >= 7200)
    # - latest quote in 0-1h (0 <= lead < 3600)
    # Fetch in chunks via SQLite window/min-max or single scan filtered by settled_tids
    # Faster: create temp-free chunked query using IN (...) for earliest in [2h,6h], earliest in [4h,6h], latest in [0,1h]
    open_2_6 = {}
    open_4_6 = {}
    close_0_1 = {}

    CHUNK = 500
    for i in range(0, len(settled_tids), CHUNK):
        sub = settled_tids[i : i + CHUNK]
        ph = ",".join("?" * len(sub))
        # Earliest 2-6h (minimum ts with tip_ts - ts >= 7200)
        q_e2 = f"""
        SELECT k.tid, k.ts, k.yes_bid, k.yes_ask, k.no_bid, k.no_ask, k.yes_bid_size, k.yes_ask_size
        FROM kalshi_quotes k
        JOIN (
          SELECT k2.tid, MIN(k2.ts) AS min_ts
          FROM kalshi_quotes k2 JOIN meta_ticker m2 ON k2.tid=m2.tid
          WHERE k2.tid IN ({ph}) AND (m2.tip_ts - k2.ts) >= 7200
            AND k2.yes_ask > 0 AND k2.yes_ask < 1 AND k2.yes_bid >= 0 AND k2.yes_ask >= k2.yes_bid
          GROUP BY k2.tid
        ) t ON k.tid = t.tid AND k.ts = t.min_ts
        """
        for r in cur.execute(q_e2, sub).fetchall():
            open_2_6[r[0]] = r[1:]

        q_e4 = f"""
        SELECT k.tid, k.ts, k.yes_bid, k.yes_ask, k.no_bid, k.no_ask, k.yes_bid_size, k.yes_ask_size
        FROM kalshi_quotes k
        JOIN (
          SELECT k2.tid, MIN(k2.ts) AS min_ts
          FROM kalshi_quotes k2 JOIN meta_ticker m2 ON k2.tid=m2.tid
          WHERE k2.tid IN ({ph}) AND (m2.tip_ts - k2.ts) >= 14400
            AND k2.yes_ask > 0 AND k2.yes_ask < 1 AND k2.yes_bid >= 0 AND k2.yes_ask >= k2.yes_bid
          GROUP BY k2.tid
        ) t ON k.tid = t.tid AND k.ts = t.min_ts
        """
        for r in cur.execute(q_e4, sub).fetchall():
            open_4_6[r[0]] = r[1:]

        q_c = f"""
        SELECT k.tid, k.ts, k.yes_bid, k.yes_ask, k.no_bid, k.no_ask, k.yes_bid_size, k.yes_ask_size
        FROM kalshi_quotes k
        JOIN (
          SELECT k2.tid, MAX(k2.ts) AS max_ts
          FROM kalshi_quotes k2 JOIN meta_ticker m2 ON k2.tid=m2.tid
          WHERE k2.tid IN ({ph}) AND (m2.tip_ts - k2.ts) >= 0 AND (m2.tip_ts - k2.ts) < 3600
            AND k2.yes_ask > 0 AND k2.yes_ask < 1 AND k2.yes_bid >= 0 AND k2.yes_ask >= k2.yes_bid
          GROUP BY k2.tid
        ) t ON k.tid = t.tid AND k.ts = t.max_ts
        """
        for r in cur.execute(q_c, sub).fetchall():
            close_0_1[r[0]] = r[1:]

    con.close()

    def build_panel(open_dict):
        rows = []
        for tid, oq in open_dict.items():
            if tid not in close_0_1:
                continue
            cq = close_0_1[tid]
            m = meta[tid]
            ots, o_yb, o_ya, o_nb, o_na, o_ybs, o_yas = oq
            cts, c_yb, c_ya, c_nb, c_na, _, _ = cq
            if o_nb is None:
                o_nb = round(1.0 - o_ya, 4)
            if o_na is None:
                o_na = round(1.0 - o_yb, 4)
            if c_nb is None:
                c_nb = round(1.0 - c_ya, 4)
            if c_na is None:
                c_na = round(1.0 - c_yb, 4)
            lead_h = (m["tip_ts"] - ots) / 3600.0
            obi = np.nan
            if o_ybs is not None and o_yas is not None and (o_ybs + o_yas) > 0:
                obi = (o_ybs - o_yas) / (o_ybs + o_yas)

            for side, o_ask, o_bid, c_ask, c_bid, hit in [
                ("yes", o_ya, o_yb, c_ya, c_yb, m["yes_hit"]),
                ("no", o_na, o_nb, c_na, c_nb, 1 - m["yes_hit"]),
            ]:
                if o_ask is None or o_bid is None or c_ask is None or c_bid is None:
                    continue
                if not (0.35 <= o_ask <= 0.95) or o_bid < 0 or o_ask < o_bid:
                    continue
                o_sp = o_ask - o_bid
                if o_sp > 0.0601:
                    continue  # liquid ask filter
                c_mid = 0.5 * (c_ask + c_bid)
                f_o = kalshi_taker_fee(o_ask)
                f_cb = kalshi_taker_fee(c_bid)
                f_ca = kalshi_taker_fee(c_ask)
                hold_t = (hit - o_ask - f_o) / (o_ask + f_o)
                exit_t = (c_bid - o_ask - f_o - f_cb) / (o_ask + f_o)
                wait_t = (hit - c_ask - f_ca) / (c_ask + f_ca) if c_ask > 0 else np.nan
                mp_o = maker_price(o_bid, o_ask)
                mf_o = kalshi_maker_fee(mp_o)
                hold_m = (hit - mp_o - mf_o) / (mp_o + mf_o) if mp_o > 0 else np.nan
                exit_m2t = (c_bid - mp_o - mf_o - f_cb) / (mp_o + mf_o) if mp_o > 0 else np.nan
                mp_c = maker_price(c_bid, c_ask)
                mf_c = kalshi_maker_fee(mp_c)
                wait_m = (hit - mp_c - mf_c) / (mp_c + mf_c) if mp_c > 0 else np.nan

                # Side-signed OBI: positive means orderbook favors THIS side
                side_obi = obi if side == "yes" else (-obi if not np.isnan(obi) else np.nan)
                rows.append({
                    "tid": tid, "ticker": m["ticker"], "sport": m["sport"], "kind": m["kind"],
                    "gid": m["event_ticker"], "date": m["night"], "side": side,
                    "band": ask_band(o_ask), "lead_h": lead_h,
                    "o_ask": o_ask, "o_bid": o_bid, "o_spread": o_sp,
                    "c_ask": c_ask, "c_bid": c_bid, "c_mid": c_mid, "c_spread": c_ask - c_bid,
                    "clv_mid": c_mid - o_ask, "clv_bid": c_bid - o_ask,
                    "hit": hit, "obi": obi, "side_obi": side_obi,
                    "hold_taker_roi": hold_t, "exit_taker_roi": exit_t, "wait_taker_roi": wait_t,
                    "hold_maker_roi": hold_m, "exit_m2t_roi": exit_m2t, "wait_maker_roi": wait_m,
                })
        return pd.DataFrame(rows)

    df_2_6 = build_panel(open_2_6)
    df_4_6 = build_panel(open_4_6)

    def summarize_panel(df, tag, add_cells=True):
        if len(df) == 0:
            return {"n": 0}
        out = {
            "n": int(len(df)),
            "n_tickers": int(df["tid"].nunique()),
            "n_games": int(df["gid"].nunique()),
            "n_days": int(df["date"].nunique()),
            "date_min": str(df["date"].min()),
            "date_max": str(df["date"].max()),
            "mean_lead_h": round(float(df["lead_h"].mean()), 2),
            "mean_o_ask": round(float(df["o_ask"].mean()), 4),
            "mean_o_spread": round(float(df["o_spread"].mean()), 4),
            "mean_c_spread": round(float(df["c_spread"].mean()), 4),
            "mean_hit": round(float(df["hit"].mean()), 4),
            "clv_mid": round(float(df["clv_mid"].mean()), 5),
            "clv_bid": round(float(df["clv_bid"].mean()), 5),
            "hold_taker_roi": round(float(df["hold_taker_roi"].mean()), 5),
            "exit_taker_roi": round(float(df["exit_taker_roi"].mean()), 5),
            "wait_taker_roi": round(float(df["wait_taker_roi"].mean()), 5),
            "hold_maker_roi": round(float(df["hold_maker_roi"].mean()), 5),
            "exit_m2t_roi": round(float(df["exit_m2t_roi"].mean()), 5),
            "wait_maker_roi": round(float(df["wait_maker_roi"].mean()), 5),
            "by_sport_kind": {},
            "by_band": {},
            "causal_obi_signal": {},
        }
        for (sp, kd), g in df.groupby(["sport", "kind"]):
            out["by_sport_kind"][f"{sp}_{kd}"] = {
                "n": int(len(g)), "n_games": int(g["gid"].nunique()),
                "mean_o_spread": round(float(g["o_spread"].mean()), 4),
                "mean_c_spread": round(float(g["c_spread"].mean()), 4),
                "clv_mid": round(float(g["clv_mid"].mean()), 5),
                "clv_bid": round(float(g["clv_bid"].mean()), 5),
                "hold_taker_roi": round(float(g["hold_taker_roi"].mean()), 5),
                "exit_taker_roi": round(float(g["exit_taker_roi"].mean()), 5),
                "wait_taker_roi": round(float(g["wait_taker_roi"].mean()), 5),
                "hold_maker_roi": round(float(g["hold_maker_roi"].mean()), 5),
            }
        for b in ["35-70c", "70-85c", "85-95c"]:
            g = df[df["band"] == b]
            if len(g) > 0:
                out["by_band"][b] = {
                    "n": int(len(g)), "n_games": int(g["gid"].nunique()),
                    "clv_mid": round(float(g["clv_mid"].mean()), 5),
                    "clv_bid": round(float(g["clv_bid"].mean()), 5),
                    "hold_taker_roi": round(float(g["hold_taker_roi"].mean()), 5),
                    "exit_taker_roi": round(float(g["exit_taker_roi"].mean()), 5),
                    "wait_taker_roi": round(float(g["wait_taker_roi"].mean()), 5),
                    "hold_maker_roi": round(float(g["hold_maker_roi"].mean()), 5),
                }

        # Causal early-open OBI signals:
        # (1) Follow side_obi >= +0.50 (pressure favors side)
        # (2) Fade side_obi >= +0.50 (buy opposite side when retail bid wall >= +0.50, motivated by Exp 312)
        for sname, sub in [
            ("follow_obi_ge_0.50", df[df["side_obi"] >= 0.50]),
            ("fade_obi_le_neg0.50", df[df["side_obi"] <= -0.50]),
            ("nba_prop_fade_yes_wall", df[(df["sport"] == "nba") & (df["kind"] == "prop") & (df["side"] == "no") & (df["obi"] >= 0.50)]),
            ("ncaab_follow_obi_ge_0.50", df[(df["sport"] == "ncaab") & (df["side_obi"] >= 0.50)]),
        ]:
            if len(sub) >= 20:
                out["causal_obi_signal"][sname] = {
                    "n": int(len(sub)), "n_games": int(sub["gid"].nunique()), "n_days": int(sub["date"].nunique()),
                    "clv_mid": round(float(sub["clv_mid"].mean()), 5),
                    "clv_bid": round(float(sub["clv_bid"].mean()), 5),
                    "hold_taker_roi": round(float(sub["hold_taker_roi"].mean()), 5),
                    "exit_taker_roi": round(float(sub["exit_taker_roi"].mean()), 5),
                    "hold_maker_roi": round(float(sub["hold_maker_roi"].mean()), 5),
                }

        if add_cells:
            # Core unconditional execution comparison cells
            for mkey, mlabel in [
                ("clv_mid", f"T1B {tag} All: CLV(close_mid - open_ask)"),
                ("clv_bid", f"T1B {tag} All: CLV(close_bid - open_ask)"),
                ("hold_taker_roi", f"T1B {tag} All: Hold-to-Settlement Taker ROI"),
                ("exit_taker_roi", f"T1B {tag} All: Close-Exit at Tip Taker ROI"),
                ("wait_taker_roi", f"T1B {tag} All: Wait <1h Taker ROI"),
                ("hold_maker_roi", f"T1B {tag} All: Hold-to-Settlement Maker(bid+1c) ROI"),
                ("exit_m2t_roi", f"T1B {tag} All: Maker-Entry->Taker-Close-Exit ROI"),
                ("wait_maker_roi", f"T1B {tag} All: Wait <1h Maker(bid+1c) ROI"),
            ]:
                formal_cells.append(
                    make_cell(
                        f"T1B_{tag}_{mkey}",
                        "Track1B_ShadowQuotes",
                        mlabel,
                        df[mkey].values,
                        df["gid"].values,
                        df["date"].values,
                        extra={"mean_o_ask": out["mean_o_ask"], "mean_hit": out["mean_hit"]},
                        seed_offset=len(formal_cells) + 1,
                    )
                )
            # Ask-band cells for Hold Taker, Exit Taker, Hold Maker
            for b in ["35-70c", "70-85c", "85-95c"]:
                g = df[df["band"] == b]
                if len(g) >= 30:
                    for mkey in ["clv_mid", "hold_taker_roi", "exit_taker_roi", "hold_maker_roi"]:
                        formal_cells.append(
                            make_cell(
                                f"T1B_{tag}_{b}_{mkey}",
                                "Track1B_ShadowQuotes",
                                f"T1B {tag} [{b}]: {mkey}",
                                g[mkey].values,
                                g["gid"].values,
                                g["date"].values,
                                extra={"mean_o_ask": round(float(g["o_ask"].mean()), 4), "mean_hit": round(float(g["hit"].mean()), 4)},
                                seed_offset=len(formal_cells) + 1,
                            )
                        )
            # Causal OBI signal formal cells
            for sname, sub in [
                ("follow_obi_ge_0.50", df[df["side_obi"] >= 0.50]),
                ("fade_obi_le_neg0.50", df[df["side_obi"] <= -0.50]),
                ("nba_prop_fade_yes_wall", df[(df["sport"] == "nba") & (df["kind"] == "prop") & (df["side"] == "no") & (df["obi"] >= 0.50)]),
            ]:
                if len(sub) >= 30:
                    for mkey in ["clv_mid", "hold_taker_roi", "hold_maker_roi"]:
                        formal_cells.append(
                            make_cell(
                                f"T1B_{tag}_{sname}_{mkey}",
                                "Track1B_CausalSignal",
                                f"T1B {tag} {sname}: {mkey}",
                                sub[mkey].values,
                                sub["gid"].values,
                                sub["date"].values,
                                seed_offset=len(formal_cells) + 1,
                            )
                        )
        return out

    res_4_6 = summarize_panel(df_4_6, "4_6h", add_cells=True)
    res_2_6 = summarize_panel(df_2_6, "2_6h", add_cells=True)
    return {
        "lead_audit": lead_audit,
        "spread_table": spread_table,
        "window_4_6h": res_4_6,
        "window_2_6h": res_2_6,
    }


# ==============================================================================
# TRACK 1C: Multi-Season Opening-vs-Closing Book Lines (data/odds_hist.db?mode=ro)
# ==============================================================================
def run_track1c(formal_cells):
    print("[Track 1C] Auditing multi-season opening-vs-closing lines in data/odds_hist.db?mode=ro...")
    con = sqlite3.connect(f"file:{REPO}/data/odds_hist.db?mode=ro", uri=True)
    # Pull paired early (>6h, >12h) and close (<1h) snapshots on same (sport, event_id, book, market, player, line)
    q = """
    SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price
    FROM prop_lines
    WHERE over_price IS NOT NULL AND under_price IS NOT NULL
      AND over_price != 0 AND under_price != 0
    """
    df = pd.read_sql_query(q, con)
    con.close()

    # Parse timestamps (ISO UTC)
    ct = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    st = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df["lead_h"] = (ct - st).dt.total_seconds() / 3600.0
    df["date"] = ct.dt.strftime("%Y-%m-%d")
    # Exclude Nov 28-29 per standing rule
    mmdd = ct.dt.strftime("%m-%d")
    df = df[(df["lead_h"] >= 0) & (~mmdd.isin(["11-28", "11-29"]))].copy()

    # Compute devigged p_over and vig (overround)
    po = np.where(df["over_price"] > 0, 100.0 / (df["over_price"] + 100.0), (-df["over_price"]) / (-df["over_price"] + 100.0))
    pu = np.where(df["under_price"] > 0, 100.0 / (df["under_price"] + 100.0), (-df["under_price"]) / (-df["under_price"] + 100.0))
    df["vig"] = (po + pu) - 1.0
    df["p_over"] = po / (po + pu)

    # Season label
    yr = ct.loc[df.index].dt.year
    mo = ct.loc[df.index].dt.month
    df["season"] = np.where(mo >= 8, yr.astype(str) + "-" + (yr + 1).astype(str).str[-2:], (yr - 1).astype(str) + "-" + yr.astype(str).str[-2:])

    key = ["sport", "event_id", "book", "market", "player", "line"]
    close_df = df[df["lead_h"] < 1.0].sort_values("lead_h").drop_duplicates(subset=key, keep="first")
    close_df = close_df[key + ["p_over", "vig", "lead_h"]].rename(columns={"p_over": "p_close", "vig": "vig_close", "lead_h": "close_lead_h"})

    out = {"windows": {}}
    for wname, lo_h, hi_h in [("gt12h", 12.0, 999.0), ("gt6h", 6.0, 999.0), ("2_6h", 2.0, 6.0)]:
        early_df = df[(df["lead_h"] >= lo_h) & (df["lead_h"] < hi_h)].sort_values("lead_h", ascending=False).drop_duplicates(subset=key, keep="first")
        merged = early_df.merge(close_df, on=key, how="inner")
        if len(merged) == 0:
            out["windows"][wname] = {"n": 0}
            continue
        merged["abs_move"] = (merged["p_close"] - merged["p_over"]).abs()
        merged["clv_over"] = merged["p_close"] - merged["p_over"]
        # Cross-book early dispersion signal (strictly at early snapshot):
        # Compute consensus p_open across books for same (sport, event_id, market, player, line)
        gkey = ["sport", "event_id", "market", "player", "line"]
        cons = merged.groupby(gkey)["p_over"].agg(["mean", "count"]).reset_index().rename(columns={"mean": "cons_open", "count": "n_books"})
        merged = merged.merge(cons, on=gkey, how="left")
        # Strictly causal leave-one-book-out consensus at early open:
        merged["other_cons_open"] = np.where(
            merged["n_books"] >= 2,
            (merged["cons_open"] * merged["n_books"] - merged["p_over"]) / (merged["n_books"] - 1),
            np.nan,
        )
        merged["div_open"] = merged["other_cons_open"] - merged["p_over"]
        # Signed forward CLV when buying Over if div_open >= +0.03 or Under if div_open <= -0.03
        sig = merged[merged["div_open"].abs() >= 0.03].copy()
        sig["signed_clv"] = np.where(sig["div_open"] > 0, sig["clv_over"], -sig["clv_over"])
        # Net of vig/Kalshi-equivalent fee (~1.75c taker on 50c line + half-vig)
        sig["signed_clv_net_fee"] = sig["signed_clv"] - 0.0175

        wrec = {
            "n_book_lines": int(len(merged)),
            "n_events": int(merged["event_id"].nunique()),
            "n_days": int(merged["date"].nunique()),
            "date_min": str(merged["date"].min()),
            "date_max": str(merged["date"].max()),
            "mean_vig_open": round(float(merged["vig"].mean()), 5),
            "mean_vig_close": round(float(merged["vig_close"].mean()), 5),
            "mean_abs_move": round(float(merged["abs_move"].mean()), 5),
            "p90_abs_move": round(float(merged["abs_move"].quantile(0.90)), 5),
            "n_div_ge_3c": int(len(sig)),
            "div_signed_clv": round(float(sig["signed_clv"].mean()), 5) if len(sig) else None,
            "div_signed_clv_net_1.75c": round(float(sig["signed_clv_net_fee"].mean()), 5) if len(sig) else None,
            "by_sport": {},
        }
        for sp, sg in merged.groupby("sport"):
            ssig = sig[sig["sport"] == sp]
            wrec["by_sport"][sp] = {
                "n": int(len(sg)), "n_events": int(sg["event_id"].nunique()), "n_days": int(sg["date"].nunique()),
                "seasons": sorted(sg["season"].unique().tolist()),
                "mean_vig_open": round(float(sg["vig"].mean()), 5),
                "mean_vig_close": round(float(sg["vig_close"].mean()), 5),
                "mean_abs_move": round(float(sg["abs_move"].mean()), 5),
                "n_div_ge_3c": int(len(ssig)),
                "div_signed_clv": round(float(ssig["signed_clv"].mean()), 5) if len(ssig) else None,
            }
        out["windows"][wname] = wrec

        if len(sig) >= 30:
            formal_cells.append(
                make_cell(
                    f"T1C_{wname}_div3c_signed_clv",
                    "Track1C_OddsHist",
                    f"T1C odds_hist {wname} cross-book div>=3c: Signed Forward CLV",
                    sig["signed_clv"].values,
                    sig["event_id"].values,
                    sig["date"].values,
                    extra={"mean_vig_open": wrec["mean_vig_open"], "mean_vig_close": wrec["mean_vig_close"]},
                    seed_offset=len(formal_cells) + 1,
                )
            )
            formal_cells.append(
                make_cell(
                    f"T1C_{wname}_div3c_signed_clv_net_fee",
                    "Track1C_OddsHist",
                    f"T1C odds_hist {wname} cross-book div>=3c: Signed CLV net 1.75c Kalshi fee",
                    sig["signed_clv_net_fee"].values,
                    sig["event_id"].values,
                    sig["date"].values,
                    seed_offset=len(formal_cells) + 1,
                )
            )
    return out


# ==============================================================================
# TRACK 2A & 2B: NBA PBP Cliffs (Q2 3rd-Foul Truncation & Q3 >=15pt Blowout Pull)
# ==============================================================================
def parse_clock_sec(c_str: str) -> float:
    if not c_str or ":" not in str(c_str):
        return 0.0
    parts = str(c_str).split(":")
    try:
        return float(parts[0]) * 60.0 + float(parts[1])
    except Exception:
        return 0.0


def run_track2_nba(formal_cells):
    print("[Track 2A/2B] Parsing 1,237 full NBA PBP games in data/nba_factors/summary_slim/...")
    slim_files = sorted(glob.glob(f"{REPO}/data/nba_factors/summary_slim/*.json"))

    foul_rows = []
    blowout_starter_rows = []
    blowout_team_rows = []

    n_games_parsed = 0
    for fp in slim_files:
        with open(fp) as fh:
            g = json.load(fh)
        gid = str(g.get("id", os.path.basename(fp)))
        date_raw = str(g.get("date", ""))[:10]
        if len(date_raw) != 10 or date_raw[5:] in ("11-28", "11-29"):
            continue
        plays = g.get("plays", [])
        if not plays:
            continue
        n_games_parsed += 1
        # Chronological fold: F1 = 2025-10..2025-12, F2 = 2026-01..2026-10
        fold = "F1_OctDec2025" if date_raw <= "2025-12-31" else "F2_JanOct2026"

        # Track per-athlete cumulative fouls & points by quarter
        ath_fouls_h1 = defaultdict(int)
        ath_foul3_q2_elapsed = {}  # elapsed game minutes when 3rd foul occurred in Q2
        ath_pts_before_f3 = {}
        ath_pts_q = defaultdict(lambda: [0, 0, 0, 0, 0])  # index 0..3 = Q1..Q4, 4 = OT
        ath_team = {}
        q3_end_h, q3_end_a = None, None
        q4_end_h, q4_end_a = None, None
        prev_h, prev_a = 0, 0

        for pl in plays:
            p = pl.get("p")
            if p is None:
                continue
            p = int(p)
            h = pl.get("h")
            a = pl.get("a")
            if h is None or a is None:
                continue
            h, a = int(h), int(a)
            dh = max(0, h - prev_h)
            da = max(0, a - prev_a)
            pts_delta = dh + da
            prev_h, prev_a = h, a

            if p == 3:
                q3_end_h, q3_end_a = h, a
            if p == 4:
                q4_end_h, q4_end_a = h, a

            aths = pl.get("ath") or []
            tm = pl.get("tm")
            t_str = str(pl.get("t", "")).lower()
            x_str = str(pl.get("x", "")).lower()

            # Attribute points to primary athlete ath[0]
            if pts_delta > 0 and pts_delta <= 4 and aths:
                a0 = str(aths[0])
                qi = min(p - 1, 4) if p >= 1 else 0
                ath_pts_q[a0][qi] += pts_delta
                if tm:
                    ath_team[a0] = str(tm)

            # Attribute personal/shooting/offensive/loose-ball fouls (exclude technical/turnover duplicates)
            is_foul = ("foul" in t_str) and ("turnover" not in t_str) and ("technical" not in t_str)
            if is_foul and aths and p in (1, 2):
                a0 = str(aths[0])
                if tm:
                    ath_team[a0] = str(tm)
                ath_fouls_h1[a0] += 1
                if p == 2 and ath_fouls_h1[a0] == 3 and a0 not in ath_foul3_q2_elapsed:
                    sec_rem_q2 = parse_clock_sec(pl.get("c", "0:00"))
                    elapsed_min = 12.0 + (12.0 - sec_rem_q2 / 60.0)
                    ath_foul3_q2_elapsed[a0] = max(12.1, min(24.0, elapsed_min))
                    ath_pts_before_f3[a0] = ath_pts_q[a0][0] + ath_pts_q[a0][1]

        # Cliff 1: Active players with >= 4 pts in H1 (scorers/starters)
        # Compare Q2 3rd-foul players vs 0-2 foul players in same game
        for a0, qpts in ath_pts_q.items():
            pts_h1 = qpts[0] + qpts[1]
            pts_h2 = qpts[2] + qpts[3]
            pts_tot = pts_h1 + pts_h2
            if pts_h1 < 4:
                continue  # focus on active scorers/prop-relevant players
            has_q2_f3 = a0 in ath_foul3_q2_elapsed
            linear_tot_h1 = pts_h1 * 2.0  # naive linear pace from H1
            if has_q2_f3:
                el = ath_foul3_q2_elapsed[a0]
                pb = ath_pts_before_f3[a0]
                linear_from_f3 = pb * (48.0 / el)
            else:
                linear_from_f3 = linear_tot_h1
            foul_rows.append({
                "gid": gid, "date": date_raw, "fold": fold, "ath": a0,
                "has_q2_f3": int(has_q2_f3),
                "pts_h1": pts_h1, "pts_h2": pts_h2, "pts_tot": pts_tot,
                "h2_minus_h1": pts_h2 - pts_h1,
                "tot_minus_lin_h1": pts_tot - linear_tot_h1,
                "tot_minus_lin_f3": pts_tot - linear_from_f3,
                "under_lin_h1": int(pts_tot < linear_tot_h1),
            })

        # Cliff 2: Q3 margin >= 15 blowout starter pull
        if q3_end_h is not None and q4_end_h is not None:
            margin_q3 = abs(q3_end_h - q3_end_a)
            is_blow = int(margin_q3 >= 15)
            q3_tot = q3_end_h + q3_end_a
            q4_pts_game = (q4_end_h + q4_end_a) - q3_tot
            lin_q4_game = q3_tot / 3.0
            blowout_team_rows.append({
                "gid": gid, "date": date_raw, "fold": fold,
                "margin_q3": margin_q3, "is_blow": is_blow,
                "q3_tot": q3_tot, "q4_pts": q4_pts_game,
                "q4_minus_lin": q4_pts_game - lin_q4_game,
                "under_lin_q4": int(q4_pts_game < lin_q4_game),
            })
            # Top-5 Q1-Q3 scorers per team (primary starter/usage proxy)
            by_tm = defaultdict(list)
            for a0, qpts in ath_pts_q.items():
                p13 = qpts[0] + qpts[1] + qpts[2]
                if p13 >= 6:
                    by_tm[ath_team.get(a0, "unk")].append((p13, qpts[3], a0))
            for tm, lst in by_tm.items():
                lst.sort(reverse=True)
                for p13, p4, a0 in lst[:5]:
                    lin_q4 = p13 / 3.0
                    blowout_starter_rows.append({
                        "gid": gid, "date": date_raw, "fold": fold, "ath": a0,
                        "margin_q3": margin_q3, "is_blow": is_blow,
                        "pts_q13": p13, "pts_q4": p4,
                        "q4_minus_lin": p4 - lin_q4,
                        "zero_q4": int(p4 == 0),
                        "under_lin_q4": int(p4 < lin_q4),
                    })

    fdf = pd.DataFrame(foul_rows)
    bdf = pd.DataFrame(blowout_starter_rows)
    tdf = pd.DataFrame(blowout_team_rows)

    # Also check multi-season player_features.pkl (2023-2025) for foul truncation & blowout starter mins
    pf = pd.read_pickle(f"{REPO}/data/nba_factors/player_features.pkl")
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    pf["abs_margin"] = pf["margin"].abs()
    pf_foul_check = {
        "seasons": [2023, 2024, 2025],
        "n_rows": int(len(pf)),
        "mean_min_pf_0_2": round(float(pf[pf["pf"] <= 2]["min"].mean()), 2),
        "mean_min_pf_3": round(float(pf[pf["pf"] == 3]["min"].mean()), 2),
        "mean_min_pf_4_5": round(float(pf[pf["pf"].isin([4, 5])]["min"].mean()), 2),
        "mean_min_pf_6": round(float(pf[pf["pf"] >= 6]["min"].mean()), 2),
        "mean_q4_starter_min_close": round(float(pf["t_q4_close_starter_min"].dropna().mean()), 2) if "t_q4_close_starter_min" in pf else None,
        "mean_q4_starter_min_lead": round(float(pf["t_q4_lead_starter_min"].dropna().mean()), 2) if "t_q4_lead_starter_min" in pf else None,
        "mean_q4_starter_min_trail": round(float(pf["t_q4_trail_starter_min"].dropna().mean()), 2) if "t_q4_trail_starter_min" in pf else None,
    }

    # Summarize Cliff 1 (Q2 3rd foul)
    f3 = fdf[fdf["has_q2_f3"] == 1]
    f0 = fdf[fdf["has_q2_f3"] == 0]
    cliff1 = {
        "n_games_parsed": n_games_parsed,
        "date_min": str(fdf["date"].min()), "date_max": str(fdf["date"].max()),
        "n_days": int(fdf["date"].nunique()),
        "q2_foul3_n": int(len(f3)), "control_n": int(len(f0)),
        "q2_foul3_mean_pts_h1": round(float(f3["pts_h1"].mean()), 3),
        "q2_foul3_mean_pts_h2": round(float(f3["pts_h2"].mean()), 3),
        "control_mean_pts_h1": round(float(f0["pts_h1"].mean()), 3),
        "control_mean_pts_h2": round(float(f0["pts_h2"].mean()), 3),
        "q2_foul3_h2_minus_h1": round(float(f3["h2_minus_h1"].mean()), 3),
        "control_h2_minus_h1": round(float(f0["h2_minus_h1"].mean()), 3),
        "q2_foul3_tot_minus_lin_f3": round(float(f3["tot_minus_lin_f3"].mean()), 3),
        "q2_foul3_under_lin_h1_rate": round(float(f3["under_lin_h1"].mean()), 4),
        "control_under_lin_h1_rate": round(float(f0["under_lin_h1"].mean()), 4),
        "by_fold": {},
        "multi_season_pf_check": pf_foul_check,
        "live_kalshi_prop_asks": "DATA MISSING (0 timestamped live KXNBAPTS/KXNBAREB/KXNBAAST quotes at Q2 3rd-foul PBP transitions on disk)",
    }
    for fl in ["F1_OctDec2025", "F2_JanOct2026"]:
        s3 = f3[f3["fold"] == fl]
        s0 = f0[f0["fold"] == fl]
        cliff1["by_fold"][fl] = {
            "f3_n": int(len(s3)), "ctrl_n": int(len(s0)),
            "f3_h2_minus_h1": round(float(s3["h2_minus_h1"].mean()), 3) if len(s3) else None,
            "ctrl_h2_minus_h1": round(float(s0["h2_minus_h1"].mean()), 3) if len(s0) else None,
            "f3_tot_minus_lin_f3": round(float(s3["tot_minus_lin_f3"].mean()), 3) if len(s3) else None,
            "f3_under_lin_h1": round(float(s3["under_lin_h1"].mean()), 4) if len(s3) else None,
        }

    # Formal cells for Cliff 1
    for fl_tag, sub in [("All", f3), ("F1", f3[f3["fold"] == "F1_OctDec2025"]), ("F2", f3[f3["fold"] == "F2_JanOct2026"])]:
        if len(sub) >= 20:
            formal_cells.append(
                make_cell(
                    f"T2A_Q2Foul3_{fl_tag}_tot_minus_lin_f3",
                    "Track2A_NBA_Q2Foul3",
                    f"T2A NBA Q2 3rd-Foul ({fl_tag}): Actual Pts - Linear Pace from Foul3",
                    sub["tot_minus_lin_f3"].values,
                    sub["gid"].values,
                    sub["date"].values,
                    extra={"mean_h1": round(float(sub["pts_h1"].mean()), 2), "mean_h2": round(float(sub["pts_h2"].mean()), 2)},
                    seed_offset=len(formal_cells) + 1,
                )
            )

    # Summarize Cliff 2 (Q3 >=15pt blowout)
    b1 = bdf[bdf["is_blow"] == 1]
    b0 = bdf[bdf["is_blow"] == 0]
    t1 = tdf[tdf["is_blow"] == 1]
    t0 = tdf[tdf["is_blow"] == 0]
    cliff2 = {
        "n_games": int(len(tdf)),
        "blowout_games_n": int(len(t1)),
        "close_games_n": int(len(t0)),
        "date_min": str(bdf["date"].min()), "date_max": str(bdf["date"].max()),
        "n_days": int(bdf["date"].nunique()),
        "blowout_starter_n": int(len(b1)), "close_starter_n": int(len(b0)),
        "blowout_starter_q4_pts": round(float(b1["pts_q4"].mean()), 3),
        "close_starter_q4_pts": round(float(b0["pts_q4"].mean()), 3),
        "blowout_starter_q4_minus_lin": round(float(b1["q4_minus_lin"].mean()), 3),
        "close_starter_q4_minus_lin": round(float(b0["q4_minus_lin"].mean()), 3),
        "blowout_starter_zero_q4_rate": round(float(b1["zero_q4"].mean()), 4),
        "close_starter_zero_q4_rate": round(float(b0["zero_q4"].mean()), 4),
        "blowout_starter_under_lin_rate": round(float(b1["under_lin_q4"].mean()), 4),
        "close_starter_under_lin_rate": round(float(b0["under_lin_q4"].mean()), 4),
        "blowout_game_q4_minus_lin": round(float(t1["q4_minus_lin"].mean()), 3),
        "close_game_q4_minus_lin": round(float(t0["q4_minus_lin"].mean()), 3),
        "by_fold": {},
        "live_kalshi_prop_asks": "DATA MISSING (0 timestamped live KXNBAPTS quotes at Q3 blowout transitions on disk)",
    }
    for fl in ["F1_OctDec2025", "F2_JanOct2026"]:
        sb1 = b1[b1["fold"] == fl]
        sb0 = b0[b0["fold"] == fl]
        cliff2["by_fold"][fl] = {
            "blow_n": int(len(sb1)), "close_n": int(len(sb0)),
            "blow_q4_minus_lin": round(float(sb1["q4_minus_lin"].mean()), 3) if len(sb1) else None,
            "close_q4_minus_lin": round(float(sb0["q4_minus_lin"].mean()), 3) if len(sb0) else None,
            "blow_zero_q4_rate": round(float(sb1["zero_q4"].mean()), 4) if len(sb1) else None,
            "close_zero_q4_rate": round(float(sb0["zero_q4"].mean()), 4) if len(sb0) else None,
        }

    for fl_tag, sub in [("All", b1), ("F1", b1[b1["fold"] == "F1_OctDec2025"]), ("F2", b1[b1["fold"] == "F2_JanOct2026"])]:
        if len(sub) >= 20:
            formal_cells.append(
                make_cell(
                    f"T2B_Q3Blowout_{fl_tag}_starter_q4_minus_lin",
                    "Track2B_NBA_Q3Blowout",
                    f"T2B NBA Q3>=15 Blowout ({fl_tag}): Starter Q4 Pts - Linear Pace",
                    sub["q4_minus_lin"].values,
                    sub["gid"].values,
                    sub["date"].values,
                    extra={"zero_q4_rate": round(float(sub["zero_q4"].mean()), 4)},
                    seed_offset=len(formal_cells) + 1,
                )
            )
    formal_cells.append(
        make_cell(
            "T2B_Q3Blowout_All_game_q4_minus_lin",
            "Track2B_NBA_Q3Blowout",
            "T2B NBA Q3>=15 Blowout (All): Game Q4 Total Pts - Linear Pace",
            t1["q4_minus_lin"].values,
            t1["gid"].values,
            t1["date"].values,
            seed_offset=len(formal_cells) + 1,
        )
    )
    return cliff1, cliff2


# ==============================================================================
# TRACK 2C + REAL LIVE KALSHI ASKS (Dec 9-23 live_game/capture & joined_ladder)
# ==============================================================================
def run_track2_nhl_and_live_kalshi(formal_cells):
    print("[Track 2C + Live Kalshi] Auditing NHL <4m 6v5 ENG surge & real live Kalshi SPREAD/TOTAL asks...")

    # 1. Multi-season fs_nhl_dataset pull_secs surge (2023-24..2026-27)
    nhl_df = pd.read_parquet(f"{REPO}/research/freebuff_runs/fs_nhl_dataset.parquet")
    # Aggregate to game-level: total goals & whether any goalie pull happened
    g_nhl = nhl_df.groupby(["gid", "date", "season"]).agg(
        total_goals=("y_goals", "sum"),
        max_pull_secs=("pull_secs", "max"),
        max_opp_pull_secs=("opp_pull_secs", "max"),
    ).reset_index()
    g_nhl["any_pull"] = ((g_nhl["max_pull_secs"] > 0) | (g_nhl["max_opp_pull_secs"] > 0)).astype(int)
    fs_nhl_audit = {
        "n_games": int(len(g_nhl)),
        "seasons": sorted(g_nhl["season"].unique().tolist()),
        "pct_games_with_pull_gt0": round(float(g_nhl["any_pull"].mean()), 4),
        "note": "fs_nhl_dataset pull_secs is a team-level prior rolling feature (positive on 89.9% of rows), not an in-game <4m PBP timestamp; exact <4m 1-2 goal lead state transitions are measured on research/live_game/capture/2026-*.jsonl below.",
    }

    # 2. Load live_game/capture/2026-*.jsonl for exact NHL & NBA live state + final scores
    cap_files = sorted(glob.glob(f"{REPO}/research/live_game/capture/2026-*.jsonl"))
    snaps = {}  # snap_id -> state dict
    final_by_ev = {}  # event_id -> (final_home, final_away, date, league)
    nhl_state_rows = []

    for f in cap_files:
        d = os.path.basename(f).replace(".jsonl", "")
        with open(f) as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                ev = str(o.get("event_id", ""))
                lg = o.get("league")
                if not ev or lg not in ("nhl", "nba"):
                    continue
                hs = o.get("home_score")
                as_ = o.get("away_score")
                if hs is None or as_ is None:
                    hs = o.get("sb_home_score")
                    as_ = o.get("sb_away_score")
                if hs is None or as_ is None:
                    continue
                hs, as_ = int(hs), int(as_)
                if o.get("is_final") is True or o.get("status") == "post":
                    final_by_ev[ev] = (hs, as_, d, lg)
                if o.get("status") == "in":
                    sid = o.get("snap_id")
                    per = o.get("period") or o.get("sb_period")
                    srem = o.get("sec_remaining")
                    if sid:
                        snaps[sid] = {
                            "event_id": ev, "league": lg, "date": d,
                            "period": int(per) if per is not None else None,
                            "sec_remaining": float(srem) if srem is not None else None,
                            "home_score": hs, "away_score": as_,
                            "margin": abs(hs - as_), "total": hs + as_,
                            "fetched_at": o.get("fetched_at"),
                        }

    # For NHL Cliff 3: take the FIRST snapshot per game entering P3 with 180 <= sec_remaining <= 260 (~4m left)
    nhl_p3_first = {}
    for sid, st in snaps.items():
        if st["league"] != "nhl" or st["period"] != 3 or st["sec_remaining"] is None:
            continue
        ev = st["event_id"]
        if ev not in final_by_ev:
            continue
        sr = st["sec_remaining"]
        if 120.0 <= sr <= 260.0:
            # Keep snapshot closest to 240s (4m left)
            if ev not in nhl_p3_first or abs(sr - 240.0) < abs(nhl_p3_first[ev]["sec_remaining"] - 240.0):
                nhl_p3_first[ev] = st

    nhl_4m_rows = []
    for ev, st in nhl_p3_first.items():
        fh, fa, fd, _ = final_by_ev[ev]
        fin_tot = fh + fa
        fin_mar = abs(fh - fa)
        delta_goals = fin_tot - st["total"]
        # Regular 5v5 pace for remaining seconds (~5.85 goals per 60 min = 0.001625 goals/sec)
        lin_goals = (5.85 / 3600.0) * st["sec_remaining"]
        nhl_4m_rows.append({
            "gid": ev, "date": st["date"], "margin": st["margin"],
            "is_eng_zone": int(st["margin"] in (1, 2)),
            "sec_remaining": st["sec_remaining"],
            "delta_goals": delta_goals,
            "delta_minus_lin": delta_goals - lin_goals,
            "scored_ge1": int(delta_goals >= 1),
            "lead_expanded": int(fin_mar > st["margin"]) if st["margin"] > 0 else 0,
        })
    ndf = pd.DataFrame(nhl_4m_rows)
    eng = ndf[ndf["is_eng_zone"] == 1] if len(ndf) else pd.DataFrame()
    non_eng = ndf[ndf["is_eng_zone"] == 0] if len(ndf) else pd.DataFrame()

    cliff3 = {
        "fs_nhl_audit": fs_nhl_audit,
        "live_capture_date_min": str(ndf["date"].min()) if len(ndf) else None,
        "live_capture_date_max": str(ndf["date"].max()) if len(ndf) else None,
        "live_capture_n_days": int(ndf["date"].nunique()) if len(ndf) else 0,
        "n_nhl_games_at_4m": int(len(ndf)),
        "eng_zone_1_2g_n": int(len(eng)),
        "non_eng_0_or_3plus_n": int(len(non_eng)),
        "eng_zone_mean_delta_goals": round(float(eng["delta_goals"].mean()), 4) if len(eng) else None,
        "non_eng_mean_delta_goals": round(float(non_eng["delta_goals"].mean()), 4) if len(non_eng) else None,
        "eng_zone_delta_minus_5v5_pace": round(float(eng["delta_minus_lin"].mean()), 4) if len(eng) else None,
        "eng_zone_p_ge1_goal": round(float(eng["scored_ge1"].mean()), 4) if len(eng) else None,
        "non_eng_p_ge1_goal": round(float(non_eng["scored_ge1"].mean()), 4) if len(non_eng) else None,
        "eng_zone_lead_expanded_rate": round(float(eng["lead_expanded"].mean()), 4) if len(eng) else None,
        "live_kalshi_prop_asks": "DATA MISSING (0 timestamped live KXNHLPTS/KXNHLGOAL quotes on disk)",
    }

    if len(eng) >= 15:
        formal_cells.append(
            make_cell(
                "T2C_NHL_4m_ENG_delta_minus_5v5",
                "Track2C_NHL_ENG",
                "T2C NHL <4m 1-2G Lead: Actual Remaining Goals - 5v5 Linear Pace",
                eng["delta_minus_lin"].values,
                eng["gid"].values,
                eng["date"].values,
                extra={"p_ge1_goal": cliff3["eng_zone_p_ge1_goal"], "mean_delta_goals": cliff3["eng_zone_mean_delta_goals"]},
                seed_offset=len(formal_cells) + 1,
            )
        )

    # 3. REAL Dec 9-13 Live Kalshi SPREAD/TOTAL asks from joined_ladder + batches_*.jsonl
    batches = {}
    for bf in sorted(glob.glob(f"{REPO}/research/live_game/capture/joined_ladder/batches_*.jsonl")):
        with open(bf) as fh:
            for line in fh:
                if not line.strip():
                    continue
                o = json.loads(line)
                batches[o["batch_id"]] = o

    nhl_live_total_rows = []
    nba_live_total_rows = []
    seen_nhl_ev = set()
    seen_nba_ev = set()

    for jf in sorted(glob.glob(f"{REPO}/research/live_game/capture/joined_ladder/2026-*.jsonl")):
        with open(jf) as fh:
            for line in fh:
                if not line.strip():
                    continue
                o = json.loads(line)
                if not o.get("any_fresh") or o.get("status") != "in":
                    continue
                sid = o.get("snap_id")
                st = snaps.get(sid)
                if not st:
                    continue
                ev = st["event_id"]
                if ev not in final_by_ev:
                    continue
                fin_h, fin_a, _, _ = final_by_ev[ev]
                fin_tot = fin_h + fin_a

                mk = o.get("markets") or {}
                tot_info = mk.get("TOTAL")
                if not tot_info or tot_info.get("age_s", 999) > 60.0:
                    continue
                batch = batches.get(tot_info.get("batch_id"))
                if not batch:
                    continue

                # NHL <4m 1-2 goal lead -> Live Total OVER (YES) on rung = current_total + 0.5
                if st["league"] == "nhl" and st["period"] == 3 and st["sec_remaining"] is not None:
                    if 30.0 <= st["sec_remaining"] <= 240.0 and st["margin"] in (1, 2) and ev not in seen_nhl_ev:
                        target_line = st["total"] + 0.5
                        best_rung = None
                        for r in batch.get("rungs", []):
                            ln = r.get("line") or r.get("floor_strike")
                            if ln is not None and abs(float(ln) - target_line) < 0.05:
                                best_rung = r
                                break
                        if best_rung:
                            ya, yb = best_rung.get("yes_ask"), best_rung.get("yes_bid")
                            if ya is not None and yb is not None and 0.05 <= ya <= 0.95 and (ya - yb) <= 0.0601:
                                seen_nhl_ev.add(ev)
                                hit = int(fin_tot > target_line)
                                f_t = kalshi_taker_fee(ya)
                                mp = maker_price(yb, ya)
                                f_m = kalshi_maker_fee(mp)
                                nhl_live_total_rows.append({
                                    "gid": ev, "date": st["date"], "ticker": best_rung.get("ticker"),
                                    "sec_remaining": st["sec_remaining"], "margin": st["margin"],
                                    "ask": ya, "bid": yb, "spread": ya - yb, "hit": hit,
                                    "taker_roi": (hit - ya - f_t) / (ya + f_t),
                                    "maker_roi": (hit - mp - f_m) / (mp + f_m) if mp > 0 else np.nan,
                                })

                # NBA Q3 >=15pt blowout -> Live Total UNDER (NO) on closest 35-70c rung
                if st["league"] == "nba" and st["period"] == 3 and st["margin"] >= 15 and ev not in seen_nba_ev:
                    cands = []
                    for r in batch.get("rungs", []):
                        na, nb = r.get("no_ask"), r.get("no_bid")
                        ln = r.get("line") or r.get("floor_strike")
                        if na is not None and nb is not None and ln is not None and 0.35 <= na <= 0.70 and (na - nb) <= 0.0601:
                            cands.append((abs(na - 0.50), float(ln), na, nb, r.get("ticker")))
                    if cands:
                        cands.sort()
                        _, ln, na, nb, tk = cands[0]
                        seen_nba_ev.add(ev)
                        hit = int(fin_tot < ln)
                        f_t = kalshi_taker_fee(na)
                        mp = maker_price(nb, na)
                        f_m = kalshi_maker_fee(mp)
                        nba_live_total_rows.append({
                            "gid": ev, "date": st["date"], "ticker": tk,
                            "margin": st["margin"], "line": ln,
                            "ask": na, "bid": nb, "spread": na - nb, "hit": hit,
                            "taker_roi": (hit - na - f_t) / (na + f_t),
                            "maker_roi": (hit - mp - f_m) / (mp + f_m) if mp > 0 else np.nan,
                        })

    def summarize_live(rows, prefix, label):
        df = pd.DataFrame(rows)
        if len(df) == 0:
            return {"n": 0, "status": "DATA MISSING / 0 matched fresh live rungs"}
        rec = {
            "n": int(len(df)),
            "n_games": int(df["gid"].nunique()),
            "n_days": int(df["date"].nunique()),
            "date_min": str(df["date"].min()),
            "date_max": str(df["date"].max()),
            "too_short": bool(df["date"].nunique() < 14),
            "mean_ask": round(float(df["ask"].mean()), 4),
            "mean_spread": round(float(df["spread"].mean()), 4),
            "hit_rate": round(float(df["hit"].mean()), 4),
            "hit_minus_ask": round(float((df["hit"] - df["ask"]).mean()), 4),
            "taker_roi": round(float(df["taker_roi"].mean()), 5),
            "maker_roi": round(float(df["maker_roi"].mean()), 5),
        }
        if len(df) >= 5:
            formal_cells.append(
                make_cell(
                    f"{prefix}_taker_roi",
                    "Track2_LiveKalshi",
                    f"{label}: Real Live Kalshi Taker ROI",
                    df["taker_roi"].values,
                    df["gid"].values,
                    df["date"].values,
                    extra={"mean_ask": rec["mean_ask"], "hit_rate": rec["hit_rate"]},
                    seed_offset=len(formal_cells) + 1,
                )
            )
            formal_cells.append(
                make_cell(
                    f"{prefix}_maker_roi",
                    "Track2_LiveKalshi",
                    f"{label}: Real Live Kalshi Maker(bid+1c) ROI",
                    df["maker_roi"].values,
                    df["gid"].values,
                    df["date"].values,
                    extra={"mean_ask": rec["mean_ask"], "hit_rate": rec["hit_rate"]},
                    seed_offset=len(formal_cells) + 1,
                )
            )
        return rec

    live_kalshi = {
        "nhl_4m_eng_kxnhltotal_over": summarize_live(nhl_live_total_rows, "T2C_Live_KXNHLTOTAL_Over", "T2C NHL <4m 1-2G KXNHLTOTAL OVER"),
        "nba_q3_blowout_kxnbatotal_under": summarize_live(nba_live_total_rows, "T2B_Live_KXNBATOTAL_Under", "T2B NBA Q3>=15 KXNBATOTAL UNDER"),
        "live_kalshi_prop_availability": "DATA MISSING across all 3 cliffs (joined_ladder captures SPREAD & TOTAL only; 0 live player-prop ticks on disk)",
    }
    return cliff3, live_kalshi


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results_map, scalar_cnt = load_results_map()
    formal_cells = []

    t1a = run_track1a(results_map, formal_cells)
    t1b = run_track1b(results_map, formal_cells)
    t1c = run_track1c(formal_cells)
    cliff1, cliff2 = run_track2_nba(formal_cells)
    cliff3, live_kalshi = run_track2_nhl_and_live_kalshi(formal_cells)

    # Multiplicity correction across ALL formal cells
    pvals = [c["p_cons"] for c in formal_cells]
    bh_q = bh_adjust(pvals)
    holm_q = holm_adjust(pvals)
    for c, bq, hq in zip(formal_cells, bh_q, holm_q):
        c["bh_q"] = round(bq, 6)
        c["holm_q"] = round(hq, 6)

    payload = {
        "generated_at": datetime.datetime.now().isoformat(),
        "audit_id": "AP-2026-12-23-1215",
        "seed": SEED,
        "b_boot": B_BOOT,
        "scalar_excluded_in_results_jsonl": scalar_cnt,
        "n_formal_cells": len(formal_cells),
        "track1": {
            "1A_nba_ladder_gt6h_gt12h": t1a,
            "1B_shadow_quotes_multisport": t1b,
            "1C_odds_hist_multiseason": t1c,
        },
        "track2": {
            "2A_nba_q2_foul3_pbp": cliff1,
            "2B_nba_q3_blowout_pbp": cliff2,
            "2C_nhl_4m_eng_surge": cliff3,
            "live_kalshi_asks": live_kalshi,
        },
        "formal_cells": formal_cells,
    }

    with open(OUT_JSON, "w") as fh:
        json.dump(payload, fh, indent=2)

    # Print crisp console summary
    print(f"\n=== COMPLETED AP-2026-12-23-1215 AUDIT ({len(formal_cells)} formal cells) ===")
    print(f"Wrote {OUT_JSON}")
    for c in formal_cells:
        flag = " [TOO SHORT]" if c["too_short"] else ""
        sig = " *BH<0.05*" if c["bh_q"] < 0.05 else ""
        print(f"  {c['cell_id']:44s} n={c['n']:5d} d={c['n_days']:2d} mean={c['mean']:+.5f} gCI={c['game_ci95']} dCI={c['date_ci95']} bh={c['bh_q']:.4f}{sig}{flag}")


if __name__ == "__main__":
    main()
