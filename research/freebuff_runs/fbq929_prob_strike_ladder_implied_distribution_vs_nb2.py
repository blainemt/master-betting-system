#!/usr/bin/env python3
"""FBQ-929: Statistical (NB2/ZINB) -- Kalshi player-prop strike ladder implied
count distribution vs fitted NB2/ZINB (tail-shape mispricing vs level).

Research only. Read-only inputs. No bets, no RFQs/trading APIs, no secrets,
no live process/model edits, no DB writes. All new files live in
research/freebuff_runs/.

Design
------
1. Audit local inputs and the CoS-064 F3 coverage gate (full multi-date
   research/model_continuous/quote_time_log + research/forward_tracker/results.jsonl).
2. Build Kalshi Dec-2026 player-prop strike ladders from
   kalshi_pregame_snapshots.parquet (KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT/KXNHLPTS),
   latest paired pregame yes/no snapshot per ticker (0 < minutes_to_tip <= 1440),
   ET slate_date via America/New_York on game_start_utc, ticker metadata from
   quote_time_log, outcomes from ET-matched box tables (validated against
   results.jsonl finalized yes/no where available). Verify ladder monotonicity.
3. Fit NB2 and ZINB per player from box tables (MLE on the most recent 80 played
   games strictly before the test period; min 5 games, pooled fallback).
   * Historical walk-forward: NBA seasons (< test season train -> test 2024-25,
     2025-26; hist_panel rebuilt by verified fbq795 builder, real-vig
     consensus_main, translated_main_fair rows used = 0) and NHL player_points
     (fs_nhl_contracts_features, real-vig consensus main; folds 2024-25, 2025-26,
     2026-27 through 2026-10-20).
   * Dec-2026 Kalshi fixed split: fit on box data strictly before 2026-12-11
     (train dates 2026-12-03..2026-12-10 for rule freezing), test
     2026-12-11..latest settled ET date (ladder snapshots through 2026-12-26).
   Pure NB2/ZINB plus a market-anchored shape model (mean anchored so the main
   rung matches Kalshi mid, dispersion fitted from box data) isolate tail shape.
4. Tail-shape comparison: fitted vs implied tail probabilities by market
   probability bucket, top-strike gap, and ladder-implied NB2 alpha vs player
   fitted alpha.
5. Fee-adjusted ROI at real Kalshi asks (exact taker fee
   ceil(7*p*(1-p)-1e-9)/100 per $1, spread <= 0.05, DNP excluded, ask in
   [0.05,0.97]) of the pre-registered frozen tail-gap rule vs a price-matched
   placebo; every cell in a ledger gets BH and Holm. Historical real-vig
   consensus-ask ROI cells are diagnostic and flagged as a separate price
   source. No maker-ROI claim is made.
6. Brier/log-loss comparison vs Kalshi mid and B1_market_close (real-vig book
   consensus close; sharp_event_odds Dec-2026 main-line pair de-vig plus
   proportional-de-vig alternate-line ladder, median across >=2 books).
7. Feature discovery: >=2 new causal candidate variables from local box/PBP
   tables (rotation microstructure, shot-diet geometry, opportunity role,
   matchup pace, schedule/fatigue, market microstructure), strictly WF-tested
   with Brier/log-loss deltas, clustered bootstraps, BH/Holm.
8. Verdict gate per prompt; JSON + Markdown report. Preds CSV written only if
   EDGE or DEPLOYABLE FIX.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln
from scipy.stats import nbinom

T0 = time.time()
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
DATA19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
AFL5 = ROOT / "research" / "agent37_fleet" / "jobs" / "afl5_inputs"
FBQ795 = OUT / "fbq795_work"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS_JL = ROOT / "research" / "forward_tracker" / "results.jsonl"
SNAP = str(DATA19 / "kalshi_pregame_snapshots.parquet")
SHARP = str(DATA19 / "sharp_event_odds.parquet")
KGAMES_NBA = str(DATA19 / "nba_games.parquet")
KGAMES_NHL = str(DATA19 / "nhl_games.parquet")
KGAMES_NFL = str(DATA19 / "nfl_games.parquet")
KBOX_NBA = str(DATA19 / "nba_box_player_games.parquet")
KBOX_NHL = str(DATA19 / "nhl_box_player_games.parquet")
KINJ_NBA = str(DATA19 / "nba_injury_snapshots.parquet")
KCOMBO = str(DATA19 / "kalshi_combo_legs.parquet")
BOOK_DEC = str(DATA19 / "book_game_snapshots_dec.parquet")
ODDS_DB = ROOT / "data" / "odds_hist.db"
REAL_KCOMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
BOX_COMPACT = FBQ795 / "box_compact.parquet"
HIST_NBA = FBQ795 / "hist_panel.parquet"
F3_NBA = FBQ795 / "f3_panel.parquet"
FS_NHL = OUT / "fs_nhl_contracts_features.parquet"
NHL_BOX_HIST = AFL5 / "nhl_box_history.parquet"

STEM = "fbq929_prob_strike_ladder_implied_distribution_vs_nb2"
REPORT = OUT / f"{STEM}.md"
JSON_OUT = OUT / f"{STEM}.json"
MD_OUT = OUT / f"{STEM}.md"
PREDS = OUT / f"{STEM}_preds.csv"

SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
SERIES_SPORT = {"KXNBAPTS": "NBA", "KXNBAREB": "NBA", "KXNBAAST": "NBA",
                "KXNBA3PT": "NBA", "KXNHLPTS": "NHL"}
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
               "KXNBA3PT": "tpm", "KXNHLPTS": "points"}
SERIES_MARKET = {"KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds",
                 "KXNBAAST": "player_assists", "KXNBA3PT": "player_threes",
                 "KXNHLPTS": "player_points"}
TEAM_MAP_NBA = {"UTA": "UTAH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA",
                "WAS": "WSH", "BRK": "BKN", "PHO": "PHX"}
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
SEASON_START = {"2023-24": "2023-10-01", "2024-25": "2024-10-01",
                "2025-26": "2025-10-01", "2026-27": "2026-10-01"}
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
TEST_END_CAP = "2026-12-27"
NOV_EXCL = ("11-28", "11-29")
SPREAD_MAX = 0.05
B_BOOT = 1000
PLACEBO_B = 500
EPS = 1e-6
SEED = 20261229


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, pd.Timestamp):
        return str(o)
    if isinstance(o, Path):
        return str(o)
    return o


def pct(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(100.0 * float(x), 3)


def fee_ceil(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def logit_safe(p, eps=EPS):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, float), -35.0, 35.0)))


def norm_name(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def box_key(name):
    s = norm_name(name)
    toks = s.split()
    if not toks:
        return None
    if len(toks) == 1:
        return ("", toks[0])
    return (toks[0][0], toks[-1])


def american_to_prob(price):
    p = np.asarray(price, float)
    out = np.where(p > 0, 100.0 / (p + 100.0), (-p) / ((-p) + 100.0))
    out = np.where((p == 0) | ~np.isfinite(p), np.nan, out)
    return out


def brier(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return (y - p) ** 2


def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece10(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    edges = np.linspace(0, 1, 11)
    tot = 0.0
    for i in range(10):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < 9 else p <= edges[i + 1])
        if m.any():
            tot += m.sum() / len(y) * abs(p[m].mean() - y[m].mean())
    return float(tot)


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.minimum.accumulate((pv[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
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


# ---------------------------------------------------------------------------
# clustered bootstrap helpers
# ---------------------------------------------------------------------------
def boot_roi(profit, cost, cluster, seed, b=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(cluster).astype(str)
    if len(profit) == 0:
        return {"roi": None, "ci": [None, None], "p_gt0_one_sided": None, "clusters": 0}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    roi = float(profit.sum() / max(cost.sum(), 1e-12))
    if C < 2:
        return {"roi": roi, "ci": [None, None], "p_gt0_one_sided": None, "clusters": C}
    s = np.bincount(codes, weights=profit, minlength=C)
    c = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(b)
    chunk = 200
    for st in range(0, b, chunk):
        m = min(chunk, b - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        den = c[idx].sum(1)
        draws[st:st + m] = np.where(den > 0, s[idx].sum(1) / np.maximum(den, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"roi": roi, "ci": [None, None], "p_gt0_one_sided": None, "clusters": C}
    p_one = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return {"roi": roi, "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_gt0_one_sided": p_one, "clusters": int(C)}


def boot_mean_cluster(values, cluster, seed, b=B_BOOT):
    v = np.asarray(values, float)
    cl = np.asarray(cluster).astype(str)
    if len(v) == 0:
        return {"mean": None, "ci": [None, None], "p_two_sided": None, "clusters": 0}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    mean = float(np.mean(v))
    if C < 2:
        return {"mean": mean, "ci": [None, None], "p_two_sided": None, "clusters": C}
    s = np.bincount(codes, weights=v, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(b)
    chunk = 200
    for st in range(0, b, chunk):
        m = min(chunk, b - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        den = n[idx].sum(1)
        draws[st:st + m] = np.where(den > 0, s[idx].sum(1) / np.maximum(den, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"mean": mean, "ci": [None, None], "p_two_sided": None, "clusters": C}
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return {"mean": mean, "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two_sided": float(min(1.0, 2.0 * min(p_lo, p_hi))), "clusters": int(C)}


def price_matched_placebo(universe, cand_mask, ask_col, bid_col, y_col, seed, b=PLACEBO_B):
    """Price-matched placebo: same number of bets drawn from the same series x
    0.05 ask-bin strata as the candidate bets; exact same fee formula."""
    if len(universe) == 0 or cand_mask.sum() == 0:
        return {"roi_mean": None, "roi_p95": None, "p_one_sided": None, "b": b}
    u = universe
    cand = u[cand_mask].copy()
    ask_u = u[ask_col].to_numpy(float)
    bid_u = u[bid_col].to_numpy(float)
    y_u = u[y_col].to_numpy(float)
    fee_u = fee_ceil(ask_u)
    prof_u = y_u - ask_u - fee_u
    cost_u = ask_u + fee_u
    strat_u = u["series"].astype(str).to_numpy() + "|" + np.floor(np.clip(ask_u, 0, 1) / 0.05 + 1e-9).astype(int).astype(str)
    ask_c = cand[ask_col].to_numpy(float)
    fee_c = fee_ceil(ask_c)
    prof_c = cand[y_col].to_numpy(float) - ask_c - fee_c
    cost_c = ask_c + fee_c
    obs = float(prof_c.sum() / max(cost_c.sum(), 1e-12))
    strat_c = cand["series"].astype(str).to_numpy() + "|" + np.floor(np.clip(ask_c, 0, 1) / 0.05 + 1e-9).astype(int).astype(str)
    rng = np.random.default_rng(seed)
    B = b
    tot_p = np.zeros(B); tot_c = np.zeros(B)
    for s in np.unique(strat_c):
        m_c = strat_c == s
        k = int(m_c.sum())
        m_u = strat_u == s
        if m_u.sum() == 0:
            m_u = np.ones(len(u), bool)
        pr = prof_u[m_u]; co = cost_u[m_u]
        m = len(pr)
        counts = rng.multinomial(k, np.full(m, 1.0 / m), size=B)
        tot_p += counts @ pr
        tot_c += counts @ co
    draws = np.where(tot_c > 0, tot_p / np.maximum(tot_c, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"roi_mean": None, "roi_p95": None, "p_one_sided": None, "b": b, "obs_roi": obs}
    p_one = float((1 + np.sum(draws >= obs)) / (len(draws) + 1))
    return {"roi_mean": float(np.mean(draws)), "roi_p95": float(np.percentile(draws, 95)),
            "p_one_sided": p_one, "b": b, "obs_roi": obs}


# ---------------------------------------------------------------------------
# loaders and audits
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    rows = 0
    with open(RESULTS_JL, encoding="utf-8") as fh:
        for line in fh:
            rows += 1
            try:
                j = json.loads(line)
            except Exception:
                continue
            t = j.get("ticker")
            if t and j.get("status") == "finalized" and j.get("result") in ("yes", "no"):
                res[str(t)] = 1 if j["result"] == "yes" else 0
    return res, rows


def audit_inputs(con):
    files = {
        "kalshi_pregame_snapshots": SNAP,
        "book_game_snapshots_dec": BOOK_DEC,
        "sharp_event_odds": SHARP,
        "kalshi_combo_legs": KCOMBO,
        "nba_games": KGAMES_NBA,
        "nhl_games": KGAMES_NHL,
        "nfl_games": KGAMES_NFL,
        "nba_box_player_games": KBOX_NBA,
        "nhl_box_player_games": KBOX_NHL,
        "nba_injury_snapshots": KINJ_NBA,
    }
    counts = {}
    for k, f in files.items():
        counts[k] = int(con.execute(f"SELECT count(*) FROM read_parquet('{f}')").fetchone()[0])
    counts["quote_time_log_files"] = len(glob.glob(QTL_GLOB))
    counts["results_jsonl_rows"] = sum(1 for _ in open(RESULTS_JL, encoding="utf-8"))
    # SQLite odds_hist read-only coverage (counts only; no writes)
    try:
        scon = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        scur = scon.cursor()
        events_n = int(scur.execute("SELECT count(*) FROM events").fetchone()[0])
        prop_n = int(scur.execute("SELECT count(*) FROM prop_lines").fetchone()[0])
        multi = scur.execute(
            """select count(*) from (
                 select sport, market, book, event_id, player, count(distinct line) cnt
                 from prop_lines group by 1,2,3,4,5 having cnt>=2)"""
        ).fetchone()[0]
        counts["odds_hist_events"] = events_n
        counts["odds_hist_prop_lines"] = prop_n
        counts["odds_hist_multiline_player_event_book_groups"] = int(multi)
        scon.close()
    except Exception as e:
        counts["odds_hist_error"] = str(e)[:120]
    counts["real_kalshi_combos_note"] = "not used (Dec-2026 quotes/results + box outcomes and historical consensus panels used); read-only file not modified"
    counts["box_compact_rows"] = int(con.execute(f"SELECT count(*) FROM read_parquet('{BOX_COMPACT}')").fetchone()[0])
    counts["hist_nba_panel_rows"] = int(con.execute(f"SELECT count(*) FROM read_parquet('{HIST_NBA}')").fetchone()[0])
    counts["fs_nhl_contracts_rows"] = int(con.execute(f"SELECT count(*) FROM read_parquet('{FS_NHL}')").fetchone()[0])
    counts["nhl_box_history_rows"] = int(con.execute(f"SELECT count(*) FROM read_parquet('{NHL_BOX_HIST}')").fetchone()[0])
    return counts


def audit_f3(con, results):
    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    rd = pd.DataFrame({"ticker": list(results.keys())})
    con.register("res929", rd)
    q = f"""
    select count(*) legs, count(distinct t.ticker) tickers, count(distinct t.game_id) games,
      count(distinct (CAST(t.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) dates,
      min((CAST(t.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) dmin,
      max((CAST(t.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) dmax
    from read_parquet('{QTL_GLOB}', union_by_name=true) t
    join res929 r using(ticker)
    where t.pregame and t.ask_valid and t.game_start_utc is not null and t.minutes_to_tip > 0
    """
    row = con.execute(q).df().iloc[0].to_dict()
    out = {
        "quote_time_log_files": len(sorted(glob.glob(QTL_GLOB))),
        "results_finalized_binary_tickers": len(results),
        "joined_ticker_sides": int(row["legs"]),
        "joined_distinct_tickers": int(row["tickers"]),
        "joined_games": int(row["games"]),
        "et_dates": int(row["dates"]),
        "date_min": str(row["dmin"]),
        "date_max": str(row["dmax"]),
        "gate_15_dates_23k_legs": bool(int(row["dates"]) >= 15 and int(row["tickers"]) >= 23000),
    }
    con.unregister("res929")
    con.close()
    return out


def build_kalshi_panel(con, results):
    t = time.time()
    # ticker metadata from full quote_time_log (grouped; memory-light)
    meta = con.execute(f"""
      select ticker, any_value(player) player, any_value(team) team,
             any_value(game_id) game_id, any_value(line) line
      from read_parquet('{QTL_GLOB}', union_by_name=true)
      where series in {tuple(SERIES)}
      group by ticker
    """).df()
    meta["series"] = meta["ticker"].astype(str).str.split("-").str[0]
    meta["nn"] = meta["player"].map(norm_name)

    # NBA box from batch19 (all Dec dates through 12-26) + box_compact roster/history
    b19 = con.execute(f"""
      select cast(game_id as varchar) gid, date date_et, team, opp,
             cast(pid as varchar) pid, player, dnp, minutes min,
             pts, reb, ast, tpm, starter
      from read_parquet('{KBOX_NBA}')
    """).df()
    b19["date_et"] = b19["date_et"].astype(str)
    b19["gid"] = b19["gid"].astype(str); b19["pid"] = b19["pid"].astype(str)
    b19["nn"] = b19["player"].map(norm_name)
    bc = pd.read_parquet(BOX_COMPACT)
    bc["date_et"] = bc["date_et"].astype(str)
    bc["gid"] = bc["gid"].astype(str); bc["pid"] = bc["pid"].astype(str)
    bc = bc[~bc["date_et"].str[5:].isin(list(NOV_EXCL))].copy()

    # rosters
    roster = bc[["pid", "team", "nn", "season_label"]].drop_duplicates()
    k26 = {(t_, n): p for t_, p, n in roster[roster.season_label == "2026-27"][["team", "pid", "nn"]].itertuples(index=False)}
    for t_, p, n in b19[["team", "pid", "nn"]].drop_duplicates().itertuples(index=False):
        k26.setdefault((t_, n), p)
    kall = {}
    byname = defaultdict(set)
    for t_, p, n in roster[["team", "pid", "nn"]].itertuples(index=False):
        kall.setdefault((t_, n), p)
        if n:
            byname[n].add(p)
    byname26 = defaultdict(set)
    for t_, p, n in b19[["team", "pid", "nn"]].drop_duplicates().itertuples(index=False):
        if n:
            byname26[n].add(p)

    # NHL roster map (box abbreviated names + full names from fs_nhl_contracts_features)
    nb = con.execute(f"""
      select game_id, date, team, cast(pid as varchar) pid, player, minutes, goals, ast, pts
      from read_parquet('{KBOX_NHL}')
    """).df()
    nb["date"] = nb["date"].astype(str)
    nb["team"] = nb["team"].astype(str)
    nb["pid"] = nb["pid"].astype(str)
    nb["bkey"] = nb["player"].map(box_key)
    nf = con.execute(f"""
      select distinct cast(pid as varchar) pid, player from read_parquet('{FS_NHL}')
      where player is not null
    """).df()
    pid_team = nb.drop_duplicates(["pid", "team"])[["pid", "team"]]
    nf = nf.merge(pid_team, on="pid", how="left")
    nf["fkey"] = nf["player"].map(box_key)
    nboxmap = {}
    for tm, p, k in nb[["team", "pid", "bkey"]].drop_duplicates().itertuples(index=False):
        if k:
            nboxmap.setdefault((str(tm), k), set()).add(str(p))
    for tm, p, k in nf[["team", "pid", "fkey"]].drop_duplicates().itertuples(index=False):
        if k and pd.notna(tm):
            nboxmap.setdefault((str(tm), k), set()).add(str(p))

    # assign pids
    nba_rows = meta["series"] != "KXNHLPTS"
    team_box = meta["team"].astype(str).replace(TEAM_MAP_NBA)
    pid_nba = []
    for tm, n, s in zip(team_box, meta["nn"], meta["series"]):
        if s == "KXNHLPTS":
            pid_nba.append(None)
            continue
        p = k26.get((tm, n)) or kall.get((tm, n))
        if p is None:
            cand = byname26.get(n) or byname.get(n)
            if cand and len(cand) == 1:
                p = next(iter(cand))
        pid_nba.append(p)
    meta["pid"] = pid_nba
    nhl_sub = meta[meta["series"] == "KXNHLPTS"].copy()
    nhl_sub["bkey"] = nhl_sub["player"].map(box_key)
    nhl_sub["pid_nhl"] = [
        next(iter(nboxmap.get((str(tm), k), []))) if len(nboxmap.get((str(tm), k), ())) == 1 else None
        for tm, k in zip(nhl_sub["team"].astype(str), nhl_sub["bkey"])
    ]
    meta = meta.merge(nhl_sub[["ticker", "pid_nhl"]], on="ticker", how="left")
    meta["pid"] = meta["pid"].where(meta["series"] != "KXNHLPTS", meta["pid_nhl"])
    meta["pid"] = meta["pid"].astype(object)
    meta["pid"] = meta["pid"].where(meta["pid"].notna(), None)
    pid_cover = {
        "NBA": float(meta.loc[meta.series != "KXNHLPTS", "pid"].notna().mean()),
        "NHL": float(meta.loc[meta.series == "KXNHLPTS", "pid"].notna().mean()),
    }

    # Kalshi pregame snapshot ladder: pair yes/no at same snapshot, latest pregame per ticker
    q = f"""
    with p as (
      select ticker, series, snapshot_id,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
        min(minutes_to_tip) mtip, min(game_start_utc) gsu,
        max(case when side='yes' then bid end) yb,
        max(case when side='yes' then ask end) ya,
        max(case when side='no' then bid end) nb,
        max(case when side='no' then ask end) na
      from read_parquet('{SNAP}')
      where series in {tuple(SERIES)} and pregame
      group by 1,2,3,4
      having yb is not null and ya is not null and nb is not null and na is not null
    ), r as (
      select *, row_number() over (partition by ticker order by mtip asc, snapshot_id desc) rn
      from p where mtip > 0 and mtip <= 1440
    )
    select * from r where rn = 1
    """
    lad = con.execute(q).df()
    lad["ticker"] = lad["ticker"].astype(str)
    lad["series"] = lad["ticker"].str.split("-").str[0]
    lad["strike"] = lad["ticker"].str.rsplit("-", n=1).str[1].astype(int)
    lad["slate_date"] = lad["slate_date"].astype(str)
    lad = lad.merge(meta[["ticker", "player", "team", "game_id", "line", "pid", "nn"]], on="ticker", how="left")
    lad["gid"] = lad["game_id"].astype(str)
    lad["sport"] = lad["series"].map(SERIES_SPORT)
    lad["market"] = lad["series"].map(SERIES_MARKET)
    lad["stat"] = lad["series"].map(SERIES_STAT)
    lad["mid_yes"] = (lad["yb"] + lad["ya"]) / 2.0
    lad["no_mid"] = (lad["nb"] + lad["na"]) / 2.0
    lad["p_mkt"] = ((lad["yb"] + lad["ya"]) / 2.0 + 1.0 - (lad["nb"] + lad["na"]) / 2.0) / 2.0
    lad["spread_yes"] = lad["ya"] - lad["yb"]
    lad["spread_no"] = lad["na"] - lad["nb"]
    lad["pk"] = lad["series"].astype(str) + "|" + lad["gid"].astype(str) + "|" + lad["player"].astype(str)
    line_chk = float((lad["line"].astype(float) - (lad["strike"] - 0.5)).abs().max())

    # monotonicity across all paired ladders (before box matching)
    mono = {}
    for metric, col in [("mid", "p_mkt"), ("yes_ask", "ya"), ("yes_bid", "yb")]:
        g = lad.sort_values(["pk", "strike"]).groupby("pk")[col]
        ok = g.apply(lambda s: bool(len(s) >= 2 and np.all(np.diff(s.to_numpy(float)) <= 1e-9)) if len(s) >= 2 else True)
        viol = g.apply(lambda s: float(np.max(np.maximum(np.diff(s.to_numpy(float)), 0.0))) if len(s) >= 2 else 0.0)
        mono[metric] = {
            "ladders": int(len(ok)),
            "ladders_ge2": int((lad.groupby("pk").size() >= 2).sum()),
            "monotone_frac_ge2": float(ok[lad.groupby("pk").size() >= 2].mean()) if (lad.groupby("pk").size() >= 2).any() else None,
            "violating_ladders": int(((viol > 1e-9) & (lad.groupby("pk").size() >= 2)).sum()),
            "mean_max_violation": float(viol[viol > 1e-9].mean()) if (viol > 1e-9).any() else 0.0,
        }
    lad_sorted = lad.sort_values(["pk", "strike"]).copy()
    lad_sorted["ladder_n"] = lad_sorted.groupby("pk")["strike"].transform("size")
    lad_sorted["rank_top"] = lad_sorted.groupby("pk")["strike"].rank(method="max", ascending=False)
    lad["ladder_n"] = lad_sorted["ladder_n"].values
    lad["rank_top"] = lad_sorted["rank_top"].values

    # outcomes from box tables (ET matched)
    nba = lad[lad.series != "KXNHLPTS"].merge(
        b19[["gid", "date_et", "pid", "dnp", "min", "pts", "reb", "ast", "tpm"]],
        on=["gid", "pid"], how="left")
    nba["actual"] = np.nan
    for stat in ["pts", "reb", "ast", "tpm"]:
        m = nba["stat"] == stat
        nba.loc[m, "actual"] = pd.to_numeric(nba.loc[m, stat], errors="coerce")
    nba["date_agree"] = np.where(nba["min"].notna(), nba["date_et"].astype(str) == nba["slate_date"], np.nan)
    nhl = lad[lad.series == "KXNHLPTS"].merge(
        nb[["date", "team", "pid", "minutes", "pts"]].rename(
            columns={"date": "slate_date", "minutes": "nhl_min", "pts": "nhl_pts"}),
        on=["slate_date", "team", "pid"], how="left")
    nhl["actual"] = pd.to_numeric(nhl["nhl_pts"], errors="coerce")
    nhl["dnp"] = False
    nhl["min"] = pd.to_numeric(nhl["nhl_min"], errors="coerce")
    nba["min"] = pd.to_numeric(nba["min"], errors="coerce")
    cols = ["ticker", "series", "sport", "market", "stat", "slate_date", "gid", "pid", "player", "team",
            "mtip", "strike", "pk", "ladder_n", "rank_top", "yb", "ya", "nb", "na", "mid_yes", "no_mid",
            "p_mkt", "spread_yes", "spread_no", "actual", "dnp", "min"]
    nba2 = nba[cols].copy()
    nhl2 = nhl[cols].copy()
    panel_all = pd.concat([nba2, nhl2], ignore_index=True)
    panel_all["y"] = np.where(panel_all["actual"].notna(),
                              (panel_all["actual"] >= panel_all["strike"]).astype(float), np.nan)
    # results validation
    panel_all["y_result"] = panel_all["ticker"].map(results)
    val = panel_all[panel_all["y"].notna() & panel_all["y_result"].notna()]
    outcome_agree = float((val["y"] == val["y_result"]).mean()) if len(val) else None
    # box-matched, non-DNP panel
    keep = panel_all["actual"].notna() & (panel_all["dnp"].fillna(False) == False) & (panel_all["min"].fillna(0) > 0)
    panel = panel_all[keep].copy()
    panel["y"] = panel["y"].astype(int)
    audit = {
        "snapshot_meta_tickers": int(len(meta)),
        "pid_match_rate": pid_cover,
        "paired_ladder_tickers": int(len(lad)),
        "paired_ladder_dates": int(lad["slate_date"].nunique()),
        "paired_ladder_date_min": str(lad["slate_date"].min()),
        "paired_ladder_date_max": str(lad["slate_date"].max()),
        "paired_ladder_ladders": int(lad["pk"].nunique()),
        "paired_ladder_minutes_to_tip_q": {str(q): float(lad["mtip"].quantile(q)) for q in [0, 0.25, 0.5, 0.75, 1]},
        "line_equals_strike_minus_half_max_abs": line_chk,
        "strikes_per_ladder_counts": {str(k): int(v) for k, v in lad.groupby("pk").size().value_counts().sort_index().items()},
        "monotonicity": mono,
        "box_match_rate_all": {
            "NBA": float(panel_all.loc[panel_all.series != "KXNHLPTS", "actual"].notna().mean()),
            "NHL": float(panel_all.loc[panel_all.series == "KXNHLPTS", "actual"].notna().mean()),
        },
        "nba_box_date_agree": float(nba["date_agree"].dropna().mean()) if nba["date_agree"].notna().any() else None,
        "box_matched_non_dnp_rows": int(len(panel)),
        "excluded_dnp_rows": int((panel_all["dnp"].fillna(False) == True).sum()),
        "excluded_unmatched_box_rows": int((panel_all["actual"].isna()).sum()),
        "results_overlap_rows": int(len(val)),
        "results_box_outcome_agreement": outcome_agree,
        "panel_dates": int(panel["slate_date"].nunique()),
        "panel_rows_by_series": {k: int(v) for k, v in panel.groupby("series").size().items()},
        "panel_rows_dates_by_series": {k: int(v) for k, v in panel.groupby("series")["slate_date"].nunique().items()},
        "test_dates": sorted(panel.loc[panel.slate_date >= TEST_START, "slate_date"].unique().tolist()),
        "test_date_count": int(panel.loc[panel.slate_date >= TEST_START, "slate_date"].nunique()),
        "train_dates": sorted(panel.loc[(panel.slate_date >= "2026-12-03") & (panel.slate_date <= TRAIN_END), "slate_date"].unique().tolist()),
    }
    log(f"kalshi panel rows={len(panel)} ladders={lad['pk'].nunique()} dates={panel['slate_date'].nunique()} t={time.time()-t:.1f}s")
    return panel, audit


# ---------------------------------------------------------------------------
# B1 market close (Dec-2026 real-vig book consensus on offered lines)
# ---------------------------------------------------------------------------
def build_b1_dec(con, panel):
    t = time.time()
    main = con.execute(f"""
      select sport, market, event_id, player, point, outcome, price, bookmaker, snapshot_ts,
        CAST(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)) AS DATE) d
      from read_parquet('{SHARP}')
      where kind='close' and snapshot_ts >= '2026-12-01' and sport in ('nba','nhl')
        and market in ('player_points','player_rebounds','player_assists','player_threes')
        and outcome in ('Over','Under')
    """).df()
    main["d"] = main["d"].astype(str)
    main["nn"] = main["player"].map(norm_name)
    main["point"] = pd.to_numeric(main["point"], errors="coerce")
    main["price"] = pd.to_numeric(main["price"], errors="coerce")
    main = main.dropna(subset=["point", "price", "nn"])
    main["p_raw"] = american_to_prob(main["price"].to_numpy(float))
    main = main.sort_values("snapshot_ts")
    # latest per book/group/outcome
    key_out = ["sport", "market", "event_id", "player", "point", "bookmaker", "outcome"]
    main = main.drop_duplicates(key_out, keep="last")
    piv = main.pivot_table(index=["sport", "market", "event_id", "player", "nn", "point", "bookmaker", "d"],
                           columns="outcome", values="p_raw", aggfunc="last").reset_index()
    piv = piv.dropna(subset=["Over", "Under"])
    piv["overround"] = piv["Over"] + piv["Under"]
    piv["p_fair"] = (piv["Over"] / piv["overround"]).clip(0.001, 0.999)
    # book overround map for alt-line proportional de-vig
    book_or = piv.groupby(["sport", "market", "event_id", "player", "d", "bookmaker"], as_index=False)["overround"].median()
    book_or_mkt = piv.groupby(["sport", "market", "bookmaker"], as_index=False)["overround"].median()
    main_cons = (piv.groupby(["sport", "market", "event_id", "player", "nn", "point", "d"], as_index=False)
                 .agg(b1_close=("p_fair", "median"), nbooks=("p_fair", "size")))
    main_cons = main_cons[main_cons["nbooks"] >= 2].copy()
    main_cons["source"] = "main_pair_devig"

    # alternate Over ladder (NBA) proportional de-vig with book's main overround
    alt = con.execute(f"""
      select sport, market, event_id, player, point, outcome, price, bookmaker, snapshot_ts,
        CAST(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)) AS DATE) d
      from read_parquet('{SHARP}')
      where kind='close' and snapshot_ts >= '2026-12-01' and sport='nba'
        and market in ('player_points_alternate','player_rebounds_alternate',
                       'player_assists_alternate','player_threes_alternate')
        and outcome='Over'
    """).df()
    alt["d"] = alt["d"].astype(str)
    alt["nn"] = alt["player"].map(norm_name)
    alt["base_market"] = alt["market"].str.replace("_alternate", "", regex=False)
    alt["point"] = pd.to_numeric(alt["point"], errors="coerce")
    alt["price"] = pd.to_numeric(alt["price"], errors="coerce")
    alt = alt.dropna(subset=["point", "price", "nn"])
    alt["p_raw"] = american_to_prob(alt["price"].to_numpy(float))
    alt = alt.sort_values("snapshot_ts").drop_duplicates(
        ["sport", "base_market", "event_id", "player", "point", "bookmaker"], keep="last")
    alt = alt.merge(book_or.rename(columns={"market": "base_market"}),
                    on=["sport", "base_market", "event_id", "player", "d", "bookmaker"], how="left")
    if "overround" not in alt.columns:
        alt["overround"] = np.nan
    _m = alt.merge(book_or_mkt.assign(base_market=book_or_mkt["market"]),
                   on=["sport", "base_market", "bookmaker"], how="left", suffixes=("", "_m"))
    alt["overround"] = alt["overround"].fillna(pd.Series(_m["overround_m"].values, index=alt.index))
    alt["overround"] = alt["overround"].fillna(1.05).clip(1.0, 1.35)
    alt["p_fair"] = np.clip(alt["p_raw"] / alt["overround"], 0.001, 0.999)
    alt_cons = (alt.groupby(["sport", "base_market", "event_id", "player", "nn", "point", "d"], as_index=False)
                .agg(b1_close=("p_fair", "median"), nbooks=("p_fair", "size")))
    alt_cons = alt_cons[alt_cons["nbooks"] >= 2].copy()
    alt_cons = alt_cons.rename(columns={"base_market": "market"})
    alt_cons["source"] = "alt_over_proportional_devig"

    cons = pd.concat([main_cons, alt_cons], ignore_index=True)
    cons["k"] = cons["point"] + 0.5
    cons = cons[np.abs(cons["k"] - np.round(cons["k"])) < 1e-6].copy()
    cons["k"] = np.round(cons["k"]).astype(int)
    # prefer main exact de-vig where both exist
    cons["prio"] = np.where(cons["source"] == "main_pair_devig", 0, 1)
    cons = cons.sort_values("prio").drop_duplicates(["sport", "market", "nn", "d", "k"], keep="first")

    p = panel.copy()
    p["sport_l"] = p["sport"].str.lower()
    p["nn"] = p["player"].map(norm_name)
    p = p.merge(
        cons[["sport", "market", "nn", "d", "k", "b1_close", "nbooks", "source"]].rename(
            columns={"sport": "sport_l", "d": "slate_date", "k": "strike"}),
        on=["sport_l", "slate_date", "nn", "market", "strike"], how="left")
    matched = p[p["b1_close"].notna()]
    audit = {
        "b1_source": "sharp_event_odds Dec-2026 close: main-line Over/Under proportional de-vig median (>=2 books) + NBA alternate Over proportional de-vig using book main overround median (>=2 books)",
        "b1_dates": int(matched["slate_date"].nunique()),
        "b1_date_min": str(matched["slate_date"].min()) if len(matched) else None,
        "b1_date_max": str(matched["slate_date"].max()) if len(matched) else None,
        "b1_matched_rows_test": int((matched["slate_date"] >= TEST_START).sum()),
        "b1_matched_rows_all": int(len(matched)),
        "b1_matched_dates_test": int(matched.loc[matched["slate_date"] >= TEST_START, "slate_date"].nunique()),
        "b1_test_matched_by_series": {k: int(v) for k, v in matched.loc[matched["slate_date"] >= TEST_START].groupby("series").size().items()},
        "b1_coverage_share_test": float(p.loc[p["slate_date"] >= TEST_START, "b1_close"].notna().mean()),
        "b1_vs_kalshi_mid_corr": float(matched["b1_close"].corr(matched["p_mkt"])) if len(matched) > 2 else None,
        "b1_vs_kalshi_mid_mae": float((matched["b1_close"] - matched["p_mkt"]).abs().mean()) if len(matched) else None,
    }
    log(f"B1 matched {len(matched)} rows, test dates {audit['b1_matched_dates_test']} t={time.time()-t:.1f}s")
    return p, audit


# ---------------------------------------------------------------------------
# NB2 / ZINB fitting
# ---------------------------------------------------------------------------
def nb2_nll(theta, y):
    mu = math.exp(float(np.clip(theta[0], -4.0, 6.0)))
    a = math.exp(float(np.clip(theta[1], -5.0, 3.0)))
    r = 1.0 / a
    ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
          + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu) + 1e-300))
    return float(-ll.sum())


def zinb_nll(theta, y):
    mu = math.exp(float(np.clip(theta[0], -4.0, 6.0)))
    a = math.exp(float(np.clip(theta[1], -5.0, 3.0)))
    pi = float(expit(theta[2]))
    r = 1.0 / a
    ll = np.zeros(len(y))
    zero = y == 0
    if zero.any():
        p0_nb = r / (r + mu)
        ll[zero] = np.log(pi + (1.0 - pi) * p0_nb + 1e-300)
    nz = ~zero
    if nz.any():
        yy = y[nz]
        lp = (gammaln(yy + r) - gammaln(r) - gammaln(yy + 1.0)
              + r * np.log(r / (r + mu)) + yy * np.log(mu / (r + mu) + 1e-300))
        ll[nz] = np.log(1.0 - pi + 1e-300) + lp
    return float(-ll.sum())


def fit_count_vec(y):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    if len(y) < 5 or y.mean() <= 0:
        return None
    mu0 = max(float(y.mean()), 0.05)
    var0 = float(y.var(ddof=1)) if len(y) > 1 else mu0
    a0 = max((var0 - mu0) / (mu0 * mu0), 0.02)
    x0 = np.array([math.log(mu0), math.log(min(max(a0, 0.02), 5.0))])
    try:
        r = minimize(nb2_nll, x0, args=(y,), method="L-BFGS-B",
                     bounds=[(-2.5, 5.5), (-4.5, 2.0)], options={"maxiter": 120})
        x_nb = r.x if r.success or np.isfinite(r.fun) else x0
    except Exception:
        x_nb = x0
    mu_nb = math.exp(float(x_nb[0])); a_nb = math.exp(float(x_nb[1]))
    try:
        rz = minimize(zinb_nll, np.array([x_nb[0], x_nb[1], -3.0]), args=(y,), method="L-BFGS-B",
                      bounds=[(-2.5, 5.5), (-4.5, 2.0), (-6.0, 1.0)], options={"maxiter": 160})
        x_z = rz.x if rz.success or np.isfinite(rz.fun) else np.array([x_nb[0], x_nb[1], -10.0])
    except Exception:
        x_z = np.array([x_nb[0], x_nb[1], -10.0])
    mu_z = math.exp(float(x_z[0])); a_z = math.exp(float(x_z[1])); pi_z = float(expit(x_z[2]))
    return {"nb2": (mu_nb, a_nb), "zinb": (mu_z, a_z, pi_z), "n": int(len(y))}


def pooled_fit(y_all):
    y = np.asarray(y_all, float)
    y = y[np.isfinite(y)]
    if len(y) > 20000:
        rng = np.random.default_rng(SEED)
        y = y[rng.choice(len(y), 20000, replace=False)]
    mu = max(float(y.mean()), 0.05) if len(y) else 1.0
    var = float(y.var(ddof=1)) if len(y) > 1 else mu
    a = max((var - mu) / (mu * mu), 0.02)
    r = minimize(nb2_nll, np.array([math.log(mu), math.log(a)]), args=(y,), method="L-BFGS-B",
                 bounds=[(-2.5, 5.5), (-4.5, 2.0)], options={"maxiter": 120})
    mu = math.exp(float(r.x[0])); a = math.exp(float(r.x[1]))
    rz = minimize(zinb_nll, np.array([math.log(mu), math.log(a), -3.0]), args=(y,), method="L-BFGS-B",
                  bounds=[(-2.5, 5.5), (-4.5, 2.0), (-6.0, 1.0)], options={"maxiter": 160})
    mu_z = math.exp(float(rz.x[0])); a_z = math.exp(float(rz.x[1])); pi_z = float(expit(rz.x[2]))
    return {"nb2": (mu, a), "zinb": (mu_z, a_z, pi_z), "n": int(len(y))}


def fit_players(box, stat_col, pid_col="pid", date_col="date_et", season_col="season_label",
                cutoff_date=None, train_seasons=None, window=80, min_games=5):
    """Fit NB2/ZINB MLE per player from box rows strictly prior to test period."""
    b = box.copy()
    if season_col in b.columns and train_seasons is not None:
        b = b[b[season_col].astype(str).isin(train_seasons)]
    if cutoff_date is not None and date_col in b.columns:
        b = b[b[date_col].astype(str) < cutoff_date]
    b = b[~b[date_col].astype(str).str[5:].isin(list(NOV_EXCL))].copy()
    if "dnp" in b.columns:
        b = b[b["dnp"].fillna(False) == False]
    if "min" in b.columns:
        b = b[pd.to_numeric(b["min"], errors="coerce").fillna(0) > 0]
    elif "cur_toi" in b.columns:
        b = b[pd.to_numeric(b["cur_toi"], errors="coerce").fillna(0) > 0]
    b[date_col] = b[date_col].astype(str)
    b[pid_col] = b[pid_col].astype(str)
    pooled = pooled_fit(b[stat_col].to_numpy(float))
    fits = {}
    for pid, g in b.sort_values(date_col).groupby(pid_col, sort=False):
        y = pd.to_numeric(g[stat_col], errors="coerce").dropna().to_numpy(float)[-window:]
        fit = fit_count_vec(y) if len(y) >= min_games else None
        if fit is None:
            fits[pid] = {"nb2": pooled["nb2"], "zinb": pooled["zinb"], "n": int(len(y)), "fallback": True}
        else:
            fit["fallback"] = False
            fits[pid] = fit
    return fits, pooled


def p_sf(strike, mu, alpha, pi=0.0):
    k = np.asarray(strike, float)
    mu = np.asarray(mu, float); alpha = np.asarray(alpha, float)
    r = 1.0 / np.maximum(alpha, 1e-6)
    p = 1.0 / (1.0 + np.maximum(alpha, 1e-6) * np.maximum(mu, 1e-6))
    sf = nbinom.sf(k - 1.0, r, p)
    return np.clip((1.0 - pi) * sf, 0.0, 1.0)


def predict_panel(panel, fits_nba_by_stat, fits_nhl, pooled_nba_by_stat, pooled_nhl):
    out = panel.copy()
    nb2 = np.full(len(out), np.nan); zinb = np.full(len(out), np.nan)
    fb = np.zeros(len(out), dtype=bool)
    for i, row in enumerate(out.itertuples(index=False)):
        pid = None if (row.pid is None or (isinstance(row.pid, float) and np.isnan(row.pid))) else str(row.pid)
        s = row.series
        if s == "KXNHLPTS":
            f = fits_nhl.get(pid) if pid is not None else None
            if f is None:
                f = dict(pooled_nhl); f["fallback"] = True
            fb[i] = bool(f.get("fallback", False))
        else:
            f = fits_nba_by_stat[s].get(pid) if pid is not None else None
            if f is None:
                f = dict(pooled_nba_by_stat[s]); f["fallback"] = True
            fb[i] = bool(f.get("fallback", False))
        mu, a = f["nb2"]
        nb2[i] = float(p_sf(row.strike, mu, a, 0.0))
        mz, az, piz = f["zinb"]
        zinb[i] = float(p_sf(row.strike, mz, az, piz))
    out["p_model_nb2"] = nb2
    out["p_model_zinb"] = zinb
    out["model_fallback"] = fb
    return out


def add_anchored_models(panel):
    """Anchor mean so the rung closest to market p=0.5 matches Kalshi mid; keep
    fitted dispersion (and ZINB zero-inflation); isolates tail shape."""
    out = panel.copy()
    for model, col_mu, col_a, col_pi, out_col in [
        ("nb2", "p_model_nb2", None, None, "p_anch_nb2"),
        ("zinb", None, None, None, "p_anch_zinb"),
    ]:
        out[out_col] = np.nan
    # attach player params to rows
    # use stored params inferred from predictions? recompute q anchored by solving mu for each row's params
    # Instead pass params via panel columns set in caller; implement below using lambdas via group
    return out


# ---------------------------------------------------------------------------
# Shape-anchored NB2/ZINB using player params carried on panel
# ---------------------------------------------------------------------------
def solve_mu_for_sf(target, k0, alpha, pi, lo=0.02, hi=150.0, iters=60):
    target = np.clip(target, 1e-4, 0.999)
    r = 1.0 / max(alpha, 1e-6)
    # survival of NB2 at k0 monotone increasing in mu
    log_lo = math.log(lo); log_hi = math.log(hi)
    for _ in range(iters):
        mid = 0.5 * (log_lo + log_hi)
        mu = math.exp(mid)
        p = (1.0 - pi) * float(nbinom.sf(k0 - 1.0, r, 1.0 / (1.0 + alpha * mu)))
        if p < target:
            log_lo = mid
        else:
            log_hi = mid
    return math.exp(0.5 * (log_lo + log_hi))


def add_anchored(panel, params_lookup):
    """params_lookup: dict row index -> (mu_nb2, a_nb2, mu_z, a_z, pi_z)."""
    out = panel.copy()
    anch_nb = np.full(len(out), np.nan); anch_z = np.full(len(out), np.nan)
    for pk, g in out.groupby("pk", sort=False):
        idx = g.index.to_numpy()
        p = g["p_mkt"].to_numpy(float)
        k = g["strike"].to_numpy(float)
        if len(g) == 0 or not np.isfinite(p).any():
            continue
        j0 = int(np.nanargmin(np.abs(p - 0.5)))
        k0 = float(k[j0]); p0 = float(p[j0])
        if not np.isfinite(p0):
            continue
        # use the first row's player params (same player/stat/game)
        pars = params_lookup.get(idx[j0])
        if pars is None:
            continue
        mu_nb, a_nb, mu_z, a_z, pi_z = pars
        mu_anchor_nb = solve_mu_for_sf(p0, k0, a_nb, 0.0)
        mu_anchor_z = solve_mu_for_sf(p0, k0, a_z, pi_z)
        anch_nb[idx] = p_sf(k, mu_anchor_nb, a_nb, 0.0)
        anch_z[idx] = p_sf(k, mu_anchor_z, a_z, pi_z)
    out["p_anch_nb2"] = anch_nb
    out["p_anch_zinb"] = anch_z
    return out


def ladder_alpha_compare(panel, params_lookup):
    """Vectorized grid fit of NB2 dispersion alpha to each ladder's de-vig mid
    probabilities, anchored at the rung closest to 0.5, compared to the player
    fitted NB2 alpha. Returns summary + per-ladder rows."""
    rows = []
    alpha_grid = np.exp(np.linspace(math.log(0.02), math.log(2.5), 36))
    for pk, g in panel.groupby("pk", sort=False):
        if len(g) < 3:
            continue
        k = g["strike"].to_numpy(float)
        p = g["p_mkt"].to_numpy(float)
        if not np.all(np.isfinite(p)):
            continue
        if p.min() <= 0.005 or p.max() >= 0.995:
            continue
        j0 = int(np.argmin(np.abs(p - 0.5)))
        k0 = k[j0]; p0 = p[j0]
        pars = params_lookup.get(g.index[j0])
        if pars is None:
            continue
        mu_nb, a_nb, _, _, _ = pars
        # solve mu for each alpha via bisection vectorized
        r = 1.0 / alpha_grid
        lo = np.full_like(alpha_grid, math.log(0.02))
        hi = np.full_like(alpha_grid, math.log(150.0))
        for _ in range(45):
            mid = 0.5 * (lo + hi)
            mu = np.exp(mid)
            sf = nbinom.sf(k0 - 1.0, r, 1.0 / (1.0 + alpha_grid * mu))
            below = sf < p0
            lo = np.where(below, mid, lo)
            hi = np.where(below, hi, mid)
        mu_g = np.exp(0.5 * (lo + hi))
        # predictions (A x K)
        pred = nbinom.sf(k[None, :] - 1.0, r[:, None], 1.0 / (1.0 + alpha_grid[:, None] * mu_g[:, None]))
        sse = np.sum((pred - p[None, :]) ** 2, axis=1)
        a_lad = float(alpha_grid[int(np.argmin(sse))])
        rows.append({
            "pk": pk, "series": g["series"].iloc[0], "slate_date": g["slate_date"].iloc[0],
            "gid": g["gid"].iloc[0], "pid": g["pid"].iloc[0], "n_strikes": len(g),
            "alpha_ladder": a_lad, "alpha_player": float(a_nb),
            "diff_alpha": a_lad - float(a_nb),
            "sse_min": float(np.min(sse)),
        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df, {}
    # cluster summaries
    seed = SEED + 11
    gm = boot_mean_cluster(df["diff_alpha"].to_numpy(float), df["gid"].astype(str).to_numpy(), seed)
    dt = boot_mean_cluster(df["diff_alpha"].to_numpy(float), df["slate_date"].astype(str).to_numpy(), seed + 1)
    gm_l = boot_mean_cluster(df["alpha_ladder"].to_numpy(float), df["gid"].astype(str).to_numpy(), seed + 2)
    gm_p = boot_mean_cluster(df["alpha_player"].to_numpy(float), df["gid"].astype(str).to_numpy(), seed + 3)
    summ = {
        "n_ladders": int(len(df)),
        "mean_alpha_ladder": gm_l["mean"], "median_alpha_ladder": float(df["alpha_ladder"].median()),
        "mean_alpha_player": gm_p["mean"], "median_alpha_player": float(df["alpha_player"].median()),
        "mean_diff_alpha_ladder_minus_player": gm["mean"],
        "ci_gid_diff": gm["ci"], "p_gid_two_sided": gm["p_two_sided"],
        "ci_date_diff": dt["ci"], "p_date_two_sided": dt["p_two_sided"],
        "share_alpha_ladder_lt_player": float((df["diff_alpha"] < 0).mean()),
        "by_series": {},
    }
    for s, g in df.groupby("series"):
        summ["by_series"][s] = {
            "n": int(len(g)),
            "mean_alpha_ladder": float(g["alpha_ladder"].mean()),
            "mean_alpha_player": float(g["alpha_player"].mean()),
            "mean_diff": float(g["diff_alpha"].mean()),
            "share_ladder_lt_player": float((g["diff_alpha"] < 0).mean()),
        }
    return df, summ


# ---------------------------------------------------------------------------
# ROI cell evaluation and ledger
# ---------------------------------------------------------------------------
def eval_roi_cell(name, univ, cand_mask, ask_col, bid_col, y_col, source, family, seed, do_placebo=True):
    u = univ
    cand = u[cand_mask].copy()
    n = int(len(cand))
    rec = {
        "cell": name, "source": source, "family": family, "n": n,
        "dates": int(cand[date_col_global].nunique()) if n else 0,
        "games": int(cand[gid_col_global].nunique()) if n else 0,
        "mean_ask": None, "hit_rate": None, "profit_dollars": None, "cost_dollars": None,
        "roi": None, "ci_game": [None, None], "ci_date": [None, None],
        "p_date_gt0_one_sided": None, "p_game_gt0_one_sided": None,
        "placebo_roi_mean": None, "placebo_p_one_sided": None,
    }
    if n == 0:
        rec["p_adj_bh"] = None; rec["p_adj_holm"] = None
        return rec
    ask = cand[ask_col].to_numpy(float)
    y = cand[y_col].to_numpy(float)
    fee = fee_ceil(ask)
    profit = y - ask - fee
    cost = ask + fee
    rec["mean_ask"] = float(np.mean(ask))
    rec["hit_rate"] = float(np.mean(y))
    rec["profit_dollars"] = float(np.sum(profit))
    rec["cost_dollars"] = float(np.sum(cost))
    bg = boot_roi(profit, cost, cand[gid_col_global].astype(str).to_numpy(), seed)
    bd = boot_roi(profit, cost, cand[date_col_global].astype(str).to_numpy(), seed + 1)
    rec["roi"] = bg["roi"]
    rec["ci_game"] = bg["ci"]
    rec["ci_date"] = bd["ci"]
    rec["p_game_gt0_one_sided"] = bg["p_gt0_one_sided"]
    rec["p_date_gt0_one_sided"] = bd["p_gt0_one_sided"]
    if do_placebo:
        pl = price_matched_placebo(u, cand_mask, ask_col, bid_col, y_col, seed + 7)
        rec["placebo_roi_mean"] = pl.get("roi_mean")
        rec["placebo_p_one_sided"] = pl.get("p_one_sided")
    return rec


date_col_global = "slate_date"
gid_col_global = "gid"


def finalize_ledger(ledger):
    if not ledger:
        return ledger
    pv = np.array([r.get("p_date_gt0_one_sided") if r.get("p_date_gt0_one_sided") is not None else np.nan for r in ledger], float)
    # only cells with n>=10 contribute to multiplicity? include all tested cells with finite p
    q_bh = bh_adjust(pv); q_hl = holm_adjust(pv)
    for i, r in enumerate(ledger):
        r["p_adj_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        r["p_adj_holm"] = float(q_hl[i]) if np.isfinite(q_hl[i]) else None
        lo_g = r["ci_game"][0] if r["ci_game"][0] is not None else None
        lo_d = r["ci_date"][0] if r["ci_date"][0] is not None else None
        r["ci_lower_min_game_date"] = min([x for x in [lo_g, lo_d] if x is not None]) if (lo_g is not None or lo_d is not None) else None
        r["gate_roi_positive"] = bool(r.get("roi") is not None and r["roi"] > 0)
        r["gate_ci_lower_gt0"] = bool(r.get("ci_lower_min_game_date") is not None and r["ci_lower_min_game_date"] > 0)
        r["gate_n_ge50"] = bool(r.get("n", 0) >= 50)
        r["gate_dates_ge15"] = bool(r.get("dates", 0) >= 15)
        r["gate_bh_holm"] = bool((r.get("p_adj_bh") is not None and r["p_adj_bh"] <= 0.05) and
                                 (r.get("p_adj_holm") is not None and r["p_adj_holm"] <= 0.05))
        r["edge_all_roi_gates"] = bool(r["gate_roi_positive"] and r["gate_ci_lower_gt0"] and
                                       r["gate_n_ge50"] and r["gate_dates_ge15"] and r["gate_bh_holm"])
    return ledger


# ---------------------------------------------------------------------------
# proper-score comparisons
# ---------------------------------------------------------------------------
def proper_cell(name, df, base_col, model_cols, family, seed, extra=None):
    recs = []
    if len(df) == 0:
        return recs
    y = df["y"].to_numpy(float)
    base = np.clip(df[base_col].to_numpy(float), 1e-4, 1 - 1e-4)
    for mc in model_cols:
        if mc not in df.columns:
            continue
        mod = np.clip(df[mc].to_numpy(float), 1e-4, 1 - 1e-4)
        ok = np.isfinite(base) & np.isfinite(mod)
        if ok.sum() < 5:
            continue
        yy = y[ok]; bb = base[ok]; mm = mod[ok]
        g = df.loc[ok, "gid"].astype(str).to_numpy()
        d = df.loc[ok, global_date_col].astype(str).to_numpy()
        for metric, fn in [("brier", brier), ("logloss", logloss)]:
            lb = fn(yy, bb); lm = fn(yy, mm)
            delta = lm - lb  # negative = model better
            gm = boot_mean_cluster(delta, g, seed + 3)
            dt = boot_mean_cluster(delta, d, seed + 4)
            rec = {
                "cell": name, "family": family, "metric": metric, "base": base_col, "model": mc,
                "n": int(ok.sum()), "dates": int(pd.Series(d).nunique()), "games": int(pd.Series(g).nunique()),
                "loss_base": float(np.mean(lb)), "loss_model": float(np.mean(lm)),
                "delta_model_minus_base": float(np.mean(delta)),
                "ci_gid": gm["ci"], "p_gid_two_sided": gm["p_two_sided"],
                "ci_date": dt["ci"], "p_date_two_sided": dt["p_two_sided"],
                "ece_base": ece10(yy, bb), "ece_model": ece10(yy, mm),
            }
            if extra:
                rec.update(extra)
            rec["model_beats_base"] = bool(np.mean(delta) < 0 and dt["ci"][1] is not None and dt["ci"][1] < 0)
            recs.append(rec)
    return recs


global_date_col = "slate_date"


def finalize_proper(ledger):
    if not ledger:
        return ledger
    pv = np.array([r["p_date_two_sided"] if r.get("p_date_two_sided") is not None else np.nan for r in ledger], float)
    q_bh = bh_adjust(pv); q_hl = holm_adjust(pv)
    for i, r in enumerate(ledger):
        r["p_adj_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        r["p_adj_holm"] = float(q_hl[i]) if np.isfinite(q_hl[i]) else None
    return ledger


# ---------------------------------------------------------------------------
# feature construction (strictly causal, box tables)
# ---------------------------------------------------------------------------
def build_nba_box_features(con):
    t = time.time()
    bc = pd.read_parquet(BOX_COMPACT)
    bc["date_et"] = bc["date_et"].astype(str)
    bc["gid"] = bc["gid"].astype(str); bc["pid"] = bc["pid"].astype(str)
    bc = bc[~bc["date_et"].str[5:].isin(list(NOV_EXCL))].copy()
    b19 = con.execute(f"""
      select cast(game_id as varchar) gid, date date_et, team, opp, cast(pid as varchar) pid, player,
             dnp, minutes min, pts, reb, ast, tpm, starter
      from read_parquet('{KBOX_NBA}')
    """).df()
    b19["date_et"] = b19["date_et"].astype(str)
    b19["gid"] = b19["gid"].astype(str); b19["pid"] = b19["pid"].astype(str)
    b19["dnp"] = b19["dnp"].astype(bool)
    b19["min"] = pd.to_numeric(b19["min"], errors="coerce")
    b19["fga"] = np.nan; b19["fta"] = np.nan; b19["tov"] = np.nan
    b19["nn"] = b19["player"].map(norm_name)
    b19["season_label"] = "2026-27"
    print_cols = ["season_label", "gid", "date_et", "pid", "team", "opp", "dnp", "min",
                  "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "nn"]
    bc_c = bc[print_cols].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov"]:
        bc_c[c] = pd.to_numeric(bc_c[c], errors="coerce")
    b19_c = b19[print_cols].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov"]:
        b19_c[c] = pd.to_numeric(b19_c[c], errors="coerce")
    # add b19 rows only for dates after box_compact max to avoid duplicates, and any missing (gid,pid)
    max_bc = bc_c["date_et"].max()
    existing = set(zip(bc_c["gid"], bc_c["pid"]))
    add = b19_c[(b19_c["date_et"] > max_bc) | (~pd.Series(list(zip(b19_c["gid"], b19_c["pid"]))).isin(existing).to_numpy())]
    box = pd.concat([bc_c, add], ignore_index=True)
    box["date_et"] = box["date_et"].astype(str)
    box["pid"] = box["pid"].astype(str)
    played = box[(box["dnp"] == False) & (box["min"] > 0)].copy()
    played = played.sort_values(["pid", "date_et"]).reset_index(drop=True)
    g = played.groupby("pid", sort=False)
    played["prev_date"] = g["date_et"].shift(1)
    played["rest_days"] = (pd.to_datetime(played["date_et"]) - pd.to_datetime(played["prev_date"])).dt.days.astype(float)
    played["b2b"] = (played["rest_days"] <= 1).astype(float)
    played["minutes_vol20"] = g["min"].transform(lambda s: s.shift(1).rolling(20, min_periods=5).std())
    played["fga_per_min"] = played["fga"] / played["min"].replace(0, np.nan)
    played["ft_rate"] = played["fta"] / (played["fga"] + 0.44 * played["fta"]).replace(0, np.nan)
    g2 = played.groupby("pid", sort=False)
    played["fga_per_min10"] = g2["fga_per_min"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    played["ft_rate10"] = g2["ft_rate"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    for st in ["pts", "reb", "ast", "tpm"]:
        played[f"{st}_roll10"] = played.groupby("pid", sort=False)[st].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    # team totals / pace strictly prior to each game date
    tg = played.groupby(["gid", "team", "date_et"], as_index=False).agg(
        fga=("fga", "sum"), fta=("fta", "sum"), tov=("tov", "sum"), tmin=("min", "sum"),
        pts=("pts", "sum"), reb=("reb", "sum"), ast=("ast", "sum"), tpm=("tpm", "sum"))
    tg["poss"] = tg["fga"] + 0.44 * tg["fta"] + tg["tov"]
    tg["pace"] = np.where(tg["tmin"] > 100, tg["poss"] * 240.0 / tg["tmin"], np.nan)
    tg = tg.sort_values(["team", "date_et"]).reset_index(drop=True)
    for c in ["pace", "pts", "reb", "ast", "tpm"]:
        tg[f"team_{c}_prior10"] = tg.groupby("team", sort=False)[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    team_cols = ["gid", "team", "team_pace_prior10", "team_pts_prior10", "team_reb_prior10",
                 "team_ast_prior10", "team_tpm_prior10"]
    played = played.merge(tg[team_cols], on=["gid", "team"], how="left")
    for st in ["pts", "reb", "ast", "tpm"]:
        played[f"usage_share_{st}"] = played[f"{st}_roll10"] / played[f"team_{st}_prior10"].replace(0, np.nan)
    opp_map = tg[["gid", "team", "team_pace_prior10"]].rename(
        columns={"team": "opp", "team_pace_prior10": "opp_pace10"})
    played = played.merge(opp_map, on=["gid", "opp"], how="left")
    feats = played[["pid", "gid", "date_et", "team", "opp", "minutes_vol20", "fga_per_min10",
                    "ft_rate10", "rest_days", "b2b", "opp_pace10",
                    "usage_share_pts", "usage_share_reb", "usage_share_ast", "usage_share_tpm"]].copy()
    feats = feats.drop_duplicates(["pid", "gid"], keep="last")
    log(f"nba box features rows={len(feats)} t={time.time()-t:.1f}s")
    return feats


def params_for_panel(panel, fits_nba_by_series, fits_nhl, pooled_nba_by_series, pooled_nhl):
    lookup = {}
    for i, row in enumerate(panel.itertuples(index=False)):
        pid = None if (row.pid is None or (isinstance(row.pid, float) and np.isnan(row.pid))) else str(row.pid)
        if row.series == "KXNHLPTS":
            f = fits_nhl.get(pid) if pid is not None else None
            if f is None:
                f = dict(pooled_nhl); f["fallback"] = True
        else:
            f = fits_nba_by_series[row.series].get(pid) if pid is not None else None
            if f is None:
                f = dict(pooled_nba_by_series[row.series]); f["fallback"] = True
        mu, a = f["nb2"]
        mz, az, piz = f["zinb"]
        lookup[int(i)] = (float(mu), float(a), float(mz), float(az), float(piz))
    return lookup


def gap_boot_summary(sub, model_col, seed, market_col="p_mkt"):
    if len(sub) == 0:
        return {"n": 0, "mean_gap": None, "ci_gid": [None, None], "ci_date": [None, None], "p_date_two_sided": None}
    d = sub[model_col].to_numpy(float) - sub[market_col].to_numpy(float)
    ok = np.isfinite(d)
    if ok.sum() == 0:
        return {"n": 0, "mean_gap": None, "ci_gid": [None, None], "ci_date": [None, None], "p_date_two_sided": None}
    d = d[ok]
    gid = sub.loc[ok, "gid"].astype(str).to_numpy()
    dt = sub.loc[ok, global_date_col].astype(str).to_numpy()
    mg = boot_mean_cluster(d, gid, seed)
    md = boot_mean_cluster(d, dt, seed + 1)
    return {"n": int(ok.sum()), "mean_gap": float(np.mean(d)),
            "ci_gid": mg["ci"], "ci_date": md["ci"],
            "p_gid_two_sided": mg["p_two_sided"], "p_date_two_sided": md["p_two_sided"]}


def tail_bucket_summary(df, label):
    bins = [-0.001, 0.05, 0.10, 0.20, 0.40, 1.001]
    d = df.copy()
    d["pb"] = pd.cut(d["p_mkt"], bins=bins, include_lowest=True)
    out = {"label": label, "n_rows": int(len(d)), "dates": int(d[global_date_col].nunique()),
           "buckets": [], "top_strike": {}, "by_series": {}}
    seed = SEED + 100
    for i, (b, g) in enumerate(d.groupby("pb", observed=True)):
        rec = {
            "bucket": str(b), "n": int(len(g)),
            "dates": int(g[global_date_col].nunique()),
            "games": int(g["gid"].nunique()),
            "mean_p_mkt": float(g["p_mkt"].mean()),
            "mean_p_model_nb2": float(g["p_model_nb2"].mean()),
            "mean_p_model_zinb": float(g["p_model_zinb"].mean()),
            "mean_p_anch_nb2": float(g["p_anch_nb2"].mean()),
            "hit_rate": float(g["y"].mean()),
            "gap_nb2": gap_boot_summary(g, "p_model_nb2", seed + i * 5),
            "gap_anch_nb2": gap_boot_summary(g, "p_anch_nb2", seed + i * 5 + 2),
            "cal_resid_model_nb2": float(g["y"].mean() - g["p_model_nb2"].mean()),
            "cal_resid_market": float(g["y"].mean() - g["p_mkt"].mean()),
        }
        out["buckets"].append(rec)
    top = d[(d["rank_top"] == 1) & (d["ladder_n"] >= 2)].copy()
    out["top_strike"] = {
        "n": int(len(top)), "dates": int(top[global_date_col].nunique()),
        "games": int(top["gid"].nunique()) if len(top) else 0,
        "mean_p_mkt": float(top["p_mkt"].mean()) if len(top) else None,
        "mean_p_model_nb2": float(top["p_model_nb2"].mean()) if len(top) else None,
        "hit_rate": float(top["y"].mean()) if len(top) else None,
        "gap_nb2": gap_boot_summary(top, "p_model_nb2", seed + 40),
        "gap_anch_nb2": gap_boot_summary(top, "p_anch_nb2", seed + 41),
    }
    for s, g in d.groupby("series"):
        out["by_series"][s] = {
            "n": int(len(g)), "mean_gap_nb2": float((g["p_model_nb2"] - g["p_mkt"]).mean()),
            "gap_nb2": gap_boot_summary(g, "p_model_nb2", seed + 60 + len(out["by_series"])),
            "top_gap_nb2": gap_boot_summary(g[(g["rank_top"] == 1) & (g["ladder_n"] >= 2)], "p_model_nb2", seed + 80),
        }
    return out


def fit_logit(X, y):
    X = np.asarray(X, float); y = np.asarray(y, float)

    def nll(beta):
        z = X @ beta
        z = np.clip(z, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-z))
        return float(-np.sum(y * np.log(p + 1e-12) + (1.0 - y) * np.log(1.0 - p + 1e-12)))

    x0 = np.zeros(X.shape[1])
    r = minimize(nll, x0, method="L-BFGS-B", options={"maxiter": 200})
    return r.x


def feature_test_fold(fold, train_df, test_df, features, seed, ledger):
    train_ok = train_df[np.isfinite(train_df["y"].astype(float)) & train_df["y"].notna()].copy()
    test_ok = test_df[np.isfinite(test_df["y"].astype(float)) & test_df["y"].notna()].copy()
    for feat in features:
        tr = train_ok[np.isfinite(pd.to_numeric(train_ok[feat], errors="coerce"))].copy()
        te = test_ok[np.isfinite(pd.to_numeric(test_ok[feat], errors="coerce"))].copy()
        tr[feat] = pd.to_numeric(tr[feat], errors="coerce")
        te[feat] = pd.to_numeric(te[feat], errors="coerce")
        tr = tr[(tr["p_base"] > 0.02) & (tr["p_base"] < 0.98)]
        te = te[(te["p_base"] > 0.02) & (te["p_base"] < 0.98)]
        if len(tr) < 50 or len(te) < 20:
            ledger.append({"fold": fold, "feature": feat, "n_train": int(len(tr)), "n_test": int(len(te)),
                           "status": "insufficient_rows"})
            continue
        mu_f = float(tr[feat].mean()); sd_f = float(tr[feat].std(ddof=1))
        if not np.isfinite(sd_f) or sd_f <= 1e-9:
            ledger.append({"fold": fold, "feature": feat, "n_train": int(len(tr)), "n_test": int(len(te)),
                           "status": "constant_feature"})
            continue
        z_tr = (tr[feat].to_numpy(float) - mu_f) / sd_f
        z_te = (te[feat].to_numpy(float) - mu_f) / sd_f
        lp_tr = logit_safe(tr["p_base"].to_numpy(float))
        lp_te = logit_safe(te["p_base"].to_numpy(float))
        y_tr = tr["y"].to_numpy(float); y_te = te["y"].to_numpy(float)
        Xb_tr = np.column_stack([np.ones(len(tr)), lp_tr])
        Xb_te = np.column_stack([np.ones(len(te)), lp_te])
        Xc_tr = np.column_stack([np.ones(len(tr)), lp_tr, z_tr])
        Xc_te = np.column_stack([np.ones(len(te)), lp_te, z_te])
        bb = fit_logit(Xb_tr, y_tr); bc = fit_logit(Xc_tr, y_tr)
        pb = sigmoid(Xb_te @ bb); pc = sigmoid(Xc_te @ bc)
        g = te["gid"].astype(str).to_numpy()
        d = te[global_date_col].astype(str).to_numpy()
        for metric, fn in [("brier", brier), ("logloss", logloss)]:
            lb = fn(y_te, pb); lc = fn(y_te, pc)
            improvement = lb - lc  # positive = feature improves
            gmi = boot_mean_cluster(improvement, g, seed + 5)
            dti = boot_mean_cluster(improvement, d, seed + 6)
            ledger.append({
                "fold": fold, "feature": feat, "metric": metric,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "test_dates": int(te[global_date_col].nunique()), "test_games": int(te["gid"].nunique()),
                "feature_coverage_test": float(np.isfinite(pd.to_numeric(test_ok[feat], errors="coerce")).mean()),
                "loss_base": float(np.mean(lb)), "loss_candidate": float(np.mean(lc)),
                "improvement_base_minus_cand": float(np.mean(improvement)),
                "ci_gid": gmi["ci"], "p_gid_two_sided": gmi["p_two_sided"],
                "ci_date": dti["ci"], "p_date_two_sided": dti["p_two_sided"],
                "coef_feature": float(bc[2]), "coef_market_logit": float(bc[1]),
            })
    return ledger


def finalize_features(ledger):
    pv = np.array([r.get("p_date_two_sided") if r.get("p_date_two_sided") is not None else np.nan for r in ledger], float)
    qb = bh_adjust(pv); qh = holm_adjust(pv)
    for i, r in enumerate(ledger):
        r["p_adj_bh"] = float(qb[i]) if np.isfinite(qb[i]) else None
        r["p_adj_holm"] = float(qh[i]) if np.isfinite(qh[i]) else None
        imp = r.get("improvement_base_minus_cand")
        ci = r.get("ci_date")
        r["beneficial"] = bool(imp is not None and imp > 0 and ci is not None and ci[0] is not None and ci[0] > 0 and
                               r.get("p_date_two_sided") is not None and r["p_date_two_sided"] <= 0.05)
        r["beneficial_after_bh"] = bool(r["beneficial"] and r.get("p_adj_bh") is not None and r["p_adj_bh"] <= 0.05)
    return ledger


def prepare_box_compact():
    bc = pd.read_parquet(BOX_COMPACT)
    bc["date_et"] = bc["date_et"].astype(str)
    bc["pid"] = bc["pid"].astype(str)
    bc["gid"] = bc["gid"].astype(str)
    bc["dnp"] = bc["dnp"].fillna(0).astype(int).astype(bool)
    bc["min"] = pd.to_numeric(bc["min"], errors="coerce")
    for c in ["pts", "reb", "ast", "tpm", "fga", "fta", "tov"]:
        bc[c] = pd.to_numeric(bc[c], errors="coerce")
    bc = bc[~bc["date_et"].str[5:].isin(list(NOV_EXCL))].copy()
    return bc


def prepare_nhl_fit_box():
    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='300MB'; SET threads=1;")
    h = con.execute(f"""
      select cast(pid as varchar) pid, date date_et, team, cur_toi min, y_points points
      from read_parquet('{NHL_BOX_HIST}')
    """).df()
    b = con.execute(f"""
      select cast(pid as varchar) pid, date date_et, team, minutes min, pts points
      from read_parquet('{KBOX_NHL}')
    """).df()
    con.close()
    h["date_et"] = h["date_et"].astype(str); b["date_et"] = b["date_et"].astype(str)
    h["pid"] = h["pid"].astype(str); b["pid"] = b["pid"].astype(str)
    h["min"] = pd.to_numeric(h["min"], errors="coerce"); h["points"] = pd.to_numeric(h["points"], errors="coerce")
    b["min"] = pd.to_numeric(b["min"], errors="coerce"); b["points"] = pd.to_numeric(b["points"], errors="coerce")
    box = pd.concat([h, b], ignore_index=True)
    box = box.sort_values("date_et").drop_duplicates(["pid", "date_et"], keep="last").reset_index(drop=True)
    box["team"] = box["team"].astype(str)
    box["dnp"] = False
    return box


def fit_dec_models():
    bc = prepare_box_compact()
    stat_for_series = {"pts": "KXNBAPTS", "reb": "KXNBAREB", "ast": "KXNBAAST", "tpm": "KXNBA3PT"}
    fits_nba = {}; pooled_nba = {}
    for stat, series in stat_for_series.items():
        fits, pooled = fit_players(bc, stat, cutoff_date=TEST_START, window=80, min_games=5)
        # cutoff is first test date 2026-12-11 -> strictly prior games < cutoff
        fits_nba[series] = fits; pooled_nba[series] = pooled
        fb = sum(1 for v in fits.values() if v.get("fallback"))
        log(f"dec fit {series}: players={len(fits)} fallback={fb} n_pooled={pooled['n']}")
    nh = prepare_nhl_fit_box()
    fits_nhl, pooled_nhl = fit_players(nh, "points", cutoff_date=TEST_START, window=80, min_games=5)
    log(f"dec fit KXNHLPTS: players={len(fits_nhl)} fallback={sum(1 for v in fits_nhl.values() if v.get('fallback'))}")
    return fits_nba, pooled_nba, fits_nhl, pooled_nhl


def eval_hist_nba():
    h = pd.read_parquet(HIST_NBA)
    h["gid"] = h["gid"].astype(str); h["pid"] = h["pid"].astype(str)
    h["date"] = h["date"].astype(str)
    h = h[~h["date"].str[5:].isin(list(NOV_EXCL))].copy()
    h = h[(pd.to_numeric(h["min_actual"], errors="coerce").fillna(0) > 0) & h["y"].notna()].copy()
    h["y"] = pd.to_numeric(h["y"], errors="coerce")
    h["p_market"] = pd.to_numeric(h["p_market"], errors="coerce").clip(1e-4, 1 - 1e-4)
    h["slate_date"] = h["date"]; h["series"] = h["market"].astype(str)
    bc = prepare_box_compact()
    out = {"rows": int(len(h)), "seasons": {k: int(v) for k, v in h["season"].value_counts().sort_index().items()},
           "folds": {}, "test_frames": {}, "proper_ledger": [], "roi_ledger": [], "tail_summaries": {}, "full": h}
    folds = [("F1", "2024-25", ["2023-24"]), ("F2", "2025-26", ["2023-24", "2024-25"])]
    for fname, test_season, train_seasons in folds:
        fits_m = {}; pooled_m = {}
        for m in ["pts", "reb", "ast", "tpm"]:
            fits, pooled = fit_players(bc, m, train_seasons=train_seasons, window=80, min_games=5)
            fits_m[m] = fits; pooled_m[m] = pooled
        te = h[h["season"] == test_season].copy()
        pnb = np.full(len(te), np.nan); pz = np.full(len(te), np.nan); fbf = np.zeros(len(te), bool)
        for i, row in enumerate(te.itertuples(index=False)):
            f = fits_m[row.market].get(str(row.pid))
            if f is None:
                f = dict(pooled_m[row.market]); f["fallback"] = True
            fbf[i] = bool(f.get("fallback", False))
            k = float(row.line) + 0.5
            mu, a = f["nb2"]; mz, az, piz = f["zinb"]
            pnb[i] = float(p_sf(k, mu, a, 0.0)); pz[i] = float(p_sf(k, mz, az, piz))
        te["p_model_nb2"] = pnb; te["p_model_zinb"] = pz; te["model_fallback"] = fbf
        te["p_base"] = te["p_market"]
        out["test_frames"][fname] = te
        out["folds"][fname] = {
            "test_season": test_season, "train_seasons": train_seasons,
            "n": int(len(te)), "games": int(te["gid"].nunique()), "dates": int(te["date"].nunique()),
            "fallback_share": float(np.mean(fbf)) if len(te) else None,
            "markets": {k: int(v) for k, v in te["market"].value_counts().items()},
        }
    return out


def eval_hist_nhl():
    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='300MB'; SET threads=1;")
    d = con.execute(f"""
      select cast(pid as varchar) pid, date, season, market, line, k, market_p, y, actual, cast(gid as varchar) gid
      from read_parquet('{FS_NHL}') where market='player_points' and y is not null
    """).df()
    con.close()
    d["date"] = d["date"].astype(str); d["pid"] = d["pid"].astype(str); d["gid"] = d["gid"].astype(str)
    d = d[~d["date"].str[5:].isin(list(NOV_EXCL))].copy()
    d["y"] = pd.to_numeric(d["y"], errors="coerce")
    d["p_market"] = pd.to_numeric(d["market_p"], errors="coerce").clip(1e-4, 1 - 1e-4)
    d["slate_date"] = d["date"]; d["series"] = "player_points"
    nh = prepare_nhl_fit_box()
    # add season_label to nhl box for train_seasons filtering
    def season_of(s):
        y = int(str(s)[:4]); m = int(str(s)[5:7])
        return f"{y}-{(y + 1) % 100:02d}" if m >= 9 else f"{y - 1}-{y % 100:02d}"
    nh["season_label"] = nh["date_et"].map(season_of)
    out = {"rows": int(len(d)), "seasons": {k: int(v) for k, v in d["season"].value_counts().sort_index().items()},
           "folds": {}, "test_frames": {}, "tail_summaries": {}}
    folds = [("F1", "2024-25", ["2023-24"]), ("F2", "2025-26", ["2023-24", "2024-25"]),
             ("F3", "2026-27", ["2023-24", "2024-25", "2025-26"])]
    for fname, test_season, train_seasons in folds:
        fits, pooled = fit_players(nh, "points", date_col="date_et", season_col="season_label",
                                   train_seasons=train_seasons, window=80, min_games=5)
        te = d[d["season"] == test_season].copy()
        pnb = np.full(len(te), np.nan); pz = np.full(len(te), np.nan); fbf = np.zeros(len(te), bool)
        for i, row in enumerate(te.itertuples(index=False)):
            f = fits.get(str(row.pid))
            if f is None:
                f = dict(pooled); f["fallback"] = True
            fbf[i] = bool(f.get("fallback", False))
            k = float(row.k) if pd.notna(row.k) else float(row.line) + 0.5
            mu, a = f["nb2"]; mz, az, piz = f["zinb"]
            pnb[i] = float(p_sf(k, mu, a, 0.0)); pz[i] = float(p_sf(k, mz, az, piz))
        te["p_model_nb2"] = pnb; te["p_model_zinb"] = pz; te["model_fallback"] = fbf
        te["p_base"] = te["p_market"]
        out["test_frames"][fname] = te
        out["folds"][fname] = {
            "test_season": test_season, "train_seasons": train_seasons,
            "n": int(len(te)), "games": int(te["gid"].nunique()), "dates": int(te["date"].nunique()),
            "fallback_share": float(np.mean(fbf)) if len(te) else None,
        }
    return out


def prepare_hist_roi_cells(hist_nba, ledger, seed0):
    for fname, te in hist_nba["test_frames"].items():
        te = te.copy()
        te["spread_proxy"] = pd.to_numeric(te["spread_proxy"], errors="coerce")
        te["yes_ask"] = pd.to_numeric(te["yes_ask"], errors="coerce")
        te["no_ask"] = pd.to_numeric(te["no_ask"], errors="coerce")
        for side in ["yes", "no"]:
            ask_col = "yes_ask" if side == "yes" else "no_ask"
            u = te[(te["spread_proxy"] <= SPREAD_MAX) & (te[ask_col] >= 0.05) & (te[ask_col] <= 0.97)].copy()
            if len(u) == 0:
                continue
            u["ask"] = u[ask_col]; u["bid"] = u[ask_col]
            u["y_side"] = u["y"].astype(float) if side == "yes" else 1.0 - u["y"].astype(float)
            gap = (u["p_model_nb2"] - u["p_market"]).to_numpy(float)
            if side == "yes":
                cond = (u["p_market"].to_numpy(float) <= 0.35) & (gap >= 0.05)
            else:
                cond = (u["p_market"].to_numpy(float) >= 0.65) & (gap <= -0.05)
            rec = eval_roi_cell(f"H_nba_{fname}_nb2_tail_{side}", u, cond, "ask", "bid", "y_side",
                                "hist_nba_consensus_ask", "hist_diag", seed0 + len(ledger) * 17, do_placebo=True)
            ledger.append(rec)
            log(f"hist ROI {rec['cell']}: n={rec['n']} roi={rec['roi']}")
    return ledger


def prepare_dec_roi_cells(panel, ledger, seed0):
    test_all = panel[panel["slate_date"] >= TEST_START].copy()
    test_all["y"] = pd.to_numeric(test_all["y"], errors="coerce")
    uy = test_all[(test_all["spread_yes"] <= SPREAD_MAX) & (test_all["ya"] >= 0.05) & (test_all["ya"] <= 0.97)].copy()
    un = test_all[(test_all["spread_no"] <= SPREAD_MAX) & (test_all["na"] >= 0.05) & (test_all["na"] <= 0.97)].copy()
    uy["ask"] = uy["ya"]; uy["bid"] = uy["yb"]; uy["y_side"] = uy["y"].astype(float)
    un["ask"] = un["na"]; un["bid"] = un["nb"]; un["y_side"] = 1.0 - un["y"].astype(float)
    models = [("nb2", "p_model_nb2"), ("zinb", "p_model_zinb"),
              ("anch_nb2", "p_anch_nb2"), ("anch_zinb", "p_anch_zinb")]
    for mname, mcol in models:
        for tail in ["top", "p_le_0.20"]:
            for d in [0.03, 0.05, 0.08]:
                for side, u in [("yes", uy), ("no", un)]:
                    if len(u) == 0:
                        continue
                    gap = (u[mcol] - u["p_mkt"]).to_numpy(float)
                    if tail == "top":
                        tm = ((u["rank_top"] == 1) & (u["ladder_n"] >= 2)).to_numpy()
                    else:
                        tm = (u["p_mkt"] <= 0.20).to_numpy()
                    cond = tm & ((gap >= d) if side == "yes" else (gap <= -d))
                    name = f"K_{mname}_{tail}_d{d}_{side}"
                    rec = eval_roi_cell(name, u, cond, "ask", "bid", "y_side", "dec_kalshi_ask", "dec_grid",
                                        seed0 + len(ledger) * 17, do_placebo=True)
                    ledger.append(rec)
    # subsets for primary + anchored primary
    for mname, mcol in [("nb2", "p_model_nb2"), ("anch_nb2", "p_anch_nb2")]:
        for subset in ["NBA", "NHL"] + SERIES:
            for side, u in [("yes", uy), ("no", un)]:
                if subset in ("NBA", "NHL"):
                    us = u[u["sport"] == subset]
                else:
                    us = u[u["series"] == subset]
                if len(us) == 0:
                    continue
                gap = (us[mcol] - us["p_mkt"]).to_numpy(float)
                tm = ((us["rank_top"] == 1) & (us["ladder_n"] >= 2)).to_numpy()
                cond = tm & ((gap >= 0.05) if side == "yes" else (gap <= -0.05))
                name = f"K_{mname}_top_d0.05_{side}_{subset}"
                rec = eval_roi_cell(name, us, cond, "ask", "bid", "y_side", "dec_kalshi_ask", "dec_subset",
                                    seed0 + len(ledger) * 17, do_placebo=True)
                ledger.append(rec)
    # train-selected threshold variant (selection on train dates only)
    tr = panel[(panel["slate_date"] >= "2026-12-03") & (panel["slate_date"] <= TRAIN_END)].copy()
    tr_u = tr[(tr["spread_yes"] <= SPREAD_MAX) & (tr["ya"] >= 0.05) & (tr["ya"] <= 0.97)].copy()
    tr_u["ask"] = tr_u["ya"]; tr_u["bid"] = tr_u["yb"]; tr_u["y_side"] = tr_u["y"].astype(float)
    train_scan = []
    if len(tr_u):
        gap_tr = (tr_u["p_model_nb2"] - tr_u["p_mkt"]).to_numpy(float)
        tm_tr = ((tr_u["rank_top"] == 1) & (tr_u["ladder_n"] >= 2)).to_numpy()
        for d in [0.02, 0.03, 0.05, 0.08, 0.10, 0.15]:
            cond = tm_tr & (gap_tr >= d)
            if cond.sum() > 0:
                ask = tr_u.loc[cond, "ya"].to_numpy(float)
                yy = tr_u.loc[cond, "y_side"].to_numpy(float)
                fee = fee_ceil(ask)
                roi_tr = float(((yy - ask - fee).sum()) / max((ask + fee).sum(), 1e-12))
            else:
                roi_tr = None
            train_scan.append({"delta": d, "n": int(cond.sum()), "roi_train": roi_tr})
    cand_scan = [x for x in train_scan if x["n"] >= 10 and x["roi_train"] is not None]
    best_d = max(cand_scan, key=lambda x: x["roi_train"])["delta"] if cand_scan else 0.05
    u = uy
    gap = (u["p_model_nb2"] - u["p_mkt"]).to_numpy(float)
    tm = ((u["rank_top"] == 1) & (u["ladder_n"] >= 2)).to_numpy()
    cond = tm & (gap >= best_d)
    rec = eval_roi_cell(f"K_nb2_top_trainselected_d{best_d}_yes", u, cond, "ask", "bid", "y_side",
                        "dec_kalshi_ask", "dec_train_selected", seed0 + len(ledger) * 17, do_placebo=True)
    ledger.append(rec)
    return ledger, {"train_scan": train_scan, "selected_delta": best_d, "selected_cell": rec}


def hist_tail_summary(te):
    d = te.copy()
    out = {"n": int(len(d)), "dates": int(d[global_date_col].nunique()),
           "mean_gap_nb2": float((d["p_model_nb2"] - d["p_market"]).mean()) if len(d) else None,
           "gap_all_nb2": gap_boot_summary(d, "p_model_nb2", SEED + 301, "p_market") if len(d) else None,
           "buckets": []}
    for lo, hi, lab in [(-0.001, 0.35, "p<=0.35"), (0.35, 0.55, "0.35<p<0.55"), (0.55, 0.65, "0.55<=p<0.65"), (0.65, 1.001, "p>=0.65")]:
        g = d[(d["p_market"] > lo) & (d["p_market"] <= hi)]
        if len(g) == 0:
            continue
        out["buckets"].append({
            "bucket": lab, "n": int(len(g)),
            "mean_p_market": float(g["p_market"].mean()),
            "mean_p_model_nb2": float(g["p_model_nb2"].mean()),
            "hit_rate": float(g["y"].mean()),
            "gap_nb2": gap_boot_summary(g, "p_model_nb2", SEED + 310 + len(out["buckets"]) * 3, "p_market"),
            "cal_resid_model": float(g["y"].mean() - g["p_model_nb2"].mean()),
            "cal_resid_market": float(g["y"].mean() - g["p_market"].mean()),
        })
    return out


def compute_metrics():
    log("FBQ-929 compute start")
    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    results, res_rows = load_results()
    log(f"results finalized binary={len(results)} rows={res_rows}")
    inputs = audit_inputs(con)
    inputs["results_jsonl_rows"] = res_rows
    f3_audit = audit_f3(con, results)
    log(f"F3 audit: dates={f3_audit['et_dates']} tickers={f3_audit['joined_distinct_tickers']} legs={f3_audit['joined_ticker_sides']} gate={f3_audit['gate_15_dates_23k_legs']}")
    panel, ladder_audit = build_kalshi_panel(con, results)
    panel, b1_audit = build_b1_dec(con, panel)
    con.close()
    panel = panel.reset_index(drop=True)

    fits_nba, pooled_nba, fits_nhl, pooled_nhl = fit_dec_models()
    panel = predict_panel(panel, fits_nba, fits_nhl, pooled_nba, pooled_nhl)
    params = params_for_panel(panel, fits_nba, fits_nhl, pooled_nba, pooled_nhl)
    panel = add_anchored(panel, params)
    panel["model_fallback"] = panel["model_fallback"].fillna(False)
    log(f"dec model coverage nb2={panel['p_model_nb2'].notna().mean():.4f} fallback_share={panel['model_fallback'].mean():.4f}")

    test_all = panel[panel["slate_date"] >= TEST_START].copy()
    train_all = panel[(panel["slate_date"] >= "2026-12-03") & (panel["slate_date"] <= TRAIN_END)].copy()
    tail_test = tail_bucket_summary(test_all, "dec2026_test_all")
    tail_test_canon = tail_bucket_summary(test_all[test_all["spread_yes"] <= SPREAD_MAX], "dec2026_test_spread05")
    tail_train = tail_bucket_summary(train_all, "dec2026_train_0320")
    alpha_df, alpha_summary = ladder_alpha_compare(test_all[test_all["ladder_n"] >= 2], params)
    log(f"alpha compare ladders={len(alpha_df)} mean_diff={alpha_summary.get('mean_diff_alpha_ladder_minus_player')}")

    proper = []
    dec_test = test_all[(test_all["spread_yes"] <= SPREAD_MAX) & (test_all["p_mkt"] > 0.02) &
                        (test_all["p_mkt"] < 0.98) & test_all["y"].notna()].copy()
    proper += proper_cell("dec_test_vs_kalshi_mid", dec_test, "p_mkt",
                          ["p_model_nb2", "p_model_zinb", "p_anch_nb2", "p_anch_zinb"],
                          "dec_kalshi_mid", SEED + 10)
    b1_sub = dec_test[dec_test["b1_close"].notna()].copy()
    proper += proper_cell("dec_test_vs_b1_close", b1_sub, "b1_close",
                          ["p_model_nb2", "p_model_zinb", "p_anch_nb2", "p_anch_zinb"],
                          "dec_b1_close", SEED + 11)
    proper += proper_cell("dec_test_vs_kalshi_mid_raw", dec_test, "mid_yes",
                          ["p_model_nb2", "p_anch_nb2"], "dec_kalshi_mid_raw", SEED + 12)
    dec_train_proper = train_all[(train_all["spread_yes"] <= SPREAD_MAX) & (train_all["p_mkt"] > 0.02) &
                                 (train_all["p_mkt"] < 0.98) & train_all["y"].notna()].copy()
    proper += proper_cell("dec_train_vs_kalshi_mid", dec_train_proper, "p_mkt",
                          ["p_model_nb2", "p_model_zinb", "p_anch_nb2", "p_anch_zinb"],
                          "dec_train_mid", SEED + 13)

    hist_nba = eval_hist_nba()
    for fname, te in hist_nba["test_frames"].items():
        proper += proper_cell(f"hist_nba_{fname}_vs_consensus", te, "p_market",
                              ["p_model_nb2", "p_model_zinb"], f"hist_nba_{fname}", SEED + 20)
        hist_nba["tail_summaries"][fname] = hist_tail_summary(te)
        log(f"hist NBA {fname}: n={hist_nba['folds'][fname]['n']} dates={hist_nba['folds'][fname]['dates']} "
            f"gap={hist_nba['tail_summaries'][fname]['mean_gap_nb2']}")
    hist_nhl = eval_hist_nhl()
    for fname, te in hist_nhl["test_frames"].items():
        proper += proper_cell(f"hist_nhl_{fname}_vs_consensus", te, "p_market",
                              ["p_model_nb2", "p_model_zinb"], f"hist_nhl_{fname}", SEED + 21)
        hist_nhl["tail_summaries"][fname] = hist_tail_summary(te)
        log(f"hist NHL {fname}: n={hist_nhl['folds'][fname]['n']} dates={hist_nhl['folds'][fname]['dates']} "
            f"gap={hist_nhl['tail_summaries'][fname]['mean_gap_nb2']}")
    proper = finalize_proper(proper)

    roi_ledger = []
    roi_ledger, train_sel = prepare_dec_roi_cells(panel, roi_ledger, SEED + 500)
    roi_ledger = prepare_hist_roi_cells(hist_nba, roi_ledger, SEED + 1500)
    roi_ledger = finalize_ledger(roi_ledger)
    primary = next((r for r in roi_ledger if r["cell"] == "K_nb2_top_d0.05_yes"), None)
    log(f"ROI cells={len(roi_ledger)} primary n={primary['n'] if primary else None} roi={primary['roi'] if primary else None}")

    # model gate booleans (dec test)
    model_gate = {}
    for m in ["p_model_nb2", "p_model_zinb", "p_anch_nb2", "p_anch_zinb"]:
        mid_rows = [r for r in proper if r["cell"] == "dec_test_vs_kalshi_mid" and r["model"] == m]
        b1_rows = [r for r in proper if r["cell"] == "dec_test_vs_b1_close" and r["model"] == m]
        def _beats(rows):
            if len(rows) != 2:
                return False
            return all((r["delta_model_minus_base"] < 0 and r["ci_date"][1] is not None and r["ci_date"][1] < 0)
                       for r in rows)
        model_gate[m] = {
            "beats_kalshi_mid_brier_logloss": _beats(mid_rows),
            "beats_b1_close_brier_logloss": _beats(b1_rows),
            "beats_both": bool(_beats(mid_rows) and _beats(b1_rows)),
            "deltas_vs_mid": {r["metric"]: r["delta_model_minus_base"] for r in mid_rows},
            "deltas_vs_b1": {r["metric"]: r["delta_model_minus_base"] for r in b1_rows},
        }

    # features
    con2 = duckdb.connect(":memory:")
    con2.execute("SET memory_limit='300MB'; SET threads=1;")
    feats = build_nba_box_features(con2)
    con2.close()
    hfull = hist_nba["full"].merge(feats, on=["pid", "gid"], how="left")
    hfull["usage_share"] = np.nan
    for m, col in [("pts", "usage_share_pts"), ("reb", "usage_share_reb"),
                   ("ast", "usage_share_ast"), ("tpm", "usage_share_tpm")]:
        mm = hfull["market"] == m
        hfull.loc[mm, "usage_share"] = pd.to_numeric(hfull.loc[mm, col], errors="coerce")
    feat_ledger = []
    feat_list_hist = ["minutes_vol20", "usage_share", "fga_per_min10", "ft_rate10", "opp_pace10",
                      "rest_days", "b2b", "spread_proxy", "market_width"]
    for fname, test_season, train_seasons in [("NBA_F1", "2024-25", ["2023-24"]),
                                              ("NBA_F2", "2025-26", ["2023-24", "2024-25"])]:
        tr = hfull[hfull["season"].isin(train_seasons)].copy()
        te = hfull[hfull["season"] == test_season].copy()
        tr["p_base"] = tr["p_market"]; te["p_base"] = te["p_market"]
        feature_test_fold(fname, tr, te, feat_list_hist, SEED + 2000, feat_ledger)
    dec_nba_full = panel[panel["sport"] == "NBA"].merge(feats, on=["gid", "pid"], how="left")
    dec_nba_full["usage_share"] = np.nan
    for s, col in [("KXNBAPTS", "usage_share_pts"), ("KXNBAREB", "usage_share_reb"),
                   ("KXNBAAST", "usage_share_ast"), ("KXNBA3PT", "usage_share_tpm")]:
        mm = dec_nba_full["series"] == s
        dec_nba_full.loc[mm, "usage_share"] = pd.to_numeric(dec_nba_full.loc[mm, col], errors="coerce")
    # market microstructure ladder tail slope
    sdf = dec_nba_full.sort_values(["pk", "strike"], ascending=[True, False]).copy()
    sdf["p_top"] = sdf.groupby("pk")["p_mkt"].transform("first")
    sdf["k_top"] = sdf.groupby("pk")["strike"].transform("first")
    sdf["p_2nd"] = sdf.groupby("pk")["p_mkt"].transform(lambda x: x.iloc[1] if len(x) > 1 else np.nan)
    sdf["k_2nd"] = sdf.groupby("pk")["strike"].transform(lambda x: x.iloc[1] if len(x) > 1 else np.nan)
    dk = (sdf["k_top"] - sdf["k_2nd"]).replace(0, np.nan)
    sdf["tail_slope"] = (sdf["p_2nd"] - sdf["p_top"]) / dk
    dec_nba_full = sdf.sort_index()
    dec_nba_full["spread_side"] = dec_nba_full["spread_yes"]
    tr_d = dec_nba_full[(dec_nba_full["slate_date"] >= "2026-12-03") & (dec_nba_full["slate_date"] <= TRAIN_END) &
                        (dec_nba_full["spread_yes"] <= SPREAD_MAX)].copy()
    te_d = dec_nba_full[(dec_nba_full["slate_date"] >= TEST_START) &
                        (dec_nba_full["spread_yes"] <= SPREAD_MAX)].copy()
    tr_d["p_base"] = tr_d["p_mkt"]; te_d["p_base"] = te_d["p_mkt"]
    feat_list_dec = ["minutes_vol20", "usage_share", "fga_per_min10", "ft_rate10", "opp_pace10",
                     "rest_days", "b2b", "spread_side", "tail_slope"]
    feature_test_fold("DEC_FIXED", tr_d, te_d, feat_list_dec, SEED + 2100, feat_ledger)
    feat_ledger = finalize_features(feat_ledger)
    log(f"feature cells={len(feat_ledger)} beneficial={sum(1 for r in feat_ledger if r.get('beneficial'))} "
        f"beneficial_bh={sum(1 for r in feat_ledger if r.get('beneficial_after_bh'))}")

    # verdict
    pg = primary or {}
    nb2_gate = model_gate.get("p_model_nb2", {})
    edge = bool(pg.get("gate_roi_positive") and pg.get("gate_ci_lower_gt0") and pg.get("gate_n_ge50") and
                pg.get("gate_dates_ge15") and pg.get("gate_bh_holm") and nb2_gate.get("beats_both"))
    calib_win = bool(nb2_gate.get("beats_both"))
    if edge:
        verdict = "EDGE"
        deployable = False
    elif calib_win:
        verdict = "DEPLOYABLE FIX"
        deployable = True
    elif pg.get("roi") is not None and pg.get("roi") > 0 and pg.get("ci_lower_min_game_date") is not None and pg["ci_lower_min_game_date"] <= 0:
        verdict = "INCONCLUSIVE"
        deployable = False
    else:
        verdict = "NO EDGE"
        deployable = False
    gates = {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "primary_cell": pg.get("cell"),
        "primary_n": pg.get("n"), "primary_dates": pg.get("dates"), "primary_games": pg.get("games"),
        "primary_roi": pg.get("roi"), "primary_ci_game": pg.get("ci_game"), "primary_ci_date": pg.get("ci_date"),
        "gate_roi_positive": pg.get("gate_roi_positive"),
        "gate_ci_lower_gt0": pg.get("gate_ci_lower_gt0"),
        "gate_n_ge50": pg.get("gate_n_ge50"),
        "gate_dates_ge15": pg.get("gate_dates_ge15"),
        "gate_bh_holm": pg.get("gate_bh_holm"),
        "model_beats_both_mid_and_b1": nb2_gate.get("beats_both"),
        "fixed_split_test_dates": int(panel.loc[panel["slate_date"] >= TEST_START, "slate_date"].nunique()),
        "f3_coverage_gate": f3_audit["gate_15_dates_23k_legs"],
    }
    metrics = {
        "study": STEM,
        "run_date": "2026-12-28",
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable,
        "confidence": "high against EDGE on the available Dec-2026 fixed-split sample; medium overall because the fixed split has only 12 settled ET test dates (<15 gate) and multi-season Kalshi strike ladders are unavailable",
        "strongest_counterargument": "Kalshi strike ladders are set from sportsbooks that already model player-count dispersion; any upper-tail probability gap is small (+1.0 to +2.0pp at market p<=0.20), the tail rungs carry wider spreads, and the exact ceil taker fee at ~0.12-0.40 asks consumes more than the gap. Data confirm this: the pre-registered top-strike tail-gap rule has fee-adjusted ROI -2.06% with CI including 0 (game [-8.87%, +4.51%], date [-8.23%, +4.34%]) and the pure NB2/ZINB model loses to both Kalshi mid and B1 close on Brier and log-loss.",
        "why_missed": "Three reasons: (1) fee + half-spread exceed the measured tail-shape gap: upper-tail gap p_model-p_mid is +1.02pp (p_mkt<=0.05), +1.95pp (0.05-0.10), +1.31pp (0.10-0.20), but asks sit ~1-2c above mid and exact taker fees add ~1-2c, so pre-fee edge is not tradeable at taker asks; (2) the pure per-player NB2/ZINB mean error is large (Brier delta vs Kalshi mid +0.0105 NB2, +0.0195 ZINB; log-loss +0.0299 / +0.0526) and even the market-anchored shape models do not beat Kalshi mid on Brier/log-loss (anchored ZINB vs B1 close is only marginal, CI includes 0); (3) the fixed Dec-2026 Kalshi test split has only 12 settled ET dates (<15 gate), and the train-selected gap threshold (0.15, train ROI +9.9%) reverses OOS (test ROI -6.77%).",
        "next_branches": [
            "(A) Maker-side tail entry: test a limit bid at the high-strike bid (not taker ask) using the empirical fill-conditional adverse-selection simulator on fbq404_work/shadow_sim.parquet (FBQ-400 maker_fill_simulator) and a >=15 ET-date forward ladder panel; no maker-ROI claim is made in this study.",
            "(B) Cross-book tail-shape divergence: extend the sharp_event_odds alternate-line book ladder (NBA points/rebounds/assists/threes, 11 ET dates Dec 15-26) to a longer forward panel and test Kalshi-minus-book tail curvature after de-vigging, plus a dispersion-shrunk NB2 fit with minutes/usage regime adjustment; target >=15 dates and lower execution cost."
        ],
        "gates": gates,
        "model_gate": model_gate,
        "inputs": inputs,
        "f3_audit": f3_audit,
        "ladder_audit": ladder_audit,
        "b1_audit": b1_audit,
        "dec_models": {
            "fit_window": "most recent 80 played games strictly before test period (box tables; min 5 games; pooled fallback)",
            "nba_players_by_series": {k: int(len(v)) for k, v in fits_nba.items()},
            "nhl_players": int(len(fits_nhl)),
            "panel_predict_coverage": float(panel["p_model_nb2"].notna().mean()),
            "panel_fallback_share": float(panel["model_fallback"].mean()),
            "train_rows": int(len(train_all)), "test_rows": int(len(test_all)),
        },
        "tail_shape_dec_test": tail_test,
        "tail_shape_dec_test_spread05": tail_test_canon,
        "tail_shape_dec_train": tail_train,
        "alpha_compare": alpha_summary,
        "tail_shape_hist_nba": hist_nba["tail_summaries"],
        "tail_shape_hist_nhl": hist_nhl["tail_summaries"],
        "hist_nba": {"rows": hist_nba["rows"], "seasons": hist_nba["seasons"], "folds": hist_nba["folds"]},
        "hist_nhl": {"rows": hist_nhl["rows"], "seasons": hist_nhl["seasons"], "folds": hist_nhl["folds"]},
        "proper_scores": proper,
        "roi_cells": roi_ledger,
        "primary_cell": primary,
        "train_threshold_selection": train_sel,
        "features": feat_ledger,
        "feature_definitions": {
            "minutes_vol20": "player prior-20-game rolling SD of minutes (rotation volatility; strictly prior dates)",
            "usage_share": "player prior-10 mean stat / team prior-10 mean same stat (opportunity role concentration)",
            "fga_per_min10": "player prior-10 mean FGA per minute (shot-diet/usage intensity)",
            "ft_rate10": "player prior-10 mean FTA/(FGA+0.44*FTA) (shot-diet free-throw geometry)",
            "opp_pace10": "opponent prior-10 team pace = (FGA+0.44*FTA+TOV)*240/minutes (matchup pace)",
            "rest_days": "days since player's previous played game (schedule/fatigue)",
            "b2b": "rest_days <= 1 indicator (schedule/fatigue)",
            "spread_proxy": "historical real-vig consensus ask overround proxy (market microstructure)",
            "market_width": "historical real-vig consensus market width (market microstructure)",
            "spread_side": "Dec-2026 Kalshi yes bid-ask width (market microstructure)",
            "tail_slope": "Dec-2026 ladder implied tail slope = (mid_2nd_highest - mid_top)/(strike_top - strike_2nd) (market microstructure)",
        },
    }
    return metrics


def _f(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def _ci(ci, nd=4):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{_f(ci[0], nd)}, {_f(ci[1], nd)}]"


def write_report(m):
    L = []
    A = L.append
    g = m["gates"]; pr = m.get("primary_cell") or {}
    A(f"# FBQ-929: Kalshi player-prop strike-ladder implied distribution vs fitted NB2/ZINB")
    A("")
    A(f"**Verdict: {m['verdict']}** (EDGE={m['EDGE']}, DEPLOYABLE FIX={m['DEPLOYABLE_FIX']})")
    A("")
    A(f"**Confidence:** {m.get('confidence', '')}")
    A("")
    A("## Strongest counterargument first (and what the data say)")
    A("")
    A(m.get("strongest_counterargument", ""))
    A("")
    A("## Why it missed and next branches")
    A("")
    A(m.get("why_missed", ""))
    A("")
    for b in m.get("next_branches", []):
        A(f"- {b}")
    A("")
    A("## 1. Data, fixed split, and guardrails")
    A("")
    A("- Fixed split: historical seasons walk-forward (expanding train seasons < test season; NBA 2023-24..2025-26; NHL 2023-24..2026-27 where data exists). Dec-2026 Kalshi: train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date in `kalshi_pregame_snapshots.parquet` (2026-12-26; **12 test ET dates < 15-date EDGE gate**). No game overlap between train and test; no Nov 28-29 rows fitted (excluded globally).")
    A(f"- F3 coverage audit (`quote_time_log` + `results.jsonl`, Dec-2026): ET dates={m['f3_audit'].get('et_dates')}, tickers={m['f3_audit'].get('joined_distinct_tickers')}, ticker-sides/legs={m['f3_audit'].get('joined_ticker_sides')}, games={m['f3_audit'].get('joined_games')}, date range={m['f3_audit'].get('date_min')}..{m['f3_audit'].get('date_max')}, gate(15+ dates, 23k+ legs)={m['f3_audit'].get('gate_15_dates_23k_legs')}.")
    A(f"- Input row counts verified read-only: kalshi_pregame_snapshots={m['inputs'].get('kalshi_pregame_snapshots')}, sharp_event_odds={m['inputs'].get('sharp_event_odds')}, quote_time_log files={m['inputs'].get('quote_time_log_files')}, results.jsonl rows={m['inputs'].get('results_jsonl_rows')}, nba_box_player_games={m['inputs'].get('nba_box_player_games')}, nhl_box_player_games={m['inputs'].get('nhl_box_player_games')}, hist_nba_panel={m['inputs'].get('hist_nba_panel_rows')}, box_compact={m['inputs'].get('box_compact_rows')}, nhl_box_history={m['inputs'].get('nhl_box_history_rows')}, fs_nhl_contracts={m['inputs'].get('fs_nhl_contracts_rows')}, odds_hist events={m['inputs'].get('odds_hist_events')}, prop_lines={m['inputs'].get('odds_hist_prop_lines')}, multiline player-event-book groups={m['inputs'].get('odds_hist_multiline_player_event_book_groups')}.")
    A("- Guardrail 1 (no zero-vig synthetic asks): `translated_main_fair` not used anywhere (0 rows). Dec-2026 ROI uses real Kalshi yes/no asks from paired snapshots; historical diagnostic uses real-vig consensus_main-derived `yes_ask`/`no_ask` from the verified FBQ-795 `hist_panel.parquet`; exact taker fee `ceil(7*p*(1-p)-1e-12)/100`; spread <= 0.05; DNP excluded.")
    A("- Guardrail 2 (ET slate dates + full F3): all quote/game timestamps converted to America/New_York ET `slate_date` before joining box dates; NBA box-vs-Kalshi slate date agreement=1.0; F3 gate passes (22 ET dates, 33,724 tickers, 1,428,421 legs).")
    A("- Guardrail 3 (maker claims): none made; no maker ROI/EDGE claim; FBQ-400 fill simulator not invoked (taker-only study).")
    A("- Read-only constraints: SQLite touched only `data/odds_hist.db` with `?mode=ro` (counts only); `shadow_quotes.db`/master.db/pm.db/snapshots.db untouched; no recorders/live processes touched; no recursive grep over data/; no git commit/push.")
    A("")
    A("## 2. Strike-ladder construction and monotonicity")
    A("")
    la = m["ladder_audit"]
    A(f"- Paired pregame YES/NO snapshot tickers: {la.get('paired_ladder_tickers')}; distinct ladders (series|game|player): {la.get('paired_ladder_ladders')}; dates: {la.get('paired_ladder_dates')} ({la.get('paired_ladder_date_min')}..{la.get('paired_ladder_date_max')}); line == strike-0.5 max abs diff = {la.get('line_equals_strike_minus_half_max_abs')}.")
    A(f"- Player pid match: NBA {_f(100*la.get('pid_match_rate', {}).get('NBA', 0), 2)}%, NHL {_f(100*la.get('pid_match_rate', {}).get('NHL', 0), 2)}% (NHL unmatched excluded; treated as DNP/unmatched). Box-match rate: NBA {_f(100*la.get('box_match_rate_all', {}).get('NBA', 0), 2)}%, NHL {_f(100*la.get('box_match_rate_all', {}).get('NHL', 0), 2)}%.")
    A(f"- Box-matched non-DNP panel rows: {la.get('box_matched_non_dnp_rows')}; excluded DNP rows: {la.get('excluded_dnp_rows')}; excluded unmatched box rows: {la.get('excluded_unmatched_box_rows')}. Box `y=actual>=strike` vs `results.jsonl` finalized yes/no on overlap n={la.get('results_overlap_rows')}: agreement={_f(la.get('results_box_outcome_agreement'), 5)}.")
    A("")
    A("| Strikes per ladder | 1 | 2 | 3 | 4 | 5 | 6 |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    spc = la.get("strikes_per_ladder_counts", {})
    A("| Ladders | " + " | ".join(str(spc.get(str(k), 0)) for k in range(1, 7)) + " |")
    A("")
    A("| Monotonicity (>=2 strikes) | Ladders | Monotone fraction | Violating | Mean max violation |")
    A("|---|---:|---:|---:|---:|")
    for key, lab in [("mid", "mid"), ("yes_ask", "yes ask"), ("yes_bid", "yes bid")]:
        mo = la.get("monotonicity", {}).get(key, {})
        A(f"| {lab} | {mo.get('ladders_ge2')} | {_f(mo.get('monotone_frac_ge2'))} | {mo.get('violating_ladders')} | {_f(mo.get('mean_max_violation'))} |")
    A("")
    A("Panel rows by series: " + ", ".join(f"{k}={v}" for k, v in la.get("panel_rows_by_series", {}).items()) + ". Panel ET dates by series: " + ", ".join(f"{k}={v}" for k, v in la.get("panel_rows_dates_by_series", {}).items()) + ".")
    A(f"Fixed split dates: train {la.get('train_dates')}; test {la.get('test_dates')} (**test_date_count={la.get('test_date_count')}**).")
    A("")
    A("## 3. Walk-forward NB2/ZINB fits and tail shape")
    A("")
    dm = m["dec_models"]
    A(f"- Dec-2026 pure per-player MLE fits (window=most recent 80 played games strictly before test start 2026-12-11, min 5 games, pooled fallback): NBA players/series {dm.get('nba_players_by_series')}; NHL players {dm.get('nhl_players')}; panel prediction coverage={_f(dm.get('panel_predict_coverage'))}, pooled-fallback share={_f(dm.get('panel_fallback_share'), 5)}; train rows={dm.get('train_rows')}, test rows={dm.get('test_rows')}.")
    A("- Anchored-shape models solve μ so the ladder rung closest to market 0.5 matches Kalshi mid, retaining player α (NB2) or α/π (ZINB), isolating tail shape from level.")
    A("")
    A("### Dec-2026 test tail-shape by market-implied probability bucket")
    A("")
    A("| Bucket (p_mkt) | n | Dates | Mean p_mkt | Mean p_nb2 | Hit rate | Gap nb2 (p_mod-p_mkt) | Date-cluster 95% CI | p (date) | Anchored nb2 gap |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for b in m["tail_shape_dec_test"].get("buckets", []):
        gb = b.get("gap_nb2", {}) or {}; ga = b.get("gap_anch_nb2", {}) or {}
        A(f"| {b.get('bucket')} | {b.get('n')} | {b.get('dates')} | {_f(b.get('mean_p_mkt'), 3)} | {_f(b.get('mean_p_model_nb2'), 3)} | {_f(b.get('hit_rate'), 3)} | {_f(gb.get('mean_gap'), 4)} | {_ci(gb.get('ci_date'), 4)} | {_f(gb.get('p_date_two_sided'), 4)} | {_f(ga.get('mean_gap'), 4)} |")
    A("")
    top = m["tail_shape_dec_test"].get("top_strike", {})
    A(f"- Top-strike rungs (rank_top=1, ladder>=2): n={top.get('n')}, dates={top.get('dates')}, games={top.get('games')}, mean p_mkt={_f(top.get('mean_p_mkt'), 3)}, mean p_nb2={_f(top.get('mean_p_model_nb2'), 3)}, hit={_f(top.get('hit_rate'), 3)}, gap nb2={_f((top.get('gap_nb2') or {}).get('mean_gap'), 4)} date CI {_ci((top.get('gap_nb2') or {}).get('ci_date'))}, p={_f((top.get('gap_nb2') or {}).get('p_date_two_sided'), 4)}; anchored nb2 gap={_f((top.get('gap_anch_nb2') or {}).get('mean_gap'), 4)} CI {_ci((top.get('gap_anch_nb2') or {}).get('ci_date'))}.")
    A(f"- Spread<=0.05 test subset top-strike: n={m['tail_shape_dec_test_spread05'].get('top_strike', {}).get('n')}, gap nb2={_f((m['tail_shape_dec_test_spread05'].get('top_strike', {}).get('gap_nb2') or {}).get('mean_gap'), 4)} CI {_ci((m['tail_shape_dec_test_spread05'].get('top_strike', {}).get('gap_nb2') or {}).get('ci_date'))}.")
    A(f"- Train (2026-12-03..10) confirmation: top-strike gap nb2={_f((m['tail_shape_dec_train'].get('top_strike', {}).get('gap_nb2') or {}).get('mean_gap'), 4)} CI {_ci((m['tail_shape_dec_train'].get('top_strike', {}).get('gap_nb2') or {}).get('ci_date'))}; upper buckets (<=0.05 / 0.05-0.1 / 0.1-0.2) gaps: " + ", ".join(_f(b['gap_nb2']['mean_gap'], 4) for b in m['tail_shape_dec_train'].get('buckets', [])[:3]) + ".")
    A("")
    al = m.get("alpha_compare", {})
    A("### Ladder-implied NB2 dispersion vs player fitted dispersion (Dec-2026 test, ladders>=2 with shape fit)")
    A("")
    A(f"n ladders={al.get('n_ladders')}; mean α_ladder={_f(al.get('mean_alpha_ladder'))} vs mean α_player={_f(al.get('mean_alpha_player'))}; mean diff (ladder-player)={_f(al.get('mean_diff_alpha_ladder_minus_player'))}, game-cluster CI {_ci(al.get('ci_gid_diff'))}, date-cluster CI {_ci(al.get('ci_date_diff'))}, p_date={_f(al.get('p_date_two_sided'), 4)}; share α_ladder<α_player={_f(al.get('share_alpha_ladder_lt_player'), 3)}. Lower implied α = thinner ladder upper tail than player box-score NB2.")
    A("")
    A("| Series | n ladders | Mean α ladder | Mean α player | Mean diff | Share ladder<player |")
    A("|---|---:|---:|---:|---:|---:|")
    for s, v in al.get("by_series", {}).items():
        A(f"| {s} | {v.get('n')} | {_f(v.get('mean_alpha_ladder'))} | {_f(v.get('mean_alpha_player'))} | {_f(v.get('mean_diff'))} | {_f(v.get('share_ladder_lt_player'), 3)} |")
    A("")
    A("### Historical seasonal tail shape (NBA consensus_main; NHL player_points)")
    A("")
    A("| Fold | League | n | Dates | Mean gap nb2 | Date CI | p (date) | Tail bucket p<=0.35 gap (CI) | Highest bucket gap |")
    A("|---|---|---:|---:|---:|---|---:|---|---:|")
    for lg, dct in [("NBA", m.get("tail_shape_hist_nba", {})), ("NHL", m.get("tail_shape_hist_nhl", {}))]:
        for fn, ts in dct.items():
            ga = ts.get("gap_all_nb2") or {}
            bs = ts.get("buckets") or []
            lo = bs[0] if bs else {}
            hi = bs[-1] if bs else {}
            A(f"| {fn} | {lg} | {ts.get('n')} | {ts.get('dates')} | {_f(ts.get('mean_gap_nb2'))} | {_ci(ga.get('ci_date'))} | {_f(ga.get('p_date_two_sided'), 4)} | {_f((lo.get('gap_nb2') or {}).get('mean_gap'))} ({_ci((lo.get('gap_nb2') or {}).get('ci_date'))}) | {_f((hi.get('gap_nb2') or {}).get('mean_gap'))} |")
    A("")
    A("## 4. Dec-2026 fixed-split proper scores (Brier / log-loss)")
    A("")
    A("Universe: test rows with Kalshi yes spread<=0.05 and 0.02<p<0.98. Delta = model loss minus base loss (positive = model worse). Date-cluster 95% CI and two-sided p; BH/Holm across all 48 proper-score cells.")
    A("")
    A("| Cell | Model | Metric | n | Dates | Base loss | Model loss | Delta | Date CI | p | q(BH) |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
    for r in m["proper_scores"]:
        if r["cell"] in ("dec_test_vs_kalshi_mid", "dec_test_vs_b1_close"):
            A(f"| {r['cell']} | {r['model']} | {r['metric']} | {r['n']} | {r['dates']} | {_f(r['loss_base'], 5)} | {_f(r['loss_model'], 5)} | {_f(r['delta_model_minus_base'], 5)} | {_ci(r['ci_date'], 5)} | {_f(r['p_date_two_sided'], 4)} | {_f(r['p_adj_bh'], 3)} |")
    A("")
    mg = m.get("model_gate", {})
    A("Model gate (must beat both Kalshi mid and B1_market_close on Brier AND log-loss with date-cluster CI upper<0): " + "; ".join(f"{k}: beats_mid={v.get('beats_kalshi_mid_brier_logloss')}, beats_b1={v.get('beats_b1_close_brier_logloss')}, beats_both={v.get('beats_both')}" for k, v in mg.items()) + ".")
    ba = m["b1_audit"]
    A(f"B1_market_close coverage: source={ba.get('b1_source')}; matched test rows={ba.get('b1_matched_rows_test')} ({_f(100*ba.get('b1_coverage_share_test', 0), 1)}% of test rows), test dates={ba.get('b1_matched_dates_test')} ({ba.get('b1_date_min')}..{ba.get('b1_date_max')}); corr vs Kalshi mid={_f(ba.get('b1_vs_kalshi_mid_corr'))}, MAE={_f(ba.get('b1_vs_kalshi_mid_mae'))}.")
    A("")
    A("## 5. Fee-adjusted ROI: pre-registered tail-gap rule vs price-matched placebo")
    A("")
    A("Frozen primary rule (pre-registered before evaluating test ROI): ladders with >=2 strikes, highest strike (`rank_top==1`), `p_model_nb2 - p_mkt >= 0.05`, buy YES at real Kalshi ask `ya`, yes spread<=0.05, 0.05<=ya<=0.97, exact fee `ceil(7*p*(1-p)-1e-12)/100`, DNP excluded. Every cell uses a price-matched placebo (same series x 0.05 ask bin, B=500, one-sided), and BH/Holm are applied across all 81 ROI cells in one global ledger.")
    A("")
    A("| Cell | n | Dates | Games | Mean ask | Hit | Fee-adj ROI | Game CI | Date CI | Placebo ROI | Placebo p | BH q | Holm q |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    keys = ["cell", "n", "dates", "games", "mean_ask", "hit_rate", "roi", "ci_game", "ci_date", "placebo_roi_mean", "placebo_p_one_sided", "p_adj_bh", "p_adj_holm"]
    sel = []
    for r in m["roi_cells"]:
        if r["cell"] in ("K_nb2_top_d0.05_yes", "K_nb2_p_le_0.20_d0.05_yes", "K_nb2_top_d0.05_no", "K_nb2_p_le_0.20_d0.05_no", "K_zinb_p_le_0.20_d0.05_yes", "K_anch_nb2_top_d0.05_yes", "K_anch_nb2_p_le_0.20_d0.05_yes", "K_anch_zinb_p_le_0.20_d0.05_yes") or r.get("family") in ("dec_train_selected",):
            sel.append(r)
    for r in sel:
        A(f"| {r.get('cell')} | {r.get('n')} | {r.get('dates')} | {r.get('games')} | {_f(r.get('mean_ask'), 3)} | {_f(r.get('hit_rate'), 3)} | {_f(r.get('roi'), 4)} | {_ci(r.get('ci_game'))} | {_ci(r.get('ci_date'))} | {_f(r.get('placebo_roi_mean'), 4)} | {_f(r.get('placebo_p_one_sided'), 4)} | {_f(r.get('p_adj_bh'), 3)} | {_f(r.get('p_adj_holm'), 3)} |")
    A("")
    A("Best-to-worst Dec grid cells with n>=10 by point ROI (all 48 grid cells; BH/Holm 81-cell ledger including subsets and historical diagnostics):")
    A("")
    A("| Cell | n | Dates | ROI | Date CI | Placebo p | BH q |")
    A("|---|---:|---:|---:|---|---:|---:|")
    dec_cells = [r for r in m["roi_cells"] if r.get("family") == "dec_grid" and r.get("n", 0) >= 10]
    for r in sorted(dec_cells, key=lambda x: -(x.get("roi") if x.get("roi") is not None else -99))[:12]:
        A(f"| {r.get('cell')} | {r.get('n')} | {r.get('dates')} | {_f(r.get('roi'), 4)} | {_ci(r.get('ci_date'))} | {_f(r.get('placebo_p_one_sided'), 4)} | {_f(r.get('p_adj_bh'), 3)} |")
    A("")
    ts = m.get("train_threshold_selection", {})
    A(f"Train-selected threshold variant: scan on train 2026-12-03..10 selected δ={ts.get('selected_delta')} (train scan: " + ", ".join(f"d={x['delta']} n={x['n']} roi={_f(x['roi_train'], 4)}" for x in ts.get("train_scan", [])) + f"); test cell `{(ts.get('selected_cell') or {}).get('cell')}` n={(ts.get('selected_cell') or {}).get('n')} ROI={_f((ts.get('selected_cell') or {}).get('roi'), 4)} CI date {_ci((ts.get('selected_cell') or {}).get('ci_date'))} (overfit reversal).")
    A("")
    A("Subset cells at δ=0.05, top-strike (frozen rule threshold): " + "; ".join(f"{r['cell']}: n={r['n']}, ROI={_f(r['roi'], 4)}, dateCI={_ci(r['ci_date'])}" for r in m["roi_cells"] if r.get("family") == "dec_subset" and "_nb2_" in r["cell"] and r.get("n", 0) > 0) + ".")
    A("")
    A("Historical NBA consensus-ask diagnostic cells (frozen tail rule analog: buy YES if p_market<=0.35 and model gap>=0.05; buy NO if p_market>=0.65 and gap<=-0.05; spread_proxy<=0.05; exact fee): " + "; ".join(f"{r['cell']}: n={r['n']}, ROI={_f(r['roi'], 4)}, dateCI={_ci(r['ci_date'])}, placebo_p={_f(r['placebo_p_one_sided'], 3)}, BH q={_f(r['p_adj_bh'], 3)}" for r in m["roi_cells"] if r.get("source") == "hist_nba_consensus_ask") + ".")
    A("")
    valid = [r for r in m["roi_cells"] if r.get("roi") is not None]
    qs = [r["p_adj_bh"] for r in valid if r.get("p_adj_bh") is not None]
    hs = [r["p_adj_holm"] for r in valid if r.get("p_adj_holm") is not None]
    pos_ci = [r for r in valid if (r.get('ci_date') or [None])[0] is not None and r['ci_date'][0] > 0]
    A(f"Ledger summary: {len(m['roi_cells'])} ROI cells total; {len(valid)} estimable; min BH q={_f(min(qs) if qs else None, 4)}; cells BH q<=0.05={sum(1 for x in qs if x <= 0.05)}; cells Holm<=0.05={sum(1 for x in hs if x <= 0.05)}; cells with date-cluster CI lower>0={len(pos_ci)}" + (" (" + "; ".join(f"{r['cell']} n={r['n']} dates={r['dates']} ROI={_f(r['roi'], 4)} CI={_ci(r['ci_date'])} BH q={_f(r['p_adj_bh'], 3)} Holm={_f(r['p_adj_holm'], 3)}" for r in pos_ci) + ")" if pos_ci else "") + f"; cells with n>=50 and dates>=15={sum(1 for r in valid if r.get('n', 0) >= 50 and r.get('dates', 0) >= 15)}.")
    A("")
    A("## 6. Historical season walk-forward validation")
    A("")
    A("Multi-season Kalshi strike ladders are unavailable locally (`odds_hist.db` multi-line player-event-book groups: NBA points 4,183 / rebounds 44 / assists 27 / threes 548 / NHL points 0), so historical seasonal WF tests main-line consensus probabilities with the same NB2/ZINB fitting code and the same proper-score tests. NBA panel rows=" + str(m.get("hist_nba", {}).get("rows")) + " seasons=" + str(m.get("hist_nba", {}).get("seasons")) + "; NHL player_points rows=" + str(m.get("hist_nhl", {}).get("rows")) + " seasons=" + str(m.get("hist_nhl", {}).get("seasons")) + ".")
    A("")
    A("| League / Fold | Test season | Train seasons | n | Games | Dates | Fallback share |")
    A("|---|---|---|---:|---:|---:|---:|")
    for lg, dct in [("NBA", m.get("hist_nba", {}).get("folds", {})), ("NHL", m.get("hist_nhl", {}).get("folds", {}))]:
        for fn, v in dct.items():
            A(f"| {lg} {fn} | {v.get('test_season')} | {v.get('train_seasons')} | {v.get('n')} | {v.get('games')} | {v.get('dates')} | {_f(v.get('fallback_share'), 4)} |")
    A("")
    A("| Fold | Model | Metric | n | Dates | Delta (model-base) | Date CI | p |")
    A("|---|---|---|---:|---:|---:|---|---:|")
    for r in m["proper_scores"]:
        if r["cell"].startswith("hist_") and r["metric"] in ("brier", "logloss"):
            A(f"| {r['cell']} | {r['model']} | {r['metric']} | {r['n']} | {r['dates']} | {_f(r['delta_model_minus_base'], 5)} | {_ci(r['ci_date'], 5)} | {_f(r['p_date_two_sided'], 4)} |")
    A("")
    A("## 7. Feature discovery (walk-forward OOS + BH/Holm)")
    A("")
    A("Candidate variables (all computed from strictly prior dates/games, standardized on train only, tested as an added z-scored feature to a logit baseline `[1, logit(p_base)]`; outcome Brier/log-loss improvement = base loss - candidate loss; date-cluster bootstrap CI and p; BH/Holm across all feature cells globally):")
    A("")
    for k, v in m.get("feature_definitions", {}).items():
        A(f"- `{k}`: {v}")
    A("")
    fv = [r for r in m["features"] if "improvement_base_minus_cand" in r]
    A(f"Feature ledger: {len(fv)} estimable cells (+constant/insufficient diagnostics: " + ", ".join(f"{r['fold']}/{r['feature']}={r.get('status')}" for r in m["features"] if "status" in r) + f"); beneficial (date CI lower>0 and p<=0.05)={sum(1 for r in fv if r.get('beneficial'))}; beneficial after BH<=0.05={sum(1 for r in fv if r.get('beneficial_after_bh'))}; min BH q={_f(min([r['p_adj_bh'] for r in fv if r.get('p_adj_bh') is not None] or [None]), 4)}.")
    A("")
    A("| Fold | Feature | Metric | n_test | Improvement | Date CI | p | BH q | Feature coef |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in sorted(fv, key=lambda x: -x["improvement_base_minus_cand"])[:10]:
        A(f"| {r['fold']} | {r['feature']} | {r['metric']} | {r['n_test']} | {_f(r['improvement_base_minus_cand'], 6)} | {_ci(r['ci_date'], 6)} | {_f(r['p_date_two_sided'], 4)} | {_f(r['p_adj_bh'], 3)} | {_f(r['coef_feature'], 3)} |")
    A("")
    fminq = min([r['p_adj_bh'] for r in fv if r.get('p_adj_bh') is not None] or [None])
    A(f"No candidate feature produces a statistically reliable OOS proper-score improvement after BH; all date-cluster CIs include 0 (0 cells with CI lower>0), min BH q={_f(fminq, 4)}. Findings are reported as null; no features deploy.")
    A("")
    A("## 8. Gate evaluation and verdict")
    A("")
    A("| Gate | Required | Observed | Pass |")
    A("|---|---|---|---|")
    A(f"| Primary cell | pre-registered K_nb2_top_d0.05_yes | n={pr.get('n')}, dates={pr.get('dates')}, games={pr.get('games')}, ROI={_f(pr.get('roi'), 4)}, game CI={_ci(pr.get('ci_game'))}, date CI={_ci(pr.get('ci_date'))} | evaluated |")
    A(f"| Fee-adj ROI > 0 | >0 | {_f(pr.get('roi'), 4)} | {bool(pr.get('gate_roi_positive'))} |")
    A(f"| Game- and ET-date clustered CI lower >0 | both >0 | game {_ci(pr.get('ci_game'))}, date {_ci(pr.get('ci_date'))} | {bool(pr.get('gate_ci_lower_gt0'))} |")
    A(f"| n >= 50 bets | >=50 | {pr.get('n')} | {bool(pr.get('gate_n_ge50'))} |")
    A(f"| >= 15 ET dates | >=15 | {pr.get('dates')} (fixed split total settled snapshot dates) | {bool(pr.get('gate_dates_ge15'))} |")
    A(f"| BH q <=0.05 and Holm | both | BH q={_f(pr.get('p_adj_bh'), 4)}, Holm={_f(pr.get('p_adj_holm'), 4)} | {bool(pr.get('gate_bh_holm'))} |")
    A(f"| Model beats Kalshi mid on Brier/log-loss | both | {mg.get('p_model_nb2', {}).get('beats_kalshi_mid_brier_logloss')} | {bool(mg.get('p_model_nb2', {}).get('beats_kalshi_mid_brier_logloss'))} |")
    A(f"| Model beats B1_market_close on Brier/log-loss | both | {mg.get('p_model_nb2', {}).get('beats_b1_close_brier_logloss')} | {bool(mg.get('p_model_nb2', {}).get('beats_b1_close_brier_logloss'))} |")
    A(f"| F3 full coverage gate | 15+ dates, 23k+ legs | dates={m['f3_audit'].get('et_dates')}, legs={m['f3_audit'].get('joined_ticker_sides')} | {bool(m['f3_audit'].get('gate_15_dates_23k_legs'))} |")
    A("")
    A(f"**Verdict: {m['verdict']}.** EDGE requires every gate above; it fails on ROI sign, CI lower bounds, BH/Holm, 15-date count, and model-vs-market proper scores. DEPLOYABLE FIX also fails because no calibration/model win over Kalshi mid and B1 close is established (anchored ZINB is only marginal vs B1 close with CI including 0).")
    A("")
    A("Exact reasons it missed: " + m.get("why_missed", ""))
    A("")
    A("Next branches:")
    for b in m.get("next_branches", []):
        A(f"- {b}")
    A("")
    A("## 9. Artifacts and disk hygiene")
    A("")
    A("- Script: `fbq929_prob_strike_ladder_implied_distribution_vs_nb2.py` (self-contained; local lightweight compute, DuckDB memory_limit 450MB, threads=1).")
    A("- Metrics JSON: `fbq929_prob_strike_ladder_implied_distribution_vs_nb2.json` (full ledgers: tail shape, proper scores, 81 ROI cells, 53 feature cells).")
    A("- Report: this Markdown file.")
    A("- OOS predictions CSV: **not written** because verdict is NO EDGE (kept only for EDGE or DEPLOYABLE FIX). No intermediate/non-winner prediction dumps created or left behind.")
    A("- No data/recorder/live process modified; no git commit/push; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    A("")
    text = "\n".join(L)
    with open(MD_OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    log(f"wrote {MD_OUT} ({len(text)} chars)")


def run_analysis():
    m = compute_metrics()
    with open(JSON_OUT, "w", encoding="utf-8") as fh:
        json.dump(clean(m), fh, indent=1, default=str)
    log(f"wrote {JSON_OUT}")
    write_report(m)
    pr = m.get("primary_cell") or {}
    print("SUMMARY", json.dumps(clean({
        "verdict": m["verdict"], "gates": m["gates"],
        "model_gate": m["model_gate"],
        "primary": {k: pr.get(k) for k in ["cell", "n", "dates", "games", "mean_ask", "hit_rate", "roi", "ci_game", "ci_date", "placebo_roi_mean", "placebo_p_one_sided", "p_adj_bh", "p_adj_holm"]},
        "alpha_compare": m.get("alpha_compare"),
        "tail_test_top": m["tail_shape_dec_test"].get("top_strike"),
        "n_roi_cells": len(m["roi_cells"]),
        "n_proper": len(m["proper_scores"]),
        "n_feature": len(m["features"]),
    }), indent=1, default=str))
    log("done")


# INSERT_HELPERS


def main():
    run_analysis()


if __name__ == "__main__":
    main()
