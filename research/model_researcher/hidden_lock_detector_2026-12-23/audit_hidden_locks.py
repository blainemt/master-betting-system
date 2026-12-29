#!/usr/bin/env python3
"""
MR-66 / CoS-058: Hidden Lock Detector — Strict OOS & Real-Kalshi-Ask Audit.
Deterministic (SEED=20261223, B=2000), strictly read-only on all SQLite DBs.
"""
import glob
import json
import math
import os
import re
import sqlite3
import sys
import gc
import warnings
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

SEED = 20261223
B_BOOT = 2000
ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/model_researcher/hidden_lock_detector_2026-12-23")
os.makedirs(OUT_DIR, exist_ok=True)



def _fnum(*vals):
    for v in vals:
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def leg_side_ask(leg):
    """CoS-066: bought-side ask at placement, same rule as research/forward_checks/fc_common.ask_of.

    side_ask when present; else for NO legs 1 - bid_at_place (then 1 - yes_bid_at_place),
    then the side-correct ask / live_ask / no_ask; for YES legs ask_at_place, live_ask, ask.
    Never raw ask_at_place on a NO leg: receipts store the YES quote there.
    """
    sa = _fnum(leg.get("side_ask"))
    if sa is not None:
        return sa
    side = str(leg.get("side") or "yes").lower()
    if side == "no":
        bp = _fnum(leg.get("bid_at_place"), leg.get("yes_bid_at_place"))
        if bp is not None:
            return 1.0 - bp
        return _fnum(leg.get("ask"), leg.get("live_ask"), leg.get("no_ask"))
    return _fnum(leg.get("ask_at_place"), leg.get("live_ask"), leg.get("ask"),
                 leg.get("yes_ask"), leg.get("yes_ask_at_place"))


def kalshi_fee_vec(ask: np.ndarray) -> np.ndarray:
    """Exact Kalshi taker ceil-cent fee: ceil(7 * ask * (1 - ask)) / 100."""
    a = np.clip(ask, 0.0, 1.0)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def american_to_implied(odds):
    if odds is None or (isinstance(odds, float) and math.isnan(odds)):
        return None
    o = float(odds)
    if o == 0:
        return None
    if o > 0:
        return 100.0 / (o + 100.0)
    return (-o) / (-o + 100.0)


def devig_pair(o1, o2):
    p1 = american_to_implied(o1)
    p2 = american_to_implied(o2)
    if p1 is None or p2 is None or (p1 + p2) <= 0:
        return None, None
    s = p1 + p2
    return p1 / s, p2 / s


def cluster_bootstrap(y, ask, clusters, B=B_BOOT, seed=SEED):
    """Vectorized cluster bootstrap for hit rate, hit-ask, EV/contract, ROI on cost."""
    n = len(y)
    if n == 0:
        return None
    y = np.asarray(y, dtype=np.float64)
    ask = np.asarray(ask, dtype=np.float64)
    fee = kalshi_fee_vec(ask)
    pnl = y - ask - fee
    cost = ask + fee

    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    K = int(inv.max()) + 1
    c_n = np.bincount(inv, minlength=K).astype(np.float64)
    c_y = np.bincount(inv, weights=y, minlength=K)
    c_ask = np.bincount(inv, weights=ask, minlength=K)
    c_pnl = np.bincount(inv, weights=pnl, minlength=K)
    c_cost = np.bincount(inv, weights=cost, minlength=K)

    if K < 2:
        hit = float(y.mean())
        m_ask = float(ask.mean())
        ev = float(pnl.mean())
        roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else 0.0
        return {
            "K": K,
            "hit_ci": [hit, hit],
            "edge_ci": [hit - m_ask, hit - m_ask],
            "ev_ci": [ev, ev],
            "roi_ci": [roi, roi],
            "p_ev_pos": 1.0,
        }

    rng = np.random.default_rng(seed)
    W = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(np.float64)
    bn = W @ c_n
    by = W @ c_y
    bask = W @ c_ask
    bpnl = W @ c_pnl
    bcost = W @ c_cost

    bhit = by / bn
    bedge = (by - bask) / bn
    bev = bpnl / bn
    broi = np.where(bcost > 0, bpnl / bcost, 0.0)

    p_ev_pos = float((1 + np.sum(bev <= 0.0)) / (B + 1))
    return {
        "K": K,
        "hit_ci": [float(np.percentile(bhit, 2.5)), float(np.percentile(bhit, 97.5))],
        "edge_ci": [float(np.percentile(bedge, 2.5)), float(np.percentile(bedge, 97.5))],
        "ev_ci": [float(np.percentile(bev, 2.5)), float(np.percentile(bev, 97.5))],
        "roi_ci": [float(np.percentile(broi, 2.5)), float(np.percentile(broi, 97.5))],
        "p_ev_pos": p_ev_pos,
    }


def eval_cell(df, p_col="model_p", ask_col="ask", y_col="y", game_col="game_id", date_col="date", seed=SEED):
    n = len(df)
    if n == 0:
        return {"n": 0}
    y = df[y_col].to_numpy(dtype=np.float64)
    ask = df[ask_col].to_numpy(dtype=np.float64)
    p = df[p_col].to_numpy(dtype=np.float64) if p_col and p_col in df.columns else np.full(n, np.nan)
    fee = kalshi_fee_vec(ask)
    pnl = y - ask - fee
    cost = ask + fee

    games = df[game_col].astype(str).to_numpy()
    dates = df[date_col].astype(str).to_numpy()
    g_boot = cluster_bootstrap(y, ask, games, B=B_BOOT, seed=seed)
    d_boot = cluster_bootstrap(y, ask, dates, B=B_BOOT, seed=seed + 1)

    hit = float(y.mean())
    m_ask = float(ask.mean())
    m_p = float(np.nanmean(p)) if np.any(~np.isnan(p)) else None
    ev = float(pnl.mean())
    roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else 0.0

    return {
        "n": int(n),
        "n_games": int(g_boot["K"]),
        "n_dates": int(d_boot["K"]),
        "hit": round(hit, 5),
        "mean_ask": round(m_ask, 5),
        "mean_p": round(m_p, 5) if m_p is not None else None,
        "cal_gap": round(hit - m_p, 5) if m_p is not None else None,
        "hit_minus_ask": round(hit - m_ask, 5),
        "ev_per_contract": round(ev, 5),
        "roi_on_cost": round(roi, 5),
        "game_hit_ci95": [round(x, 4) for x in g_boot["hit_ci"]],
        "game_ev_ci95": [round(x, 4) for x in g_boot["ev_ci"]],
        "game_roi_ci95": [round(x, 4) for x in g_boot["roi_ci"]],
        "game_p_ev_pos": round(g_boot["p_ev_pos"], 5),
        "date_hit_ci95": [round(x, 4) for x in d_boot["hit_ci"]],
        "date_ev_ci95": [round(x, 4) for x in d_boot["ev_ci"]],
        "date_roi_ci95": [round(x, 4) for x in d_boot["roi_ci"]],
        "date_p_ev_pos": round(d_boot["p_ev_pos"], 5),
    }


def adjust_bh_holm(pvals):
    m = len(pvals)
    if m == 0:
        return [], []
    arr = np.asarray(pvals, dtype=np.float64)
    order = np.argsort(arr)
    bh = np.empty(m, dtype=np.float64)
    running = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx = order[rank_rev]
        rank = rank_rev + 1
        val = min(running, arr[idx] * m / rank)
        running = val
        bh[idx] = min(1.0, val)
    holm = np.empty(m, dtype=np.float64)
    running_h = 0.0
    for i in range(m):
        idx = order[i]
        val = max(running_h, arr[idx] * (m - i))
        running_h = val
        holm[idx] = min(1.0, val)
    return [round(float(x), 5) for x in bh], [round(float(x), 5) for x in holm]


def parse_ts_utc(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return None
    s = str(s).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def norm_name(s):
    if not s:
        return ""
    s = str(s).lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def load_game_results_map():
    """Load Dec 2026 final scores from game_lines.db (RO) keyed by ESPN source_event_id."""
    conn = sqlite3.connect(f"file:{os.path.join(ROOT, 'data/game_lines.db')}?mode=ro", uri=True)
    df = pd.read_sql_query(
        """
        SELECT ge.source_event_id, ge.sport, ge.game_date, ge.home, ge.away,
               gr.home_score, gr.away_score
        FROM game_events ge
        JOIN game_results gr ON ge.event_key = gr.event_key
        WHERE ge.game_date >= '2026-12-01'
          AND gr.home_score IS NOT NULL AND gr.away_score IS NOT NULL
        """,
        conn,
    )
    conn.close()
    out = {}
    for r in df.itertuples(index=False):
        if r.source_event_id:
            out[str(r.source_event_id)] = {
                "sport": r.sport, "home": r.home, "away": r.away,
                "home_score": float(r.home_score), "away_score": float(r.away_score),
            }
    return out


def grade_game_line_row(market_type, yes_sub_title, kalshi_title, ticker, line, side, gr):
    """Return 1/0/None for a game-line row graded against game_results."""
    hs, aws = gr["home_score"], gr["away_score"]
    if market_type == "total":
        if line is None or (isinstance(line, float) and math.isnan(line)):
            return None
        tl = str(kalshi_title or "").lower()
        if not ("over" in tl or "total" in tl):
            return None
        tot = hs + aws
        if abs(tot - float(line)) < 1e-9:
            return None
        yes_win = tot > float(line)
        return int(yes_win if side == "yes" else (not yes_win))

    # Match team to home/away
    st = norm_name(yes_sub_title)
    h = norm_name(gr["home"])
    a = norm_name(gr["away"])
    tside = None
    if st:
        if (st in h or h in st) and not (st in a or a in st):
            tside = "home"
        elif (st in a or a in st) and not (st in h or h in st):
            tside = "away"
        else:
            st_t, h_t, a_t = set(st.split()), set(h.split()), set(a.split())
            ho, ao = len(st_t & h_t), len(st_t & a_t)
            if ho > ao and ho > 0:
                tside = "home"
            elif ao > ho and ao > 0:
                tside = "away"
            else:
                suf = str(ticker).split("-")[-1].lower()
                if suf and len(suf) <= 5:
                    if suf == h[:len(suf)] and suf != a[:len(suf)]:
                        tside = "home"
                    elif suf == a[:len(suf)] and suf != h[:len(suf)]:
                        tside = "away"
    if tside is None:
        return None
    margin = (hs - aws) if tside == "home" else (aws - hs)
    if market_type == "moneyline":
        if margin == 0:
            return None
        yes_win = margin > 0
        return int(yes_win if side == "yes" else (not yes_win))
    if market_type == "spread":
        if line is None or (isinstance(line, float) and math.isnan(line)):
            return None
        k_line = abs(float(line))
        if abs(margin - k_line) < 1e-9:
            return None
        yes_win = margin > k_line
        return int(yes_win if side == "yes" else (not yes_win))
    return None


def load_results_jsonl():
    res = {}
    bad = 0
    path = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
    with open(path, "r", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                bad += 1
                continue
            t = o.get("ticker")
            r = o.get("result")
            if t and r in ("yes", "no"):
                res[t] = r
    return res, bad


def audit_forward_tracker(results_map):
    path = os.path.join(ROOT, "research/forward_tracker/log.jsonl")
    rows = []
    bad = 0
    skipped_posttip = 0
    with open(path, "r", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                bad += 1
                continue
            ticker = o.get("ticker")
            if ticker not in results_map:
                continue
            side = (o.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            ask = o.get("ask")
            if ask is None or not (0.01 <= float(ask) <= 0.99):
                continue
            lt = parse_ts_utc(o.get("logged_at"))
            tip = parse_ts_utc(o.get("tip"))
            if lt is not None and tip is not None and lt >= tip:
                skipped_posttip += 1
                continue
            y = 1 if results_map[ticker] == side else 0
            date_str = str(o.get("tip") or o.get("logged_at") or "")[:10]
            rows.append({
                "ticker": ticker,
                "side": side,
                "sport": str(o.get("sport") or "").lower(),
                "market": str(o.get("market") or "").lower(),
                "game_id": str(o.get("game_id") or o.get("event") or ticker),
                "date": date_str,
                "logged_at": lt.timestamp() if lt else 0.0,
                "ask": float(ask),
                "bid": float(o["bid"]) if o.get("bid") is not None else np.nan,
                "spread": float(o["spread"]) if o.get("spread") is not None else np.nan,
                "model_p": float(o["model_p"]) if o.get("model_p") is not None else np.nan,
                "cal_p": float(o["cal_p"]) if o.get("cal_p") is not None else np.nan,
                "cal_n": float(o["cal_n"]) if o.get("cal_n") is not None else np.nan,
                "cal_method": str(o.get("cal_method") or ""),
                "injury": str(o.get("injury") or ""),
                "y": y,
            })

    df_all = pd.DataFrame(rows)
    df_all.sort_values("logged_at", inplace=True)
    df_latest = df_all.drop_duplicates(subset=["ticker", "side"], keep="last").reset_index(drop=True)
    df_earliest = df_all.drop_duplicates(subset=["ticker", "side"], keep="first").reset_index(drop=True)

    no_anom = int(((df_latest["side"] == "no") & (df_latest["ask"] > 0.7) & (df_latest["model_p"] < 0.5)).sum())

    ask_bands = {
        "0.35_0.65": (0.35, 0.65),
        "0.30_0.70": (0.30, 0.70),
        "0.35_0.70": (0.35, 0.70),
        "0.65_0.80": (0.65, 0.80),
    }
    p_thresholds = [0.75, 0.80, 0.85, 0.90, 0.95]

    grid = {}
    for p_col in ["model_p", "cal_p"]:
        grid[p_col] = {}
        for bname, (lo, hi) in ask_bands.items():
            grid[p_col][bname] = {}
            sub_band = df_latest[(df_latest["ask"] >= lo) & (df_latest["ask"] <= hi) & df_latest[p_col].notna()]
            grid[p_col][bname]["all_in_band"] = eval_cell(sub_band, p_col=p_col)
            for thr in p_thresholds:
                sub = sub_band[sub_band[p_col] >= thr]
                grid[p_col][bname][f"p_ge_{int(thr*100)}"] = eval_cell(sub, p_col=p_col)

    earliest_sens = {}
    for p_col in ["model_p", "cal_p"]:
        earliest_sens[p_col] = {}
        for bname in ["0.35_0.65", "0.35_0.70"]:
            lo, hi = ask_bands[bname]
            sub_band = df_earliest[(df_earliest["ask"] >= lo) & (df_earliest["ask"] <= hi) & df_earliest[p_col].notna()]
            earliest_sens[p_col][bname] = {
                f"p_ge_{int(thr*100)}": eval_cell(sub_band[sub_band[p_col] >= thr], p_col=p_col)
                for thr in [0.80, 0.85, 0.90, 0.95]
            }

    gap_bands = [
        ("gap_15_25", 0.15, 0.25),
        ("gap_25_35", 0.25, 0.35),
        ("gap_35_plus", 0.35, 1.01),
    ]
    strat_rows = []
    for p_col in ["model_p", "cal_p"]:
        for bname in ["0.35_0.65", "0.35_0.70"]:
            lo, hi = ask_bands[bname]
            sub_b = df_latest[(df_latest["ask"] >= lo) & (df_latest["ask"] <= hi) & df_latest[p_col].notna()].copy()
            sub_b["gap"] = sub_b[p_col] - sub_b["ask"]
            for (sp, mk, sd), grp in sub_b.groupby(["sport", "market", "side"]):
                for gname, glo, ghi in gap_bands:
                    sub = grp[(grp["gap"] >= glo) & (grp["gap"] < ghi)]
                    if len(sub) < 10:
                        continue
                    m = eval_cell(sub, p_col=p_col)
                    m.update({"p_type": p_col, "ask_band": bname, "sport": sp, "market": mk, "side": sd, "gap_band": gname})
                    strat_rows.append(m)

    if strat_rows:
        g_bh, g_holm = adjust_bh_holm([r["game_p_ev_pos"] for r in strat_rows])
        d_bh, d_holm = adjust_bh_holm([r["date_p_ev_pos"] for r in strat_rows])
        for i, r in enumerate(strat_rows):
            r["game_q_bh"] = g_bh[i]
            r["game_p_holm"] = g_holm[i]
            r["date_q_bh"] = d_bh[i]
            r["date_p_holm"] = d_holm[i]

    gates = {}
    sub70 = df_latest[(df_latest["ask"] >= 0.35) & (df_latest["ask"] <= 0.70)]
    for p_col in ["model_p", "cal_p"]:
        for thr in [0.80, 0.85, 0.90]:
            base = sub70[sub70[p_col] >= thr]
            gates[f"{p_col}_ge_{int(thr*100)}_all"] = eval_cell(base, p_col=p_col)
            gates[f"{p_col}_ge_{int(thr*100)}_cal_n_ge200"] = eval_cell(base[base["cal_n"] >= 200], p_col=p_col)
            gates[f"{p_col}_ge_{int(thr*100)}_tight_spread_le03"] = eval_cell(base[base["spread"] <= 0.03], p_col=p_col)
            gates[f"{p_col}_ge_{int(thr*100)}_not_listed_inj"] = eval_cell(base[base["injury"].str.lower() == "not listed"], p_col=p_col)

    return {
        "n_raw_settled_pretip": int(len(df_all)),
        "n_unique_latest": int(len(df_latest)),
        "bad_jsonl_lines": bad,
        "skipped_posttip": skipped_posttip,
        "no_side_orientation_anomalies": no_anom,
        "grid_latest": grid,
        "earliest_sensitivity": earliest_sens,
        "stratified_family_n": len(strat_rows),
        "stratified_bh_pass_n": sum(1 for r in strat_rows if r["game_q_bh"] < 0.05 and r["date_q_bh"] < 0.05 and r["ev_per_contract"] > 0),
        "stratified_top20_by_ev": sorted(strat_rows, key=lambda x: x["ev_per_contract"], reverse=True)[:20],
        "stratified_worst10_by_ev": sorted(strat_rows, key=lambda x: x["ev_per_contract"])[:10],
        "existing_gates": gates,
    }, df_latest


def load_and_audit_quote_time_log_and_m2(results_map, game_results_map):
    snaps = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = [
        "snapshot_id", "snapshot_ts_utc", "sport", "market_type", "event_ticker",
        "game_key", "ticker", "kalshi_title", "yes_sub_title", "line",
        "game_id", "game_start_utc", "game_date_pt", "pregame",
        "yes_ask", "no_ask", "side", "ask", "ask_valid",
        "player", "team", "injury_status", "model_age_min",
        "model_p_raw", "model_p", "model_p_capped", "saturated",
    ]
    results_keys = set(results_map.keys())
    n_pregame_rows = 0
    n_graded_rows = 0

    latest_chunks = []
    m1_parts = []
    m3_parts = []
    mono_parts = []
    conv_parts = []
    n_intra_arb_snaps = 0
    intra_arb_tickers = set()

    for idx_f, p in enumerate(snaps):
        try:
            d = pd.read_parquet(p, columns=cols)
        except Exception:
            continue
        d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & (d["ask"] >= 0.01) & (d["ask"] <= 0.99)]
        n_pregame_rows += len(d)
        if len(d) == 0:
            continue
        d["side"] = d["side"].str.lower()
        d["sport"] = d["sport"].str.upper()
        d["res"] = d["ticker"].map(results_map)
        in_res = d["res"].isin(["yes", "no"])
        # Also grade game_lines (NBA/NHL/NFL/NCAAB) from game_results_map when not in results.jsonl
        is_gl = (~in_res) & d["market_type"].isin(["moneyline", "spread", "total"]) & d["game_id"].notna()
        y_arr = np.full(len(d), -1, dtype=np.int8)
        if in_res.any():
            y_arr[in_res.to_numpy()] = (d.loc[in_res, "res"] == d.loc[in_res, "side"]).astype(np.int8).to_numpy()
        if is_gl.any():
            gl_idx = np.flatnonzero(is_gl.to_numpy())
            for ii in gl_idx:
                r = d.iloc[ii]
                gid_s = str(r["game_id"]).replace(".0", "")
                gr = game_results_map.get(gid_s)
                if gr is not None:
                    gv = grade_game_line_row(r["market_type"], r["yes_sub_title"], r["kalshi_title"], r["ticker"], r["line"], r["side"], gr)
                    if gv is not None:
                        y_arr[ii] = gv
        d["y"] = y_arr
        d = d[d["y"] >= 0].copy()
        if len(d) == 0:
            continue
        n_graded_rows += len(d)
        d["date"] = d["game_date_pt"].astype(str).str[:10]
        d["game_id_str"] = d["game_id"].fillna(d["game_key"]).astype(str)

        # M2 per-snapshot scan (fast on ~5k rows)
        yr = d[d["side"] == "yes"]
        if len(yr) > 0:
            ya = yr["yes_ask"].to_numpy(dtype=np.float64)
            na = yr["no_ask"].to_numpy(dtype=np.float64)
            am = (ya > 0) & (na > 0) & ((ya + na + kalshi_fee_vec(ya) + kalshi_fee_vec(na)) < 1.0)
            if am.any():
                n_intra_arb_snaps += int(am.sum())
                intra_arb_tickers.update(yr.loc[am, "ticker"].tolist())

        dl = d[d["line"].notna()].copy()
        if len(dl) > 0:
            dl["entity"] = dl["player"].fillna(dl["yes_sub_title"]).fillna("").astype(str)
            dl = dl[dl["entity"] != ""]
            if len(dl) > 0:
                dl["line_f"] = dl["line"].astype(float)
                gcols = ["event_ticker", "market_type", "entity", "side"]
                dl.sort_values(gcols + ["line_f"], inplace=True)
                g = dl.groupby(gcols, sort=False)
                dl["prev_line"] = g["line_f"].shift(1)
                dl["prev_ask"] = g["ask"].shift(1)
                dl["next_line"] = g["line_f"].shift(-1)
                dl["next_ask"] = g["ask"].shift(-1)

                ym = (dl["side"] == "yes") & (dl["next_line"] > dl["line_f"]) & (dl["ask"] < dl["next_ask"] - 0.005)
                nm = (dl["side"] == "no") & (dl["prev_line"] < dl["line_f"]) & (dl["ask"] < dl["prev_ask"] - 0.005)
                if (ym | nm).any():
                    md = dl[ym | nm][["ticker", "side", "snapshot_ts_utc", "ask", "model_p", "y", "game_id_str", "date", "prev_ask", "next_ask"]].copy()
                    md["neighbor_ask"] = np.where(md["side"] == "yes", md["next_ask"], md["prev_ask"])
                    md["anom_gap"] = md["neighbor_ask"] - md["ask"]
                    mono_parts.append(md[["ticker", "side", "snapshot_ts_utc", "ask", "model_p", "y", "game_id_str", "date", "anom_gap", "neighbor_ask"]])

                h3 = (dl["prev_line"] < dl["line_f"]) & (dl["line_f"] < dl["next_line"])
                if h3.any():
                    c3 = dl[h3]
                    w = (c3["line_f"] - c3["prev_line"]) / (c3["next_line"] - c3["prev_line"])
                    interp = c3["prev_ask"] + w * (c3["next_ask"] - c3["prev_ask"])
                    cgap = interp - c3["ask"]
                    cm = cgap >= 0.05
                    if cm.any():
                        cd = c3.loc[cm, ["ticker", "side", "snapshot_ts_utc", "ask", "y", "game_id_str", "date"]].copy()
                        cd["interp_ask"] = interp[cm].to_numpy()
                        cd["cliff_gap"] = cgap[cm].to_numpy()
                        conv_parts.append(cd)

        # Keep M1 game lines
        gl = d[d["market_type"].isin(["moneyline", "spread", "total"])]
        if len(gl) > 0:
            m1_parts.append(gl[[
                "ticker", "side", "sport", "market_type", "game_id", "game_id_str", "date",
                "snapshot_ts_utc", "game_start_utc", "yes_sub_title", "kalshi_title", "line", "ask", "y"
            ]])

        # Keep M3 NBA YES props
        np_sub = d[(d["sport"] == "NBA") & (d["side"] == "yes") & (d["market_type"].isin(["prop_points", "prop_rebounds", "prop_assists", "prop_threes"]))]
        if len(np_sub) > 0:
            m3_parts.append(np_sub[[
                "ticker", "side", "sport", "market_type", "player", "team", "injury_status",
                "snapshot_ts_utc", "game_start_utc", "date", "game_id_str", "ask", "model_p", "y"
            ]])

        # Keep compact rows for latest dedup (flush every 50 files)
        latest_chunks.append(d[[
            "ticker", "side", "sport", "market_type", "game_id", "game_id_str", "date",
            "snapshot_ts_utc", "game_start_utc", "yes_sub_title", "ask", "model_p_raw", "model_p",
            "model_age_min", "saturated", "model_p_capped", "y"
        ]])
        if len(latest_chunks) >= 50:
            tmp = pd.concat(latest_chunks, ignore_index=True)
            tmp.sort_values("snapshot_ts_utc", inplace=True)
            tmp = tmp.drop_duplicates(subset=["ticker", "side"], keep="last")
            latest_chunks = [tmp]

    df_latest = pd.concat(latest_chunks, ignore_index=True)
    df_latest.sort_values("snapshot_ts_utc", inplace=True)
    df_latest = df_latest.drop_duplicates(subset=["ticker", "side"], keep="last").reset_index(drop=True)
    del latest_chunks
    gc.collect()

    ask_bands = {
        "0.35_0.65": (0.35, 0.65),
        "0.30_0.70": (0.30, 0.70),
        "0.35_0.70": (0.35, 0.70),
        "0.65_0.80": (0.65, 0.80),
    }
    grid = {}
    for p_col in ["model_p_raw", "model_p"]:
        grid[p_col] = {}
        for bname, (lo, hi) in ask_bands.items():
            grid[p_col][bname] = {}
            sub_b = df_latest[(df_latest["ask"] >= lo) & (df_latest["ask"] <= hi) & df_latest[p_col].notna()]
            grid[p_col][bname]["all_in_band"] = eval_cell(sub_b, p_col=p_col, game_col="game_id_str")
            for thr in [0.75, 0.80, 0.85, 0.90, 0.95]:
                grid[p_col][bname][f"p_ge_{int(thr*100)}"] = eval_cell(
                    sub_b[sub_b[p_col] >= thr], p_col=p_col, game_col="game_id_str"
                )

    sub70 = df_latest[(df_latest["ask"] >= 0.35) & (df_latest["ask"] <= 0.70) & df_latest["model_p"].notna()]
    qgates = {}
    for thr in [0.80, 0.85, 0.90]:
        b = sub70[sub70["model_p"] >= thr]
        qgates[f"model_p_ge_{int(thr*100)}_all"] = eval_cell(b, p_col="model_p", game_col="game_id_str")
        qgates[f"model_p_ge_{int(thr*100)}_fresh_le60m_unsat"] = eval_cell(
            b[(b["model_age_min"] <= 60) & (b["saturated"] == False) & (b["model_p_capped"] == False)],
            p_col="model_p", game_col="game_id_str",
        )

    qtl_out = {
        "n_snaps_loaded": len(snaps),
        "n_pregame_rows": int(n_pregame_rows),
        "n_graded_rows": int(n_graded_rows),
        "n_unique_graded_latest": int(len(df_latest)),
        "grid_latest": grid,
        "quality_gates": qgates,
    }

    # Finalize M2
    mono_df = pd.concat(mono_parts, ignore_index=True) if mono_parts else pd.DataFrame(columns=["ticker", "side", "snapshot_ts_utc", "ask", "model_p", "y", "game_id_str", "date", "anom_gap", "neighbor_ask"])
    conv_df = pd.concat(conv_parts, ignore_index=True) if conv_parts else pd.DataFrame(columns=["ticker", "side", "snapshot_ts_utc", "ask", "y", "game_id_str", "date", "interp_ask", "cliff_gap"])
    mono_u = mono_df.sort_values("snapshot_ts_utc").drop_duplicates(subset=["ticker", "side"], keep="first") if len(mono_df) else mono_df
    conv_u = conv_df.sort_values("snapshot_ts_utc").drop_duplicates(subset=["ticker", "side"], keep="first") if len(conv_df) else conv_df

    m2_out = {
        "n_intra_strike_arb_snaps": n_intra_arb_snaps,
        "n_intra_strike_arb_unique": len(intra_arb_tickers),
        "monotonicity_total_snaps": int(len(mono_df)),
        "monotonicity_unique_all": eval_cell(mono_u, p_col="model_p", game_col="game_id_str"),
        "monotonicity_unique_ask_0.35_0.65": eval_cell(
            mono_u[(mono_u["ask"] >= 0.35) & (mono_u["ask"] <= 0.65)], p_col="model_p", game_col="game_id_str"
        ),
        "monotonicity_unique_ask_0.30_0.70": eval_cell(
            mono_u[(mono_u["ask"] >= 0.30) & (mono_u["ask"] <= 0.70)], p_col="model_p", game_col="game_id_str"
        ),
        "monotonicity_unique_gap_ge05": eval_cell(
            mono_u[mono_u["anom_gap"] >= 0.05], p_col="model_p", game_col="game_id_str"
        ),
        "monotonicity_liquid_neighbor_le94_ask_0.35_0.65": eval_cell(
            mono_u[(mono_u["ask"] >= 0.35) & (mono_u["ask"] <= 0.65) & (mono_u["neighbor_ask"] <= 0.94)],
            p_col="model_p", game_col="game_id_str",
        ),
        "convexity_cliff_ge05_all": eval_cell(conv_u, p_col="interp_ask", game_col="game_id_str"),
        "convexity_cliff_ge05_ask_0.35_0.65": eval_cell(
            conv_u[(conv_u["ask"] >= 0.35) & (conv_u["ask"] <= 0.65)], p_col="interp_ask", game_col="game_id_str"
        ),
        "convexity_cliff_ge10_ask_0.35_0.65": eval_cell(
            conv_u[(conv_u["ask"] >= 0.35) & (conv_u["ask"] <= 0.65) & (conv_u["cliff_gap"] >= 0.10)],
            p_col="interp_ask", game_col="game_id_str",
        ),
        "convexity_cliff_ge05_ask_0.30_0.70": eval_cell(
            conv_u[(conv_u["ask"] >= 0.30) & (conv_u["ask"] <= 0.70)], p_col="interp_ask", game_col="game_id_str"
        ),
    }

    df_m1 = pd.concat(m1_parts, ignore_index=True) if m1_parts else pd.DataFrame()
    df_m3 = pd.concat(m3_parts, ignore_index=True) if m3_parts else pd.DataFrame()
    return qtl_out, m2_out, df_m1, df_m3, df_latest


def audit_real_kalshi_combos(results_map):
    path = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
    leg_rows = []
    n_records = 0
    with open(path, "r", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_records += 1
            placed_at = str(o.get("placed_at") or "")[:10]
            legs = []
            if isinstance(o.get("legs"), list) and o["legs"]:
                legs = o["legs"]
            elif o.get("legs_file") and os.path.exists(os.path.join(ROOT, o["legs_file"])):
                try:
                    with open(os.path.join(ROOT, o["legs_file"])) as lf:
                        ld = json.load(lf)
                    if isinstance(ld, list):
                        legs = ld
                    elif isinstance(ld, dict):
                        legs = ld.get("legs") or ld.get("rows") or []
                except Exception:
                    pass
            for lg in legs:
                if not isinstance(lg, dict):
                    continue
                ticker = lg.get("ticker") or lg.get("kalshi_ticker")
                if not ticker or ticker not in results_map:
                    continue
                side = (lg.get("side") or "yes").lower()
                if side not in ("yes", "no"):
                    continue
                # CoS-066: ask_at_place is the YES quote even on NO legs; use the bought-side ask.
                ask = leg_side_ask(lg)
                if ask is None:
                    continue
                ask = float(ask)
                if ask > 1.0:
                    ask = ask / 100.0
                if not (0.01 <= ask <= 0.99):
                    continue
                mp = lg.get("model_p") or lg.get("hit_prob") or lg.get("p_model")
                cp = lg.get("cal_p") or lg.get("blend_p") or lg.get("alt_cal_p")
                y = 1 if results_map[ticker] == side else 0
                leg_rows.append({
                    "ticker": ticker,
                    "side": side,
                    "game_id": str(lg.get("game_id") or lg.get("event") or (ticker.split("-")[1] if "-" in ticker else ticker)),
                    "date": placed_at or "unknown",
                    "ask": ask,
                    "model_p": float(mp) if mp is not None else np.nan,
                    "cal_p": float(cp) if cp is not None else np.nan,
                    "y": y,
                })
    if not leg_rows:
        return {"n_records": n_records, "n_graded_legs": 0}
    df = pd.DataFrame(leg_rows)
    df_u = df.drop_duplicates(subset=["ticker", "side"], keep="last").reset_index(drop=True)
    return {
        "n_records": n_records,
        "n_graded_leg_instances": int(len(df)),
        "n_unique_graded_legs": int(len(df_u)),
        "ask_quantiles_unique": {str(q): round(float(df_u["ask"].quantile(q)), 4) for q in [0.05, 0.25, 0.50, 0.75, 0.95]},
        "unique_all": eval_cell(df_u, p_col="model_p"),
        "unique_ask_0.35_0.70": eval_cell(df_u[(df_u["ask"] >= 0.35) & (df_u["ask"] <= 0.70)], p_col="model_p"),
        "unique_ask_0.35_0.65": eval_cell(df_u[(df_u["ask"] >= 0.35) & (df_u["ask"] <= 0.65)], p_col="model_p"),
        "unique_ask_0.35_0.70_model_ge85": eval_cell(df_u[(df_u["ask"] >= 0.35) & (df_u["ask"] <= 0.70) & (df_u["model_p"] >= 0.85)], p_col="model_p"),
        "unique_ask_0.35_0.70_cal_ge85": eval_cell(df_u[(df_u["ask"] >= 0.35) & (df_u["ask"] <= 0.70) & (df_u["cal_p"] >= 0.85)], p_col="cal_p"),
        "unique_ask_gt_0.85": eval_cell(df_u[df_u["ask"] > 0.85], p_col="model_p"),
    }


def audit_multiseason_and_master():
    out = {}

    fbq_path = os.path.join(ROOT, "research/freebuff_runs/fbq015_legs.parquet")
    df_f = pd.read_parquet(fbq_path)
    df_f["y"] = df_f["hit"].astype(int)
    df_f["game_id"] = df_f["gid"].astype(str)
    df_f["date"] = df_f["date"].astype(str).str[:10]
    fbq_res = {"n_total": int(len(df_f))}
    for bname, (lo, hi) in [("0.35_0.65", (0.35, 0.65)), ("0.35_0.70", (0.35, 0.70))]:
        sub = df_f[(df_f["ask"] >= lo) & (df_f["ask"] <= hi)].copy()
        sub["gap"] = sub["fair"] - sub["ask"]
        fbq_res[bname] = {
            "all": eval_cell(sub, p_col="fair"),
            "fair_ge_75": eval_cell(sub[sub["fair"] >= 0.75], p_col="fair"),
            "fair_ge_80": eval_cell(sub[sub["fair"] >= 0.80], p_col="fair"),
            "fair_ge_85": eval_cell(sub[sub["fair"] >= 0.85], p_col="fair"),
            "gap_ge_05": eval_cell(sub[sub["gap"] >= 0.05], p_col="fair"),
            "gap_ge_10": eval_cell(sub[sub["gap"] >= 0.10], p_col="fair"),
        }
    out["fbq015_legs"] = fbq_res

    fs_path = os.path.join(ROOT, "research/freebuff_runs/fs_nba_base.parquet")
    df_b = pd.read_parquet(fs_path, columns=[
        "gid", "date_et", "season", "market", "line", "nv_over", "po", "pu", "actual",
        "n_prior", "mean_stat", "sd_stat"
    ])
    df_b = df_b[(df_b["n_prior"] >= 5) & (df_b["sd_stat"] > 0.5) & df_b["nv_over"].notna() & df_b["actual"].notna()].copy()
    z = (df_b["mean_stat"] - df_b["line"]) / df_b["sd_stat"]
    vec_erf = np.vectorize(math.erf)
    df_b["raw_norm_p_over"] = 0.5 * (1.0 + vec_erf(z / math.sqrt(2.0)))
    df_b["y_over"] = (df_b["actual"] > df_b["line"]).astype(int)
    df_b["game_id"] = df_b["gid"].astype(str)
    df_b["date"] = df_b["date_et"].astype(str).str[:10]
    fs_res = {"n_total": int(len(df_b))}
    for bname, (lo, hi) in [("0.35_0.65", (0.35, 0.65)), ("0.35_0.70", (0.35, 0.70))]:
        sub = df_b[(df_b["nv_over"] >= lo) & (df_b["nv_over"] <= hi)]
        fs_res[bname] = {
            "all": eval_cell(sub, p_col="raw_norm_p_over", ask_col="nv_over", y_col="y_over"),
            **{
                f"raw_p_ge_{int(thr*100)}": eval_cell(
                    sub[sub["raw_norm_p_over"] >= thr], p_col="raw_norm_p_over", ask_col="nv_over", y_col="y_over"
                )
                for thr in [0.75, 0.80, 0.85, 0.90, 0.95]
            },
        }
    out["fs_nba_base_raw_normal_oos"] = fs_res

    conn = sqlite3.connect(f"file:{os.path.join(ROOT, 'data/master.db')}?mode=ro", uri=True)
    df_fc = pd.read_sql_query(
        """
        SELECT league, model, event_id, market, prob, nv_prob, close_nv, y, locked_at, start_utc
        FROM forecasts
        WHERE y IS NOT NULL AND prob IS NOT NULL AND nv_prob IS NOT NULL
          AND locked_at < start_utc
        """,
        conn,
    )
    df_fc["game_id"] = df_fc["event_id"].astype(str)
    df_fc["date"] = df_fc["start_utc"].astype(str).str[:10]
    fc_res = {"n_total": int(len(df_fc))}
    for bname, (lo, hi) in [("0.35_0.65", (0.35, 0.65)), ("0.35_0.70", (0.35, 0.70))]:
        sub = df_fc[(df_fc["nv_prob"] >= lo) & (df_fc["nv_prob"] <= hi)]
        fc_res[bname] = {
            "all": eval_cell(sub, p_col="prob", ask_col="nv_prob"),
            **{
                f"prob_ge_{int(thr*100)}": eval_cell(sub[sub["prob"] >= thr], p_col="prob", ask_col="nv_prob")
                for thr in [0.75, 0.80, 0.85, 0.90, 0.95]
            },
        }
    out["master_db_forecasts"] = fc_res

    cur = conn.cursor()
    pl_rows = []
    for r in cur.execute(
        """
        SELECT p.league, p.event_id, p.market, p.selection, p.venue_implied, p.fair_prob,
               p.model_prob, p.blended_prob, p.confidence, p.flags, p.shown_at, s.payload
        FROM pick_log p
        JOIN pick_settlement s ON p.id = s.pick_id
        WHERE p.venue = 'Kalshi' AND p.venue_implied BETWEEN 0.30 AND 0.80
        """
    ):
        try:
            sp = json.loads(r[11]) if r[11] else {}
        except Exception:
            continue
        if sp.get("grading_status") != "settled" or sp.get("profit") is None:
            continue
        prof = float(sp["profit"])
        if prof > 0:
            y = 1
        elif prof < 0:
            y = 0
        else:
            continue
        flags_str = str(r[9] or "")
        pl_rows.append({
            "league": str(r[0] or ""),
            "game_id": str(r[1] or ""),
            "market": str(r[2] or ""),
            "ask": float(r[4]),
            "fair_prob": float(r[5]) if r[5] is not None else np.nan,
            "model_prob": float(r[6]) if r[6] is not None else np.nan,
            "blended_prob": float(r[7]) if r[7] is not None else np.nan,
            "confidence": str(r[8] or ""),
            "stale_flag": "stale" in flags_str.lower(),
            "date": str(r[10] or "")[:10],
            "y": y,
        })
    conn.close()
    if pl_rows:
        df_pl = pd.DataFrame(pl_rows).drop_duplicates(
            subset=["game_id", "market", "ask", "blended_prob"], keep="last"
        )
        pl_res = {"n_settled_030_080": int(len(df_pl))}
        sub70 = df_pl[(df_pl["ask"] >= 0.35) & (df_pl["ask"] <= 0.70)]
        for pcol in ["model_prob", "blended_prob", "fair_prob"]:
            subp = sub70[sub70[pcol].notna()]
            pl_res[pcol] = {
                f"ge_{int(thr*100)}": eval_cell(subp[subp[pcol] >= thr], p_col=pcol)
                for thr in [0.75, 0.80, 0.85, 0.90, 0.95]
            }
        pl_res["stale_flag_blended_ge80"] = eval_cell(
            sub70[sub70["stale_flag"] & (sub70["blended_prob"] >= 0.80)], p_col="blended_prob"
        )
        pl_res["high_conf_blended_ge80"] = eval_cell(
            sub70[(sub70["confidence"].str.lower() == "high") & (sub70["blended_prob"] >= 0.80)], p_col="blended_prob"
        )
        out["master_db_kalshi_pick_log"] = pl_res
    else:
        out["master_db_kalshi_pick_log"] = {"n_settled_030_080": 0}

    conf_summary = {}
    for fn, label in [
        ("research/freebuff_runs/fbq312_late_lineup_conformal_abstain_residual_logit_nba_nhl_port.json", "FBQ-312"),
        ("research/freebuff_runs/fbq313_nfl_prekickoff_conformal_ticket_architecture_singles_vs_combos.json", "FBQ-313"),
        ("research/freebuff_runs/fbq314_focal_asymmetric_residual_market_logit_conformal_abstain.json", "FBQ-314"),
    ]:
        p = os.path.join(ROOT, fn)
        if os.path.exists(p):
            try:
                with open(p) as f:
                    d = json.load(f)
                conf_summary[label] = {
                    "verdict": d.get("verdict") or d.get("gate_verdict"),
                    "edge_gate": d.get("edge_gate") if "edge_gate" in d else d.get("EDGE"),
                    "deployable_fix": d.get("deployable_fix_gate") if "deployable_fix_gate" in d else d.get("DEPLOYABLE_FIX"),
                }
            except Exception as e:
                conf_summary[label] = {"error": str(e)}
    out["existing_conformal_studies"] = conf_summary
    return out


def audit_m1_stale_vs_dk(df_snap_graded):
    gl = df_snap_graded[df_snap_graded["market_type"].isin(["moneyline", "spread", "total"])].copy()
    if len(gl) == 0:
        return {"n_matched": 0}
    gl["game_id_clean"] = gl["game_id"].dropna().astype(str).str.replace(r"\.0$", "", regex=True)
    gl = gl[gl["game_id_clean"].notna() & (gl["game_id_clean"] != "")].copy()
    gids = sorted(gl["game_id_clean"].unique().tolist())

    conn = sqlite3.connect(f"file:{os.path.join(ROOT, 'data/game_lines.db')}?mode=ro", uri=True)
    ev_df = pd.read_sql_query(
        "SELECT event_key, sport, game_date, home, away, source_event_id FROM game_events WHERE game_date >= '2026-12-01'",
        conn,
    )
    ev_df["source_event_id"] = ev_df["source_event_id"].astype(str)
    ev_map = ev_df.set_index("source_event_id").to_dict(orient="index")

    matched_keys = [ev_map[g]["event_key"] for g in gids if g in ev_map]
    if not matched_keys:
        conn.close()
        return {"n_matched": 0, "note": "No game_id overlap with game_events"}

    dk_chunks = []
    for i in range(0, len(matched_keys), 400):
        chunk = matched_keys[i : i + 400]
        ph = ",".join(["?"] * len(chunk))
        q = f"""
            SELECT event_key, market, line, home_price, away_price, over_price, under_price, fetched_at
            FROM game_lines
            WHERE book_or_source = 'DraftKings' AND event_key IN ({ph})
        """
        dk_chunks.append(pd.read_sql_query(q, conn, params=chunk))
    conn.close()
    dk = pd.concat(dk_chunks, ignore_index=True)
    dk["dk_ts_s"] = pd.to_datetime(dk["fetched_at"], utc=True, errors="coerce").astype("int64") // 10**9
    dk = dk[dk["dk_ts_s"] > 0].copy()

    # Pre-devig DK rows once (vectorized!)
    def vec_imp(arr):
        a = np.asarray(arr, dtype=np.float64)
        out = np.full_like(a, np.nan)
        pos = a > 0
        neg = a < 0
        out[pos] = 100.0 / (a[pos] + 100.0)
        out[neg] = (-a[neg]) / (-a[neg] + 100.0)
        return out

    ih = vec_imp(dk["home_price"])
    ia = vec_imp(dk["away_price"])
    sh = ih + ia
    dk["p_home"] = np.where(sh > 0, ih / sh, np.nan)
    dk["p_away"] = np.where(sh > 0, ia / sh, np.nan)
    io = vec_imp(dk["over_price"])
    iu = vec_imp(dk["under_price"])
    so = io + iu
    dk["p_over"] = np.where(so > 0, io / so, np.nan)
    dk["p_under"] = np.where(so > 0, iu / so, np.nan)
    dk["line_r"] = np.round(pd.to_numeric(dk["line"], errors="coerce") * 2.0) / 2.0

    # Index DK arrays by (event_key, market, line_r) for O(log M) searchsorted!
    dk_ml = {}
    for ek, grp in dk[dk["market"] == "moneyline"].groupby("event_key", sort=False):
        g2 = grp[grp["p_home"].notna()].sort_values("dk_ts_s")
        if len(g2):
            dk_ml[ek] = (g2["dk_ts_s"].to_numpy(), g2["p_home"].to_numpy(), g2["p_away"].to_numpy())

    dk_tot = {}
    for (ek, lr), grp in dk[dk["market"] == "total"].groupby(["event_key", "line_r"], sort=False):
        g2 = grp[grp["p_over"].notna()].sort_values("dk_ts_s")
        if len(g2):
            dk_tot[(ek, float(lr))] = (g2["dk_ts_s"].to_numpy(), g2["p_over"].to_numpy(), g2["p_under"].to_numpy())

    dk_spr = {}
    for (ek, lr), grp in dk[dk["market"] == "spread"].groupby(["event_key", "line_r"], sort=False):
        g2 = grp[grp["p_home"].notna()].sort_values("dk_ts_s")
        if len(g2):
            dk_spr[(ek, float(lr))] = (g2["dk_ts_s"].to_numpy(), g2["p_home"].to_numpy(), g2["p_away"].to_numpy())

    # Cache team side matching per (ticker, gid)
    tside_cache = {}
    def match_team_side(sub_title, ticker, home, away):
        ck = (ticker, home, away)
        if ck in tside_cache:
            return tside_cache[ck]
        st = norm_name(sub_title)
        h = norm_name(home)
        a = norm_name(away)
        res_s = None
        if st:
            if (st in h or h in st) and not (st in a or a in st):
                res_s = "home"
            elif (st in a or a in st) and not (st in h or h in st):
                res_s = "away"
            else:
                st_toks, h_toks, a_toks = set(st.split()), set(h.split()), set(a.split())
                ho, ao = len(st_toks & h_toks), len(st_toks & a_toks)
                if ho > ao and ho > 0:
                    res_s = "home"
                elif ao > ho and ao > 0:
                    res_s = "away"
                else:
                    suf = str(ticker).split("-")[-1].lower()
                    if suf and len(suf) <= 5:
                        if suf == h[:len(suf)] and suf != a[:len(suf)]:
                            res_s = "home"
                        elif suf == a[:len(suf)] and suf != h[:len(suf)]:
                            res_s = "away"
        tside_cache[ck] = res_s
        return res_s

    gl["k_ts_s"] = pd.to_datetime(gl["snapshot_ts_utc"], utc=True, errors="coerce").astype("int64") // 10**9
    gl["tip_ts_s"] = pd.to_datetime(gl["game_start_utc"], utc=True, errors="coerce").astype("int64") // 10**9
    gl = gl[(gl["k_ts_s"] > 0) & ((gl["tip_ts_s"] <= 0) | (gl["k_ts_s"] < gl["tip_ts_s"]))].copy()

    joined = []
    for row in gl.itertuples(index=False):
        gid = row.game_id_clean
        ev = ev_map.get(gid)
        if ev is None:
            continue
        ek = ev["event_key"]
        mkt = row.market_type
        k_s = row.k_ts_s
        tip_s = row.tip_ts_s

        p_dk_live = None
        p_dk_close = None
        dk_age_min = None

        if mkt == "moneyline":
            arrs = dk_ml.get(ek)
            if arrs is None:
                continue
            tside = match_team_side(row.yes_sub_title, row.ticker, ev["home"], ev["away"])
            if tside is None:
                continue
            ts_a, ph_a, pa_a = arrs
            idx = int(np.searchsorted(ts_a, k_s, side="right")) - 1
            if idx < 0:
                continue
            dk_age_min = (k_s - ts_a[idx]) / 60.0
            if dk_age_min > 360.0:
                continue
            p_yes = ph_a[idx] if tside == "home" else pa_a[idx]
            p_dk_live = p_yes if row.side == "yes" else (1.0 - p_yes)
            cidx = (int(np.searchsorted(ts_a, tip_s, side="left")) - 1) if tip_s > 0 else (len(ts_a) - 1)
            if cidx >= 0:
                cp_yes = ph_a[cidx] if tside == "home" else pa_a[cidx]
                p_dk_close = cp_yes if row.side == "yes" else (1.0 - cp_yes)

        elif mkt == "total":
            if pd.isna(row.line):
                continue
            title_l = str(row.kalshi_title or "").lower()
            if not ("over" in title_l or "total" in title_l):
                continue
            lr = round(float(row.line) * 2.0) / 2.0
            arrs = dk_tot.get((ek, lr))
            if arrs is None:
                continue
            ts_a, po_a, pu_a = arrs
            idx = int(np.searchsorted(ts_a, k_s, side="right")) - 1
            if idx < 0:
                continue
            dk_age_min = (k_s - ts_a[idx]) / 60.0
            if dk_age_min > 360.0:
                continue
            p_dk_live = po_a[idx] if row.side == "yes" else pu_a[idx]
            cidx = (int(np.searchsorted(ts_a, tip_s, side="left")) - 1) if tip_s > 0 else (len(ts_a) - 1)
            if cidx >= 0:
                p_dk_close = po_a[cidx] if row.side == "yes" else pu_a[cidx]

        elif mkt == "spread":
            if pd.isna(row.line):
                continue
            tside = match_team_side(row.yes_sub_title, row.ticker, ev["home"], ev["away"])
            if tside is None:
                continue
            k_line = round(abs(float(row.line)) * 2.0) / 2.0
            target_lr = -k_line if tside == "home" else +k_line
            arrs = dk_spr.get((ek, target_lr))
            if arrs is None:
                continue
            ts_a, ph_a, pa_a = arrs
            idx = int(np.searchsorted(ts_a, k_s, side="right")) - 1
            if idx < 0:
                continue
            dk_age_min = (k_s - ts_a[idx]) / 60.0
            if dk_age_min > 360.0:
                continue
            p_yes = ph_a[idx] if tside == "home" else pa_a[idx]
            p_dk_live = p_yes if row.side == "yes" else (1.0 - p_yes)
            cidx = (int(np.searchsorted(ts_a, tip_s, side="left")) - 1) if tip_s > 0 else (len(ts_a) - 1)
            if cidx >= 0:
                cp_yes = ph_a[cidx] if tside == "home" else pa_a[cidx]
                p_dk_close = cp_yes if row.side == "yes" else (1.0 - cp_yes)

        if p_dk_live is None:
            continue

        joined.append({
            "ticker": row.ticker,
            "side": row.side,
            "sport": row.sport,
            "market": mkt,
            "game_id": gid,
            "date": row.date,
            "snapshot_ts_utc": row.snapshot_ts_utc,
            "ask": float(row.ask),
            "p_dk_live": float(p_dk_live),
            "p_dk_close": float(p_dk_close) if p_dk_close is not None else np.nan,
            "dk_age_min": float(dk_age_min),
            "gap_live": float(p_dk_live - float(row.ask)),
            "gap_close": float(p_dk_close - float(row.ask)) if p_dk_close is not None else np.nan,
            "y": int(row.y),
        })

    if not joined:
        return {"n_matched_snaps": 0}

    df_j = pd.DataFrame(joined)
    df_j.sort_values("snapshot_ts_utc", inplace=True)
    df_latest = df_j.drop_duplicates(subset=["ticker", "side"], keep="last").reset_index(drop=True)

    res = {
        "n_matched_snaps": int(len(df_j)),
        "n_unique_latest": int(len(df_latest)),
        "markets_matched": df_latest["market"].value_counts().to_dict(),
        "sports_matched": df_latest["sport"].value_counts().to_dict(),
        "odds_hist_dec2026_overlap": 0,
        "odds_hist_note": "odds_hist.db prop_lines ends 2026-04-12 (NBA), 2026-10-21 (NHL), 2026-01-04 (NFL); zero Dec 2026 prop overlap.",
        "latest_pretip_grid": {},
        "first_trigger_grid": {},
        "fresh_dk_le30m_first_trigger": {},
    }

    for bname, (lo, hi) in [("0.35_0.65", (0.35, 0.65)), ("0.30_0.70", (0.30, 0.70))]:
        res["latest_pretip_grid"][bname] = {}
        res["first_trigger_grid"][bname] = {}
        res["fresh_dk_le30m_first_trigger"][bname] = {}

        sub_l = df_latest[(df_latest["ask"] >= lo) & (df_latest["ask"] <= hi)]
        res["latest_pretip_grid"][bname]["all"] = eval_cell(sub_l, p_col="p_dk_live")

        for gthr in [0.05, 0.08, 0.10, 0.15, 0.20]:
            k = f"gap_ge_{int(round(gthr*100)):02d}"
            s1 = sub_l[sub_l["gap_live"] >= gthr]
            m1 = eval_cell(s1, p_col="p_dk_live")
            if len(s1) > 0:
                m1["mean_gap_live"] = round(float(s1["gap_live"].mean()), 4)
                m1["mean_gap_close"] = round(float(s1["gap_close"].mean()), 4) if s1["gap_close"].notna().any() else None
            res["latest_pretip_grid"][bname][k] = m1

            s_all = df_j[(df_j["ask"] >= lo) & (df_j["ask"] <= hi) & (df_j["gap_live"] >= gthr)]
            s_first = s_all.drop_duplicates(subset=["ticker", "side"], keep="first")
            m2 = eval_cell(s_first, p_col="p_dk_live")
            if len(s_first) > 0:
                m2["mean_gap_live"] = round(float(s_first["gap_live"].mean()), 4)
                m2["mean_gap_close"] = round(float(s_first["gap_close"].mean()), 4) if s_first["gap_close"].notna().any() else None
                m2["median_dk_age_min"] = round(float(s_first["dk_age_min"].median()), 1)
            res["first_trigger_grid"][bname][k] = m2

            s_fresh = s_all[s_all["dk_age_min"] <= 30.0].drop_duplicates(subset=["ticker", "side"], keep="first")
            m3 = eval_cell(s_fresh, p_col="p_dk_live")
            if len(s_fresh) > 0:
                m3["mean_gap_live"] = round(float(s_fresh["gap_live"].mean()), 4)
                m3["mean_gap_close"] = round(float(s_fresh["gap_close"].mean()), 4) if s_fresh["gap_close"].notna().any() else None
            res["fresh_dk_le30m_first_trigger"][bname][k] = m3

    ft_cells = []
    for bname in ["0.35_0.65", "0.30_0.70"]:
        for k, v in res["first_trigger_grid"][bname].items():
            if v.get("n", 0) >= 5:
                ft_cells.append((bname, k, v))
    if ft_cells:
        gbh, gholm = adjust_bh_holm([c[2]["game_p_ev_pos"] for c in ft_cells])
        dbh, dholm = adjust_bh_holm([c[2]["date_p_ev_pos"] for c in ft_cells])
        for i, (bname, k, v) in enumerate(ft_cells):
            v["game_q_bh"] = gbh[i]
            v["game_p_holm"] = gholm[i]
            v["date_q_bh"] = dbh[i]
            v["date_p_holm"] = dholm[i]

    return res


def audit_m3_nba_injury_shock(df_snap_graded):
    box_files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/box/*.json")))
    pg_rows = []
    team_name_to_abbr = {}
    for bf in box_files:
        try:
            with open(bf) as f:
                b = json.load(f)
        except Exception:
            continue
        gid = str(b.get("id") or os.path.basename(bf).replace(".json", ""))
        gdate = str(b.get("date") or "")[:10]
        for team_blk in b.get("players", []):
            tinfo = team_blk.get("team", {})
            tabbr = str(tinfo.get("abbreviation") or "").upper()
            dn = norm_name(tinfo.get("displayName") or "")
            nm = norm_name(tinfo.get("name") or "")
            if tabbr and dn:
                team_name_to_abbr[dn] = tabbr
            if tabbr and nm:
                team_name_to_abbr[nm] = tabbr
            stats_list = team_blk.get("statistics", [])
            if not stats_list:
                continue
            st0 = stats_list[0]
            names = st0.get("names") or st0.get("keys") or []
            idx_min = names.index("MIN") if "MIN" in names else -1
            idx_pts = names.index("PTS") if "PTS" in names else -1
            idx_ast = names.index("AST") if "AST" in names else -1
            idx_fg = names.index("FG") if "FG" in names else -1
            for ath in st0.get("athletes", []):
                pname = norm_name(ath.get("athlete", {}).get("displayName") or "")
                vals = ath.get("stats") or []
                if not pname or not vals:
                    continue
                def parse_num(idx):
                    if idx < 0 or idx >= len(vals):
                        return 0.0
                    v = str(vals[idx]).strip()
                    if "-" in v:
                        v = v.split("-")[1]
                    if ":" in v:
                        parts = v.split(":")
                        return float(parts[0]) + float(parts[1]) / 60.0
                    try:
                        return float(v)
                    except Exception:
                        return 0.0
                mins = parse_num(idx_min)
                pts = parse_num(idx_pts)
                ast = parse_num(idx_ast)
                fga = parse_num(idx_fg)
                if mins <= 0:
                    continue
                pg_rows.append({
                    "gid": gid, "date": gdate, "team": tabbr, "player": pname,
                    "min": mins, "usage": pts + 1.5 * ast + 0.8 * fga,
                })

    df_pg = pd.DataFrame(pg_rows)
    df_pg.sort_values(["team", "player", "date", "gid"], inplace=True)
    df_pg["prior_min"] = df_pg.groupby(["team", "player"])["min"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean()
    )
    df_pg["prior_usage"] = df_pg.groupby(["team", "player"])["usage"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean()
    )
    df_pg_valid = df_pg[df_pg["prior_usage"].notna()].copy()
    team_player_hist = defaultdict(list)
    for r in df_pg_valid.itertuples(index=False):
        team_player_hist[r.team].append((r.date, r.player, r.prior_usage, r.prior_min))

    def get_top2_prior(team, game_date):
        latest = {}
        for d, pl, u, m in team_player_hist.get(team, []):
            if d < game_date:
                latest[pl] = (u, m)
        if len(latest) < 2:
            return set()
        by_u = sorted(latest.items(), key=lambda x: x[1][0], reverse=True)[:2]
        by_m = sorted(latest.items(), key=lambda x: x[1][1], reverse=True)[:2]
        return {x[0] for x in by_u} | {x[0] for x in by_m}

    inj_files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/injuries/2026-12-*.json")))
    inj_records = []
    corrupt_files = []
    for inf in inj_files:
        if os.path.basename(inf) == "2026-12-20.json":
            corrupt_files.append(os.path.basename(inf))
            continue
        try:
            with open(inf) as f:
                d = json.load(f)
        except Exception:
            corrupt_files.append(os.path.basename(inf))
            continue
        snap_ts = parse_ts_utc(d.get("timestamp"))
        if snap_ts is None:
            continue
        for team_entry in d.get("injuries", []):
            tname = norm_name(team_entry.get("displayName") or "")
            tabbr = team_name_to_abbr.get(tname, "")
            if not tabbr:
                continue
            for item in team_entry.get("injuries", []):
                status = str(item.get("status") or "").strip().lower()
                if status != "out":
                    continue
                ath = item.get("athlete") or {}
                pname = norm_name(ath.get("displayName") or "")
                if pname:
                    inj_records.append((snap_ts, tabbr, pname))

    nba_props = df_snap_graded[
        (df_snap_graded["sport"] == "NBA")
        & (df_snap_graded["market_type"].isin(["prop_points", "prop_rebounds", "prop_assists", "prop_threes"]))
        & (df_snap_graded["side"] == "yes")
    ].copy()

    if len(nba_props) == 0:
        return {"n_nba_props": 0}

    nba_props["player_norm"] = nba_props["player"].apply(norm_name)
    nba_props["team_u"] = nba_props["team"].fillna("").astype(str).str.upper()
    nba_props["k_ts"] = pd.to_datetime(nba_props["snapshot_ts_utc"], utc=True, errors="coerce")
    nba_props["tip_ts"] = pd.to_datetime(nba_props["game_start_utc"], utc=True, errors="coerce")

    game_team_shocks = {}
    for (tu, gd, tip_ts), _ in nba_props.groupby(["team_u", "date", "tip_ts"]):
        if not tu or pd.isna(tip_ts):
            continue
        top2 = get_top2_prior(tu, gd)
        if not top2:
            continue
        earliest_out_ts = None
        out_stars = set()
        for its, itm, ipl in inj_records:
            if itm != tu or ipl not in top2:
                continue
            dt_h = (tip_ts.to_pydatetime() - its).total_seconds() / 3600.0
            if 0.0 < dt_h <= 24.0:
                out_stars.add(ipl)
                if earliest_out_ts is None or its < earliest_out_ts:
                    earliest_out_ts = its
        if out_stars:
            game_team_shocks[(tu, gd)] = (earliest_out_ts, sorted(out_stars))

    nba_props["has_star_out"] = [
        (r.team_u, r.date) in game_team_shocks and r.player_norm not in game_team_shocks[(r.team_u, r.date)][1]
        for r in nba_props.itertuples(index=False)
    ]
    nba_props["star_out_ts"] = [
        game_team_shocks[(r.team_u, r.date)][0] if (r.team_u, r.date) in game_team_shocks else pd.NaT
        for r in nba_props.itertuples(index=False)
    ]
    nba_props["active_teammate"] = nba_props["injury_status"].fillna("").str.lower().isin(["not listed", "", "active", "probable"])
    nba_latest = nba_props.sort_values("snapshot_ts_utc").drop_duplicates(subset=["ticker", "side"], keep="last")

    res = {
        "n_box_games": len(box_files),
        "n_injury_files_loaded": len(inj_files) - len(corrupt_files),
        "corrupt_injury_files_skipped": corrupt_files,
        "n_team_game_star_out_shocks": len(game_team_shocks),
        "latest_pretip": {},
        "staleness_timing_0.35_0.65": {},
    }

    for bname, (lo, hi) in [("0.35_0.65", (0.35, 0.65)), ("0.30_0.70", (0.30, 0.70))]:
        sub = nba_latest[(nba_latest["ask"] >= lo) & (nba_latest["ask"] <= hi) & nba_latest["active_teammate"]]
        res["latest_pretip"][bname] = {
            "star_out_teammate_yes": eval_cell(sub[sub["has_star_out"]], p_col="model_p", game_col="game_id_str"),
            "no_star_out_baseline": eval_cell(sub[~sub["has_star_out"]], p_col="model_p", game_col="game_id_str"),
            "star_out_and_model_ge70": eval_cell(sub[sub["has_star_out"] & (sub["model_p"] >= 0.70)], p_col="model_p", game_col="game_id_str"),
        }

    shock_snaps = nba_props[
        nba_props["has_star_out"] & nba_props["active_teammate"]
        & (nba_props["ask"] >= 0.35) & (nba_props["ask"] <= 0.65)
        & nba_props["star_out_ts"].notna()
    ].copy()
    if len(shock_snaps) > 0:
        shock_snaps["min_after_inj"] = (shock_snaps["k_ts"] - pd.to_datetime(shock_snaps["star_out_ts"], utc=True)).dt.total_seconds() / 60.0
        for label, mask in [
            ("before_inj_ts", shock_snaps["min_after_inj"] < 0),
            ("within_60m_after_inj", (shock_snaps["min_after_inj"] >= 0) & (shock_snaps["min_after_inj"] <= 60)),
            ("gt_60m_after_inj", shock_snaps["min_after_inj"] > 60),
        ]:
            s = shock_snaps[mask].sort_values("snapshot_ts_utc").drop_duplicates(subset=["ticker", "side"], keep="first")
            res["staleness_timing_0.35_0.65"][label] = eval_cell(s, p_col="model_p", game_col="game_id_str")

    return res


def audit_m4_lineup_goalie_rest(df_snap_latest):
    conn_l = sqlite3.connect(f"file:{os.path.join(ROOT, 'data/lineups.db')}?mode=ro", uri=True)
    dfo = pd.read_sql_query(
        "SELECT snapshot_day, captured_at, teamAbbreviation, name, positionIdentifier, injuryStatus, gameTimeDecision FROM dfo_lines WHERE snapshot_day >= '2026-12-01' AND groupIdentifier = 'g'",
        conn_l,
    )
    conn_l.close()
    dfo["cap_ts"] = pd.to_datetime(dfo["captured_at"], utc=True, errors="coerce")

    nhl_snaps = df_snap_latest[df_snap_latest["sport"] == "NHL"].copy()
    nhl_snaps["tip_ts"] = pd.to_datetime(nhl_snaps["game_start_utc"], utc=True, errors="coerce")
    nhl_games = nhl_snaps[["game_id_str", "date", "tip_ts"]].drop_duplicates()
    n_pretip_dfo = 0
    n_posttip_dfo = 0
    for r in nhl_games.itertuples(index=False):
        if pd.isna(r.tip_ts):
            continue
        day_dfo = dfo[dfo["snapshot_day"] == r.date]
        if len(day_dfo) == 0:
            continue
        if (day_dfo["cap_ts"] < r.tip_ts).any():
            n_pretip_dfo += 1
        else:
            n_posttip_dfo += 1

    conn_g = sqlite3.connect(f"file:{os.path.join(ROOT, 'data/game_lines.db')}?mode=ro", uri=True)
    evs = pd.read_sql_query(
        "SELECT event_key, sport, game_date, home, away, source_event_id FROM game_events WHERE game_date >= '2026-11-20' ORDER BY game_date",
        conn_g,
    )
    conn_g.close()

    last_played = {}
    rest_map = {}
    for r in evs.itertuples(index=False):
        gd = datetime.strptime(str(r.game_date)[:10], "%Y-%m-%d").date()
        hk = (r.sport, r.home)
        ak = (r.sport, r.away)
        h_rest = (gd - last_played[hk]).days - 1 if hk in last_played else None
        a_rest = (gd - last_played[ak]).days - 1 if ak in last_played else None
        if r.source_event_id:
            rest_map[str(r.source_event_id)] = (h_rest, a_rest, r.home, r.away)
        last_played[hk] = gd
        last_played[ak] = gd

    gl = df_snap_latest[df_snap_latest["market_type"].isin(["moneyline", "spread"])].copy()
    gl["gid_c"] = gl["game_id"].dropna().astype(str).str.replace(r"\.0$", "", regex=True)

    rest_rows = []
    for r in gl.itertuples(index=False):
        if r.gid_c not in rest_map:
            continue
        hr, ar, hn, an = rest_map[r.gid_c]
        if hr is None or ar is None:
            continue
        st = norm_name(r.yes_sub_title)
        h = norm_name(hn)
        a = norm_name(an)
        if st and (st in h or h in st) and not (st in a or a in st):
            tside = "home"
        elif st and (st in a or a in st) and not (st in h or h in st):
            tside = "away"
        else:
            continue
        bet_home = (tside == "home" and r.side == "yes") or (tside == "away" and r.side == "no")
        team_rest = hr if bet_home else ar
        opp_rest = ar if bet_home else hr
        rest_rows.append({
            "sport": r.sport,
            "market": r.market_type,
            "game_id": r.gid_c,
            "date": r.date,
            "ask": float(r.ask),
            "model_p": float(r.model_p) if pd.notna(r.model_p) else np.nan,
            "team_rest": team_rest,
            "opp_rest": opp_rest,
            "opp_b2b_team_rested": (opp_rest == 0) and (team_rest >= 1),
            "rest_diff_ge2": (team_rest - opp_rest) >= 2,
            "y": int(r.y),
        })

    df_r = pd.DataFrame(rest_rows)
    rest_res = {}
    if len(df_r) > 0:
        for bname, (lo, hi) in [("0.35_0.65", (0.35, 0.65)), ("0.30_0.70", (0.30, 0.70))]:
            sub = df_r[(df_r["ask"] >= lo) & (df_r["ask"] <= hi)]
            rest_res[bname] = {
                "opp_b2b_team_rested_all_sports": eval_cell(sub[sub["opp_b2b_team_rested"]], p_col="model_p"),
                "rest_diff_ge2_all_sports": eval_cell(sub[sub["rest_diff_ge2"]], p_col="model_p"),
                "opp_b2b_nba": eval_cell(sub[sub["opp_b2b_team_rested"] & (sub["sport"] == "NBA")], p_col="model_p"),
                "opp_b2b_nhl": eval_cell(sub[sub["opp_b2b_team_rested"] & (sub["sport"] == "NHL")], p_col="model_p"),
                "opp_b2b_ncaab": eval_cell(sub[sub["opp_b2b_team_rested"] & (sub["sport"] == "NCAAB")], p_col="model_p"),
            }

    return {
        "dfo_lines_dec2026_rows": int(len(dfo)),
        "dfo_lines_max_day": str(dfo["snapshot_day"].max()) if len(dfo) else None,
        "nhl_dec2026_games_in_qtl": int(len(nhl_games)),
        "nhl_games_with_pretip_dfo_goalie": n_pretip_dfo,
        "nhl_games_with_only_posttip_dfo_goalie": n_posttip_dfo,
        "goalie_data_gap_note": "data/lineups.db dfo_lines stopped capturing after 2026-12-11 and captures at 02:00-04:04 UTC next day (post-puck-drop for East Coast games); no live pre-tip confirmed starter goalie timestamp feed exists on disk for Dec 12-23.",
        "rest_edge_n_matched": int(len(df_r)),
        "rest_edge_results": rest_res,
    }


def main():
    print("Loading results.jsonl...", flush=True)
    results_map, bad_res = load_results_jsonl()
    game_results_map = load_game_results_map()
    print(f"Loaded {len(results_map)} finalized tickers (bad={bad_res}) + {len(game_results_map)} Dec 2026 game_results", flush=True)

    print("Step 1A: Auditing forward_tracker...", flush=True)
    ft_res, _ = audit_forward_tracker(results_map)

    print("Step 1B + M2: Streaming quote_time_log...", flush=True)
    qtl_res, m2_res, df_m1_snaps, df_m3_snaps, df_snap_latest = load_and_audit_quote_time_log_and_m2(results_map, game_results_map)

    print("Step 1C: Auditing real_kalshi_combos.jsonl...", flush=True)
    rkc_res = audit_real_kalshi_combos(results_map)

    print("Step 1D: Auditing multi-season OOS (fbq015, fs_nba_base, master.db RO)...", flush=True)
    ms_res = audit_multiseason_and_master()

    print("Step 2 - M1: Auditing stale Kalshi vs DraftKings live-timestamped consensus...", flush=True)
    m1_res = audit_m1_stale_vs_dk(df_m1_snaps)

    print("Step 2 - M3: Auditing NBA strictly pre-tip injury/usage-redistribution shock...", flush=True)
    m3_res = audit_m3_nba_injury_shock(df_m3_snaps)

    print("Step 2 - M4: Auditing confirmed lineup / goalie / rest-edge shock...", flush=True)
    m4_res = audit_m4_lineup_goalie_rest(df_snap_latest)

    full = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "step1_forward_tracker": ft_res,
        "step1_quote_time_log": qtl_res,
        "step1_real_kalshi_combos": rkc_res,
        "step1_multiseason_and_master": ms_res,
        "step2_m1_stale_vs_dk": m1_res,
        "step2_m2_broken_ladders": m2_res,
        "step2_m3_nba_injury_shock": m3_res,
        "step2_m4_lineup_goalie_rest": m4_res,
    }

    out_path = os.path.join(OUT_DIR, "results.json")
    with open(out_path, "w") as f:
        json.dump(full, f, indent=2)
    print(f"Wrote {out_path}", flush=True)


if __name__ == "__main__":
    main()
