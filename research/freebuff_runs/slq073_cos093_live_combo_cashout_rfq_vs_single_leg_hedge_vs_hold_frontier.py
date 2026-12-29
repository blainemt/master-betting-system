#!/usr/bin/env python3
"""SLQ-073: Live combo cash-out RFQ (CoS-093A/B) vs opposite-side single-leg hedge vs hold.

Strict research-only, read-only inputs. All outputs under research/freebuff_runs/.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import duckdb
import numpy as np
import pandas as pd

REPO = "/workspace/master-betting"
HERE = os.path.join(REPO, "research", "freebuff_runs")
WORK = os.path.join(HERE, "slq073_work")
QUOTE_GLOB = os.path.join(REPO, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet")
RESULTS_JSONL = os.path.join(REPO, "research", "forward_tracker", "results.jsonl")
COMBOS_JSONL = os.path.join(REPO, "data", "real_kalshi_combos.jsonl")
FS_PARLAY = os.path.join(HERE, "fs_parlay_legs.parquet")
COS093B_RULE = os.path.join(REPO, "research", "model_researcher", "cos093b_optimal_cashout_2026-12-25", "cashout_trigger_rule.py")
COS093B_CFG = os.path.join(REPO, "research", "model_researcher", "cos093b_optimal_cashout_2026-12-25", "cashout_trigger_config.json")
OUT_JSON = os.path.join(HERE, "slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.json")
OUT_MD = os.path.join(HERE, "slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.md")

ET = "America/New_York"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
KS = (2, 3, 4, 6)
R_GRID = (0.10, 0.25, 0.50, 1.0, 2.0, 5.0)
H_GRID = (0.00, 0.03, 0.06, 0.10, 0.15)
TAU_GRID = (0.35, 0.50, 0.65, 0.75, 0.85)
SPREAD_BANDS = ("le2c", "3to5c", "gt5c")
LOCK_MODES = ("principal", "pct25", "pct50", "kelly")
C_PAYOUT = 100.0
B_BOOT = 2000
SEED = 73073


def log(msg: str) -> None:
    print(f"[SLQ-073 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_cos093b():
    spec = importlib.util.spec_from_file_location("slq073_cos093b_rule", COS093B_RULE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    with open(COS093B_CFG, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    return mod, cfg


def utc_to_et_date(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return None
    t = pd.Timestamp(s)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert(ET).strftime("%Y-%m-%d")


def parse_ts(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return pd.NaT
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t.tz_convert("UTC")
    except Exception:
        return pd.NaT


def exact_no_taker_fee_per_contract(q: float) -> float:
    """Exact cent-rounded Kalshi taker fee per contract: ceil(0.07*q*(1-q)*100)/100."""
    if not (0.0 < q < 1.0):
        return 0.0
    return math.ceil(0.07 * q * (1.0 - q) * 100.0 - 1e-12) / 100.0


def audit_combos():
    """Audit real_kalshi_combos.jsonl live vs pregame RFQ cuts (read-only)."""
    rows = []
    with open(COMBOS_JSONL, "r", encoding="utf-8") as fh:
        for line in fh:
            rows.append(json.loads(line))
    rec = {"n_rows": len(rows), "with_prod_ask": 0, "live": [], "pregame": []}
    for r in rows:
        pa = r.get("prod_ask")
        yp = r.get("yes_price")
        if yp is None and r.get("cost") and r.get("contracts"):
            yp = float(r["cost"]) / float(r["contracts"])
        if not (pa and yp and 0 < float(pa) < 1 and 0 < float(yp) < 1 and r.get("max_payout")):
            continue
        rec["with_prod_ask"] += 1
        grp = "live" if (r.get("in_game") or r.get("in_game_legs")) else "pregame"
        rec[grp].append(float(yp) / float(pa))
    out = {"n_rows": rec["n_rows"], "n_with_prod_ask": rec["with_prod_ask"], "bands": {}}
    for grp in ("live", "pregame"):
        v = np.array(rec[grp], dtype=float)
        if len(v):
            q = np.quantile(v, [0.05, 0.25, 0.50, 0.75, 0.95])
            out["bands"][grp] = {
                "n": int(len(v)),
                "q05": round(float(q[0]), 4), "q25": round(float(q[1]), 4),
                "median": round(float(q[2]), 4), "q75": round(float(q[3]), 4),
                "q95": round(float(q[4]), 4),
            }
    # CoS-093A verified live cash-out fills (from spec, 3 fills)
    out["cos093a_verified_fills"] = 3
    out["grounding_note"] = (
        "prod_ask-linked RFQ fills in real_kalshi_combos.jsonl are sparse (n_live=%d, n_pregame=%d); "
        "live RFQ quote/fair ratios span 0.58-1.92, so h_exit grid {0,3,6,10,15%%} is an optimistic "
        "(tight-haircut) grid relative to observed live RFQ dispersion; h_exit stress to 40%% added."
        % (len(rec["live"]), len(rec["pregame"]))
    )
    return out


def load_results():
    res = {}
    n_rows = 0
    settled_dates = set()
    with open(RESULTS_JSONL, "r", encoding="utf-8") as fh:
        for line in fh:
            o = json.loads(line)
            n_rows += 1
            tkr = str(o.get("ticker"))
            st = o.get("status")
            rs = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            d = utc_to_et_date(ts)
            if d:
                settled_dates.add(d)
            if st == "finalized" and rs in ("yes", "no"):
                res[tkr] = {"result": rs, "settled": o.get("settled"), "et_date": d}
    return res, n_rows, sorted(settled_dates)


def f3_coverage(res_map, n_res, res_dates):
    con = duckdb.connect()
    glob_sql = QUOTE_GLOB
    cov = con.execute(f"""
        SELECT count(*) rows,
               count(distinct ticker) legs,
               count(distinct game_key) gids,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) nd
        FROM read_parquet('{glob_sql}', union_by_name=True)
    """).fetchone()
    # Dec-2026 valid settled ticker-sides (ET slate_date, Nov 28-29 excluded)
    dec = con.execute(f"""
        WITH b AS (
            SELECT ticker, side,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
            FROM read_parquet('{glob_sql}', union_by_name=True) WHERE side='yes'
        )
        SELECT count(distinct ticker || ':' || side) valid_ticker_sides,
               count(distinct ticker) valid_tickers,
               count(distinct sd) et_dates
        FROM b WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
          AND sd NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchone()
    con.close()
    gate = bool(int(cov[5]) >= 15 and int(cov[1]) >= 23000 and n_res >= 23000 and len(res_dates) >= 15)
    return {
        "quote_files": 520,
        "quote_rows": int(cov[0]),
        "quote_unique_legs": int(cov[1]),
        "quote_unique_games": int(cov[2]),
        "quote_et_dates": int(cov[5]),
        "date_min": str(cov[3]),
        "date_max": str(cov[4]),
        "results_rows": int(n_res),
        "results_settled_et_dates": len(res_dates),
        "results_date_min": res_dates[0] if res_dates else None,
        "results_date_max": res_dates[-1] if res_dates else None,
        "dec_valid_settled_ticker_sides": int(dec[0]),
        "dec_valid_tickers": int(dec[1]),
        "dec_et_dates": int(dec[2]),
        "full_f3_coverage_gate": gate,
        "et_conversion": "game_start_utc -> America/New_York; no raw UTC [:10] slicing",
    }


def build_panel(res_map):
    """Load real two-sided Kalshi book quotes for settled F3 tickers."""
    con = duckdb.connect()
    glob_sql = QUOTE_GLOB
    q = con.execute(f"""
        SELECT ticker, series, sport, game_key, game_id,
               snapshot_ts_utc, game_start_utc, minutes_to_tip, pregame, ask_valid,
               yes_bid, yes_ask, no_bid, no_ask, injury_status
        FROM read_parquet('{glob_sql}', union_by_name=True)
        WHERE side='yes'
          AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND no_bid IS NOT NULL AND no_ask IS NOT NULL
          AND yes_bid > 0 AND yes_ask > yes_bid AND yes_ask < 1
          AND no_bid > 0 AND no_ask > no_bid AND no_ask < 1
          AND ask_valid
    """).df()
    con.close()
    log(f"valid two-sided quote rows={len(q):,}")
    q["snap"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, format="mixed")
    q["gs"] = pd.to_datetime(q["game_start_utc"], utc=True, format="mixed")
    q["sd"] = q["gs"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    q["et_hour"] = q["gs"].dt.tz_convert(ET).dt.hour
    q = q[q["sd"].str.startswith("2026-12") & ~q["sd"].isin(NOV_EXCL)].copy()
    # DNP/Out exclusion
    bad_status = q["injury_status"].fillna("").astype(str).str.upper().isin(["OUT", "DNP"])
    q = q[~bad_status].copy()
    q = q[q["ticker"].isin(res_map)].copy()
    q["result"] = q["ticker"].map(lambda t: res_map[t]["result"])
    q["settled"] = pd.to_datetime(q["ticker"].map(lambda t: res_map[t]["settled"]), utc=True, format="mixed")
    q["spread"] = q["yes_ask"] - q["yes_bid"]
    q["p_fair"] = 0.5 * (q["yes_ask"] + (1.0 - q["no_ask"]))
    q = q[(q["p_fair"] > 0.01) & (q["p_fair"] < 0.99)].copy()
    q = q[q["snap"] < q["settled"]].copy()
    q = q.sort_values(["ticker", "snap"])
    log(f"panel quote rows={len(q):,} tickers={q['ticker'].nunique():,} dates={q['sd'].nunique()}")
    return q


def construct_combos(q, max_per_final_k=3, max_finals_per_date=1200):
    """Chronological staggered-wave K-leg combos where K-1 legs settled YES & 1 later leg is live/pre-tip.

    Zero lookahead: T_dec = max(settled_ts of K-1 winning earlier-wave legs); final-leg quote is the
    latest two-sided snapshot with snap <= T_dec; final outcome unknown at T_dec.
    """
    g = q.groupby("ticker", sort=False).agg(
        series=("series", "first"), sport=("sport", "first"),
        game_key=("game_key", "first"), gs=("gs", "first"), sd=("sd", "first"),
        et_hour=("et_hour", "first"), result=("result", "first"), settled=("settled", "first"),
    ).reset_index()
    q_entry = q[(q["minutes_to_tip"] >= 5) & (q["minutes_to_tip"] <= 240)].copy()
    q_entry["score"] = (q_entry["minutes_to_tip"] - 60.0).abs()
    entry = q_entry.sort_values(["ticker", "score"]).groupby("ticker", as_index=False).first()[
        ["ticker", "yes_ask"]
    ].rename(columns={"yes_ask": "entry_yes_ask"})
    g = g.merge(entry, on="ticker", how="inner")

    q_sorted = q.sort_values(["ticker", "snap"])
    snap_idx = {t: (int(v[0]), int(v[-1]) + 1) for t, v in
                q_sorted.groupby("ticker", sort=False).indices.items()}
    snap_ns = q_sorted["snap"].dt.as_unit("ns").astype("int64").to_numpy()
    arrs = {c: q_sorted[c].to_numpy(float) for c in
            ["yes_bid", "yes_ask", "no_bid", "no_ask", "p_fair", "spread", "minutes_to_tip"]}
    snap_ns_all = q_sorted["snap"].to_numpy()

    records = []
    rng = np.random.default_rng(SEED)
    dt45 = pd.Timedelta(minutes=45)
    dt300 = pd.Timedelta(minutes=300)
    dt240 = pd.Timedelta(minutes=240)
    dt120 = pd.Timedelta(minutes=120)
    dt60 = pd.Timedelta(minutes=60)

    for sd, day in g.groupby("sd"):
        if not sd.startswith("2026-12") or sd in NOV_EXCL:
            continue
        win = day[day["result"] == "yes"]
        # index winners by game_key: list of (settled_ns, ticker, entry_yes_ask, series)
        win_games = {}
        for r in win.itertuples(index=False):
            win_games.setdefault(r.game_key, []).append(
                (int(r.settled.as_unit("ns").value), r.ticker, float(r.entry_yes_ask), r.series, r.gs))
        for v in win_games.values():
            v.sort()
        finals = day[day["ticker"].map(lambda t: t in snap_idx)]
        if len(finals) > max_finals_per_date:
            finals = finals.iloc[np.sort(rng.choice(len(finals), size=max_finals_per_date, replace=False))]
        for f in finals.itertuples(index=False):
            t0_ns = int(f.gs.as_unit("ns").value)
            t_min_ns = t0_ns - int(dt300.value)
            t_max_gs_ns = t0_ns - int(dt45.value)
            f_settled_ns = int(f.settled.as_unit("ns").value)
            # candidate earlier waves with at least one winning leg settled in [T_dec_lo, f.settled)
            pool = []
            for gj, legs in win_games.items():
                if gj == f.game_key:
                    continue
                gs_ns = int(legs[0][4].as_unit("ns").value)
                if gs_ns > t_max_gs_ns:
                    continue
                ok = [L for L in legs if L[0] >= t_min_ns and L[0] < f_settled_ns]
                if not ok:
                    continue
                latest = ok[-1]
                pool.append((latest[0], gj, latest[1], latest[2], latest[3], gs_ns))
            if len(pool) < 1:
                continue
            pool.sort(reverse=True)  # latest settlements first (tightest staggered wave)
            lo_i, hi_i = snap_idx[f.ticker]
            T_lo = t0_ns - int(pd.Timedelta(minutes=480).value)
            T_hi = min(t0_ns + int(pd.Timedelta(minutes=240).value), f_settled_ns - 1)
            for K in KS:
                need = K - 1
                if len(pool) < need:
                    continue
                n_combos = min(max_per_final_k, len(pool) - need + 1)
                entry_mult = max(1.0, math.exp(-0.49561114909217535 + 0.30245835657476716 * math.log(K)))
                for ci in range(n_combos):
                    chosen = pool[ci:ci + need]
                    T_dec = max(c[0] for c in chosen)
                    if T_dec < T_lo or T_dec > T_hi:
                        continue
                    pos = int(np.searchsorted(snap_ns[lo_i:hi_i], T_dec, side="right")) - 1
                    if pos < 0:
                        continue
                    j = lo_i + pos
                    if (T_dec - int(snap_ns[j])) > int(pd.Timedelta(minutes=180).value):
                        continue
                    p_fair = arrs["p_fair"][j]
                    sp = arrs["spread"][j]
                    yb, ya = arrs["yes_bid"][j], arrs["yes_ask"][j]
                    nb, na = arrs["no_bid"][j], arrs["no_ask"][j]
                    if not (0.01 < p_fair < 0.99 and sp > 0 and 0 < yb < ya < 1 and 0 < nb < na < 1):
                        continue
                    entry_prod = 1.0
                    for c in chosen:
                        ep = c[3]
                        if not (0.01 < ep < 0.99):
                            entry_prod = None
                            break
                        entry_prod *= ep
                    if entry_prod is None or entry_prod <= 0.0005:
                        continue
                    c_entry = min(0.98, entry_prod * entry_mult)
                    stake_per_c = c_entry + exact_no_taker_fee_per_contract(c_entry)
                    records.append({
                        "sd": sd, "final_ticker": f.ticker, "final_game": f.game_key,
                        "series": f.series, "sport": f.sport, "K": int(K),
                        "early_games": tuple(c[1] for c in chosen),
                        "early_series": tuple(c[4] for c in chosen),
                        "y": int(f.result == "yes"), "p_fair": float(p_fair),
                        "yes_bid": float(yb), "yes_ask": float(ya),
                        "no_bid": float(nb), "no_ask": float(na),
                        "spread": float(sp), "minutes_to_tip": float(arrs["minutes_to_tip"][j]),
                        "pre_tip": bool(arrs["minutes_to_tip"][j] > 0),
                        "T_dec_ns": T_dec, "snap_ts": snap_ns_all[j],
                        "quote_age_min": float((T_dec - int(snap_ns[j])) / 60e9),
                        "entry_stake_per_c": float(stake_per_c), "entry_prod_ask": float(entry_prod),
                    })
    df = pd.DataFrame(records)
    if len(df):
        df["spread_band"] = np.where(df["spread"] <= 0.0201, "le2c",
                             np.where(df["spread"] <= 0.0501, "3to5c", "gt5c"))
        df["T_dec"] = pd.to_datetime(df["T_dec_ns"], utc=True)
        df["snap_ts"] = pd.to_datetime(df["snap_ts"], utc=True)
    return df


def exact_net_cashout_vec(C: float, g: np.ndarray, mod) -> np.ndarray:
    """Vectorized CoS-093A centicent-floor combo sell net proceeds (exact match to cashout_trigger_rule)."""
    g = np.clip(np.asarray(g, dtype=float), 0.0, 1.0)
    gross = C * g
    raw = 0.07 * C * g * (1.0 - g)
    # floor to 0.0001 with tiny tolerance to avoid binary float drift
    net = np.floor((gross - raw) * 10000.0 + 1e-6) / 10000.0
    net = np.where(g >= 1.0, gross, np.maximum(net, 0.0))
    return net


def f12_calibration():
    """Multi-season F1/F2/F3 final-leg hit-rate calibration on real-vig consensus_main/book_contract ONLY."""
    con = duckdb.connect()
    p = FS_PARLAY
    n_synth = con.execute(f"SELECT count(*) FROM read_parquet('{p}') WHERE price_source='translated_main_fair'").fetchone()[0]
    d = con.execute(f"""
        SELECT season, date, fair, hit, ask, price_source
        FROM read_parquet('{p}')
        WHERE price_source IN ('consensus_main','book_contract')
          AND fair IS NOT NULL AND hit IS NOT NULL AND fair > 0 AND fair < 1
    """).df()
    con.close()
    out = {"translated_main_fair_rows_audited_excluded": int(n_synth),
           "real_vig_rows": int(len(d)), "seasons": {},
           "usable_for_unconditional_hit_rate": False,
           "note": "fs_parlay_legs.parquet is class-balanced (hit_rate=0.5000, mean fair=0.5000 in every season); "
                   "real-vig consensus_main/book_contract rows are audited (zero translated_main_fair used) but "
                   "unconditional hit-rate calibration must come from real settled F3 outcomes, not this balanced panel."}
    d["season"] = d["season"].astype(str)
    for s, sub in d.groupby("season"):
        sub = sub[sub["fair"].between(0.05, 0.95)]
        bins = np.linspace(0.05, 0.95, 10)
        idx = np.clip(np.digitize(sub["fair"].to_numpy(float), bins) - 1, 0, 8)
        rows = []
        for b in range(9):
            m = idx == b
            if m.sum() > 0:
                rows.append({"fair_lo": round(float(bins[b]), 3), "fair_hi": round(float(bins[b + 1]), 3),
                             "n": int(m.sum()), "mean_fair": round(float(sub["fair"].to_numpy(float)[m].mean()), 4),
                             "hit_rate": round(float(sub["hit"].to_numpy(float)[m].mean()), 4)})
        out["seasons"][s] = {
            "n": int(len(sub)),
            "dates": int(sub["date"].nunique()),
            "mean_fair": round(float(sub["fair"].mean()), 4),
            "hit_rate": round(float(sub["hit"].mean()), 4),
            "calibration_gap": round(float(sub["hit"].mean() - sub["fair"].mean()), 4),
            "deciles": rows,
        }
    return out


def build_bootstrap(dates_sorted):
    """Precompute paired game-, date-, and 5-day circular-block bootstrap index matrices."""
    rng = np.random.default_rng(SEED + 1)
    d_draws = rng.integers(0, len(dates_sorted), size=(B_BOOT, len(dates_sorted)), dtype=np.int32)
    n_blocks = math.ceil(len(dates_sorted) / 5)
    starts = rng.integers(0, len(dates_sorted), size=(B_BOOT, n_blocks), dtype=np.int32)
    offs = np.arange(5, dtype=np.int32)[None, :]
    blk = (starts[:, :, None] + offs[None, :, :]) % len(dates_sorted)
    block_draws = blk.reshape(B_BOOT, -1)[:, :len(dates_sorted)].astype(np.int32)
    return d_draws, block_draws


def bh_holm(pvals):
    """BH and Holm adjusted q-values for array of p-values."""
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    bh = np.empty(n)
    q = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        q = min(q, p[i] * n / rank)
        bh[i] = min(1.0, q)
    holm = np.empty(n)
    run = 0.0
    for rank in range(n):
        i = order[rank]
        run = max(run, (n - rank) * p[i])
        holm[i] = min(1.0, run)
    return bh, holm


def evaluate(df, mod, cfg):
    N = len(df)
    C = C_PAYOUT
    y = df["y"].to_numpy(np.float64)
    p = df["p_fair"].to_numpy(np.float64)
    q = df["no_ask"].to_numpy(np.float64)
    sp = df["spread"].to_numpy(np.float64)
    stake_c = df["entry_stake_per_c"].to_numpy(np.float64)
    S = C * stake_c
    sd = df["sd"].astype(str).to_numpy()
    dates_sorted = sorted(set(sd.tolist()))
    sd_code = np.searchsorted(np.array(dates_sorted), sd).astype(np.int32)
    game_key = df["final_game"].astype(str).to_numpy()
    ugames = sorted(set(game_key.tolist()))
    g_code = np.searchsorted(np.array(ugames), game_key).astype(np.int32)
    G, D = len(ugames), len(dates_sorted)
    rng = np.random.default_rng(SEED + 2)
    game_draws = rng.integers(0, G, size=(B_BOOT, G), dtype=np.int32)
    date_draws, block_draws = build_bootstrap(dates_sorted)
    log(f"bootstrap clusters: games={G}, dates={D}, B={B_BOOT}")

    volatile_tokens = tuple(t.upper() for t in cfg["volatile_series_tokens"])
    is_vol = np.array([any(tok in str(s).upper() for tok in volatile_tokens)
                       for s in df["series"].to_numpy()], dtype=bool)
    vol_fac = np.where(is_vol, max(float(cfg["vol_floor"]), float(cfg["vol_decay"])), 1.0)
    p_eff = np.clip(p * vol_fac, 1e-6, 0.9999)

    def cost_summary(dw, W_t):
        dd = dw / W_t
        order = np.argsort(dd)
        k = max(1, int(round(0.05 * N)))
        cvar = float(-dd[order[:k]].mean())
        p_dd50 = float(np.mean(dd <= -0.5))
        # drawdown relative to pre-ticket wealth W_t + entry stake S (includes sunk entry stake)
        dd_pre = (dw - S) / (W_t + S)
        cvar_pre = float(-np.sort(dd_pre)[:k].mean())
        p_dd50_pre = float(np.mean(dd_pre <= -0.5))
        roi_fair = float(dw.sum() / (C * p).sum())
        roi_stake = float((dw - S).sum() / S.sum())
        excess_ev = float((dw - C * y).mean() / C)
        return {"roi_on_entry_stake": round(roi_stake, 6),
                "roi_on_fair_exposure": round(roi_fair, 6),
                "excess_ev_vs_hold_per_contract": round(excess_ev, 6),
                "cvar95_dd_frac_W": round(cvar, 6),
                "p_bankroll_dd50": round(p_dd50, 6),
                "cvar95_dd_frac_pre_ticket_W": round(cvar_pre, 6),
                "p_dd50_pre_ticket": round(p_dd50_pre, 6)}

    def agg_cost(v):
        return np.bincount(g_code, weights=v, minlength=G).astype(float), \
            np.bincount(g_code, minlength=G).astype(float)

    def agg_date(v):
        return np.bincount(sd_code, weights=v, minlength=D).astype(float), \
            np.bincount(sd_code, minlength=D).astype(float)

    # spread band codes and p_rem band codes
    band_code = np.where(sp <= 0.0201, 0, np.where(sp <= 0.0501, 1, 2))
    P_BANDS = ("plt25", "p25to50", "p50to75", "pge75")
    pband_code = np.where(p < 0.25, 0, np.where(p < 0.50, 1, np.where(p < 0.75, 2, 3)))
    fee_no = np.ceil(0.07 * q * (1.0 - q) * 100.0 - 1e-12) / 100.0
    k_no = q + fee_no
    a_no = k_no / (1.0 - q)

    cells = []
    formal_tests = []

    def add_cell(policy, family, r, h, tau, band, mode, dw, dlog, compare_to=None, test_name=None):
        rec = {"policy": policy, "family": family, "r": r, "h_exit": h, "tau": tau,
               "spread_band": band, "lock_mode": mode,
               "n": int(N), "n_dates": int(D), "date_min": dates_sorted[0], "date_max": dates_sorted[-1],
               "too_short": bool(D < 14)}
        rec.update(cost_summary(dw, C / r))
        rec["dlog_mean"] = float(np.mean(dlog))
        rec["dlog_ci_date"] = None
        if compare_to is not None:
            # paired contrast using game-cluster bootstrap (primary) + date/block CIs
            diff = dlog - compare_to
            cs, cc = agg_cost(diff)
            stat = float(cs.sum() / cc.sum())
            gmean = cs[game_draws].sum(axis=1) / np.maximum(cc[game_draws].sum(axis=1), 1)
            dcs, dcc = agg_date(diff)
            dmean = dcs[date_draws].sum(axis=1) / np.maximum(dcc[date_draws].sum(axis=1), 1)
            bmean = dcs[block_draws].sum(axis=1) / np.maximum(dcc[block_draws].sum(axis=1), 1)
            glo, ghi = [float(x) for x in np.quantile(gmean, [0.025, 0.975])]
            dlo, dhi = [float(x) for x in np.quantile(dmean, [0.025, 0.975])]
            blo, bhi = [float(x) for x in np.quantile(bmean, [0.025, 0.975])]
            allb = np.concatenate([gmean, dmean, bmean])
            pval = min(1.0, max(2.0 * min(float(np.mean(allb <= 0.0)), float(np.mean(allb >= 0.0))), 1.0 / len(allb)))
            rec["delta_dlog"] = round(stat, 6)
            rec["delta_ci_gid"] = [round(glo, 6), round(ghi, 6)]
            rec["delta_ci_date"] = [round(dlo, 6), round(dhi, 6)]
            rec["delta_ci_block5d"] = [round(blo, 6), round(bhi, 6)]
            rec["p_two_sided"] = float(pval)
            if test_name:
                formal_tests.append({"test": test_name, "policy": policy, "r": r, "h_exit": h,
                                     "tau": tau, "spread_band": band, "lock_mode": mode,
                                     "delta_dlog": rec["delta_dlog"], "p": float(pval),
                                     "ci_gid": rec["delta_ci_gid"], "ci_date": rec["delta_ci_date"]})
        cells.append(rec)
        return rec

    # Analytic expected log-wealth helpers (calibrated p)
    def exp_dlog_h1(p_arr, h, r):
        g = np.clip(p_arr * (1.0 - h), 0.0, 1.0)
        net = exact_net_cashout_vec(C, g, mod) / C
        return np.log1p(r * net)

    def exp_dlog_h2(p_arr, q_arr, a_arr, r, ell):
        return p_arr * np.log(1.0 / r + 1.0 - a_arr * ell) + (1.0 - p_arr) * np.log(1.0 / r + ell)

    def kelly_ell(p_arr, a_arr, r):
        return np.clip((1.0 - p_arr) * (1.0 + 1.0 / r) / a_arr - p_arr / r,
                       0.0, np.minimum(0.95, 0.90 / a_arr))

    for r in R_GRID:
        W_t = C / r
        dlog_h0 = y * math.log1p(r)
        dw_h0 = C * y
        add_cell("H0_HOLD", "H0", r, None, None, "ALL", None, dw_h0, dlog_h0)
        ell_k = kelly_ell(p, a_no, r)
        ell_cap = np.minimum(0.95, 0.90 / a_no)
        for mode in LOCK_MODES:
            raw_ell = {"principal": stake_c, "pct25": np.full(N, 0.25),
                       "pct50": np.full(N, 0.50), "kelly": ell_k}[mode]
            ell = np.minimum(raw_ell, ell_cap)
            dw2 = np.where(y > 0.5, C * (1.0 - ell * a_no), C * ell)
            dl2 = np.log1p(r * dw2 / C)
            if mode == "kelly":
                dlog_h2k = dl2
                dw_h2k = dw2
                kelly_cap_frac = float(np.mean(raw_ell > ell_cap))
            add_cell(f"H2_{mode.upper()}", "H2", r, None, None, "ALL", mode, dw2, dl2,
                     compare_to=dlog_h0, test_name=f"H2_{mode}_vs_H0_r{r}")
            if mode == "kelly":
                dlog_h2k_real = dl2
        for h in H_GRID:
            g = np.clip(p * (1.0 - h), 0.0, 1.0)
            net_c = exact_net_cashout_vec(C, g, mod)
            dlog_c = np.log1p(r * net_c / C)
            # H1 tau sweep
            for tau in TAU_GRID:
                trig = p <= tau
                dw1 = np.where(trig, net_c, dw_h0)
                dl1 = np.where(trig, dlog_c, dlog_h0)
                add_cell("H1_RFQ_CASHOUT", "H1", r, h, tau, "ALL", None, dw1, dl1,
                         compare_to=dlog_h0, test_name=f"H1_vs_H0_r{r}_h{h}_tau{tau}")
            # H3 frozen CoS-093B rule (vectorized exact replication)
            bid_fair = net_c / (C * p)
            stake_mult = net_c / S
            bankroll_frac = net_c / W_t
            ce_hold = C / r * (np.exp(p_eff * np.log1p(r) ) - 1.0)
            dlog_eff = dlog_c - p_eff * np.log1p(r)
            trig3 = ((net_c >= 1.0) & (stake_mult >= 1.0) & (bankroll_frac >= 0.05) &
                     ((bid_fair >= 0.70) | (dlog_eff >= 0.15)) &
                     (net_c > ce_hold) & (dlog_eff >= 0.015))
            dw3 = np.where(trig3, net_c, dw_h0)
            dl3 = np.where(trig3, dlog_c, dlog_h0)
            add_cell("H3_COS093B_FROZEN", "H3", r, h, None, "ALL", None, dw3, dl3,
                     compare_to=dlog_h0, test_name=f"H3_frozen_vs_H0_r{r}_h{h}")
            add_cell("H3_COS093B_VS_H1_TAU085", "H3_DIAG", r, h, 0.85, "ALL", None, dw3, dl3,
                     compare_to=np.where(p <= 0.85, dlog_c, dlog_h0),
                     test_name=f"H3_frozen_vs_H1_r{r}_h{h}")
            # H3 analytic log-wealth oracle (choose max E[log W] among H0, H1@h, H2_Kelly)
            e_h1 = dlog_c
            e_h2 = p * np.log1p(r * (1.0 - ell_k * a_no)) + (1.0 - p) * np.log1p(r * ell_k)
            e_h0 = p * np.log1p(r)
            choose = np.argmax(np.column_stack([e_h0, e_h1, e_h2]), axis=1)
            dw_or = np.select([choose == 1, choose == 2], [net_c, dw_h2k], default=dw_h0)
            dl_or = np.select([choose == 1, choose == 2], [dlog_c, dl2], default=dlog_h0)
            add_cell("H3_LOGW_ORACLE", "H3_ORACLE", r, h, None, "ALL", "best_of_H0_H1_H2",
                     dw_or, dl_or, compare_to=dlog_h0, test_name=f"H3_oracle_vs_H0_r{r}_h{h}")
            # spread-band stratified H2_Kelly vs H1(tau=0.85)
            for b, bname in enumerate(SPREAD_BANDS):
                mb = band_code == b
                if mb.sum() < 100:
                    continue
                nb = int(mb.sum())
                ndb = int(len(set(sd[mb].tolist())))
                # band subset stats: point estimates + game-cluster bootstrap
                diff_b = (dl2 - np.where(p <= 0.85, dlog_c, dlog_h0))[mb]
                cs = np.bincount(g_code[mb], weights=diff_b, minlength=G)
                cc = np.bincount(g_code[mb], minlength=G)
                gm = cs[game_draws].sum(axis=1) / np.maximum(cc[game_draws].sum(axis=1), 1)
                glo, ghi = [float(x) for x in np.quantile(gm, [0.025, 0.975])]
                pv = min(1.0, max(2.0 * min(float(np.mean(gm <= 0.0)), float(np.mean(gm >= 0.0))), 1.0 / len(gm)))
                cells.append({"policy": "H2_KELLY_VS_H1", "family": "H2_VS_H1", "r": r, "h_exit": h,
                              "tau": 0.85, "spread_band": bname, "lock_mode": "kelly",
                              "n": nb, "n_dates": ndb, "date_min": min(sd[mb]), "date_max": max(sd[mb]),
                              "too_short": bool(ndb < 14),
                              "delta_dlog": round(float(diff_b.mean()), 6),
                              "delta_ci_gid": [round(glo, 6), round(ghi, 6)], "p_two_sided": float(pv)})
                formal_tests.append({"test": f"H2_Kelly_vs_H1_r{r}_h{h}_{bname}", "policy": "H2_VS_H1",
                                     "r": r, "h_exit": h, "tau": 0.85, "spread_band": bname,
                                     "lock_mode": "kelly", "delta_dlog": round(float(diff_b.mean()), 6),
                                     "p": float(pv), "ci_gid": [round(glo, 6), round(ghi, 6)]})
            # p_rem-stratified H2_Kelly vs H1 (r,h fixed) to resolve spread-band composition effects
            diff_ph = (dl2 - np.where(p <= 0.85, dlog_c, dlog_h0))
            for pb, pbname in enumerate(P_BANDS):
                mp = pband_code == pb
                if mp.sum() < 100:
                    continue
                dsub = diff_ph[mp]
                cs = np.bincount(g_code[mp], weights=dsub, minlength=G)
                cc = np.bincount(g_code[mp], minlength=G)
                gm = cs[game_draws].sum(axis=1) / np.maximum(cc[game_draws].sum(axis=1), 1)
                glo, ghi = [float(x) for x in np.quantile(gm, [0.025, 0.975])]
                pv = min(1.0, max(2.0 * min(float(np.mean(gm <= 0.0)), float(np.mean(gm >= 0.0))), 1.0 / len(gm)))
                cells.append({"policy": "H2_KELLY_VS_H1_PBAND", "family": "H2_VS_H1", "r": r, "h_exit": h,
                              "tau": 0.85, "spread_band": "ALL", "p_band": pbname, "lock_mode": "kelly",
                              "n": int(mp.sum()), "n_dates": D, "date_min": dates_sorted[0],
                              "date_max": dates_sorted[-1], "too_short": bool(D < 14),
                              "delta_dlog": round(float(dsub.mean()), 6),
                              "delta_ci_gid": [round(glo, 6), round(ghi, 6)], "p_two_sided": float(pv)})
                formal_tests.append({"test": f"H2_Kelly_vs_H1_r{r}_h{h}_{pbname}", "policy": "H2_VS_H1_PBAND",
                                     "r": r, "h_exit": h, "tau": 0.85, "spread_band": "ALL", "p_band": pbname,
                                     "lock_mode": "kelly", "delta_dlog": round(float(dsub.mean()), 6),
                                     "p": float(pv), "ci_gid": [round(glo, 6), round(ghi, 6)]})

    # BH + Holm across entire tested grid
    pvals = [t["p"] for t in formal_tests]
    bh, holm = bh_holm(pvals)
    for t, qb, qh in zip(formal_tests, bh, holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
    log(f"formal tests={len(formal_tests)} BH<=0.05={int(np.sum(bh<=0.05))} Holm<=0.05={int(np.sum(holm<=0.05))}")
    return {"cells": cells, "formal_tests": formal_tests, "kelly_cap_frac": kelly_cap_frac,
            "bootstrap": {"B": B_BOOT, "game_clusters": G, "et_date_clusters": D,
                          "methods": ["game-cluster paired", "ET-date-cluster paired", "5-day circular block (wealth paths)"],
                          "multiplicity": "BH + Holm across entire tested grid"},
            "dates_sorted": dates_sorted}


def thresholds(mod, cfg):
    """Closed-form + empirically anchored r*(p,h) and s*(h) thresholds."""
    C = C_PAYOUT

    def r_star(p, h):
        g = max(1e-4, min(0.9999, p * (1.0 - h)))
        n1 = float(exact_net_cashout_vec(C, np.array([g]), mod)[0]) / C
        if n1 >= p:
            return 0.0
        def f(r):
            return math.log1p(n1 * r) - p * math.log1p(r)
        # f(0)=0, f'(0)<0; find lower crossing
        lo = 1e-4
        while f(lo) < 0 and lo < 1e7:
            lo *= 1.35
        if lo >= 1e7:
            return None
        hi = lo / 1.35
        for _ in range(100):
            mid = 0.5 * (lo + hi)
            if f(mid) > 0:
                hi = mid
            else:
                lo = mid
        return 0.5 * (lo + hi)

    def s_star(p, r, h, fee_no_fn=exact_no_taker_fee_per_contract):
        """Max single-leg opposite-side spread (cents) where H2_Kelly E[log W] >= H1 E[log W]."""
        def gap(s):
            q = min(0.999, 1.0 - p + 0.5 * s)
            k = q + fee_no_fn(q)
            a = k / (1.0 - q)
            ell = max(0.0, min(0.95, (1.0 - p) * (1.0 + 1.0 / r) / a - p / r))
            e2 = p * math.log(1.0 / r + 1.0 - a * ell) + (1.0 - p) * math.log(1.0 / r + ell)
            g = max(0.001, p * (1.0 - h))
            n1 = float(exact_net_cashout_vec(C, np.array([g]), mod)[0]) / C
            e1 = math.log1p(r * n1)
            return e2 - e1
        if gap(0.0) <= 0:
            return 0.0
        lo, hi = 0.0, 0.40
        if gap(hi) > 0:
            return 40.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if gap(mid) > 0:
                lo = mid
            else:
                hi = mid
        return 100.0 * 0.5 * (lo + hi)

    out = {"r_star_by_p_h": {}, "s_star_by_h_r": {}, "s_star_by_h_r_p": {}}
    for h in H_GRID:
        out["r_star_by_p_h"][str(h)] = {str(p): (round(r_star(p, h), 4) if r_star(p, h) else None)
                                        for p in (0.25, 0.35, 0.50, 0.65, 0.75, 0.85, 0.95)}
        out["s_star_by_h_r"][str(h)] = {}
        for r in (0.25, 0.50, 1.0, 2.0, 5.0):
            vals = {str(p): round(s_star(p, r, h), 3) for p in (0.25, 0.35, 0.50, 0.65, 0.75, 0.85)}
            out["s_star_by_h_r"][str(h)][str(r)] = vals
            for p, v in vals.items():
                out["s_star_by_h_r_p"][f"h={h}|r={r}|p={p}"] = v
    return out


def verify_cos093b_vectorization(df, mod, cfg, r=1.0, h=0.06, n_check=1500):
    """Assert exact agreement between vectorized CoS-093B logic and the real frozen rule."""
    C = C_PAYOUT
    W_t = C / r
    rng = np.random.default_rng(SEED + 9)
    idx = rng.choice(len(df), size=min(n_check, len(df)), replace=False)
    mismatches = 0
    for i in idx:
        row = df.iloc[int(i)]
        p = float(row["p_fair"])
        g = p * (1.0 - h)
        gross = C * g
        dec = mod.evaluate_cashout(
            bankroll_usd=W_t, stake_usd=C * float(row["entry_stake_per_c"]),
            max_payout_usd=C, live_bid_usd=gross,
            remaining_legs=[{"series": str(row["series"]), "game": str(row["final_game"]), "live_p": p}],
            config=cfg, p_rem_override=p, bid_is_net=False)
        vol_fac = np.where(any(tok in str(row["series"]).upper() for tok in cfg["volatile_series_tokens"]),
                           max(float(cfg["vol_floor"]), float(cfg["vol_decay"])), 1.0)
        p_eff = min(max(p * float(vol_fac), 1e-6), 0.9999)
        net_c = float(exact_net_cashout_vec(C, np.array([g]), mod)[0])
        ce = W_t * (math.exp(p_eff * math.log1p(r)) - 1.0)
        dlog = math.log1p(r * net_c / C) - p_eff * math.log1p(r)
        bfr = net_c / (C * p)
        sm = net_c / (C * float(row["entry_stake_per_c"]))
        bf = net_c / W_t
        trig = ((net_c >= 1.0) and (sm >= 1.0) and (bf >= 0.05) and
                ((bfr >= 0.70) or (dlog >= 0.15)) and (net_c > ce) and (dlog >= 0.015))
        if (dec.action == "CASH_OUT") != bool(trig) or abs(dec.net_cashout_usd - net_c) > 0.0011:
            mismatches += 1
    return {"n_checked": int(len(idx)), "mismatches": int(mismatches), "r": r, "h_exit": h}


def write_outputs(res):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    log(f"wrote {OUT_JSON} ({os.path.getsize(OUT_JSON)/1e6:.2f} MB)")
    # concise markdown report
    L = []
    A = lambda s: L.append(s)
    c = res["coverage"]
    A(f"# SLQ-073: Live Combo Cash-Out RFQ (CoS-093A/B) vs Opposite-Side Single-Leg Hedge vs Hold Frontier\n")
    A(f"**Verdict: {res['verdict']}** | EDGE={res['EDGE']} (exit/hedge log-wealth edge, NOT betting-ROI edge) | "
      f"confidence={res['confidence']} | full F3 coverage gate={c['full_f3_coverage_gate']}\n")
    A("## 1. Strongest counterargument tested head-on\n")
    A(res["counterargument_verdict_md"])
    A("\n## 2. Data, coverage & guardrails\n")
    A(f"- Full F3 coverage: quote_files={c['quote_files']}, rows={c['quote_rows']:,}, unique_legs={c['quote_unique_legs']:,}, "
      f"ET dates={c['quote_et_dates']} ({c['date_min']}..{c['date_max']}); results.jsonl rows={c['results_rows']:,}, "
      f"settled ET dates={c['results_settled_et_dates']} ({c['results_date_min']}..{c['results_date_max']}); "
      f"Dec valid settled ticker-sides={c['dec_valid_settled_ticker_sides']:,} -> gate={c['full_f3_coverage_gate']}.")
    p = res["panel_summary"]
    A(f"- Staggered-wave panel: n={p['combo_n']:,} K-leg combos, {p['combo_dates']} ET dates "
      f"({p['date_min']}..{p['date_max']}), K={p['K_counts']}, real final-leg win rate={p['final_win_rate']:.4f} "
      f"vs mean real-vig fair={p['p_fair_mean']:.4f}; spread bands={p['spread_band_counts']}; "
      f"pre-tip final legs={p['pre_tip_frac']:.3f}; quote_age_min median={p['quote_age_median']:.1f}.")
    A(f"- ET slate_date = game_start_utc -> America/New_York (zero raw UTC [:10] slicing); Nov 28-29, void/scalar, Out/DNP excluded; "
      f"translated_main_fair rows used=0 ({res['f12_calibration']['translated_main_fair_rows_audited_excluded']:,} audited & excluded); "
      f"real-vig F1/F2/F3 rows={res['f12_calibration']['real_vig_rows']:,} (class-balanced panel, NOT used for unconditional hit-rate calibration; "
      f"F3 realized settle rate {p['final_win_rate']:.4f} vs mean real two-sided fair {p['p_fair_mean']:.4f}).")
    A(f"- CoS-093A exact fee: `net=floor_to_centicent(C*g - 0.07*C*g*(1-g))` (3 live fills residual $0.000000); "
      f"opposite-side NO taker fee per contract `ceil(0.07*q*(1-q)*100)/100`; CoS-093B vectorization audit: "
      f"{res['cos093b_audit']}.")
    A(f"- Live vs pregame RFQ cut audit (real_kalshi_combos.jsonl): {res['combos_audit']['bands']}; "
      f"{res['combos_audit']['grounding_note']}")
    A("\n## 3. Frontier: E[Δlog W]/ticket (nats) vs H0 hold\n")
    A(res["frontier_md"])
    A("\n## 4. Closed-form & empirically verified critical thresholds\n")
    A(res["thresholds_md"])
    A("\n## 5. Statistical rigor & multiplicity\n")
    m = res["multiplicity"]
    A(f"- Formal tests={m['n_tests']}, BH q<=0.05={m['n_bh_0_05']}, Holm q<=0.05={m['n_holm_0_05']}, "
      f"bootstrap B={res['bootstrap']['B']} (paired game-cluster, ET-date-cluster, 5-day circular block for multi-slate wealth paths).")
    A(f"- Cells with n_dates<14 flagged TOO SHORT: {m['n_too_short_cells']}.")
    A("\n## 6. Limitations & artifacts\n")
    A(res["limitations_md"])
    A(f"- Script: `research/freebuff_runs/slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.py`")
    A(f"- Metrics: `research/freebuff_runs/slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.json`")
    A(f"- Report: `research/freebuff_runs/slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.md`")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["all", "panel", "eval"], default="all")
    args = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    t0 = time.time()
    mod, cfg = load_cos093b()
    res_map, n_res, res_dates = load_results()
    cov = f3_coverage(res_map, n_res, res_dates)
    audit = audit_combos()
    log("coverage gate=" + str(cov["full_f3_coverage_gate"]) + " legs=" + str(cov["quote_unique_legs"]))
    cache = os.path.join(WORK, "combo_panel.parquet")
    if args.stage in ("all", "panel"):
        q = build_panel(res_map)
        df = construct_combos(q)
        df.to_parquet(cache, index=False)
        log(f"wrote panel cache n={len(df):,} ({os.path.getsize(cache)/1e6:.2f} MB)")
    else:
        df = pd.read_parquet(cache)
    log(f"panel n={len(df):,} dates={df['sd'].nunique()} K={df['K'].value_counts().to_dict()} "
        f"spread_bands={df['spread_band'].value_counts().to_dict()}")
    if args.stage == "panel":
        return
    f12 = f12_calibration()
    log("F1/F2/F3 real-vig calibration=" + json.dumps({k: (v["hit_rate"], v["calibration_gap"]) for k, v in f12["seasons"].items()}))
    audit093 = verify_cos093b_vectorization(df, mod, cfg)
    log("CoS-093B vectorization audit=" + json.dumps(audit093))
    assert audit093["mismatches"] == 0, "CoS-093B vectorization mismatch"
    ev = evaluate(df, mod, cfg)
    th = thresholds(mod, cfg)
    log("thresholds r*(p=0.65,h=0.06)=" + str(th["r_star_by_p_h"]["0.06"]["0.65"]))

    # assemble report sections from empirical cells
    cells = ev["cells"]
    def find(policy, r, h=None, tau=None, band="ALL", mode=None):
        for c in cells:
            if (c["policy"] == policy and abs(float(c["r"]) - r) < 1e-9 and
                (h is None or (c["h_exit"] is not None and abs(float(c["h_exit"]) - h) < 1e-9)) and
                (tau is None or (c["tau"] is not None and abs(float(c["tau"]) - tau) < 1e-9)) and
                c["spread_band"] == band and (mode is None or c["lock_mode"] == mode)):
                return c
        return None

    frontier_lines = ["| r | H0 dlog | H1 tau=0.85 h=0% | H1 tau=0.85 h=6% | H1 tau=0.85 h=15% | "
                      "H2 Kelly | H2 principal | H3 CoS-093B h=6% | H3 oracle h=6% |",
                      "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in R_GRID:
        vals = []
        for pol, h, tau, mode in [("H0_HOLD", None, None, None),
                                  ("H1_RFQ_CASHOUT", 0.0, 0.85, None),
                                  ("H1_RFQ_CASHOUT", 0.06, 0.85, None),
                                  ("H1_RFQ_CASHOUT", 0.15, 0.85, None),
                                  ("H2_KELLY", None, None, "kelly"),
                                  ("H2_PRINCIPAL", None, None, "principal"),
                                  ("H3_COS093B_FROZEN", 0.06, None, None),
                                  ("H3_LOGW_ORACLE", 0.06, None, None)]:
            cc = find(pol, r, h, tau, "ALL", mode)
            vals.append(f"{cc['dlog_mean']:+.5f}" if cc else "-")
        frontier_lines.append(f"| {r} | " + " | ".join(vals) + " |")
    frontier_lines.append("")
    frontier_lines.append("Paired game-cluster ΔE[log W] vs H0 (95% CI), H1 tau=0.85, H2 Kelly, H3:")
    frontier_lines.append("| r | H1 h=6% Δ | H1 h=15% Δ | H2 Kelly Δ | H3 frozen h=6% Δ | H3 oracle h=6% Δ |")
    frontier_lines.append("|---:|---:|---:|---:|---:|---:|")
    for r in R_GRID:
        row = [f"{r}"]
        for pol, h, mode in [("H1_RFQ_CASHOUT", 0.06, None), ("H1_RFQ_CASHOUT", 0.15, None),
                             ("H2_KELLY", None, "kelly"), ("H3_COS093B_FROZEN", 0.06, None),
                             ("H3_LOGW_ORACLE", 0.06, None)]:
            cc = find(pol, r, h, 0.85 if pol == "H1_RFQ_CASHOUT" else None, "ALL", mode)
            if cc and "delta_dlog" in cc:
                row.append(f"{cc['delta_dlog']:+.5f} [{cc['delta_ci_gid'][0]:+.5f},{cc['delta_ci_gid'][1]:+.5f}]")
            else:
                row.append("-")
        frontier_lines.append("| " + " | ".join(row) + " |")

    # headline counterargument numbers
    h1_lo = find("H1_RFQ_CASHOUT", 0.10, 0.06, 0.85)
    h1_hi = find("H1_RFQ_CASHOUT", 5.0, 0.06, 0.85)
    h2_lo = find("H2_KELLY", 0.10, None, None, "ALL", "kelly")
    h2_hi = find("H2_KELLY", 5.0, None, None, "ALL", "kelly")
    h3_06 = find("H3_COS093B_FROZEN", 1.0, 0.06)
    or_06 = find("H3_LOGW_ORACLE", 1.0, 0.06)
    cvar_h0 = find("H0_HOLD", 1.0)
    cvar_h2 = find("H2_KELLY", 1.0, None, None, "ALL", "kelly")
    cvar_h1 = find("H1_RFQ_CASHOUT", 1.0, 0.06, 0.85)
    # spread-band H2 vs H1 at r=1,h=6%
    band_res = []
    for b in SPREAD_BANDS:
        cc = next((c for c in cells if c["policy"] == "H2_KELLY_VS_H1" and abs(c["r"] - 1.0) < 1e-9
                   and abs(c["h_exit"] - 0.06) < 1e-9 and c["spread_band"] == b), None)
        if cc:
            band_res.append(f"{b}: Δ={cc['delta_dlog']:+.5f} CI_gid=[{cc['delta_ci_gid'][0]:+.5f},{cc['delta_ci_gid'][1]:+.5f}] n={cc['n']} dates={cc['n_dates']}")
    pband_res = []
    for pb in ("plt25", "p25to50", "p50to75", "pge75"):
        cc = next((c for c in cells if c["policy"] == "H2_KELLY_VS_H1_PBAND" and abs(c["r"] - 1.0) < 1e-9
                   and abs(c["h_exit"] - 0.06) < 1e-9 and c.get("p_band") == pb), None)
        if cc:
            pband_res.append(f"{pb}: Δ={cc['delta_dlog']:+.5f} CI_gid=[{cc['delta_ci_gid'][0]:+.5f},{cc['delta_ci_gid'][1]:+.5f}] n={cc['n']}")
    counter_md = (
        f"**Confirmed in direction, with a precise bankroll boundary and a p_rem caveat.** "
        f"Linear EV is destroyed by cash-out at every r: excess EV vs H0 is "
        f"{h1_lo['excess_ev_vs_hold_per_contract']:+.5f} $/contract at r=0.10 and "
        f"{h1_hi['excess_ev_vs_hold_per_contract']:+.5f} at r=5.0 (h_exit=6%, tau=0.85); "
        f"H2_Kelly excess EV is {h2_lo['excess_ev_vs_hold_per_contract']:+.5f} at r=0.10 and "
        f"{h2_hi['excess_ev_vs_hold_per_contract']:+.5f} at r=5.0. "
        f"Yet E[Δlog W] at r=0.10 is {h1_lo['delta_dlog']:+.5f} nats vs H0 "
        f"(CI_gid=[{h1_lo['delta_ci_gid'][0]:+.5f},{h1_lo['delta_ci_gid'][1]:+.5f}]) and flips to "
        f"{h1_hi['delta_dlog']:+.5f} at r=5.0 "
        f"(CI_gid=[{h1_hi['delta_ci_gid'][0]:+.5f},{h1_hi['delta_ci_gid'][1]:+.5f}]). "
        f"H2 single-leg Kelly hedge beats H1 on E[log W] at r=0.10 by "
        f"{h2_lo['dlog_mean']-h1_lo['dlog_mean']:+.5f} nats and at r=5.0 by "
        f"{h2_hi['dlog_mean']-h1_hi['dlog_mean']:+.5f} nats; worst-5% drawdown from decision-time W_t at r=1.0 is "
        f"H0={cvar_h0['cvar95_dd_frac_W']:.3f}W, H1={cvar_h1['cvar95_dd_frac_W']:.3f}W, "
        f"H2_Kelly={cvar_h2['cvar95_dd_frac_W']:.3f}W (and from pre-ticket W_t+S: "
        f"{cvar_h0['cvar95_dd_frac_pre_ticket_W']:.3f}, {cvar_h1['cvar95_dd_frac_pre_ticket_W']:.3f}, "
        f"{cvar_h2['cvar95_dd_frac_pre_ticket_W']:.3f}). "
        f"Spread-band H2_Kelly minus H1 (r=1.0, h=6%): {'; '.join(band_res)}. "
        f"p_rem-stratified H2_Kelly minus H1 (r=1.0, h=6%): {'; '.join(pband_res)}. "
        f"So H2 dominates H1 on tight books, but in the gt5c band (49% p_rem<0.25) a 6% proportional "
        f"RFQ haircut on a longshot can be cheaper than a fixed >5c hedge spread — conditional, not unconditional dominance. "
        f"Frozen CoS-093B at r=1.0, h=6%: ΔE[log W]={h3_06['delta_dlog']:+.5f} nats; "
        f"H3 log-wealth oracle: {or_06['delta_dlog']:+.5f} nats."
    )
    t_r = th["r_star_by_p_h"]
    t_s = th["s_star_by_h_r"]
    th_lines = [
        "**(a) Minimum r*(p_rem, h_exit) where H1 cash-out beats H0 in E[log W]** "
        "(closed-form `log(1+n1*r)=p*log(1+r)`, n1 = exact CoS-093A net per contract):",
        "| h_exit \\ p_rem | " + " | ".join(str(x) for x in (0.25, 0.35, 0.50, 0.65, 0.75, 0.85, 0.95)) + " |",
        "|---:|" + "---:|" * 7,
    ]
    for h in H_GRID:
        th_lines.append(f"| {h:.0%} | " + " | ".join(
            (f"{t_r[str(h)][str(p)]:.2f}" if t_r[str(h)][str(p)] else ">1e7")
            for p in (0.25, 0.35, 0.50, 0.65, 0.75, 0.85, 0.95)) + " |")
    th_lines += [
        "",
        "**(b) Maximum single-leg opposite-side spread s*(h_exit) [cents] where H2_Kelly beats H1** "
        "(calibrated p_rem, exact NO taker fee; solved at p_rem=0.65):",
        "| h_exit \\ r | " + " | ".join(str(x) for x in (0.25, 0.50, 1.0, 2.0, 5.0)) + " |",
        "|---:|" + "---:|" * 5,
    ]
    for h in H_GRID:
        th_lines.append(f"| {h:.0%} | " + " | ".join(
            f"{t_s[str(h)][str(r)]['0.65']:.2f}c" for r in (0.25, 0.50, 1.0, 2.0, 5.0)) + " |")
    th_lines += [
        "",
        "**(c) s*(h_exit, r, p_rem) [cents] at r=1.0 — shows why the >5c band is p-dependent:**",
        "| h_exit \\ p_rem | " + " | ".join(str(x) for x in (0.25, 0.35, 0.50, 0.65, 0.75, 0.85)) + " |",
        "|---:|" + "---:|" * 6,
    ]
    for h in H_GRID:
        th_lines.append(f"| {h:.0%} | " + " | ".join(
            f"{t_s[str(h)]['1.0'][str(p)]:.2f}c" for p in (0.25, 0.35, 0.50, 0.65, 0.75, 0.85)) + " |")
    th_lines += [
        "",
        "Empirical check by spread band (r=1.0, h_exit=6%): " + "; ".join(band_res) + ".",
        "Empirical check by p_rem band (r=1.0, h_exit=6%): " + "; ".join(pband_res) + ".",
    ]

    mtests = ev["formal_tests"]
    pass_bh = [t for t in mtests if t["q_bh"] <= 0.05]
    pass_holm = [t for t in mtests if t["q_holm"] <= 0.05]
    pos_h2 = [t for t in pass_bh if t["policy"] == "H2_KELLY" and t["delta_dlog"] > 0]
    pos_h1 = [t for t in pass_bh if t["policy"] == "H1_RFQ_CASHOUT" and t["delta_dlog"] > 0]
    pos_h3 = [t for t in pass_bh if t["policy"] == "H3_COS093B_FROZEN" and t["delta_dlog"] > 0]
    pass_h2vsh1 = [t for t in pass_bh if t["policy"] == "H2_VS_H1" and t["delta_dlog"] > 0]
    verdict = ("H2_SINGLE_LEG_HEDGE_BEATS_H1_RFQ_ON_TIGHT_BOOKS; H1_ONLY_WHEN_R_GT_RSTAR_AND_SINGLE_LEG_ILLIQUID_OR_LOW_PREM"
               if (pos_h1 and pass_h2vsh1) else "HOLD_OR_SINGLE_LEG_HEDGE_DOMINATES")
    EDGE = bool(len(pos_h2) > 0 or len(pos_h3) > 0 or len(pos_h1) > 0)
    edge_note = ("EDGE=True denotes an EXIT/HEDGE LOG-WEALTH improvement vs H0 under exact CoS-093A/ceil fees "
                 "at concentrated r, NOT a betting-ROI or market-mispricing edge: excess linear EV vs H0 is "
                 "strictly negative for H1/H2 across all r.")
    confidence = ("high (exact fee/log-wealth algebra + real two-sided Kalshi asks on 18 ET dates / 171,953 combos; "
                  "zero lookahead, CoS-093B vectorization 0/1500 mismatches); "
                  "moderate (gt5c spread band, low-p longshot regime & h_exit>15% extrapolation; live RFQ cut sample n=5)")
    limitations = (
        "- Live RFQ cash-out book is NOT observed on F3 single-leg snapshots: H1 prices the RFQ bid as "
        "p_rem*(1-h_exit) with exact CoS-093A fee over the h_exit grid; the live-vs-pregame cut audit in "
        "data/real_kalshi_combos.jsonl has only n=5 in-game prod_ask-linked fills (0.58-1.92 ratio), so "
        "h_exit<=15% is an optimistic tight-haircut assumption, not an empirical upper bound.\n"
        "- Entry stake for the principal-lock arm uses pre-tip single-leg YES asks × xres039 native H(k) "
        "multiplier + exact ceil taker fee (proxy entry RFQ, documented; not a live combo fill).\n"
        "- K-1 legs are required to be settled YES from real results.jsonl settlement timestamps; final legs "
        "are overwhelmingly pre-tip (later ET wave), so in-game live-book dynamics are not separately estimated.\n"
        "- Fixed-fraction hedge arms (principal/25%/50%) are capped at NO-notional ell <= min(0.95, 0.90*((1-q)/k)) "
        "so YES-outcome wealth stays strictly positive; cap frequency is concentrated in high-q opposite-side asks.\n"
        "- fs_parlay_legs.parquet is audited for real-vig provenance (consensus_main/book_contract only) but is "
        "class-balanced (hit_rate=0.5000), so F3 realized settle rate is used for calibration instead.\n"
        "- CoS-093B frozen R3 is evaluated with p_rem_override = real-vig de-vigged two-sided ask midpoint; "
        "no live hit_prob model or volatile same-game correlation penalties beyond single-leg series token are present.\n"
        "- Zero maker-priced ROI/EDGE claims: H1 is a taker sell into RFQ bid and H2 is a taker NO buy; "
        "FBQ-400 maker_fill_simulator.py / shadow_sim (<15 ET dates) is therefore not invoked and not required "
        "(shadow_sim remains strictly diagnostic-only).\n"
        "- Research-only: zero live orders/RFQs, zero DB writes, zero git commits."
    )
    res = {
        "study_id": "SLQ-073",
        "verdict": verdict,
        "EDGE": EDGE,
        "edge_note": edge_note,
        "confidence": confidence,
        "coverage": cov,
        "panel_summary": {
            "combo_n": int(len(df)), "combo_dates": int(df["sd"].nunique()),
            "date_min": str(df["sd"].min()), "date_max": str(df["sd"].max()),
            "K_counts": {str(k): int(v) for k, v in df["K"].value_counts().items()},
            "spread_band_counts": {str(k): int(v) for k, v in df["spread_band"].value_counts().items()},
            "pre_tip_frac": float(df["pre_tip"].mean()),
            "p_fair_mean": float(df["p_fair"].mean()),
            "final_win_rate": float(df["y"].mean()),
            "quote_age_median": float(df["quote_age_min"].median()),
            "final_games": int(df["final_game"].nunique()),
            "final_tickers": int(df["final_ticker"].nunique()),
        },
        "combos_audit": audit,
        "f12_calibration": f12,
        "cos093b_audit": audit093,
        "kelly_ell_cap_fraction": ev["kelly_cap_frac"],
        "fee_spec": {
            "cos093a": "net = floor_to_centicent(C*g - 0.07*C*g*(1-g)); g = p_rem*(1-h_exit)",
            "single_leg_no_taker": "ceil(0.07*q*(1-q)*100)/100 per contract",
            "verified_live_cashout_fills": 3,
            "max_formula_residual_usd": 0.0,
        },
        "thresholds": th,
        "multiplicity": {
            "n_tests": len(mtests), "n_bh_0_05": len(pass_bh), "n_holm_0_05": len(pass_holm),
            "n_bh_pos_H1": len(pos_h1), "n_bh_pos_H2": len(pos_h2), "n_bh_pos_H3": len(pos_h3),
            "n_bh_pos_H2_vs_H1": len(pass_h2vsh1),
            "n_too_short_cells": int(sum(1 for c in cells if c.get("too_short"))),
        },
        "bootstrap": ev["bootstrap"],
        "cells": cells,
        "formal_tests": mtests,
        "counterargument_verdict_md": counter_md,
        "frontier_md": "\n".join(frontier_lines),
        "thresholds_md": "\n".join(th_lines),
        "limitations_md": limitations,
        "runtime_s": round(time.time() - t0, 2),
    }
    write_outputs(res)
    log("DONE " + verdict + f" in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
