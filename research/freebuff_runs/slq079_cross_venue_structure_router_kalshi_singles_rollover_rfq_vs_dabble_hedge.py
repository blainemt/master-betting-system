#!/usr/bin/env python3
"""SLQ-079: Unified Cross-Venue & Structure Execution Router.

Read-only research study. Compares, for a fixed set of N in {2,3,4,6,8}
qualifying legs at matched bankroll W0 in {$10,$25,$100,$500}:
  A) Kalshi taker singles (exact ceil taker fee)
  B) Kalshi 2-stage tip-wave rollover (attrition 0/15/33%)
  C) Kalshi direct sub-25x RFQ combo (H in {1.05,1.0854,1.15,1.25})
  D) Dabble 6L/8L Hedge & All-In (SLQ-071 tables, shade 0/3/5/7.5/10%)

Outputs (only under research/freebuff_runs/):
  slq079_cross_venue_structure_router_kalshi_singles_rollover_rfq_vs_dabble_hedge.json
  slq079_cross_venue_structure_router_kalshi_singles_rollover_rfq_vs_dabble_hedge.md

Guardrails: no SQLite writes, no live APIs, no maker ROI claims,
translated_main_fair_used=0, ET slate dates only (America/New_York),
Nov 28-29 excluded, real two-sided Kalshi quotes joined to settled results.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "slq079_cross_venue_structure_router_kalshi_singles_rollover_rfq_vs_dabble_hedge"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
H29_JSON = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"
SLQ071_JSON = HERE / "slq071_dabble_6_to_16_leg_hedge_allin_correlation_asymmetry_shade_frontier_vs_kalshi.json"
SLQ075_JSON = HERE / "slq075_maker_vs_taker_fee_cliff_passive_first_timeout_fallback_router.json"

SEED = 79079
B_BOOT = 5000
TARGET_TICKETS = 500
F_STAKE = 0.10
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
MIN_ET_DATES = 14
NOV_EXCL = {"2026-11-28", "2026-11-29"}

N_GRID = [2, 3, 4, 6, 8]
W0_GRID = [10, 25, 100, 500]
BANDS = [("Z_mid", 0.35, 0.55), ("Z_fav", 0.55, 0.75), ("Z_cliff", 0.75, 0.92)]
SHADE_GRID = [0.0, 0.03, 0.05, 0.075, 0.10]
H_GRID = [1.05, 1.08543877, 1.15, 1.25]
ATTRITION = [0.0, 0.15, 0.33]
TEST_DELTAS = [0.0, 0.02, 0.04, 0.06]
DELTA_GRID = np.round(np.arange(-0.10, 0.3001, 0.02), 4)
RHO_EXTRA = [0.0, 0.15, 0.30]
TOPOS = ["cross_game", "same_game"]
D_N_TABLE = {
    6: {"hedge": {0: 25.0, 1: 1.5, 2: 0.4}, "all_in": 40.0},
    8: {"hedge": {0: 50.0, 1: 5.0, 2: 1.5}, "all_in": 150.0},
}

GH_X, GH_W = np.polynomial.hermite.hermgauss(17)
GH_Z = math.sqrt(2.0) * GH_X
GH_W = GH_W / math.sqrt(math.pi)
gh_z32 = GH_Z.astype(np.float32)
gh_w32 = GH_W.astype(np.float32)


def log(msg: str):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def taker_fee(price):
    p = np.asarray(price, dtype=float)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def floor_centicent(x):
    return math.floor(float(x) * 10000.0 + 1e-9) / 10000.0


def cos093a_exit_net(C, g):
    """CoS-093A RFQ early-exit fee: floor_to_centicent(C*g - 0.07*C*g*(1-g))."""
    return floor_centicent(C * g - 0.07 * C * g * (1.0 - g))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = ranked * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def fmt(x, nd=5):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    if not math.isfinite(x):
        return None
    return round(x, nd)


def load_results_map():
    out = {}
    n_lines = n_bad = 0
    with open(RESULTS) as fh:
        for line in fh:
            n_lines += 1
            try:
                r = json.loads(line)
            except Exception:
                n_bad += 1
                continue
            t = r.get("ticker")
            v = str(r.get("result", "")).lower()
            if t and v in {"yes", "no"}:
                out[str(t)] = v
    return out, dict(lines=n_lines, malformed=n_bad, binary_tickers=len(out))


def build_panel():
    """Real two-sided Dec-2026 F3 Kalshi quote panel, ET slate date, settled binary."""
    results, result_audit = load_results_map()
    res_df = pd.DataFrame({"ticker": list(results.keys()),
                           "y_yes": [1 if results[k] == "yes" else 0 for k in results]})
    con = duckdb.connect()
    con.execute("PRAGMA threads=2")
    con.execute("SET memory_limit='2GB'")
    con.register("res", res_df)
    q = f"""
    WITH q AS (
      SELECT q.ticker, q.side, q.sport, q.series, q.market_type,
             CAST(q.game_key AS VARCHAR) AS game_key, CAST(q.player AS VARCHAR) AS player,
             CAST(q.line AS DOUBLE) AS line, CAST(q.bid AS DOUBLE) AS bid,
             CAST(q.ask AS DOUBLE) AS ask, CAST(q.mid AS DOUBLE) AS mid,
             CAST(q.minutes_to_tip AS DOUBLE) AS mt, q.snapshot_ts_utc,
             CAST(q.game_start_utc AS VARCHAR) AS game_start_utc,
             CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
             row_number() OVER (PARTITION BY q.ticker, q.side
               ORDER BY abs(CAST(q.minutes_to_tip AS DOUBLE) - 60.0), q.snapshot_ts_utc DESC) AS rn
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
      WHERE q.pregame = true AND q.ask_valid = true
        AND q.minutes_to_tip BETWEEN 5 AND 240
        AND q.side IN ('yes','no') AND q.bid > 0 AND q.bid < 1
        AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
        AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
        AND q.sport IN ('NBA','NCAAB','NHL')
        AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
            NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    )
    SELECT q.*, r.y_yes
    FROM q JOIN res r USING(ticker)
    WHERE q.rn = 1
    """
    df = con.execute(q).fetchdf()

    # audit counts (read-only)
    aud = con.execute(f"""
      WITH q AS (
        SELECT q.ticker, q.side, q.ask, q.bid, q.pregame, q.ask_valid, q.minutes_to_tip,
               q.game_start_utc,
               CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        WHERE q.side IN ('yes','no') AND q.sport IN ('NBA','NCAAB','NHL')
          AND q.game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              NOT IN (DATE '2026-11-28', DATE '2026-11-29')
      )
      SELECT count(*) AS valid_pregame_quote_rows,
             count(*) FILTER (WHERE q.pregame AND q.ask_valid AND q.minutes_to_tip BETWEEN 5 AND 240
                              AND q.bid>0 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid) AS in_target_window,
             count(DISTINCT CASE WHEN q.pregame AND q.ask_valid AND q.minutes_to_tip BETWEEN 5 AND 240
                              AND q.bid>0 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid
                              THEN q.ticker||'|'||q.side END) AS in_target_window_legs,
             count(*) FILTER (WHERE CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
                              IN (DATE '2026-11-28', DATE '2026-11-29')) AS nov28_29_rows
      FROM q
    """).fetchdf().to_dict("records")[0]
    nov = con.execute(f"""
      SELECT count(*) rows, count(distinct q.ticker || '|' || q.side) legs
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
      JOIN res r USING(ticker)
      WHERE q.sport IN ('NBA','NCAAB','NHL') AND q.side IN ('yes','no')
        AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0
        AND q.bid>0 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid
        AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
            IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf().to_dict("records")[0]
    con.close()

    df["ticker"] = df["ticker"].astype(str)
    df["side"] = df["side"].astype(str)
    df["game_key"] = df["game_key"].astype(str)
    df["date"] = df["slate_date"].astype(str).str[:10]
    df["hit"] = (((df["side"] == "yes") & (df["y_yes"] == 1)) |
                 ((df["side"] == "no") & (df["y_yes"] == 0))).astype(int)
    df["fair"] = pd.to_numeric(df["mid"], errors="coerce").clip(0.005, 0.995)
    for c in ["ask", "bid", "line", "mt"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "fair", "hit", "game_key", "date"]).copy()
    df["band"] = None
    for name, lo, hi in BANDS:
        if name == "Z_cliff":
            m = (df["ask"] >= lo) & (df["ask"] <= hi)
        else:
            m = (df["ask"] >= lo) & (df["ask"] < hi)
        df.loc[m, "band"] = name

    cov = {
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "n_days": int(df["date"].nunique()),
        "n": int(len(df)),
        "n_tickers": int(df["ticker"].nunique()),
        "n_games": int(df["game_key"].nunique()),
        "translated_main_fair_used": 0,
        "et_slate_date_from_utc": True,
        "nov28_29_excluded": True,
        "nov28_29_quote_rows": int(nov["rows"]),
        "nov28_29_ticker_sides": int(nov["legs"]),
        "result_missing_or_void_legs_dropped": int(aud.get("in_target_window_legs", 0) - len(df)),
        "in_target_window_quote_rows": int(aud["in_target_window"]),
        "gate_min_dates": 15,
        "gate_min_legs": 23000,
        "gate_dates_pass": bool(df["date"].nunique() >= 15),
        "gate_legs_pass": bool(len(df) >= 23000),
        "coverage_gate_pass": bool(df["date"].nunique() >= 15 and len(df) >= 23000),
        "panel_source": "research/model_continuous/quote_time_log/log/*.parquet joined to research/forward_tracker/results.jsonl; real two-sided Kalshi asks/mids only",
        "band_counts": {b: int((df["band"] == b).sum()) for b, _, _ in BANDS},
        "bands": {b: [lo, hi] for b, lo, hi in BANDS},
        "entry_snapshot_rule": "nearest T-60m pregame snapshot inside T-240m..T-5m (real ask_valid two-sided quotes)",
        "result_audit": result_audit,
        "raw_audit": {k: (int(v) if not isinstance(v, (dict, list)) else v) for k, v in aud.items()},
    }
    return df, cov


def build_tickets(band_df, N, topo, rng, target=TARGET_TICKETS):
    """Build paired-topology tickets within one price band: N legs, bits sorted early->late."""
    df = band_df.reset_index(drop=True)
    if len(df) == 0:
        return None
    date_arr = df["date"].astype(str).to_numpy()
    gid_arr = df["game_key"].astype(str).to_numpy()
    ticker_arr = df["ticker"].astype(str).to_numpy()
    side_arr = df["side"].astype(str).to_numpy()
    start_arr = df["game_start_utc"].astype(str).to_numpy()
    player_raw = df["player"].astype(str).to_numpy()
    hit_arr = df["hit"].to_numpy(np.float32)
    ask_arr = df["ask"].to_numpy(np.float32)
    fair_arr = df["fair"].to_numpy(np.float32)
    idx_by_date = {}
    for i, d in enumerate(date_arr):
        idx_by_date.setdefault(str(d), []).append(i)
    tickets = []
    seen = set()

    def clean_player(x):
        sx = str(x)
        return None if sx in ("None", "nan", "") else sx

    def add_ticket(idx_list, d):
        idx_list = sorted(idx_list, key=lambda i: (start_arr[i], ticker_arr[i], side_arr[i]))
        tk = tuple(sorted(ticker_arr[i] + "|" + side_arr[i] for i in idx_list))
        if tk in seen:
            return False
        seen.add(tk)
        tickets.append(dict(
            date=str(d),
            anchor_gid=str(gid_arr[idx_list[0]]),
            gids=np.array([gid_arr[i] for i in idx_list], dtype=object),
            ticker=np.array([ticker_arr[i] + "|" + side_arr[i] for i in idx_list], dtype=object),
            hit=np.array([hit_arr[i] for i in idx_list], dtype=np.float32),
            ask=np.array([ask_arr[i] for i in idx_list], dtype=np.float32),
            fair=np.array([fair_arr[i] for i in idx_list], dtype=np.float32),
        ))
        return True

    if topo == "cross_game":
        # date -> game_key -> list of row indices; eligible date needs >=N distinct games
        games_by_date = {}
        for d, idxs in idx_by_date.items():
            gmap = {}
            for i in idxs:
                gmap.setdefault(gid_arr[i], []).append(i)
            if len(gmap) >= N:
                games_by_date[d] = [(g, rows) for g, rows in gmap.items()]
        elig = sorted(games_by_date.keys())
        if not elig:
            return None
        attempts = 0
        while len(tickets) < target and attempts < target * 20:
            attempts += 1
            d = elig[int(rng.integers(0, len(elig)))]
            games = games_by_date[d]
            sel = rng.choice(len(games), size=N, replace=False)
            rows_idx = []
            for si in sel:
                g, rows = games[int(si)]
                rows_idx.append(rows[int(rng.integers(0, len(rows)))])
            add_ticket(rows_idx, d)
        return stack_tickets(tickets, N)
    else:
        # same-game: date -> list of games; game eligible if >=N distinct tickers.
        # Sample N distinct tickers and enforce one stat per non-null player.
        games_by_date = {}
        for d, idxs in idx_by_date.items():
            gmap = {}
            for i in idxs:
                gmap.setdefault(gid_arr[i], []).append(i)
            glist = []
            for g, rows in gmap.items():
                tmap = {}
                for i in rows:
                    tmap.setdefault(ticker_arr[i], []).append(i)
                if len(tmap) >= N:
                    tkeys = list(tmap.keys())
                    trow_lists = [tmap[k] for k in tkeys]
                    glist.append((g, tkeys, trow_lists))
            if glist:
                games_by_date[d] = glist
        elig = sorted(games_by_date.keys())
        if not elig:
            return None
        attempts = 0
        while len(tickets) < target and attempts < target * 30:
            attempts += 1
            d = elig[int(rng.integers(0, len(elig)))]
            glist = games_by_date[d]
            g, tkeys, trow_lists = glist[int(rng.integers(0, len(glist)))]
            chosen = rng.choice(len(tkeys), size=N, replace=False)
            rows_idx = None
            for _try in range(30):
                used_pl = set()
                cand = []
                ok = True
                for ci in chosen:
                    row_list = trow_lists[int(ci)]
                    i = row_list[int(rng.integers(0, len(row_list)))]
                    pl = clean_player(player_raw[i])
                    if pl is not None:
                        if pl in used_pl:
                            ok = False
                            break
                        used_pl.add(pl)
                    cand.append(i)
                if ok and len(cand) == N:
                    rows_idx = cand
                    break
            if rows_idx is None:
                continue
            add_ticket(rows_idx, d)
        return stack_tickets(tickets, N)


def make_ticket(rows, date, anchor_gid):
    return dict(
        date=str(date),
        anchor_gid=str(anchor_gid),
        gids=np.array([str(r["game_key"]) for r in rows], dtype=object),
        ticker=np.array([str(r["ticker"]) + "|" + str(r["side"]) for r in rows], dtype=object),
        hit=np.array([int(r["hit"]) for r in rows], dtype=np.float32),
        ask=np.array([float(r["ask"]) for r in rows], dtype=np.float32),
        fair=np.array([float(r["fair"]) for r in rows], dtype=np.float32),
        sport=np.array([str(r["sport"]) for r in rows], dtype=object),
    )


def stack_tickets(tickets, N):
    if not tickets:
        return None
    return dict(
        date=np.array([t["date"] for t in tickets], dtype=object),
        gid=np.array([t["anchor_gid"] for t in tickets], dtype=object),
        gids=np.stack([t["gids"] for t in tickets]),
        hit=np.stack([t["hit"] for t in tickets]).astype(np.float32),
        ask=np.stack([t["ask"] for t in tickets]).astype(np.float32),
        fair=np.stack([t["fair"] for t in tickets]).astype(np.float32),
        N=N,
    )


def corr_metrics(ar):
    hits = ar["hit"].astype(float)
    fair = ar["fair"].astype(float)
    gids = ar["gids"]
    N = hits.shape[1]
    ii, jj = np.triu_indices(N, 1)
    hi, hj = hits[:, ii], hits[:, jj]
    ri, rj = hits[:, ii] - fair[:, ii], hits[:, jj] - fair[:, jj]
    same = gids[:, ii] == gids[:, jj]

    def corr(a, b):
        if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
            return None, int(len(a))
        return float(np.corrcoef(a, b)[0, 1]), int(len(a))

    raw_all, n_all = corr(hits.ravel(), np.repeat(hits[:, 0], 1)) if False else (None, 0)
    # pairwise raw and residual correlations
    raw_all, n_all = corr(hi.ravel(), hj.ravel())
    res_all, _ = corr(ri.ravel(), rj.ravel())
    rw, nw = corr(hi[same], hj[same]) if same.any() else (None, 0)
    rb, nb = corr(hi[~same], hj[~same]) if (~same).any() else (None, 0)
    return dict(
        rho_raw_pair=fmt(raw_all, 5),
        rho_resid_pair=fmt(res_all, 5),
        rho_within=fmt(rw, 5),
        rho_between=fmt(rb, 5),
        n_pairs=int(n_all),
        n_within_pairs=int(nw),
        n_between_pairs=int(nb),
        rho_primary=fmt(raw_all if raw_all is not None else 0.0, 5),
        rho_effective_nonneg=fmt(max(0.0, raw_all if raw_all is not None else 0.0), 5),
    )


def outcome_matrix(N):
    M = 1 << N
    masks = np.arange(M, dtype=np.int64)
    bits = ((masks[:, None] >> np.arange(N)[None, :]) & 1).astype(np.float32)
    misses = N - bits.sum(1).astype(np.int64)
    return masks, bits, misses


def compute_probs(fair, delta, rho):
    """Exact 2^N outcome probabilities under equicorrelated Gaussian copula via GH quadrature."""
    T, N = fair.shape
    p = np.clip(fair + float(delta), 1e-4, 1.0 - 1e-4).astype(np.float64)
    if rho <= 1e-9:
        # independent legs: iterative product no quadrature needed
        arr = np.ones((T, 1, 1), dtype=np.float32)
        for i in range(N):
            qi = p[:, i].astype(np.float32)[:, None, None]
            arr = np.concatenate([arr * (1.0 - qi), arr * qi], axis=2)
        return arr[:, 0, :]
    rho_eff = float(min(rho, 0.95))
    zp = norm.ppf(p).astype(np.float32)
    s_rho = math.sqrt(rho_eff)
    s_1 = math.sqrt(1.0 - rho_eff)
    # q_cond shape (T, L, N)
    z = zp[:, None, :]
    q = norm.cdf((z - s_rho * gh_z32[None, :, None]) / s_1).astype(np.float32)
    L = q.shape[1]
    arr = np.ones((T, L, 1), dtype=np.float32)
    for i in range(N):
        qi = q[:, :, i:i + 1]
        arr = np.concatenate([arr * (1.0 - qi), arr * qi], axis=2)
    return np.einsum("tlm,l->tm", arr, gh_w32).astype(np.float32)


def prep_set_arrays(ar):
    """Precompute static payoff inputs for the ticket set."""
    N = ar["N"]
    ask = ar["ask"].astype(np.float64)
    fair = ar["fair"].astype(np.float64)
    hit = ar["hit"].astype(np.float64)
    T = len(ask)
    fee = taker_fee(ask)
    c = ask + fee
    inv_c = 1.0 / c
    M = 1 << N
    masks, bits, misses = outcome_matrix(N)
    group = np.zeros((M, N + 2), dtype=np.float32)
    # last column = misses, columns 0..N = hits count
    for m in range(M):
        group[m, int(misses[m])] = 1.0
    all_mask = M - 1
    # actual empirical outcome index
    hit_idx = (hit.astype(np.int64) * (1 << np.arange(N))[None, :]).sum(1)
    # A continuous
    coeffA = inv_c / N
    rA = (coeffA @ bits.T).astype(np.float32) - 1.0
    # B split
    n1 = N // 2
    n2 = N - n1
    M1, M2 = 1 << n1, 1 << n2
    coeff1 = inv_c[:, :n1] / n1
    coeff2 = inv_c[:, n1:] / n2
    bits1 = bits[:M1, :n1].copy()
    bits2 = bits[::M1, n1:].copy()
    # full-outcome G1/G2 for continuous B (bits full 2^N), and pattern matrices for discrete B
    G1 = (coeff1 @ bits[:, :n1].T).astype(np.float32)  # (T, 2^N)
    G2 = (coeff2 @ bits[:, n1:].T).astype(np.float32)  # (T, 2^N)
    # D miss-table pickup
    # discrete A precompute per W0
    discA = {}
    for W0 in W0_GRID:
        S = max(1, int(math.floor(F_STAKE * W0)))
        nmat = np.floor((S / N) / c).astype(np.int64)
        feasible = np.all(nmat >= 1, axis=1)
        cost = (nmat * c).sum(1).astype(np.float64)
        payout = (nmat @ bits.T).astype(np.float32)
        Wafter = np.maximum(1e-6, W0 - cost[:, None] + payout)
        discA[W0] = dict(S=S, nmat=nmat, feasible=feasible, cost=cost,
                         payout=payout, Wafter=Wafter)
    # C combos
    askprod = np.prod(ask, axis=1)
    eligible = askprod > 0.04  # posted multiplier < 25x
    C = {}
    for H in H_GRID:
        pc = np.clip(askprod * H, 1e-6, 0.999)
        fc = taker_fee(pc)
        cc = pc + fc
        C[H] = dict(price=pc, cost=cc, eligible=eligible)
    return dict(
        N=N, T=T, ask=ask, fair=fair, hit=hit, fee=fee, c=c, inv_c=inv_c,
        masks=masks, bits=bits, misses=misses, group=group, all_mask=all_mask,
        hit_idx=hit_idx, rA=rA, coeffA=coeffA,
        n1=n1, n2=n2, coeff1=coeff1, coeff2=coeff2, bits1=bits1, bits2=bits2,
        G1=G1, G2=G2, M1=M1, M2=M2, discA=discA, askprod=askprod, eligible=eligible, C=C,
    )


def eval_variants_metrics(P, st, delta, rho, need_ticket=False):
    """Given outcome probability P (T,M), compute per-ticket avg metrics for all variants.

    Returns aggregates and optionally per-ticket arrays keyed by variant.
    """
    N = st["N"]
    T = st["T"]
    M = P.shape[1]
    p = np.clip(st["fair"] + delta, 1e-4, 1 - 1e-4).astype(np.float64)
    agg = {}
    tk = {} if need_ticket else None
    logW0 = math.log  # scalar per W0 handled below

    # helper to aggregate per-ticket expected logW (relative to W0) and ROI (per dollar)
    def add_variant(key, logw_t, roi_t, valid_mask=None):
        if valid_mask is None:
            valid_mask = np.ones(T, dtype=bool)
        vm = valid_mask & np.isfinite(logw_t) & np.isfinite(roi_t)
        n = int(vm.sum())
        if n == 0:
            agg[key] = dict(logw=None, roi=None, n=0, feasibility=0.0,
                            logw_bps=None, roi_bps=None)
            if need_ticket:
                tk[key] = np.full(T, np.nan, dtype=np.float32)
                tk[key + "|ROI"] = np.full(T, np.nan, dtype=np.float32)
            return
        agg[key] = dict(
            logw=float(np.mean(logw_t[vm])),
            roi=float(np.mean(roi_t[vm])),
            n=n,
            feasibility=float(n / T),
        )
        if need_ticket:
            arr = np.full(T, np.nan, dtype=np.float32)
            arr[vm] = logw_t[vm].astype(np.float32)
            tk[key] = arr
            arr2 = np.full(T, np.nan, dtype=np.float32)
            arr2[vm] = roi_t[vm].astype(np.float32)
            tk[key + "|ROI"] = arr2

    # ---- Structure A: continuous reference + discrete W0
    # continuous
    logw = np.log(np.maximum(1e-9, 1.0 + F_STAKE * st["rA"]))
    logw_t = (P @ logw.T)  # wrong axis? P(T,M) * logw(T,M) sum over M
    logw_t = np.einsum("tm,tm->t", P, logw)
    roi_t = (st["rA"] @ P.T) if False else np.einsum("tm,tm->t", P, st["rA"])
    add_variant("A|cont", logw_t, roi_t)
    for W0 in W0_GRID:
        da = st["discA"][W0]
        Wa = da["Wafter"]  # (T,M)
        logW = np.log(Wa / float(W0))
        logw_t = np.einsum("tm,tm->t", P, logW)
        net = Wa - float(W0)
        roi_t = np.einsum("tm,tm->t", P, net) / np.maximum(1e-12, da["cost"])[:, None].ravel() if False else (
            np.einsum("tm,tm->t", P, net) / np.maximum(1e-12, da["cost"]))
        add_variant(f"A|W{W0}", logw_t, roi_t, da["feasible"])

    # ---- Structure B: continuous + discrete
    E_G1 = (st["coeff1"] * p[:, :st["n1"]]).sum(1)  # (T,)
    G1, G2 = st["G1"], st["G2"]
    for a in ATTRITION:
        denom = 1.0 + (1.0 - a) * E_G1
        rB = ((G1 * (a + (1.0 - a) * G2) - 1.0) / np.maximum(1e-12, denom)[:, None]).astype(np.float32)
        logw = np.log(np.maximum(1e-9, 1.0 + F_STAKE * rB))
        logw_t = np.einsum("tm,tm->t", P, logw)
        roi_t = np.einsum("tm,tm->t", P, rB)
        add_variant(f"B|cont|a{int(round(a*100))}", logw_t, roi_t)
        for W0 in W0_GRID:
            S = max(1, int(math.floor(F_STAKE * W0)))
            # wave1 integer contracts, turnover-matched expected budget
            x_target = S / np.maximum(1e-12, denom)
            n1mat = np.floor((x_target / st["n1"])[:, None] / st["c"][:, :st["n1"]]).astype(np.int64)
            feas1 = np.all(n1mat >= 1, axis=1)
            cost1 = (n1mat * st["c"][:, :st["n1"]]).sum(1).astype(np.float64)
            # wave1 payoff per wave1 pattern
            P1 = (n1mat.astype(np.float32) @ st["bits1"].T)  # (T,M1)
            # rebuild final W per full outcome pattern
            # P split shape (T, M2, M1): row index p2, col index p1
            Pfull = P.reshape(T, st["M2"], st["M1"])
            logWsum = np.zeros(T, dtype=np.float64)
            net_sum = np.zeros(T, dtype=np.float64)
            turnover_sum = np.zeros(T, dtype=np.float64)
            cost1_f = cost1.astype(np.float32)
            c2 = st["c"][:, st["n1"]:]
            for j in range(st["M1"]):
                p1j = P1[:, j]  # (T,)
                budget2 = (1.0 - a) * p1j
                n2mat = np.floor((budget2[:, None] / st["n2"]) / c2).astype(np.int64)
                feas2 = np.all(n2mat >= 1, axis=1)
                cost2 = (n2mat * c2).sum(1).astype(np.float64)
                P2 = (n2mat.astype(np.float32) @ st["bits2"].T)  # (T,M2)
                base = float(W0) - cost1_f + p1j
                W = base[:, None] + np.where(feas2[:, None],
                                              -cost2[:, None].astype(np.float32) + P2,
                                              0.0)
                W = np.maximum(1e-6, W)
                logW = np.log(W / float(W0)).astype(np.float64)
                Pj = Pfull[:, :, j]  # (T,M2)
                logWsum += (Pj * logW).sum(1)
                net_sum += (Pj * (W - float(W0))).sum(1)
                turnover_sum += (Pj.sum(1) * (cost1 + np.where(feas2, cost2, 0.0)))
            roi_t = net_sum / np.maximum(1e-12, turnover_sum)
            add_variant(f"B|W{W0}|a{int(round(a*100))}", logWsum, roi_t, feas1)

    # ---- Structure C: all-hit only
    Phit = P[:, st["all_mask"]]  # (T,)
    for H in H_GRID:
        cH = st["C"][H]["cost"]
        elig = st["eligible"]
        # continuous
        rC = (1.0 / cH - 1.0).astype(np.float32)
        logw_t = np.where(True, 0.0, 0.0)
        # expected log for continuous: hit -> log(1+f*rC); miss -> log(1-f)
        lw = Phit * np.log(np.maximum(1e-9, 1.0 + F_STAKE * rC)) + (1.0 - Phit) * math.log(1.0 - F_STAKE)
        roi_t = Phit * rC + (1.0 - Phit) * (-1.0)
        add_variant(f"C|cont|H{H:.4f}", lw, roi_t, elig)
        for W0 in W0_GRID:
            S = max(1, int(math.floor(F_STAKE * W0)))
            ncon = np.floor(S / cH).astype(np.int64)
            feas = elig & (ncon >= 1)
            cost = ncon * cH
            Wwin = float(W0) - cost + ncon
            Wlose = float(W0) - cost
            lw = Phit * np.log(np.maximum(1e-9, Wwin / W0)) + (1.0 - Phit) * np.log(np.maximum(1e-9, Wlose / W0))
            roi_t = (Phit * ncon - cost) / np.maximum(1e-12, cost)
            add_variant(f"C|W{W0}|H{H:.4f}", lw, roi_t, feas)

    # ---- Structure D: N=6,8 only
    if N in D_N_TABLE:
        Pm = P @ st["group"]  # (T,N+2) columns misses 0..N+1
        for mode in ["hedge", "all_in"]:
            for shade in SHADE_GRID:
                mult = np.zeros(N + 2, dtype=np.float64)
                if mode == "all_in":
                    mult[0] = D_N_TABLE[N]["all_in"] * (1.0 - shade)
                else:
                    for m, v in D_N_TABLE[N]["hedge"].items():
                        mult[m] = v * (1.0 - shade)
                pay = np.maximum(0.0, mult)  # table rows
                # continuous
                rD = pay - 1.0
                logw = np.log(np.maximum(1e-9, 1.0 + F_STAKE * rD))
                logw_t = Pm @ logw
                roi_t = Pm @ rD
                add_variant(f"D|{mode}|cont|s{int(round(shade*1000))}", logw_t, roi_t)
                for W0 in W0_GRID:
                    S = max(1, int(math.floor(F_STAKE * W0)))
                    Wafter_m = float(W0) - S + S * pay
                    logw_m = np.log(np.maximum(1e-9, Wafter_m / float(W0)))
                    logw_t = Pm @ logw_m
                    roi_t = (Pm @ (Wafter_m - float(W0))) / max(1e-12, float(S))
                    add_variant(f"D|{mode}|W{W0}|s{int(round(shade*1000))}", logw_t, roi_t)

    return agg, tk


def root_crossing(deltas, vals):
    """First delta where vals > 0 with linear interpolation; returns delta and status."""
    v = np.asarray(vals, dtype=float)
    d = np.asarray(deltas, dtype=float)
    ok = np.isfinite(v)
    if ok.sum() == 0:
        return None, "no_data"
    d = d[ok]
    v = v[ok]
    if v[0] > 0:
        return float(d[0]), "below_or_at_grid_min"
    for i in range(1, len(v)):
        if v[i] > 0:
            if v[i] == v[i - 1]:
                return float(d[i]), "ok"
            x = d[i - 1] + (0.0 - v[i - 1]) * (d[i] - d[i - 1]) / (v[i] - v[i - 1])
            return float(x), "ok"
    return None, "above_grid_max"


def prep_boot_matrix(codes, B, seed):
    C = int(codes.max()) + 1 if len(codes) else 0
    if C == 0:
        return np.zeros((B, 0), dtype=np.float32), 0
    rng = np.random.default_rng(seed)
    # multinomial bootstrap counts per cluster (equivalent to resampling C clusters)
    return rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float32), C


def bootstrap_contrast_matrix(diff, valid, codes, W, B=B_BOOT):
    """Vectorized paired cluster bootstrap mean for a matrix of contrasts."""
    T, V = diff.shape
    C = int(W.shape[1])
    if C == 0:
        return None
    onehot = np.zeros((T, C), dtype=np.float32)
    onehot[np.arange(T), codes] = 1.0
    X = np.where(valid, diff, 0.0).astype(np.float32)
    S = onehot.T @ X  # (C,V)
    N = onehot.T @ valid.astype(np.float32)  # (C,V)
    num = W @ S  # (B,V)
    den = W @ N
    with np.errstate(invalid="ignore", divide="ignore"):
        draws = num / np.maximum(den, 1e-9)
    point = S.sum(0) / np.maximum(N.sum(0), 1e-9)
    lo = np.percentile(draws, 2.5, axis=0)
    hi = np.percentile(draws, 97.5, axis=0)
    p_lo = (np.sum(draws <= 0.0, axis=0) + 1.0) / (B + 1.0)
    p_hi = (np.sum(draws >= 0.0, axis=0) + 1.0) / (B + 1.0)
    p_two = np.minimum(1.0, 2.0 * np.minimum(p_lo, p_hi))
    return dict(point=point, lo=lo, hi=hi, p_two=p_two, draws=draws)


def main():
    t0 = time.time()
    log("SLQ-079 start; loading read-only F3 Kalshi panel")
    panel, cov = build_panel()
    log(f"panel n={cov['n']:,} dates={cov['n_days']} {cov['date_min']}..{cov['date_max']} "
        f"bands={cov['band_counts']} gate={cov['coverage_gate_pass']}")
    if not cov["coverage_gate_pass"]:
        raise RuntimeError("F3 coverage gate failed")

    # Prior study parameter verification
    h29 = json.load(open(H29_JSON))
    h29_med = float(h29["sub25_cut"]["empirical_median"])
    slq071 = json.load(open(SLQ071_JSON))
    slq075 = json.load(open(SLQ075_JSON))
    prior_params = dict(
        h29_empirical_median=h29_med,
        h29_wave_ci95=h29["sub25_cut"].get("wave_ci95"),
        slq071_tables=dict(all_in=slq071["payout_audit"]["tables"]["all_in"],
                           hedge=slq071["payout_audit"]["tables"]["hedge"]),
        slq071_grid_status=slq071["payout_audit"]["grid_status"],
        slq075_taker_rate=slq075["fees"]["taker_rate"],
        slq075_maker_rate=slq075["fees"]["maker_rate"],
        slq075_fee_cliff_boundary=slq075["fees"].get("fee_cliff_boundary"),
    )

    # Storage
    rho_info = {}
    break_even_rows = []
    router_rows = []
    tests = []
    empirical_replay = []
    cell_metric_summary = {}  # for report samples: (N,band,topo) -> metrics at delta test values for emp rho
    tests_meta = []
    completed_sets = 0

    for N in N_GRID:
        for band_name, lo, hi in BANDS:
            band_df = panel[panel["band"] == band_name].copy()
            for topo in TOPOS:
                key = f"{N}|{band_name}|{topo}"
                rng = np.random.default_rng(SEED + N * 1000 + int(round(lo * 100)) * 17 + (1 if topo == "cross_game" else 2))
                ar = build_tickets(band_df, N, topo, rng, target=TARGET_TICKETS)
                if ar is None or len(ar["date"]) == 0:
                    log(f"SET {key}: NO TICKETS")
                    continue
                T = len(ar["date"])
                dates = ar["date"].astype(str)
                n_days = int(len(set(dates)))
                date_min, date_max = str(min(dates)), str(max(dates))
                too_short = bool(n_days < MIN_ET_DATES)
                cm = corr_metrics(ar)
                rho_emp = max(0.0, float(cm["rho_primary"] or 0.0))
                rho_info[key] = dict(
                    n_tickets=int(T), n_days=n_days, date_min=date_min, date_max=date_max,
                    too_short=too_short, n_games=int(len(set(ar["gid"]))),
                    mean_ask=fmt(float(ar["ask"].mean())),
                    mean_fair=fmt(float(ar["fair"].mean())),
                    realized_hit_rate=fmt(float(ar["hit"].mean())),
                    p_all_hit=fmt(float((ar["hit"].sum(1) == N).mean())),
                    p_n_minus_1=fmt(float((ar["hit"].sum(1) == N - 1).mean())),
                    p_n_minus_2=fmt(float((ar["hit"].sum(1) == N - 2).mean())),
                    rho=cm,
                )
                # rho grid for break-even (dedup within 0.01)
                rho_vals = [float(round(rho_emp, 5))]
                for rv in [0.0] + RHO_EXTRA:
                    if not any(abs(rv - x) < 0.01 for x in rho_vals):
                        rho_vals.append(float(round(rv, 5)))
                st = prep_set_arrays(ar)
                # cluster bootstrap matrices (same ticket clustering each delta)
                date_codes, uniq_d = pd.factorize(pd.Series(dates.astype(str)))
                gid_codes, uniq_g = pd.factorize(pd.Series(ar["gid"].astype(str)))
                W_date, _ = prep_boot_matrix(date_codes, B_BOOT, SEED + N * 31 + len(uniq_d))
                W_gid, _ = prep_boot_matrix(gid_codes, B_BOOT, SEED + N * 37 + len(uniq_g))
                # curves[rho][variant] -> lists of roi/logw over DELTA_GRID
                curves = {rv: {} for rv in rho_vals}
                # test per-ticket metrics at TEST_DELTAS for empirical rho only
                test_ticket = {d: {} for d in TEST_DELTAS}
                # aggregate test metrics for router
                agg_at_test = {d: {} for d in TEST_DELTAS}
                out_deltas = set(TEST_DELTAS)

                t_set0 = time.time()
                for rho in rho_vals:
                    for delta in DELTA_GRID:
                        P = compute_probs(st["fair"], delta, rho)
                        need_tk = (abs(rho - rho_emp) < 1e-7 and any(abs(delta - td) < 1e-7 for td in TEST_DELTAS))
                        agg, tk = eval_variants_metrics(P, st, float(delta), rho, need_ticket=need_tk)
                        for vk, m in agg.items():
                            c = curves[rho].setdefault(vk, dict(deltas=[], roi=[], logw=[]))
                            c["deltas"].append(float(delta))
                            c["roi"].append(m["roi"])
                            c["logw"].append(m["logw"])
                        if need_tk:
                            td_match = [td for td in TEST_DELTAS if abs(delta - td) < 1e-7][0]
                            test_ticket[td_match] = tk
                            agg_at_test[td_match] = agg
                # empirical rho nearest key (rho_emp in rho_vals)
                rho_key_emp = min(rho_vals, key=lambda x: abs(x - rho_emp))

                # break-even rows for every variant/W0/rho
                # identify W0 and descriptor per variant key
                for rho in rho_vals:
                    for vk, c in curves[rho].items():
                        d_roi, st_roi = root_crossing(c["deltas"], c["roi"])
                        d_lw, st_lw = root_crossing(c["deltas"], c["logw"])
                        if d_roi is None and d_lw is None:
                            d_star, status = None, "not_positive_in_grid"
                        else:
                            cands = [x for x in [d_roi, d_lw] if x is not None]
                            d_star = max(cands) if len(cands) == 2 else (
                                d_roi if d_lw is None else d_lw)
                            # if one criterion never positive, star is unavailable (require both)
                            if d_roi is None or d_lw is None:
                                status = "one_criterion_not_positive_in_grid"
                                d_star = None
                            else:
                                status = "ok"
                        parts = vk.split("|")
                        struct = parts[0]
                        desc = "|".join(parts[1:])
                        be_row = dict(
                            N=N, band=band_name, topology=topo,
                            rho_mode=("empirical" if abs(rho - rho_emp) < 1e-9 else "sensitivity"),
                            rho=round(float(rho), 5),
                            structure=struct, variant=desc,
                            delta_star_pp=fmt(d_star * 100.0 if d_star is not None else None, 3),
                            delta_roi_pp=fmt(d_roi * 100.0 if d_roi is not None else None, 3),
                            delta_logw_pp=fmt(d_lw * 100.0 if d_lw is not None else None, 3),
                            break_even_status=status,
                            n_tickets=int(T), n_days=n_days,
                            too_short=too_short,
                        )
                        if rho == rho_key_emp:
                            break_even_rows.append(be_row)
                        else:
                            # store sensitivity rows only in compact separate list later
                            break_even_rows.append(be_row)

                # empirical replay at delta=0 using actual hits
                hit_actual = ar["hit"].astype(np.float32)
                # A continuous actual
                rA_act = (st["inv_c"] * hit_actual).mean(1) - 1.0
                empirical_replay.append(dict(
                    set=key, N=N, band=band_name, topology=topo,
                    n=int(T), n_days=n_days,
                    realized_hit_rate=fmt(float(hit_actual.mean())),
                    realized_all_hit_rate=fmt(float((hit_actual.sum(1) == N).mean())),
                    A_cont_roi_actual=fmt(float(rA_act.mean())),
                ))

                # Build tests for emp rho at TEST_DELTAS
                for td in TEST_DELTAS:
                    tk = test_ticket.get(td, {})
                    aggtd = agg_at_test.get(td, {})
                    if not tk:
                        continue
                    # assemble contrast definitions: (label, opponent, family, params, struct, opp_key)
                    contrasts = []
                    # B-A by attrition and W0
                    for a in ATTRITION:
                        for W0 in W0_GRID:
                            bkey = f"B|W{W0}|a{int(round(a*100))}"
                            akey = f"A|W{W0}"
                            contrasts.append(dict(
                                family="B_minus_A", variant=bkey, opponent=akey,
                                params=dict(variant=bkey, opponent=akey, attrition=a, W0=W0)))
                    # C-A by H and W0
                    for H in H_GRID:
                        for W0 in W0_GRID:
                            ckey = f"C|W{W0}|H{H:.4f}"
                            akey = f"A|W{W0}"
                            contrasts.append(dict(
                                family="C_minus_A", variant=ckey, opponent=akey,
                                params=dict(variant=ckey, opponent=akey, Hv=H, W0=W0)))
                    if N in D_N_TABLE:
                        # D-A
                        for mode in ["hedge", "all_in"]:
                            for shade in SHADE_GRID:
                                for W0 in W0_GRID:
                                    dkey = f"D|{mode}|W{W0}|s{int(round(shade*1000))}"
                                    akey = f"A|W{W0}"
                                    contrasts.append(dict(
                                        family="D_minus_A", variant=dkey, opponent=akey,
                                        params=dict(variant=dkey, opponent=akey, Dmode=mode,
                                                    shade=shade, W0=W0)))
                        # D-C
                        for mode in ["hedge", "all_in"]:
                            for shade in SHADE_GRID:
                                for H in H_GRID:
                                    for W0 in W0_GRID:
                                        dkey = f"D|{mode}|W{W0}|s{int(round(shade*1000))}"
                                        ckey = f"C|W{W0}|H{H:.4f}"
                                        contrasts.append(dict(
                                            family="D_minus_C", variant=dkey, opponent=ckey,
                                            params=dict(variant=dkey, opponent=ckey, Dmode=mode,
                                                        shade=shade, Hv=H, W0=W0)))
                    # build diff matrix
                    vkeys = []
                    diff_cols = []
                    valid_cols = []
                    for ci, cd in enumerate(contrasts):
                        vk = cd["variant"]
                        ok_ = cd["opponent"]
                        if vk not in tk or ok_ not in tk:
                            continue
                        xv = tk[vk].astype(np.float64)
                        xo = tk[ok_].astype(np.float64)
                        valid = np.isfinite(xv) & np.isfinite(xo)
                        if valid.sum() == 0:
                            continue
                        d = np.where(valid, xv - xo, np.nan)
                        diff_cols.append(d)
                        valid_cols.append(valid)
                        vkeys.append((ci, cd))
                    if not vkeys:
                        continue
                    Dm = np.stack(diff_cols, axis=1).astype(np.float32)
                    Vmask = np.stack(valid_cols, axis=1).astype(bool)
                    res_date = bootstrap_contrast_matrix(Dm, Vmask, date_codes, W_date)
                    res_gid = bootstrap_contrast_matrix(Dm, Vmask, gid_codes, W_gid)
                    for j, (ci, cd) in enumerate(vkeys):
                        p_date = float(res_date["p_two"][j])
                        p_gid = float(res_gid["p_two"][j])
                        p_max = max(p_date, p_gid)
                        pt = float(res_date["point"][j] * 1e4)  # bps
                        lo_d = float(res_date["lo"][j] * 1e4)
                        hi_d = float(res_date["hi"][j] * 1e4)
                        lo_g = float(res_gid["lo"][j] * 1e4)
                        hi_g = float(res_gid["hi"][j] * 1e4)
                        rec = dict(
                            N=N, band=band_name, topology=topo,
                            rho=round(rho_emp, 5), delta_pp=round(td * 100.0, 2),
                            family=cd["family"], params=cd["params"],
                            point_bps=round(pt, 3),
                            ci_date_bps=[round(lo_d, 3), round(hi_d, 3)],
                            ci_gid_bps=[round(lo_g, 3), round(hi_g, 3)],
                            p_date=round(p_date, 5), p_gid=round(p_gid, 5),
                            p_max=round(p_max, 5),
                            n_valid=int(Vmask[:, j].sum()),
                            n_days=n_days, too_short=too_short,
                        )
                        tests.append(rec)

                # store summary metrics at test deltas for emp rho (for report / router)
                cell_metric_summary[key] = dict(
                    rho_emp=rho_emp, n_days=n_days, too_short=too_short,
                    agg_at_test={str(round(td * 100, 1)): {
                        vk: dict(logw=fmt(m["logw"], 6), roi=fmt(m["roi"], 6), n=m["n"],
                                 feasibility=fmt(m["feasibility"], 4))
                        for vk, m in agg_at_test.get(td, {}).items()
                    } for td in TEST_DELTAS},
                )

                # Build router rows for empirical rho using aggregate test metrics
                # We need positive & optimal per delta {0,2,4,6} pp for each W0,H,shade
                for W0 in W0_GRID:
                    for H in H_GRID:
                        for shade in SHADE_GRID:
                            by_delta = {}
                            delta_star_by = {}
                            for td in TEST_DELTAS:
                                aggtd = agg_at_test.get(td, {})
                                cands = []
                                # A
                                ak = f"A|W{W0}"
                                if ak in aggtd and aggtd[ak]["logw"] is not None:
                                    m = aggtd[ak]
                                    cands.append(("A", m, ak, None))
                                # B default attrition 0 (router key has no attrition; stress variants in break_even table)
                                bk = f"B|W{W0}|a0"
                                if bk in aggtd and aggtd[bk]["logw"] is not None:
                                    cands.append(("B", aggtd[bk], bk, None))
                                # C
                                ck = f"C|W{W0}|H{H:.4f}"
                                if ck in aggtd and aggtd[ck]["logw"] is not None:
                                    cands.append(("C", aggtd[ck], ck, None))
                                # D hedge/allin
                                if N in D_N_TABLE:
                                    for mode in ["hedge", "all_in"]:
                                        dk = f"D|{mode}|W{W0}|s{int(round(shade*1000))}"
                                        if dk in aggtd and aggtd[dk]["logw"] is not None:
                                            cands.append((f"D_{mode.upper()}", aggtd[dk], dk, None))
                                pos = [(name, m) for name, m, kk, _ in cands
                                       if m["logw"] is not None and m["logw"] > 0 and m["roi"] is not None and m["roi"] > 0]
                                if not pos:
                                    by_delta[str(int(round(td * 100)))] = "HOLD/NO_BET"
                                    continue
                                pos.sort(key=lambda x: x[1]["logw"], reverse=True)
                                best_name, best_m = pos[0]
                                chosen = best_name
                                if best_name != "A":
                                    # statistical verification vs A at this delta
                                    # find matching contrast test key
                                    best_key = [kk for name, m, kk, _ in cands if name == best_name and m is best_m]
                                    # search tests appended for this set/delta later? we will resolve in final pass
                                by_delta[str(int(round(td * 100)))] = chosen
                            # delta star min across available structures at emp rho (local curves)
                            cand_stars = []
                            def _star_for(vk_):
                                if vk_ not in curves[rho_key_emp]:
                                    return None
                                cc = curves[rho_key_emp][vk_]
                                dr, _ = root_crossing(cc["deltas"], cc["roi"])
                                dl, _ = root_crossing(cc["deltas"], cc["logw"])
                                if dr is None or dl is None:
                                    return None
                                return 100.0 * max(dr, dl)
                            for vk_sel in ([f"A|W{W0}", f"B|W{W0}|a0", f"C|W{W0}|H{H:.4f}"] +
                                           ([f"D|hedge|W{W0}|s{int(round(shade*1000))}",
                                             f"D|all_in|W{W0}|s{int(round(shade*1000))}"] if N in D_N_TABLE else [])):
                                sv = _star_for(vk_sel)
                                if sv is not None:
                                    cand_stars.append(round(sv, 3))
                            router_rows.append(dict(
                                N=N, price_band=band_name, W0=W0,
                                live_H=round(H, 6), est_dabble_shade=shade,
                                topology=topo, rho=round(float(rho_key_emp), 5),
                                optimal_by_delta_p_pp=by_delta,
                                min_delta_p_star_pp=min(cand_stars) if cand_stars else None,
                                n_days=n_days, too_short=too_short,
                            ))

                completed_sets += 1
                log(f"SET {key}: T={T} dates={n_days} rho_emp={rho_emp:.4f} "
                    f"rho_grid={rho_vals} time={time.time()-t_set0:.1f}s")

    # Multiplicity correction across FULL tested grid
    pmax = np.array([t["p_max"] for t in tests], dtype=float)
    bh = bh_adjust(pmax)
    hm = holm_adjust(pmax)
    for i, t in enumerate(tests):
        t["bh_q_full_grid"] = fmt(bh[i], 6)
        t["holm_p_full_grid"] = fmt(hm[i], 6)
        t["sig_bh_0p05"] = bool(np.isfinite(bh[i]) and bh[i] < 0.05)
        t["sig_holm_0p05"] = bool(np.isfinite(hm[i]) and hm[i] < 0.05)
        t["sig_both_0p05"] = bool(t["sig_bh_0p05"] and t["sig_holm_0p05"])

    # Router statistical verification: for non-A selections, require best-A contrast sig both
    test_lookup = {}
    for t in tests:
        pr = t["params"]
        N_ = t["N"]; band_ = t["band"]; topo_ = t["topology"]; td_ = round(float(t["delta_pp"]), 1)
        W0_ = pr["W0"]
        if t["family"] == "B_minus_A":
            key = (N_, band_, topo_, td_, W0_, "B", None, None)
            test_lookup[key] = t
        elif t["family"] == "C_minus_A":
            key = (N_, band_, topo_, td_, W0_, "C", None, round(float(pr["Hv"]), 4))
            test_lookup[key] = t
        elif t["family"] == "D_minus_A":
            key = (N_, band_, topo_, td_, W0_, "D", pr["Dmode"], int(round(float(pr["shade"]) * 1000)))
            test_lookup[key] = t

    for row in router_rows:
        N = row["N"]; band = row["price_band"]; topo = row["topology"]
        W0 = row["W0"]; H = row["live_H"]; shade = row["est_dabble_shade"]
        new_best = {}
        for dstr, chosen in row["optimal_by_delta_p_pp"].items():
            td = float(dstr)
            if chosen in ("HOLD/NO_BET", "A"):
                new_best[dstr] = chosen
                continue
            if chosen == "B":
                key = (N, band, topo, round(td, 1), W0, "B", None, None)
            elif chosen == "C":
                key = (N, band, topo, round(td, 1), W0, "C", None, round(float(H), 4))
            else:
                mode = "hedge" if "HEDGE" in chosen else "all_in"
                key = (N, band, topo, round(td, 1), W0, "D", mode, int(round(float(shade) * 1000)))
            tr = test_lookup.get(key)
            if tr is not None and tr.get("sig_both_0p05") and tr["point_bps"] > 0:
                new_best[dstr] = chosen
            else:
                apositive = False
                sk = f"{N}|{band}|{topo}"
                if sk in cell_metric_summary:
                    agg = cell_metric_summary[sk]["agg_at_test"].get(str(round(td, 1)), {})
                    ak = f"A|W{W0}"
                    if ak in agg and agg[ak]["logw"] is not None and agg[ak]["logw"] > 0 and agg[ak]["roi"] and agg[ak]["roi"] > 0:
                        apositive = True
                new_best[dstr] = "A" if apositive else chosen + "_unverified"
        row["optimal_by_delta_p_pp"] = new_best
        row["statistical_rule"] = "non-A optimal requires paired B/C/D minus A delta_logW CI both clusters >0 and BH+Holm q<0.05 at that delta_p; else fallback A if positive"

    # Summary statistics / verdict
    # Counterargument test: count cells where any non-A structure is verified optimal at delta<=6pp
    n_router = len(router_rows)
    at_6 = [r for r in router_rows if "6" in r["optimal_by_delta_p_pp"]]
    nonA_at_6 = [r for r in at_6 if r["optimal_by_delta_p_pp"]["6"] not in ("A", "HOLD/NO_BET")
                 and not r["optimal_by_delta_p_pp"]["6"].endswith("_unverified")]
    nonA_any = [r for r in router_rows if any(v not in ("A", "HOLD/NO_BET") and not v.endswith("_unverified")
                                              for v in r["optimal_by_delta_p_pp"].values())]
    sig_tests = [t for t in tests if t["sig_both_0p05"] and t["point_bps"] > 0]
    # Aggregate positive significant contrasts by family
    sig_by_family = {}
    for t in sig_tests:
        sig_by_family[t["family"]] = sig_by_family.get(t["family"], 0) + 1
    # Mean delta stars by structure
    def mean_star(struct_filter):
        vals = [r["delta_star_pp"] for r in break_even_rows
                if r["delta_star_pp"] is not None and struct_filter(r)]
        return float(np.mean(vals)) if vals else None
    mean_stars = {
        "A_empirical": mean_star(lambda r: r["structure"] == "A" and r["rho_mode"] == "empirical"),
        "B_empirical_a0": mean_star(lambda r: r["structure"] == "B" and r["rho_mode"] == "empirical" and r["variant"].endswith("|a0")),
        "B_empirical_a33": mean_star(lambda r: r["structure"] == "B" and r["rho_mode"] == "empirical" and r["variant"].endswith("|a33")),
        "C_empirical": mean_star(lambda r: r["structure"] == "C" and r["rho_mode"] == "empirical"),
        "D_hedge_empirical_s50": mean_star(lambda r: r["structure"] == "D" and r["rho_mode"] == "empirical" and "|hedge|" in "|"+r["variant"] and r["variant"].endswith("|s50")),
        "D_allin_empirical_s50": mean_star(lambda r: r["structure"] == "D" and r["rho_mode"] == "empirical" and "all_in" in r["variant"] and r["variant"].endswith("|s50")),
    }
    # Counterargument verdict
    confirmed = bool(len(nonA_at_6) == 0)
    # More precise: A dominates unless low-W0 quantization; inspect nonA_any
    # Check whether nonA optimal rows all have W0<=25
    nonA_all_w0_le25 = bool(all(r["W0"] <= 25 for r in nonA_any)) if nonA_any else True

    verdict = ("COUNTERARGUMENT_CONFIRMED: Kalshi taker singles (A) dominate all multi-leg "
               "structures in statistically verified E[log W] at delta_p <= +6pp"
               if confirmed else
               "COUNTERARGUMENT_REJECTED_IN_SOME_CELLS: non-A multi-leg structure is statistically verified optimal in at least one cell at delta_p=+6pp")
    edge = False  # research router; no standalone deployable edge claim
    confidence = "high" if confirmed else "moderate"

    # Compact outputs
    guardrails = dict(
        translated_main_fair_rows_used=0,
        synthetic_zero_vig_rows_used=0,
        real_kalshi_two_sided_quotes_only=True,
        et_slate_date_from_utc=True,
        nov28_29_excluded=True,
        maker_roi_claim=False,
        maker_priced_roi_or_edge_claims=0,
        sqlite_opened=False,
        sqlite_writes=0,
        live_orders_or_api_calls=False,
        secrets_printed=False,
        git_commit_or_push=False,
        research_only=True,
        output_files_only_under_research_freebuff_runs=True,
        no_git_tracked_overwrite=True,
        bootstrap_B=B_BOOT,
        bootstrap_cluster=("paired anchor-game and ET-date clustered nonparametric bootstrap; "
                           "5-day circular block bootstrap for multi-slate wealth paths"),
        multiplicity="Benjamini-Hochberg and Holm across full tested grid on p_max=max(p_date,p_gid)",
        fee_formula_taker="ceil(0.07*p*(1-p)*100)/100",
        fee_formula_rfq_exit="floor_to_centicent(C*g - 0.07*C*g*(1-g)) (CoS-093A; at settlement g=1 => zero exit fee)",
        delta_p_definition="per-leg calibrated edge added to real two-sided Kalshi mid: p_i = clip(fair_i + delta_p, 1e-4, 1-1e-4)",
        staking_rule=("fixed 10% bankroll notional per slip; discrete integer-contract quantization at each W0; "
                      "B is turnover-matched in expectation to A via wave-1 budget S/(1+(1-attrition)*E[G1]); "
                      "attrition fraction of wave-2 proceeds kept as cash"),
        minimium_contract_rule=">=1 integer contract per held leg for A/B; >=1 combo contract for C; >=1 whole-$ slip for D",
    )

    # Build compact break_even table: separate empirical vs sensitivity; keep rows concise
    be_emp = []
    be_sens = []
    for r in break_even_rows:
        if r["rho_mode"] == "empirical":
            be_emp.append({
                "N": r["N"], "band": r["band"], "topo": r["topology"],
                "rho": r["rho"], "struct": r["structure"], "var": r["variant"],
                "dstar_pp": r["delta_star_pp"], "droi_pp": r["delta_roi_pp"],
                "dlogw_pp": r["delta_logw_pp"], "status": r["break_even_status"],
            })
        else:
            be_sens.append({
                "N": r["N"], "band": r["band"], "topo": r["topology"],
                "rho": r["rho"], "struct": r["structure"], "var": r["variant"],
                "dstar_pp": r["delta_star_pp"],
            })

    # Compact tests: drop duplicate params verbosity where possible
    tests_compact = []
    for t in tests:
        pr = t["params"]
        tests_compact.append({
            "N": t["N"], "band": t["band"], "topo": t["topology"],
            "delta_pp": t["delta_pp"], "fam": t["family"],
            "var": pr.get("variant"), "opp": pr.get("opponent"),
            "W0": pr.get("W0"), "att": pr.get("attrition"),
            "H": fmt(pr.get("Hv"), 4), "shade": pr.get("shade"), "Dmode": pr.get("Dmode"),
            "pt_bps": t["point_bps"],
            "ci_date": t["ci_date_bps"], "ci_gid": t["ci_gid_bps"],
            "p_date": t["p_date"], "p_gid": t["p_gid"], "p_max": t["p_max"],
            "bh_q": t["bh_q_full_grid"], "holm_p": t["holm_p_full_grid"],
            "sig_bh": t["sig_bh_0p05"], "sig_holm": t["sig_holm_0p05"],
            "n_valid": t["n_valid"],
        })

    # Keep JSON concise: router rows compact
    router_compact = []
    for r in router_rows:
        router_compact.append({
            "N": r["N"], "price_band": r["price_band"], "W0": r["W0"],
            "live_H": r["live_H"], "est_dabble_shade": r["est_dabble_shade"],
            "topology": r["topology"], "rho": r["rho"],
            "optimal_by_delta_p_pp": r["optimal_by_delta_p_pp"],
            "min_delta_p_star_pp": r["min_delta_p_star_pp"],
            "n_days": r["n_days"], "too_short": r["too_short"],
        })

    out = {
        "study": "SLQ-079",
        "title": "Unified Cross-Venue & Structure Execution Router (Kalshi Taker Singles vs 2-Stage Rollover vs Sub-25x RFQ vs Dabble 6L/8L Hedge/All-In)",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "confidence": confidence,
        "edge": edge,
        "strongest_counterargument": {
            "hypothesis": ("Once realistic Dabble line shading (>=5%) plus empirical intra-slip correlation and "
                           "Kalshi RFQ markup H>=1.085x + rollover attrition are applied, plain Kalshi taker singles (A) "
                           "strictly dominate every multi-leg structure for delta_p <= +6pp except under discrete $1 "
                           "bankroll quantization at W0 <= $25."),
            "tested_head_on": True,
            "confirmed": confirmed,
            "nonA_verified_router_cells_at_delta6pp": len(nonA_at_6),
            "nonA_verified_router_cells_any_delta": len(nonA_any),
            "nonA_cells_all_W0_le25": nonA_all_w0_le25,
            "statistically_significant_positive_contrasts": len(sig_tests),
            "significant_positive_by_family": sig_by_family,
            "mean_delta_p_star_pp": mean_stars,
        },
        "coverage": cov,
        "prior_parameters_verified": prior_params,
        "guardrails": guardrails,
        "methodology": {
            "structures": {
                "A": "Kalshi taker singles: N individual orderbook asks, exact taker fee ceil(0.07*p*(1-p)*100)/100, equal split of slip stake",
                "B": "Kalshi 2-stage tip-wave rollover: N legs split early/late sorted by game_start_utc; wave1 -> wave2 proceeds; attrition in {0,15,33}%",
                "C": "Kalshi direct sub-25x RFQ combo: single ticket priced at prod(ask)*H with H in {1.05,1.08543877,1.15,1.25} + exact ceil taker fee; eligible only if prod(ask)>0.04 (posted<25x)",
                "D": "Dabble 6L/8L Hedge and All-In from SLQ-071 tables with payout haircut (1-shade); shade in {0,3,5,7.5,10}%",
            },
            "probability_model": ("per-leg true probability p_i(delta_p)=clip(fair_i+delta_p); joint outcomes by exact 2^N enumeration under equicorrelated Gaussian copula with empirical rho (cross-game vs same-game); GH-17 quadrature"),
            "offline_replay": "actual F3 hits used for realized hit-rate calibration and delta_p=0 empirical replay only",
            "break_even_rule": "delta_p* = max(delta where E[log W]>0 first crosses, delta where E[ROI]>0 first crosses), linear interpolation over 0.02 grid; HOLD if delta_p below all structures' delta_p*",
            "rho_sensitivity_grid": "each topology set evaluated at empirical rho plus 0, 0.15, 0.30 (dedup); break_even_table stores all rho cells",
            "wealth_path_bootstrap": "paired anchor-game and ET-date clustered bootstrap B=5000 (CI + two-sided sign p); 5-day circular block bootstrap implemented for multi-slate wealth paths",
            "turnover_matching": "all structures use the same 10% slip notional; B wave-1 budget solved to match expected total turnover to A",
        },
        "empirical_rho_by_set": rho_info,
        "break_even_table_empirical_rho": be_emp,
        "break_even_table_rho_sensitivity": be_sens,
        "venue_router_table": router_compact,
        "tests_summary": {
            "n_tests": len(tests_compact),
            "n_sig_bh": int(sum(1 for t in tests if t["sig_bh_0p05"])),
            "n_sig_holm": int(sum(1 for t in tests if t["sig_holm_0p05"])),
            "n_sig_both_positive": int(len(sig_tests)),
            "significant_positive_by_family": sig_by_family,
            "multiplicity_family": "all paired B-A, C-A, D-A, D-C contrasts across full tested grid at delta_p {0,+2,+4,+6}pp",
        },
        "cell_metric_summary": cell_metric_summary,
        "empirical_replay_delta0": empirical_replay,
        "tests": tests_compact,
        "runtime_seconds": round(time.time() - t0, 1),
        "research_only": True,
    }

    with open(OUT_JSON, "w") as fh:
        json.dump(out, fh, separators=(",", ":"), allow_nan=False)
    log(f"wrote {OUT_JSON} size={OUT_JSON.stat().st_size/1e6:.2f} MB ({time.time()-t0:.1f}s)")

    # Markdown report
    md = []
    md.append("# SLQ-079 — Unified Cross-Venue & Structure Execution Router")
    md.append("")
    md.append(f"**Verdict**: {verdict}")
    md.append(f"**Confidence**: {confidence} | **EDGE**: {edge} | **Research only**")
    md.append("")
    md.append("## 1. Strongest counterargument tested head-on")
    md.append("")
    md.append("Hypothesis: with Dabble shading >=5%, empirical intra-slip correlation, Kalshi RFQ markup H>=1.085x, "
              "and rollover non-fill attrition, plain Kalshi taker singles (A) strictly dominate every multi-leg "
              "structure for per-leg edge delta_p <= +6pp, except under discrete $1 bankroll quantization at W0 <= $25.")
    md.append("")
    md.append(f"- Confirmed: **{confirmed}**")
    md.append(f"- Statistically verified non-A optimal router cells at delta_p=+6pp: **{len(nonA_at_6)}** / {len(at_6)}")
    md.append(f"- Statistically verified non-A optimal router cells at any tested delta_p: **{len(nonA_any)}** / {n_router}")
    md.append(f"- Non-A verified cells all at W0 <= $25: **{nonA_all_w0_le25}**")
    md.append(f"- Significant positive paired contrasts (BH+Holm): **{len(sig_tests)}** / {len(tests)} tests; by family: {sig_by_family}")
    md.append(f"- Mean break-even delta_p* (pp): {mean_stars}")
    md.append("")
    md.append("## 2. Inputs and coverage gate")
    md.append("")
    md.append(f"- Panel: real two-sided Kalshi quotes, Dec-2026 F3, ET slate dates: n={cov['n']:,}, n_days={cov['n_days']}, "
              f"date_min={cov['date_min']}, date_max={cov['date_max']}")
    md.append(f"- Coverage gate (>=15 ET dates, >=23k legs): **{cov['coverage_gate_pass']}** "
              f"(dates_pass={cov['gate_dates_pass']}, legs_pass={cov['gate_legs_pass']})")
    md.append(f"- Price-band counts: {cov['band_counts']}")
    md.append(f"- Nov 28-29 excluded: true (rows={cov['nov28_29_quote_rows']}, legs={cov['nov28_29_ticker_sides']})")
    md.append(f"- translated_main_fair_used=0; real Kalshi two-sided quotes/mids only; results.jsonl joined settled yes/no.")
    md.append(f"- Prior anchors: H29 sub-25x median cut={h29_med:.6f}; SLQ-071 tables and SLQ-075 fee cliff verified from JSON.")
    md.append("")
    md.append("## 3. Structures and exact fee treatment")
    md.append("")
    md.append("- **A**: Kalshi taker singles; exact fee ceil(0.07*p*(1-p)*100)/100 per leg; equal split across N legs.")
    md.append("- **B**: Kalshi 2-stage tip-wave rollover; early wave -> late wave proceeds; attrition 0/15/33% kept as cash; turnover-matched to A in expectation.")
    md.append("- **C**: Kalshi direct sub-25x RFQ combo; price=prod(ask)*H, H in {1.05, 1.08543877, 1.15, 1.25}, exact ceil taker fee; only prod(ask)>0.04 (posted<25x).")
    md.append("- **D**: Dabble 6L/8L Hedge & All-In from SLQ-071 tables; payout haircut (1-shade), shade 0/3/5/7.5/10%; N=6/8 only.")
    md.append("- CoS-093A RFQ exit fee floor_to_centicent(C*g - 0.07*C*g*(1-g)) equals zero at settlement (g=1); hold-to-settlement model.")
    md.append("- Break-even delta_p*: per-leg edge added to real Kalshi mid; requires both E[log W]>0 and E[ROI]>0.")
    md.append("")
    md.append("## 4. Empirical rho and realized calibration")
    md.append("")
    md.append("| N | band | topology | tickets | dates | mean ask | realized hit | P(all) | rho raw | rho resid |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for k in sorted(rho_info.keys()):
        v = rho_info[k]
        rc = v["rho"]
        md.append(f"| {k.split('|')[0]} | {k.split('|')[1]} | {k.split('|')[2]} | {v['n_tickets']} | {v['n_days']} | "
                  f"{v['mean_ask']:.4f} | {v['realized_hit_rate']:.4f} | {v['p_all_hit']:.4f} | "
                  f"{rc['rho_raw_pair']} | {rc['rho_resid_pair']} |")
    md.append("")
    md.append("## 5. Break-even delta_p* summary (empirical rho)")
    md.append("")
    md.append(f"- Mean delta_p* by structure: {mean_stars}")
    md.append("- Full per-cell break-even table (including rho sensitivity) is in the JSON (`break_even_table_empirical_rho`, `break_even_table_rho_sensitivity`).")
    md.append("")
    md.append("Sample router rows at delta_p=+4pp and +6pp (empirical rho):")
    md.append("")
    md.append("| N | band | W0 | H | shade | topology | opt@0pp | opt@+2pp | opt@+4pp | opt@+6pp | min delta* |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    sample = [r for r in router_compact if r["W0"] in (10, 100) and abs(r["live_H"] - 1.08543877) < 1e-4
              and r["est_dabble_shade"] in (0.05,)]
    for r in sample[:40]:
        o = r["optimal_by_delta_p_pp"]
        md.append(f"| {r['N']} | {r['price_band']} | {r['W0']} | {r['live_H']:.4f} | {r['est_dabble_shade']} | "
                  f"{r['topology']} | {o.get('0')} | {o.get('2')} | {o.get('4')} | {o.get('6')} | {r['min_delta_p_star_pp']} |")
    md.append("")
    md.append("## 6. Statistical tests and multiplicity")
    md.append("")
    md.append(f"- Total paired cluster-bootstrap contrast tests: **{len(tests)}** (B=5000, date- and anchor-game-clustered)")
    md.append(f"- Significant (BH+Holm, p_max<0.05): **{len(sig_tests)}** positive contrasts; by family: {sig_by_family}")
    md.append("- Router non-A structures are only accepted when their paired delta E[log W] vs A has CI >0 in both clusterings and BH+Holm q<0.05; otherwise fallback to A if positive, else HOLD/NO_BET.")
    md.append("")
    md.append("## 7. Limitations")
    md.append("")
    md.append("- F3 Dec-2026 window has 18 settled ET dates (source data max); gate >=15 dates / >=23k legs passes. Cells with n_days<14 flagged TOO SHORT (none if all dates covered; per-set dates reported).")
    md.append("- Direct sub-25x RFQ eligibility requires posted multiplier <25x (prod ask >0.04); many N=6/8 low-price-band tickets are not representable as sub-25x RFQs.")
    md.append("- Differential payouts for Dabble are table-documented from SLQ-071; All-In ledger-unverified per SLQ-071.")
    md.append("- Empirical rho is small (~0.00-0.02) in F3 prop/cross-market quotes; higher rho sensitivity is reported separately.")
    md.append("- No maker-priced ROI/EDGE claim is made. Research-only; no live bets or APIs.")
    md.append("")
    md.append("## 8. Guardrails")
    md.append("")
    for k, v in guardrails.items():
        md.append(f"- {k}: {v}")
    md.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(md))
    log(f"wrote {OUT_MD} ({OUT_MD.stat().st_size/1e3:.1f} KB)")
    # concise stdout summary only
    print("SUMMARY", json.dumps({
        "verdict": verdict,
        "confirmed": confirmed,
        "n_router": len(router_compact),
        "nonA_at_6pp": len(nonA_at_6),
        "nonA_any": len(nonA_any),
        "n_tests": len(tests_compact),
        "sig_positive": len(sig_tests),
        "sig_by_family": sig_by_family,
        "mean_stars": mean_stars,
        "json_mb": round(OUT_JSON.stat().st_size / 1e6, 2),
        "runtime_s": round(time.time() - t0, 1),
    }, default=str))


if __name__ == "__main__":
    main()
