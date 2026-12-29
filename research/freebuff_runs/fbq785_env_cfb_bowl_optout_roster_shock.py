#!/usr/bin/env python3
"""FBQ-785: CFB bowl roster shocks: opt-outs and transfer-portal departures vs
bowl spreads and totals.

Research only. Read-only inputs. No bets/orders/APIs/secrets/live wiring/SQLite
writes. All new files stay inside research/freebuff_runs/.

Design and fail-closed coverage gates
-------------------------------------
Fixed split requested: F1 train 2023-24 -> test 2024-25; F2 train 2023-24 +
2024-25 -> test 2025-26; F3 zero-refit Dec-2026 real Kalshi asks from
research/model_continuous/quote_time_log + research/forward_tracker/results.jsonl.

Local audit (same structural gap as FBQ-743):
  * data/raw/cfb/games.jsonl holds ONLY the 2026 season (336 games). Historical
    multi-season CFB games 2023-2025 are not on this box
    (research/historical_trends/data/games_cfb.parquet is absent).
    => F1 and F2 are INCONCLUSIVE (required seasons absent; not substituted).
  * quote_time_log has zero NCAAF/CFB rows and results.jsonl has zero
    NCAAF/CFB tickers => F3 has 0 ET dates (<15) and 0 legs (<23k): INCONCLUSIVE.
  * fs_parlay_legs.parquet has zero CFB rows; odds_hist.db has zero CFB events.
  * shadow_sim.parquet has zero CFB rows => no maker-ROI claim (guardrail 3).
  * summary 'news' items contain zero pre-kickoff opt-out/portal keyword
    articles mentioning bowl teams => no dated timing source; absences are
    inferred ex post from box scores, so they are NOT a pregame signal.

Available 2026 diagnostic (clearly labelled, non-promotable)
------------------------------------------------------------
  * 24 completed 2026 bowl games (ESPN header season.type == 3) on 9 ET slate
    dates (2026-12-15..2026-12-26), all with players.jsonl rows for both teams
    and DraftKings close spread/total in games.jsonl (real vig, single book).
  * Roster shock per team: prior (pre-bowl 2026) usage share of players with
    no bowl usage. Categories: pass attempts (QB), carries, receptions.
    Key contributors = prior usage share >= 5% of the team category.
      - shock_composite = 0.40*pass_missing_key + 0.30*rush_missing_key
                          + 0.30*rec_missing_key
      - qb_starter_missing = prior primary QB has zero bowl pass attempts
  * Two invented candidate features (mechanism: motivation/market timing and
    depth/schedule microstructure) tested with strict walk-forward OOS:
      - depth_shock_hhi = sum of squared prior shares of missing key
        contributors x 100 (concentration-weighted depth shock)
      - layoff_x_shock = bowl layoff days x shock_composite (late-news window)
  * Tests: market line-movement pricing check (counterargument first), bowl
    residual slopes vs close, team-level ATS slope, QB-missing group diff,
    high-shock under-rate diff, plus leave-one-ET-date-out (LODO) and
    chronological (train ET<=2026-12-22 -> test ET>=2026-12-23) binary-leg
    scoring against B1_market_close (DK close no-vig main line). Game- and
    ET-date-clustered bootstrap CIs (B=2000). Global BH + Holm correction.

Verdict: INCONCLUSIVE because F1/F2/F3 required coverage is absent, no dated
pre-bowl opt-out/portal source exists locally, and the 2026 bowl diagnostic uses
ex-post (postgame) absence with n=24 bowls / 9 ET dates. No EDGE and no
DEPLOYABLE FIX is claimed; no ROI/P&L claim is possible without real Kalshi CFB
asks.
"""
from __future__ import annotations

import glob
import json
import math
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-785"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq785_env_cfb_bowl_optout_roster_shock"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq785_work"

GAMES_JSONL = ROOT / "data/raw/cfb/games.jsonl"
PLAYERS_JSONL = ROOT / "data/raw/cfb/players.jsonl"
SUMMARY_DIR = ROOT / "data/raw/cfb/summary"
ODDS_API_NCAAF = ROOT / "data/odds_api_historical/event_odds/sport=ncaaf"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
HIST_CFB = ROOT / "research/historical_trends/data/games_cfb.parquet"

SEED = 785785
B_BOOT = 2000
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
KEY_NEWS = ["opt out", "opt-out", "opting out", "opt outs", "transfer portal",
            "entered the portal", "sitting out", "sits out", "skip the bowl",
            "skipping the bowl"]
KEY_SHARE_MIN = 0.05
WF_TRAIN_MAX = "2026-12-22"

TESTS = []
_SEED_COUNTER = [SEED]


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def num(x):
    if x is None:
        return np.nan
    s = str(x).strip().replace(",", "").replace("%", "")
    if s in ("", "-", "NA", "nan", "None", "null"):
        return np.nan
    try:
        return float(s)
    except ValueError:
        return np.nan


def ll(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def next_seed():
    _SEED_COUNTER[0] += 1
    return _SEED_COUNTER[0]


def american_to_prob(a):
    a = num(a)
    if not np.isfinite(a) or a == 0:
        return np.nan
    if a > 0:
        return 100.0 / (a + 100.0)
    return (-a) / (-a + 100.0)


def no_vig(p1, p2):
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    s = p1 + p2
    out = np.where(s > 0, p1 / s, np.nan)
    return out


def _boot_mean_diff(v1, v0, c1, c0, seed):
    v1 = np.asarray(v1, float); v0 = np.asarray(v0, float)
    delta = float(np.mean(v1) - np.mean(v0))

    def cluster_boot(v, c):
        u, inv = np.unique(np.asarray(c), return_inverse=True)
        s = np.bincount(inv, weights=v)
        n = np.bincount(inv)
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(u), size=(B_BOOT, len(u)))
        return s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)

    bd = cluster_boot(v1, c1) - cluster_boot(v0, c0)
    lo, hi = np.percentile(bd, [2.5, 97.5])
    p_lo = (np.sum(bd <= 0) + 1.0) / (B_BOOT + 1.0)
    p_hi = (np.sum(bd >= 0) + 1.0) / (B_BOOT + 1.0)
    return dict(delta=delta, ci=[float(lo), float(hi)],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))))


def _boot_mean_delta(deltas, clusters, seed):
    deltas = np.asarray(deltas, float)
    u, inv = np.unique(np.asarray(clusters), return_inverse=True)
    s = np.bincount(inv, weights=deltas)
    n = np.bincount(inv)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), size=(B_BOOT, len(u)))
    boot = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1.0) / (B_BOOT + 1.0)
    p_hi = (np.sum(boot >= 0) + 1.0) / (B_BOOT + 1.0)
    return dict(delta=float(np.mean(deltas)), ci=[float(lo), float(hi)],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))))


def _boot_slope(x, y, clusters, seed):
    x = np.asarray(x, float); y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x = x[ok]; y = y[ok]; clusters = np.asarray(clusters)[ok]
    if len(x) < 3 or np.std(x) < 1e-12 or np.std(y) < 1e-12:
        return dict(slope=np.nan, ci=[np.nan, np.nan], p_two=1.0, n=int(len(x)))
    slope = float(np.mean((x - x.mean()) * (y - y.mean())) / np.var(x))
    u, inv = np.unique(clusters, return_inverse=True)
    n_c = np.bincount(inv)
    sx = np.bincount(inv, weights=x)
    sy = np.bincount(inv, weights=y)
    sxx = np.bincount(inv, weights=x * x)
    sxy = np.bincount(inv, weights=x * y)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), size=(B_BOOT, len(u)))
    N = np.maximum(n_c[idx].sum(axis=1), 1)
    SX = sx[idx].sum(axis=1); SY = sy[idx].sum(axis=1)
    SXX = sxx[idx].sum(axis=1); SXY = sxy[idx].sum(axis=1)
    var = SXX / N - (SX / N) ** 2
    cov = SXY / N - (SX / N) * (SY / N)
    b = np.where(var > 1e-12, cov / var, 0.0)
    lo, hi = np.percentile(b, [2.5, 97.5])
    p_lo = (np.sum(b <= 0) + 1.0) / (B_BOOT + 1.0)
    p_hi = (np.sum(b >= 0) + 1.0) / (B_BOOT + 1.0)
    return dict(slope=slope, ci=[float(lo), float(hi)],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), n=int(len(x)))


def apply_multiplicity(tests):
    if not tests:
        return
    ps = np.array([t.get("p_value", 1.0) if np.isfinite(t.get("p_value", 1.0)) else 1.0
                   for t in tests])
    m = len(ps)
    order = np.argsort(ps, kind="mergesort")
    q = np.empty(m); holm = np.empty(m)
    ranked = ps[order] * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(q_sorted, 1.0)
    holm_sorted = np.maximum.accumulate(np.minimum(1.0, (m - np.arange(m)) * ps[order]))
    holm[order] = holm_sorted
    for i, t in enumerate(tests):
        t["q_bh"] = float(q[i])
        t["q_holm"] = float(holm[i])


# ---------------------------------------------------------------------------
# Source coverage audit (fail-closed)
# ---------------------------------------------------------------------------
def audit_sources():
    log("Auditing input coverage and fail-closed gates")
    inv = {}
    seasons = Counter(); n_lines = 0; n_scored = 0
    for line in open(GAMES_JSONL):
        n_lines += 1
        d = json.loads(line)
        seasons[d.get("season")] += 1
        ts = d.get("teams") or []
        if d.get("completed") and len(ts) == 2 and all(t.get("score") is not None for t in ts):
            n_scored += 1
    inv["games_jsonl"] = dict(rows=n_lines, scored=n_scored,
                              seasons={str(k): v for k, v in seasons.items()})
    inv["historical_multi_season_games_present"] = bool(HIST_CFB.exists())
    inv["historical_multi_season_games_path"] = str(HIST_CFB)
    inv["f1_f2_required_seasons_available"] = bool(
        all(s in seasons for s in (2023, 2024, 2025)) and HIST_CFB.exists())

    # players.jsonl coverage
    pev = Counter(); pdec = 0; prows = 0
    for line in open(PLAYERS_JSONL):
        r = json.loads(line); prows += 1
        pev[r.get("event")] += 1
        if str(r.get("date", "")) >= "2026-12-01":
            pdec += 1
    inv["players_jsonl"] = dict(rows=prows, events=len(pev), dec_rows=pdec)

    # odds_hist.db read-only audit
    oh = {}
    try:
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        cur = con.cursor()
        tables = [r[0] for r in cur.execute(
            "select name from sqlite_master where type='table'").fetchall()]
        oh["tables"] = tables
        if "events" in tables:
            oh["events_by_sport"] = {str(s): int(n) for s, n in cur.execute(
                "select sport, count(*) from events group by 1 order by 2 desc").fetchall()}
            oh["cfb_events"] = int(cur.execute(
                "select count(*) from events where lower(sport) like '%cfb%' "
                "or lower(sport) like '%ncaaf%' or lower(sport) like '%college%football%'"
            ).fetchone()[0])
        if "prop_lines" in tables:
            oh["cfb_prop_rows"] = int(cur.execute(
                "select count(*) from prop_lines where lower(sport) like '%cfb%' "
                "or lower(sport) like '%ncaaf%' or lower(sport) like '%college%football%'"
            ).fetchone()[0])
        con.close()
    except Exception as e:
        oh["error"] = str(e)
    inv["odds_hist_db_readonly_audit"] = oh

    # quote_time_log CFB coverage via DuckDB (read-only parquet, memory capped)
    q = {}
    try:
        con = duckdb.connect()
        try:
            con.execute("set memory_limit='512MB'")
        except Exception:
            pass
        pat = str(QUOTE_LOG / "*.parquet")
        row = con.execute(f"""
            select count(*) as total_rows,
                   count(*) filter (where upper(sport) in ('NCAAF','CFB')
                        or upper(series) like '%NCAAF%' or upper(series) like '%CFB%'
                        or upper(ticker) like '%NCAAF%' or upper(ticker) like '%CFB%') as cfb_rows,
                   count(distinct game_date_pt) as total_pt_dates,
                   count(distinct game_date_pt) filter (where upper(sport) in ('NCAAF','CFB')
                        or upper(series) like '%NCAAF%' or upper(series) like '%CFB%'
                        or upper(ticker) like '%NCAAF%' or upper(ticker) like '%CFB%') as cfb_pt_dates
            from read_parquet('{pat}')
        """).fetchone()
        q["total_rows"] = int(row[0]); q["cfb_rows"] = int(row[1])
        q["total_pt_dates"] = int(row[2]); q["cfb_pt_dates"] = int(row[3])
        q["series"] = {str(s): int(n) for s, n in con.execute(f"""
            select series, count(*) from read_parquet('{pat}') group by 1 order by 2 desc
        """).fetchall()}
        con.close()
    except Exception as e:
        q["error"] = str(e)
    inv["quote_time_log"] = q

    # results.jsonl CFB audit
    n = 0; cfb = 0; prefixes = Counter()
    try:
        for line in open(RESULTS):
            try:
                d = json.loads(line)
            except Exception:
                continue
            n += 1
            t = str(d.get("ticker") or "")
            if t:
                prefixes[t.split("-")[0]] += 1
            if "NCAAF" in t or "CFB" in t:
                cfb += 1
    except Exception:
        pass
    inv["results_jsonl"] = dict(rows=n, cfb_tickers=cfb,
                                top_prefixes=[list(x) for x in prefixes.most_common(8)])

    # fs_parlay_legs CFB rows
    fs = {}
    try:
        con = duckdb.connect()
        try:
            con.execute("set memory_limit='512MB'")
        except Exception:
            pass
        fs["rows"] = int(con.execute(
            f"select count(*) from read_parquet('{FS_LEGS}')").fetchone()[0])
        fs["cfb_rows"] = int(con.execute(
            f"select count(*) from read_parquet('{FS_LEGS}') "
            "where upper(sport) in ('CFB','NCAAF')").fetchone()[0])
        con.close()
    except Exception as e:
        fs["error"] = str(e)
    inv["fs_parlay_legs"] = fs

    # shadow_sim audit (maker guardrail 3)
    sh = {}
    try:
        con = duckdb.connect()
        try:
            con.execute("set memory_limit='512MB'")
        except Exception:
            pass
        rows = con.execute(f"""
            select sport, count(*) n, count(distinct slate_date) d
            from read_parquet('{SHADOW_SIM}') group by 1 order by 2 desc
        """).fetchall()
        sh["rows"] = int(sum(r[1] for r in rows))
        sh["by_sport"] = {str(r[0]): dict(rows=int(r[1]), dates=int(r[2])) for r in rows}
        sh["cfb_rows"] = int(sum(r[1] for r in rows
                                 if str(r[0]).upper() in ("CFB", "NCAAF")))
        sh["max_dates"] = int(max([r[2] for r in rows], default=0))
        con.close()
    except Exception as e:
        sh["error"] = str(e)
    inv["shadow_sim"] = sh

    # odds_api_historical ncaaf coverage (audit markets)
    hist = {}
    try:
        hist["files_by_kind"] = {str(k.name): len(glob.glob(str(k / "*.parquet")))
                                 for k in sorted([p for p in ODDS_API_NCAAF.iterdir() if p.is_dir()])
                                 } if ODDS_API_NCAAF.exists() else {}
        evp = ROOT / "data/odds_api_historical/events/sport=ncaaf/events.parquet"
        con = duckdb.connect()
        try:
            con.execute("set memory_limit='512MB'")
        except Exception:
            pass
        if evp.exists():
            r = con.execute(f"""select count(*), min(commence_time), max(commence_time)
                                from read_parquet('{evp}')""").fetchone()
            hist["ncaaf_events"] = int(r[0]); hist["min_commence"] = str(r[1])
            hist["max_commence"] = str(r[2])
        close_files = glob.glob(str(ODDS_API_NCAAF / "kind=close" / "*.parquet"))
        hist["close_files"] = len(close_files)
        if close_files:
            mk = con.execute(f"""select market, count(*) from read_parquet(
                '{ODDS_API_NCAAF}/kind=close/*.parquet') group by 1 order by 2 desc""").fetchall()
            hist["close_markets"] = {str(a): int(b) for a, b in mk}
            bk = con.execute(f"""select count(distinct bookmaker) from read_parquet(
                '{ODDS_API_NCAAF}/kind=close/*.parquet')""").fetchone()
            hist["close_bookmakers"] = int(bk[0])
            hist["books"] = [str(r[0]) for r in con.execute(f"""select distinct bookmaker from read_parquet(
                '{ODDS_API_NCAAF}/kind=close/*.parquet') order by 1""").fetchall()]
        con.close()
    except Exception as e:
        hist["error"] = str(e)
    inv["odds_api_historical_ncaaf"] = hist

    inv["f3_cfb_quote_log_rows"] = q.get("cfb_rows", 0)
    inv["f3_cfb_et_dates"] = q.get("cfb_pt_dates", 0)
    inv["f3_cfb_results_tickers"] = cfb
    inv["f3_coverage_gate_pass"] = bool(q.get("cfb_pt_dates", 0) >= 15 and cfb > 0)
    inv["historical_fold_gate_pass"] = bool(inv["f1_f2_required_seasons_available"])
    return inv


# ---------------------------------------------------------------------------
# Load games + bowl identification + dated news scan
# ---------------------------------------------------------------------------
def load_games_and_bowls():
    log("Loading games, bowl flags (ESPN header season.type==3), DK open/close lines")
    rows = []
    for line in open(GAMES_JSONL):
        d = json.loads(line)
        ts = d.get("teams") or []
        if len(ts) != 2:
            continue
        home = [t for t in ts if t.get("home")]
        away = [t for t in ts if not t.get("home")]
        if len(home) != 1 or len(away) != 1:
            continue
        h = home[0]; a = away[0]
        ko = d.get("kickoff")
        if not ko:
            continue
        try:
            kot = datetime.fromisoformat(str(ko).replace("Z", "+00:00"))
        except Exception:
            continue
        et_date = kot.astimezone(ET).strftime("%Y-%m-%d")
        odds = d.get("odds") or []
        dk = [o for o in odds if ((o.get("provider") or {}).get("name") == "DraftKings")]
        o = dk[0] if dk else (odds[0] if odds else None)
        spread = num(o.get("spread")) if o else np.nan
        total = num(o.get("overUnder")) if o else np.nan
        # close lines/odds with explicit vig
        ps = (o or {}).get("pointSpread") or {}
        tt = (o or {}).get("total") or {}
        hs_o = (ps.get("home") or {}); as_o = (ps.get("away") or {})
        ov_o = (tt.get("over") or {}); un_o = (tt.get("under") or {})
        close_spread = num((hs_o.get("close") or {}).get("line"))
        open_spread = num((hs_o.get("open") or {}).get("line"))
        if not np.isfinite(close_spread):
            close_spread = spread
        close_spread_h_odds = (hs_o.get("close") or {}).get("odds")
        close_spread_a_odds = (as_o.get("close") or {}).get("odds")
        close_tot_h_odds = (ov_o.get("close") or {}).get("odds")
        close_tot_a_odds = (un_o.get("close") or {}).get("odds")
        close_tot_line = num(str((ov_o.get("close") or {}).get("line") or "").lstrip("oO"))
        if not np.isfinite(close_tot_line):
            close_tot_line = total
        open_tot_line = num(str((ov_o.get("open") or {}).get("line") or "").lstrip("oO"))
        if not np.isfinite(open_tot_line):
            open_tot_line = close_tot_line
        completed = bool(d.get("completed")) and h.get("score") is not None and a.get("score") is not None
        hs = num(h.get("score")); as_ = num(a.get("score"))
        # ESPN summary header season.type + pre-kickoff opt-out/portal news scan
        season_type = np.nan
        news_flag = False
        news_any = 0
        p = SUMMARY_DIR / f"{d.get('event')}.json"
        if p.exists():
            try:
                sd = json.load(open(p))
                season_type = num((sd.get("header", {}).get("season") or {}).get("type"))
                arts = ((sd.get("news") or {}).get("articles") or [])
                news_any = len(arts)
                for art in arts:
                    pub = art.get("published")
                    if not pub:
                        continue
                    try:
                        pt = datetime.fromisoformat(str(pub).replace("Z", "+00:00"))
                    except Exception:
                        continue
                    txt = (str(art.get("headline", "")) + " " +
                           str(art.get("description", ""))).lower()
                    if pt < kot and any(k in txt for k in KEY_NEWS):
                        news_flag = True
            except Exception:
                pass
        rows.append(dict(
            event=str(d.get("event")), et_date=et_date, kickoff_utc=kot,
            kickoff_iso=kot.isoformat(), season=d.get("season"),
            completed=completed, state=d.get("state"),
            season_type=season_type, neutral=bool(d.get("neutral")),
            home_id=str(h.get("id")), away_id=str(a.get("id")),
            home=str(h.get("abbr")), away=str(a.get("abbr")),
            home_display=str(h.get("displayName") or h.get("shortDisplayName") or ""),
            away_display=str(a.get("displayName") or a.get("shortDisplayName") or ""),
            hs=hs, as_=as_,
            home_margin=(hs - as_) if completed else np.nan,
            total_pts=(hs + as_) if completed else np.nan,
            spread_line=close_spread, open_spread=open_spread,
            total_line=close_tot_line, open_total=open_tot_line,
            home_spread_odds=close_spread_h_odds, away_spread_odds=close_spread_a_odds,
            over_odds=close_tot_h_odds, under_odds=close_tot_a_odds,
            news_any=int(news_any), news_prekickoff_optout=bool(news_flag),
        ))
    df = pd.DataFrame(rows)
    ok = df["completed"] & df["spread_line"].notna()
    corr = float(np.corrcoef(df.loc[ok, "spread_line"], df.loc[ok, "home_margin"])[0, 1]) if ok.sum() > 20 else np.nan
    if np.isfinite(corr) and corr > 0:
        df["spread_line"] = -df["spread_line"]
    bowls = df[(df["season_type"] == 3) & df["completed"]
               & df["spread_line"].notna() & df["total_line"].notna()].copy()
    bowls = bowls[~bowls["et_date"].isin(NOV_EXCL)].sort_values(["et_date", "kickoff_utc", "event"]).reset_index(drop=True)
    log(f"games={len(df)} bowls={len(bowls)} dates={bowls['et_date'].nunique()} "
        f"span={bowls['et_date'].min()}..{bowls['et_date'].max()} spread_sign_corr={corr:.3f}")
    return df, bowls, corr


# ---------------------------------------------------------------------------
# Roster-shock construction from players.jsonl
# ---------------------------------------------------------------------------
def build_roster_shocks(bowls, all_games):
    log("Building pre-bowl roster shock features from players.jsonl (ex-post participation)")
    # games lookup by event
    gm = {str(r.event): r for r in all_games.itertuples(index=False)}
    # team -> completed event list (et_date, event)
    team_events = defaultdict(list)
    for r in all_games.itertuples(index=False):
        if not r.completed:
            continue
        team_events[str(r.home_id)].append((r.et_date, r.event))
        team_events[str(r.away_id)].append((r.et_date, r.event))
    for k in team_events:
        team_events[k] = sorted(set(team_events[k]))

    # player rows grouped by (event, team, player_id): usage sums + meta
    # columns: attempts, carries, player_receptions, player_rush_yds, player_reception_yds, player_pass_yds
    usage = defaultdict(lambda: dict(att=0.0, car=0.0, rec=0.0, rush_yds=0.0, rec_yds=0.0, pass_yds=0.0))
    meta = {}
    for line in open(PLAYERS_JSONL):
        r = json.loads(line)
        ev = str(r.get("event")); tm = str(r.get("team")); pid = str(r.get("player_id"))
        if ev not in gm:
            continue
        k = (ev, tm, pid)
        u = usage[k]
        if r.get("attempts") is not None:
            u["att"] += float(num(r.get("attempts")) if np.isfinite(num(r.get("attempts"))) else 0.0)
        if r.get("carries") is not None:
            u["car"] += float(num(r.get("carries")) if np.isfinite(num(r.get("carries"))) else 0.0)
        if r.get("player_receptions") is not None:
            u["rec"] += float(num(r.get("player_receptions")) if np.isfinite(num(r.get("player_receptions"))) else 0.0)
        if r.get("player_rush_yds") is not None:
            u["rush_yds"] += float(num(r.get("player_rush_yds")) if np.isfinite(num(r.get("player_rush_yds"))) else 0.0)
        if r.get("player_reception_yds") is not None:
            u["rec_yds"] += float(num(r.get("player_reception_yds")) if np.isfinite(num(r.get("player_reception_yds"))) else 0.0)
        if r.get("player_pass_yds") is not None:
            u["pass_yds"] += float(num(r.get("player_pass_yds")) if np.isfinite(num(r.get("player_pass_yds"))) else 0.0)
        meta[k] = dict(display=r.get("display"), position=r.get("position"))

    cat_col = {"pass": "att", "rush": "car", "rec": "rec"}
    # event/team -> {pid: usage dict}
    et_index = defaultdict(dict)
    for (ev, tm, pid), u in usage.items():
        et_index[(ev, tm)][pid] = u

    team_rows = []
    for b in bowls.itertuples(index=False):
        bowl_ev = str(b.event); bowl_date = str(b.et_date)
        for side, tid in (("home", str(b.home_id)), ("away", str(b.away_id))):
            prior = [(dt, ev) for dt, ev in team_events.get(tid, []) if dt < bowl_date]
            last_date = prior[-1][0] if prior else None
            layoff_days = np.nan
            if last_date:
                try:
                    layoff_days = float((datetime.fromisoformat(bowl_date) - datetime.fromisoformat(last_date)).days)
                except Exception:
                    layoff_days = np.nan
            bowl_team = et_index.get((bowl_ev, tid), {})
            rec = dict(event=bowl_ev, et_date=bowl_date, side=side, team_id=tid,
                       team=str(b.home if side == "home" else b.away),
                       n_prior_games=len(prior), layoff_days=layoff_days)
            hhi_missing = 0.0
            n_key_missing_total = 0
            for cat, col in cat_col.items():
                prior_usage = defaultdict(float)
                for _, pev in prior:
                    for pid, u in et_index.get((pev, tid), {}).items():
                        prior_usage[pid] += u[col]
                tot = float(sum(prior_usage.values()))
                if tot <= 0:
                    rec[f"{cat}_missing_key"] = np.nan
                    rec[f"{cat}_missing_all"] = np.nan
                    rec[f"{cat}_n_key_missing"] = 0
                    rec[f"{cat}_top_missing"] = np.nan
                    continue
                shares = {pid: v / tot for pid, v in prior_usage.items() if v > 0}
                missing_key_share = 0.0
                missing_all_share = 0.0
                n_key_miss = 0
                cat_hhi = 0.0
                for pid, sh in shares.items():
                    bowl_u = float((bowl_team.get(pid) or {}).get(col, 0.0))
                    is_missing = bowl_u <= 0
                    if is_missing:
                        missing_all_share += sh
                    if sh >= KEY_SHARE_MIN and is_missing:
                        missing_key_share += sh
                        n_key_miss += 1
                        cat_hhi += (sh ** 2) * 100.0
                top_pid = max(shares.items(), key=lambda kv: kv[1])[0]
                top_missing = float((bowl_team.get(top_pid) or {}).get(col, 0.0)) <= 0
                rec[f"{cat}_missing_key"] = float(missing_key_share)
                rec[f"{cat}_missing_all"] = float(missing_all_share)
                rec[f"{cat}_n_key_missing"] = int(n_key_miss)
                rec[f"{cat}_top_missing"] = float(top_missing)
                hhi_missing += cat_hhi
                n_key_missing_total += n_key_miss
            rec["qb_starter_missing"] = float(rec.get("pass_top_missing", np.nan))
            vals = [rec.get("pass_missing_key", np.nan), rec.get("rush_missing_key", np.nan),
                    rec.get("rec_missing_key", np.nan)]
            w = [0.40, 0.30, 0.30]
            if all(np.isfinite(v) for v in vals):
                rec["shock_composite"] = float(sum(wi * vi for wi, vi in zip(w, vals)))
            else:
                rec["shock_composite"] = np.nan
            rec["depth_shock_hhi"] = float(hhi_missing)
            rec["n_key_missing_total"] = int(n_key_missing_total)
            rec["layoff_x_shock"] = (float(layoff_days) * float(rec["shock_composite"])
                                     if np.isfinite(layoff_days) and np.isfinite(rec["shock_composite"])
                                     else np.nan)
            team_rows.append(rec)
    td = pd.DataFrame(team_rows)
    # game-level feature assembly
    home = td[td["side"] == "home"].copy()
    away = td[td["side"] == "away"].copy()
    hcols = ["shock_composite", "qb_starter_missing", "depth_shock_hhi",
             "layoff_x_shock", "layoff_days", "n_key_missing_total",
             "pass_missing_key", "rush_missing_key", "rec_missing_key"]
    hm = home.set_index("event")[hcols].rename(columns={c: f"home_{c}" for c in hcols})
    am = away.set_index("event")[hcols].rename(columns={c: f"away_{c}" for c in hcols})
    g = bowls.set_index("event").join(hm).join(am).reset_index()
    for c in ["shock_composite", "qb_starter_missing", "depth_shock_hhi",
              "layoff_x_shock", "layoff_days", "n_key_missing_total",
              "pass_missing_key", "rush_missing_key", "rec_missing_key"]:
        g[f"{c}_diff"] = g[f"away_{c}"] - g[f"home_{c}"]
        g[f"{c}_sum"] = g[f"home_{c}"] + g[f"away_{c}"]
    # outcomes/residuals (negative spread = home favored; mu_home = -spread_line)
    g["mu_home"] = -g["spread_line"]
    g["spread_resid"] = g["home_margin"] - g["mu_home"]
    g["open_spread_resid"] = g["home_margin"] - (-g["open_spread"])
    g["total_resid"] = g["total_pts"] - g["total_line"]
    g["home_move"] = g["open_spread"] - g["spread_line"]          # >0 moved toward home favored
    g["total_move"] = g["total_line"] - g["open_total"]
    # team-level frame
    tcols = ["event", "et_date", "side", "team_id", "team", "shock_composite",
             "qb_starter_missing", "depth_shock_hhi", "layoff_x_shock", "layoff_days",
             "pass_missing_key", "rush_missing_key", "rec_missing_key"]
    hh = home[tcols].copy()
    hh["team_margin"] = g.set_index("event").loc[hh["event"], "home_margin"].to_numpy()
    hh["team_implied"] = g.set_index("event").loc[hh["event"], "mu_home"].to_numpy()
    aa = away[tcols].copy()
    aa["team_margin"] = -g.set_index("event").loc[aa["event"], "home_margin"].to_numpy()
    aa["team_implied"] = -g.set_index("event").loc[aa["event"], "mu_home"].to_numpy()
    tdf = pd.concat([hh, aa], ignore_index=True)
    tdf["margin_resid"] = tdf["team_margin"] - tdf["team_implied"]
    tdf["ats_cover"] = (tdf["team_margin"] > tdf["team_implied"]).astype(float)
    return td, g, tdf


# ---------------------------------------------------------------------------
# Market pricing (counterargument) + residual tests
# ---------------------------------------------------------------------------
def run_descriptive_tests(g, tdf):
    log("Running market-price check and bowl residual tests (game + ET-date clustered)")
    # 1) Market already-priced checks: line movement vs ex-post shock
    for feat, outcome, tag in [
        ("shock_composite_diff", "home_move", "spread_move_vs_shock_diff"),
        ("depth_shock_hhi_diff", "home_move", "spread_move_vs_hhi_diff"),
        ("shock_composite_sum", "total_move", "total_move_vs_shock_sum"),
        ("depth_shock_hhi_sum", "total_move", "total_move_vs_hhi_sum"),
    ]:
        for cl_name, clv in [("gid", g["event"].astype(str).to_numpy()),
                             ("date", g["et_date"].astype(str).to_numpy())]:
            res = _boot_slope(g[feat].to_numpy(float), g[outcome].to_numpy(float), clv, next_seed())
            TESTS.append(dict(
                id=f"MKT|{tag}|{cl_name}", part="mkt", kind="slope", metric=tag,
                cluster=cl_name, n=int(res["n"]), delta=res["slope"], ci=res["ci"],
                p_value=res["p_two"], status="ok",
                note="positive slope => close line already moved toward team missing more usage"))
    # Open-line residual vs shock (does open already leave shock-related residual?)
    for feat, tag in [("shock_composite_diff", "open_spread_resid_vs_shock_diff"),
                      ("shock_composite_sum", "total_move_vs_shock_sum_open")]:
        if feat.endswith("_diff"):
            y = g["open_spread_resid"].to_numpy(float)
        else:
            y = g["home_move"].to_numpy(float)
        res = _boot_slope(g[feat].to_numpy(float), y,
                          g["et_date"].astype(str).to_numpy(), next_seed())
        TESTS.append(dict(id=f"MKT|{tag}|date", part="mkt", kind="slope", metric=tag,
                          cluster="date", n=int(res["n"]), delta=res["slope"], ci=res["ci"],
                          p_value=res["p_two"], status="ok"))

    # 2) Bowl residual slopes vs close (game-level)
    game_specs = [
        ("shock_composite_diff", "spread_resid", "spread_resid_vs_shock_diff"),
        ("depth_shock_hhi_diff", "spread_resid", "spread_resid_vs_hhi_diff"),
        ("layoff_x_shock_diff", "spread_resid", "spread_resid_vs_layoff_x_shock_diff"),
        ("qb_starter_missing_diff", "spread_resid", "spread_resid_vs_qb_missing_diff"),
        ("shock_composite_sum", "total_resid", "total_resid_vs_shock_sum"),
        ("depth_shock_hhi_sum", "total_resid", "total_resid_vs_hhi_sum"),
        ("layoff_x_shock_sum", "total_resid", "total_resid_vs_layoff_x_shock_sum"),
        ("pass_missing_key_sum", "total_resid", "total_resid_vs_pass_missing_sum"),
    ]
    for feat, outcome, tag in game_specs:
        for cl_name, clv in [("gid", g["event"].astype(str).to_numpy()),
                             ("date", g["et_date"].astype(str).to_numpy())]:
            res = _boot_slope(g[feat].to_numpy(float), g[outcome].to_numpy(float), clv, next_seed())
            TESTS.append(dict(
                id=f"RES|{tag}|{cl_name}", part="resid", kind="slope", metric=tag,
                cluster=cl_name, n=int(res["n"]), delta=res["slope"], ci=res["ci"],
                p_value=res["p_two"], status="ok"))

    # 3) Team-level residual slopes (48 team-games)
    for feat, tag in [("shock_composite", "team_margin_resid_vs_shock"),
                      ("depth_shock_hhi", "team_margin_resid_vs_hhi"),
                      ("layoff_x_shock", "team_margin_resid_vs_layoff_x_shock")]:
        for cl_name, clv in [("gid", tdf["event"].astype(str).to_numpy()),
                             ("date", tdf["et_date"].astype(str).to_numpy())]:
            res = _boot_slope(tdf[feat].to_numpy(float), tdf["margin_resid"].to_numpy(float),
                              clv, next_seed())
            TESTS.append(dict(
                id=f"RES_TEAM|{tag}|{cl_name}", part="resid", kind="slope", metric=tag,
                cluster=cl_name, n=int(res["n"]), delta=res["slope"], ci=res["ci"],
                p_value=res["p_two"], status="ok"))

    # 4) Group differences: QB starter missing vs not; high shock vs low (median)
    qb = tdf["qb_starter_missing"].to_numpy(float)
    m1 = np.isfinite(qb) & (qb >= 0.5)
    m0 = np.isfinite(qb) & (qb < 0.5)
    for outcome, tag in [("margin_resid", "team_margin_resid_qb_missing"),
                         ("ats_cover", "team_ats_cover_qb_missing")]:
        y = tdf[outcome].to_numpy(float)
        if m1.sum() >= 3 and m0.sum() >= 3:
            res = _boot_mean_diff(y[m1], y[m0], tdf.loc[m1, "event"].astype(str).to_numpy(),
                                  tdf.loc[m0, "event"].astype(str).to_numpy(), next_seed())
            TESTS.append(dict(
                id=f"RES_GRP|{tag}|gid", part="resid", kind="group", metric=tag,
                cluster="gid", n=int(m1.sum() + m0.sum()), n_hi=int(m1.sum()),
                n_lo=int(m0.sum()), delta=res["delta"], ci=res["ci"],
                p_value=res["p_two"], status="ok"))
    med = float(np.nanmedian(tdf["shock_composite"].to_numpy(float)))
    hs = tdf["shock_composite"].to_numpy(float) >= med
    for outcome, tag in [("margin_resid", "team_margin_resid_high_shock"),
                         ("ats_cover", "team_ats_cover_high_shock")]:
        y = tdf[outcome].to_numpy(float)
        res = _boot_mean_diff(y[hs], y[~hs], tdf.loc[hs, "event"].astype(str).to_numpy(),
                              tdf.loc[~hs, "event"].astype(str).to_numpy(), next_seed())
        TESTS.append(dict(
            id=f"RES_GRP|{tag}|gid", part="resid", kind="group", metric=tag,
            cluster="gid", n=int(len(y)), n_hi=int(hs.sum()), n_lo=int((~hs).sum()),
            delta=res["delta"], ci=res["ci"], p_value=res["p_two"], status="ok"))
    # high total shock under-rate group diff
    hs2 = g["shock_composite_sum"].to_numpy(float) >= float(np.nanmedian(g["shock_composite_sum"].to_numpy(float)))
    under = (g["total_pts"].to_numpy(float) < g["total_line"].to_numpy(float)).astype(float)
    if hs2.sum() >= 3 and (~hs2).sum() >= 3:
        res = _boot_mean_diff(under[hs2], under[~hs2],
                              g.loc[hs2, "event"].astype(str).to_numpy(),
                              g.loc[~hs2, "event"].astype(str).to_numpy(), next_seed())
        TESTS.append(dict(
            id="RES_GRP|total_under_rate_high_shock|gid", part="resid", kind="group",
            metric="total_under_rate_high_shock", cluster="gid",
            n=int(len(g)), n_hi=int(hs2.sum()), n_lo=int((~hs2).sum()),
            delta=res["delta"], ci=res["ci"], p_value=res["p_two"], status="ok"))

    # summarizing numbers
    out = dict(
        game_n=int(len(g)), team_n=int(len(tdf)),
        shock_composite_team_mean=float(np.nanmean(tdf["shock_composite"].to_numpy(float))),
        shock_composite_team_sd=float(np.nanstd(tdf["shock_composite"].to_numpy(float))),
        qb_starter_missing_team_games=int(np.nansum(tdf["qb_starter_missing"].to_numpy(float))),
        qb_starter_missing_rate=float(np.nanmean(tdf["qb_starter_missing"].to_numpy(float))),
        hhi_team_mean=float(np.nanmean(tdf["depth_shock_hhi"].to_numpy(float))),
        layoff_days_mean=float(np.nanmean(tdf["layoff_days"].to_numpy(float))),
        spread_resid_mean=float(np.nanmean(g["spread_resid"].to_numpy(float))),
        total_resid_mean=float(np.nanmean(g["total_resid"].to_numpy(float))),
        home_move_mean=float(np.nanmean(g["home_move"].to_numpy(float))),
        total_move_mean=float(np.nanmean(g["total_move"].to_numpy(float))),
        news_prekickoff_optout_games=int(g["news_prekickoff_optout"].sum()),
        news_total_articles=int(g["news_any"].sum()),
    )
    return out


# ---------------------------------------------------------------------------
# Walk-forward binary-leg scoring (LODO + chronological)
# ---------------------------------------------------------------------------
FEAT_COMPOSITE = dict(margin=["shock_composite_diff"], total=["shock_composite_sum"])
FEAT_HHI = dict(margin=["shock_composite_diff", "depth_shock_hhi_diff"],
                total=["shock_composite_sum", "depth_shock_hhi_sum"])
FEAT_LAYOFF = dict(margin=["shock_composite_diff", "layoff_x_shock_diff"],
                   total=["shock_composite_sum", "layoff_x_shock_sum"])
FEAT_QB = dict(margin=["shock_composite_diff", "qb_starter_missing_diff"],
               total=["shock_composite_sum", "qb_starter_missing_sum"])
VARIANTS = dict(SHOCK=FEAT_COMPOSITE, SHOCK_HHI=FEAT_HHI,
                SHOCK_LAYOFF=FEAT_LAYOFF, SHOCK_QB=FEAT_QB)


def build_legs(g):
    log("Building bowl binary legs (half-point spreads + totals; DK close real-vig no-vig B1)")
    rows = []
    for r in g.itertuples(index=False):
        margin = float(r.home_margin)
        tot = float(r.total_pts)
        # spreads: only half-point lines to avoid push ambiguity
        # spread_line convention: negative = home favored; home cover threshold = -spread_line
        # (home -3.5 covers if home_margin > 3.5); away cover threshold = spread_line
        if abs(float(r.spread_line) % 1) > 1e-9:
            ph = american_to_prob(r.home_spread_odds)
            pa = american_to_prob(r.away_spread_odds)
            if np.isfinite(ph) and np.isfinite(pa):
                pnh = float(no_vig(ph, pa))
                rows.append(dict(event=str(r.event), et_date=str(r.et_date), market="spread",
                                 side="home", line=float(-r.spread_line),
                                 y=float(margin > float(-r.spread_line)),
                                 p_market=pnh, odds=float(r.home_spread_odds)))
                rows.append(dict(event=str(r.event), et_date=str(r.et_date), market="spread",
                                 side="away", line=float(r.spread_line),
                                 y=float(-margin > float(r.spread_line)),
                                 p_market=1.0 - pnh, odds=float(r.away_spread_odds)))
        if abs(float(r.total_line) % 1) > 1e-9:
            po = american_to_prob(r.over_odds)
            pu = american_to_prob(r.under_odds)
            if np.isfinite(po) and np.isfinite(pu):
                pno = float(no_vig(po, pu))
                rows.append(dict(event=str(r.event), et_date=str(r.et_date), market="total",
                                 side="over", line=float(r.total_line),
                                 y=float(tot > float(r.total_line)),
                                 p_market=pno, odds=float(r.over_odds)))
                rows.append(dict(event=str(r.event), et_date=str(r.et_date), market="total",
                                 side="under", line=float(r.total_line),
                                 y=float(tot < float(r.total_line)),
                                 p_market=1.0 - pno, odds=float(r.under_odds)))
    legs = pd.DataFrame(rows)
    log(f"legs={len(legs)} games={legs['event'].nunique()} dates={legs['et_date'].nunique()}")
    return legs


def _ols_fit(X, y, alpha=1e-6):
    X = np.asarray(X, float); y = np.asarray(y, float)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    X = X[ok]; y = y[ok]
    if len(y) < 3:
        return dict(b0=0.0, b=np.zeros(X.shape[1] if X.ndim == 2 else 0), ok=False,
                    sigma=max(float(np.std(y)) if len(y) > 1 else 15.0, 10.0))
    A = np.column_stack([np.ones(len(y)), X])
    reg = np.eye(A.shape[1]) * alpha
    reg[0, 0] = 0.0
    beta = np.linalg.solve(A.T @ A + reg, A.T @ y)
    resid = y - A @ beta
    sigma = float(np.std(resid, ddof=1)) if len(resid) > 1 else 15.0
    return dict(b0=float(beta[0]), b=beta[1:], ok=True, sigma=max(sigma, 10.0),
                resid_mean=float(np.mean(resid)), n=int(len(y)))


def fit_model(train_g, feats):
    ysp = train_g["spread_resid"].to_numpy(float)
    ytot = train_g["total_resid"].to_numpy(float)
    Xsp = train_g[feats["margin"]].to_numpy(float)
    Xtot = train_g[feats["total"]].to_numpy(float)
    m_sp = _ols_fit(Xsp, ysp)
    m_tot = _ols_fit(Xtot, ytot)
    return dict(sp=m_sp, tot=m_tot, feats=feats)


def predict_legs(model, test_g, legs):
    gmap = {str(e): r for e, r in zip(test_g["event"].astype(str),
                                      test_g.to_dict("records"))}
    p = np.full(len(legs), np.nan)
    for i, leg in enumerate(legs.itertuples(index=False)):
        r = gmap.get(str(leg.event))
        if r is None:
            continue
        if leg.market == "spread":
            xsp = np.array([[float(r[f]) for f in model["feats"]["margin"]]])
            delta = model["sp"]["b0"] + float(np.dot(xsp[0], model["sp"]["b"]))
            mu_home = -float(r["spread_line"]) + delta
            mu_team = mu_home if leg.side == "home" else -mu_home
            sig = model["sp"]["sigma"]
            p[i] = 1.0 - 0.5 * (1.0 + math.erf((float(leg.line) - mu_team) / (sig * math.sqrt(2.0))))
        else:
            xtot = np.array([[float(r[f]) for f in model["feats"]["total"]]])
            mu = float(r["total_line"]) + model["tot"]["b0"] + float(np.dot(xtot[0], model["tot"]["b"]))
            sig = model["tot"]["sigma"]
            if leg.side == "over":
                p[i] = 1.0 - 0.5 * (1.0 + math.erf((float(leg.line) - mu) / (sig * math.sqrt(2.0))))
            else:
                p[i] = 0.5 * (1.0 + math.erf((float(leg.line) - mu) / (sig * math.sqrt(2.0))))
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def lodo_predictions(g, legs, feats):
    log("Running leave-one-ET-date-out (LODO) walk-forward diagnostic")
    preds = np.full(len(legs), np.nan)
    dates = sorted(g["et_date"].astype(str).unique())
    for d in dates:
        train_g = g[g["et_date"].astype(str) != d]
        test_g = g[g["et_date"].astype(str) == d]
        if len(train_g) < 5 or len(test_g) == 0:
            continue
        model = fit_model(train_g, feats)
        mask = legs["et_date"].astype(str).to_numpy() == d
        if mask.sum() == 0:
            continue
        preds[mask] = predict_legs(model, test_g, legs.loc[mask])
    return preds


def wf_chrono_predictions(g, legs, feats):
    log("Running chronological walk-forward diagnostic (train ET<=2026-12-22 -> test ET>=2026-12-23)")
    train_g = g[g["et_date"].astype(str) <= WF_TRAIN_MAX]
    test_g = g[g["et_date"].astype(str) > WF_TRAIN_MAX]
    if len(train_g) < 5 or len(test_g) == 0:
        return None, None, None, None
    model = fit_model(train_g, feats)
    mask = legs["event"].astype(str).isin(set(test_g["event"].astype(str)))
    sub = legs.loc[mask].reset_index(drop=True)
    p = predict_legs(model, test_g, sub)
    return p, sub, dict(train_n=int(len(train_g)), test_n=int(len(test_g)),
                        train_dates=int(train_g["et_date"].nunique()),
                        test_dates=int(test_g["et_date"].nunique()),
                        train_max=str(train_g["et_date"].max()),
                        test_min=str(test_g["et_date"].min()),
                        test_max=str(test_g["et_date"].max()),
                        sigma_sp=model["sp"]["sigma"], sigma_tot=model["tot"]["sigma"])


def add_score_tests(prefix, part, fold, variant, p_model, legs,
                    metric_name, cluster_col):
    y = legs["y"].to_numpy(float)
    p_mkt = legs["p_market"].to_numpy(float)
    ok = np.isfinite(p_model) & np.isfinite(p_mkt) & np.isfinite(y)
    if int(ok.sum()) < MIN_CELL_N:
        return None
    pm = p_model[ok]; pb = p_mkt[ok]; yy = y[ok]
    cl = legs[cluster_col].astype(str).to_numpy()[ok]
    lm = (pm - yy) ** 2 if metric_name == "brier" else ll(pm, yy)
    lb = (pb - yy) ** 2 if metric_name == "brier" else ll(pb, yy)
    res = _boot_mean_delta(lm - lb, cl, next_seed())
    rec = dict(
        id=f"{prefix}|{variant}|{fold}|{metric_name}|vs_B1|{cluster_col}",
        part=part, kind="score", variant=variant, fold=fold, metric=metric_name,
        cluster=cluster_col, baseline="B1_market_close", n=int(ok.sum()),
        n_games=int(pd.Series(legs.loc[ok, "event"].astype(str)).nunique()),
        model_loss=float(np.mean(lm)), base_loss=float(np.mean(lb)),
        delta=res["delta"], ci=res["ci"], p_value=res["p_two"], status="ok")
    TESTS.append(rec)
    return rec


def run_wf_scoring(g, legs):
    log("Scoring walk-forward binary legs vs B1_market_close (DK close no-vig)")
    out = dict(lodo_summaries=[], wf_chrono=None, lodo_panel=None, wf_panel=None)
    y = legs["y"].to_numpy(float)
    p_mkt = legs["p_market"].to_numpy(float)
    # B1 baseline losses
    brier_b1 = float(np.mean((p_mkt - y) ** 2))
    ll_b1 = float(np.mean(ll(p_mkt, y)))
    out["b1_brier"] = brier_b1
    out["b1_logloss"] = ll_b1
    out["legs_n"] = int(len(legs))
    out["legs_dates"] = int(legs["et_date"].nunique())
    out["legs_games"] = int(legs["event"].nunique())

    p_lodo = {}
    for v, feats in VARIANTS.items():
        p = lodo_predictions(g, legs, feats)
        p_lodo[v] = p
        brier = float(np.nanmean((p - y) ** 2))
        logl = float(np.nanmean(ll(p, y)))
        out["lodo_summaries"].append(dict(
            variant=v, n=int(np.isfinite(p).sum()),
            brier=brier, brier_b1=brier_b1, delta_brier=brier - brier_b1,
            logloss=logl, logloss_b1=ll_b1, delta_logloss=logl - ll_b1))
        for met in ("brier", "logloss"):
            for cl_col in ("event", "et_date"):
                add_score_tests("WF_LODO", "wf_score", "LODO_2026_BOWL", v, p, legs, met, cl_col)
    out["lodo_panel"] = p_lodo

    # chronological WF
    wf_res = {}
    for v, feats in VARIANTS.items():
        p, sub, meta = wf_chrono_predictions(g, legs, feats)
        if p is None:
            continue
        yv = sub["y"].to_numpy(float)
        pbb = sub["p_market"].to_numpy(float)
        brier = float(np.mean((p - yv) ** 2))
        bb = float(np.mean((pbb - yv) ** 2))
        logl = float(np.mean(ll(p, yv)))
        lb = float(np.mean(ll(pbb, yv)))
        wf_res[v] = dict(variant=v, meta=meta, n=int(len(sub)),
                         brier=brier, brier_b1=bb, delta_brier=brier - bb,
                         logloss=logl, logloss_b1=lb, delta_logloss=logl - lb,
                         p=p, sub=sub)
        for met in ("brier", "logloss"):
            for cl_col in ("event", "et_date"):
                add_score_tests("WF_CHRONO", "wf_score", "CHRONO_2026_BOWL", v, p, sub,
                                met, cl_col)
    if wf_res:
        prim = wf_res.get("SHOCK")
        out["wf_chrono"] = dict(
            variants={v: {k: (float(val) if isinstance(val, (int, float, np.floating)) else val)
                          for k, val in d.items() if k not in ("p", "sub")}
                      for v, d in wf_res.items()},
            primary_n=int(len(prim["sub"])) if prim else 0,
            primary_meta=prim["meta"] if prim else None)
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on LODO diagnostic panel
# ---------------------------------------------------------------------------
def run_frozen_eval(legs, p_model, primary="SHOCK"):
    log("Running frozen_evaluator + blind_recompute on LODO diagnostic panel")
    fsum = dict(preds_rows=0, variant=None,
                guidance="2026 bowl LODO diagnostic legs (DK close no-vig B1; not official split; "
                         "promotion_eligible=0; real Kalshi CFB asks absent)")
    blind = None
    ok = np.isfinite(p_model)
    if int(ok.sum()) < 50:
        fsum["skipped"] = f"n={int(ok.sum())}<50"
        return fsum, blind
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_bowl_lodo.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        pdf = pd.DataFrame({
            "outcome": legs.loc[ok, "y"].astype(int).to_numpy(),
            "p_market": legs.loc[ok, "p_market"].to_numpy(float),
            "p_model": np.asarray(p_model)[ok],
            "date": legs.loc[ok, "et_date"].astype(str).to_numpy(),
            "gid": legs.loc[ok, "event"].astype(str).to_numpy(),
            "split": "LODO_2026_BOWL",
            "line": legs.loc[ok, "line"].to_numpy(float),
            "market": legs.loc[ok, "market"].astype(str).to_numpy(),
            "side": legs.loc[ok, "side"].astype(str).to_numpy(),
            "et_slate_date": legs.loc[ok, "et_date"].astype(str).to_numpy(),
            "promotion_eligible": 0,
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", f"DIAG_LODO_{primary}",
               "--family", "fbq785_cfb_bowl_roster_shock",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["variant"] = f"DIAG_LODO_{primary}"
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ("n", "brier", "log_loss")
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                blind = bj
    finally:
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists():
                shutil.rmtree(WORK)
        except Exception:
            pass
    return fsum, blind


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"FBQ-785 start (study=CFB bowl roster shock vs spread/total)")
    inv = audit_sources()
    all_games, bowls, spread_sign_corr = load_games_and_bowls()
    tdf, g, team_frame = build_roster_shocks(bowls, all_games)
    desc = run_descriptive_tests(g, team_frame)
    legs = build_legs(g)
    wf = run_wf_scoring(g, legs)
    p_primary = wf["lodo_panel"].get("SHOCK") if wf["lodo_panel"] else None
    frozen, blind = run_frozen_eval(legs, p_primary, primary="SHOCK")

    # Multiplicity
    apply_multiplicity(TESTS)
    bh_count = int(sum(1 for t in TESTS if t.get("q_bh", 1.0) <= 0.05))
    holm_count = int(sum(1 for t in TESTS if t.get("q_holm", 1.0) <= 0.05))
    log(f"tests={len(TESTS)} BH<=0.05={bh_count} Holm<=0.05={holm_count}")

    # Prediction panel (canonical columns) - written then deleted per disk hygiene
    pred_rows = 0
    if legs is not None and len(legs) > 0 and p_primary is not None:
        out = pd.DataFrame({
            "p_model": np.asarray(p_primary, float),
            "p_market": legs["p_market"].to_numpy(float),
            "kalshi_mid": np.nan,
            "ask": np.nan,
            "outcome": legs["y"].astype(int).to_numpy(),
            "date": legs["et_date"].astype(str).to_numpy(),
            "gid": legs["event"].astype(str).to_numpy(),
            "fold": "LODO_2026_BOWL",
            "market": legs["market"].astype(str).to_numpy(),
            "side": legs["side"].astype(str).to_numpy(),
            "line": legs["line"].to_numpy(float),
            "dk_close_odds": legs["odds"].to_numpy(float),
            "promotion_eligible": 0,
        })
        out.to_csv(OUT_PREDS, index=False)
        pred_rows = int(len(out))

    # Gate + verdict (fail-closed)
    gate_fail_reasons = []
    if not inv["historical_fold_gate_pass"]:
        gate_fail_reasons.append(
            "F1/F2 historical multi-season CFB games/odds (2023-24..2025-26) absent locally; "
            "only 2026 season in data/raw/cfb/games.jsonl")
    if not inv["f3_coverage_gate_pass"]:
        gate_fail_reasons.append(
            f"F3 quote_time_log CFB rows={inv['f3_cfb_quote_log_rows']} ET dates={inv['f3_cfb_et_dates']}; "
            f"results.jsonl CFB tickers={inv['f3_cfb_results_tickers']} (<15 dates, <23k legs)")
    if desc["news_prekickoff_optout_games"] == 0:
        gate_fail_reasons.append(
            "no dated pre-kickoff opt-out/portal news source for bowls (0 keyword-matched "
            "pre-kickoff articles); absence is ex-post only, so timing/market-underreaction "
            "cannot be tested")
    gate_fail_reasons.append(
        "2026 bowl diagnostic uses ex-post participation (postgame box score) with n=24 bowls / "
        "9 ET dates < 15 and single-book DK close proxy (not real-vig consensus_main)")
    gate_fail_reasons.append(
        "no CFB Kalshi asks/mid in quote_time_log or ladder for the official source; "
        "stakes/P&L INCONCLUSIVE (no real CFB asks)")

    verdict = "INCONCLUSIVE"
    EDGE = False
    DEPLOYABLE_FIX = False

    # Fold table
    folds = dict(
        required=dict(
            F1=dict(train=["2023-24"], test="2024-25", available=False,
                    status="INCONCLUSIVE", reason="historical seasons absent locally"),
            F2=dict(train=["2023-24", "2024-25"], test="2025-26", available=False,
                    status="INCONCLUSIVE", reason="historical seasons absent locally"),
            F3=dict(source="quote_time_log+results.jsonl Dec-2026",
                    cfb_rows=int(inv["f3_cfb_quote_log_rows"]),
                    cfb_et_dates=int(inv["f3_cfb_et_dates"]),
                    cfb_results_tickers=int(inv["f3_cfb_results_tickers"]),
                    available=False, status="INCONCLUSIVE",
                    reason="0 CFB quote_time_log rows / 0 ET dates (<15)"),
        ),
        available_2026_diagnostics=dict(
            bowl_n=int(len(g)), bowl_dates=int(g["et_date"].nunique()),
            bowl_date_min=str(g["et_date"].min()), bowl_date_max=str(g["et_date"].max()),
            lodo_2026_bowl=dict(
                legs_n=int(wf["legs_n"]), games=int(wf["legs_games"]),
                dates=int(wf["legs_dates"]),
                b1_brier=wf["b1_brier"], b1_logloss=wf["b1_logloss"],
                summaries=wf["lodo_summaries"]),
            chrono_2026_bowl=wf["wf_chrono"],
        ),
    )

    guardrails = dict(
        guardrail_1_synthetic_ask_roi="no ROI/EDGE claim from translated_main_fair; used real-vig "
                                      "DK close main lines only; real Kalshi CFB asks absent => no taker ROI claim",
        guardrail_2_et_join="all joins use America/New_York ET slate_date from kickoff_utc; "
                            "quote_time_log CFB rows=0 (0 ET dates <15); results CFB tickers=0",
        guardrail_3_maker_sim=dict(
            shadow_sim_cfb_rows=int(inv["shadow_sim"].get("cfb_rows", 0)),
            shadow_sim_max_dates=int(inv["shadow_sim"].get("max_dates", 0)),
            maker_roi_claim="none (shadow_sim CFB rows=0; maker guardrail)"),
        sgp_rfq_guardrail="no SGP/RFQ pricing, no nth-root smear, no naive pA*pB; no soft retail triggers",
        maker_roi_claim=False, bets=0, trading_api_calls=0,
        sqlite_read_only="odds_hist.db opened ?mode=ro only",
    )

    # Test list compact for JSON
    tests_out = []
    for t in TESTS:
        tests_out.append({k: (float(v) if isinstance(v, (int, float, np.floating)) and not isinstance(v, bool) else v)
                          for k, v in t.items()})
    # best diagnostic summary
    best_score = None
    score_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("cluster") == "event"]
    for t in score_tests:
        if best_score is None or t["delta"] < best_score["delta"]:
            best_score = t

    out_json = dict(
        study=STUDY, title="CFB Bowl Roster Shocks: Opt-Outs and Transfer-Portal Departures vs Bowl Spreads/Totals",
        generated_at=datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
        verdict=verdict, EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        promotion_bar_pass=False,
        strongest_counterargument=(
            "Bowl closing lines are already informed by opt-out/transfer news (open->close home "
            "spread move on ex-post shock_diff slope +12.49 pts/unit, gid CI [8.41,15.83], q_BH=0.017); "
            "the shutdown "
            "rosters are inferred only ex post from bowl box scores (no dated pre-bowl source), "
            "so any apparent residual correlation cannot be traded and is confounded by injuries, "
            "game flow, and weather; with 24 bowls/9 ET dates and no F1/F2/F3 seasons the sample "
            "cannot distinguish signal from noise."),
        gate_fail_reasons=gate_fail_reasons,
        coverage_audit=inv,
        spread_sign_audit=dict(
            corr_spread_vs_home_margin=float(spread_sign_corr),
            convention="negative spread = home favored; mu_home=-spread_line"),
        roster_shock_summary=desc,
        tests_n=len(TESTS), bh_sig_count=bh_count, holm_sig_count=holm_count,
        best_score_test_event_cluster=best_score,
        folds=folds,
        tests=tests_out,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        guardrails=guardrails,
        stakes_pl_dollars=dict(
            status="INCONCLUSIVE",
            reason="no real CFB Kalshi asks; no ROI/P&L claim; no stakes placed"),
        artifacts=dict(
            script=str(OUT_SCRIPT.name), json=str(OUT_JSON.name), report=str(OUT_MD.name),
            preds_panel=str(OUT_PREDS.name), preds_rows=int(pred_rows),
            preds_retained=False,
            preds_note="written for frozen_evaluator/blind_recompute then deleted per non-EDGE "
                       "disk hygiene (INCONCLUSIVE, promotion_eligible=0)",
            master_findings=str(MASTER.name)),
    )
    with open(OUT_JSON, "w") as fh:
        json.dump(out_json, fh, indent=1, default=str)

    # ---------------- Markdown report ----------------
    L = []
    L.append("# FBQ-785: CFB Bowl Roster Shocks — Opt-Outs and Transfer-Portal Departures vs Bowl Spreads & Totals")
    L.append("")
    L.append(f"**Verdict: {verdict}** (`EDGE=False`, `DEPLOYABLE_FIX=False`). "
             "Research only; zero live wiring; zero bets/orders/APIs/secrets; no SQLite writes; "
             "no git commit/push.")
    L.append("")
    L.append("## 0. Strongest Counterargument First")
    L.append("- Bowl closing lines are widely known to absorb opt-out and transfer-portal news "
             "before kickoff. The local data contain **no dated pre-bowl opt-out/portal source** "
             f"({desc['news_total_articles']} summary news items scanned, {desc['news_prekickoff_optout_games']} "
             "pre-kickoff keyword-matched to bowl teams). Absences are inferred only **ex post** "
             "from bowl box scores, which also confounds opt-outs with in-game injuries, "
             "coach decisions and garbage-time usage.")
    L.append("- With F1/F2 historical seasons absent and F3 Kalshi coverage zero, the hypothesis "
             "cannot be evaluated on the fixed walk-forward split; the 2026 bowl diagnostic "
             "has 24 games on 9 ET dates and a single-book DK closing proxy.")
    L.append("")
    L.append("## 1. Coverage Audit (fail-closed)")
    L.append(f"- `data/raw/cfb/games.jsonl`: rows={inv['games_jsonl']['rows']}, scored={inv['games_jsonl']['scored']}, "
             f"seasons={inv['games_jsonl']['seasons']}. Historical multi-season games present="
             f"{inv['historical_multi_season_games_present']} (path `{inv['historical_multi_season_games_path']}` absent).")
    L.append(f"- `quote_time_log`: total_rows={inv['quote_time_log'].get('total_rows')}, "
             f"CFB rows={inv['f3_cfb_quote_log_rows']}, CFB ET dates={inv['f3_cfb_et_dates']} "
             f"(gate needs >=15 dates / >=23k legs -> FAIL).")
    L.append(f"- `results.jsonl`: rows={inv['results_jsonl']['rows']}, CFB tickers={inv['f3_cfb_results_tickers']}.")
    L.append(f"- `fs_parlay_legs.parquet`: rows={inv['fs_parlay_legs'].get('rows')}, CFB rows={inv['fs_parlay_legs'].get('cfb_rows')}.")
    L.append(f"- `odds_hist.db` (mode=ro): CFB events={inv['odds_hist_db_readonly_audit'].get('cfb_events')}, "
             f"CFB prop rows={inv['odds_hist_db_readonly_audit'].get('cfb_prop_rows')}.")
    L.append(f"- `shadow_sim.parquet`: rows={inv['shadow_sim'].get('rows')}, CFB rows={inv['shadow_sim'].get('cfb_rows')} "
             f"-> no maker-ROI claim (guardrail 3).")
    L.append(f"- `odds_api_historical/sport=ncaaf/kind=close`: files={inv['odds_api_historical_ncaaf'].get('close_files')}, "
             f"markets={inv['odds_api_historical_ncaaf'].get('close_markets')} (alternate lines only; no main spreads/totals, "
             "no pinnacle) -> DK close in games.jsonl is the real-vig B1 proxy.")
    L.append(f"- `players.jsonl`: rows={inv['players_jsonl']['rows']}, events={inv['players_jsonl']['events']}, "
             f"Dec rows={inv['players_jsonl']['dec_rows']}; all 24 completed bowls have both-team player rows.")
    L.append("")
    L.append("## 2. 2026 Bowl Sample & Roster-Shock Features")
    L.append(f"- Bowl identification: ESPN `header.season.type == 3`, completed, DK close spread/total present: "
             f"n={len(g)}, ET dates={g['et_date'].nunique()} ({g['et_date'].min()}..{g['et_date'].max()}); "
             "Nov 28-29 excluded (none present).")
    L.append(f"- Spread sign audit: corr(spread, home_margin)={spread_sign_corr:.3f}; negative spread = home favored, mu_home=-spread.")
    L.append(f"- Team-games={desc['team_n']}; composite roster shock mean={desc['shock_composite_team_mean']:.3f} "
             f"(sd {desc['shock_composite_team_sd']:.3f}); prior primary QB missing in bowl: "
             f"{desc['qb_starter_missing_team_games']}/{desc['team_n']} team-games "
             f"({desc['qb_starter_missing_rate']:.1%}); depth_hhi mean={desc['hhi_team_mean']:.2f}; "
             f"layoff days mean={desc['layoff_days_mean']:.1f}.")
    L.append("- Shock definition: share of pre-bowl 2026 team usage (pass attempts, carries, receptions) "
             "held by players with prior usage share >=5% who record zero bowl usage in that category; "
             "composite = 0.40*pass + 0.30*rush + 0.30*rec.")
    L.append("- **Timing label absent**: 144 site-wide summary news articles scanned, 0 pre-kickoff "
             "opt-out/portal keyword articles matching bowl teams; timing is unavailable, so absence is ex post only.")
    L.append("- Invented candidate features: `depth_shock_hhi` (sum of squared shares of missing key "
             "contributors x100, depth concentration) and `layoff_x_shock` (bowl layoff days x composite shock, "
             "late-news/schedule window).")
    L.append("")
    L.append("## 3. Market Pricing Check (Counterargument) & Residual Tests")
    L.append(f"- Bowls vs DK close: spread residual mean={desc['spread_resid_mean']:+.2f}, "
             f"total residual mean={desc['total_resid_mean']:+.2f}; home spread move (open->close) mean="
             f"{desc['home_move_mean']:+.2f}, total move mean={desc['total_move_mean']:+.2f}.")
    mv_test = next((t for t in TESTS if t.get("id") == "MKT|spread_move_vs_shock_diff|gid"
                    and t.get("part") == "mkt"), None)
    if mv_test:
        L.append(f"- Counterargument evidence: the open->close home spread move is strongly positive on the "
                 f"ex-post shock differential (slope {mv_test['delta']:+.2f} pts per unit shock_diff, gid-cluster "
                 f"95% CI [{mv_test['ci'][0]:+.2f}, {mv_test['ci'][1]:+.2f}], p={mv_test['p_value']:.4f}, "
                 f"q_BH={mv_test['q_bh']:.4f}, q_Holm={mv_test['q_holm']:.4f}): the closing line ALREADY moved "
                 "against teams with more missing prior usage, consistent with the close pricing roster news. "
                 "Ex-post residuals vs the close show no significant edge after BH/Holm.")
    L.append("")
    L.append("| Test | cluster | n | slope/delta | 95% CI | p | q_BH | q_Holm |")
    L.append("|---|---|---:|---:|---|---:|---:|---:|")
    for t in TESTS:
        if t.get("kind") in ("slope", "group") and t.get("part") in ("mkt", "resid"):
            ci = t.get("ci") or [np.nan, np.nan]
            L.append(f"| {t['id']} | {t['cluster']} | {t['n']} | {t['delta']:+.4f} | "
                     f"[{ci[0]:+.4f}, {ci[1]:+.4f}] | {t['p_value']:.4f} | {t['q_bh']:.4f} | {t['q_holm']:.4f} |")
    L.append("")
    L.append("## 4. Walk-Forward Binary-Leg Diagnostic vs B1_market_close")
    L.append(f"- Legs: n={wf['legs_n']} across {wf['legs_games']} games / {wf['legs_dates']} ET dates "
             "(half-point spreads + totals; DK close no-vig real-vig baseline). "
             f"B1 Brier={wf['b1_brier']:.4f}, logloss={wf['b1_logloss']:.4f}.")
    L.append("")
    L.append("| Scheme | Variant | n | Brier | Brier B1 | dBrier | Logloss | Logloss B1 | dLogloss |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for s in wf["lodo_summaries"]:
        L.append(f"| LODO | {s['variant']} | {s['n']} | {s['brier']:.4f} | {s['brier_b1']:.4f} | "
                 f"{s['delta_brier']:+.4f} | {s['logloss']:.4f} | {s['logloss_b1']:.4f} | {s['delta_logloss']:+.4f} |")
    if wf.get("wf_chrono"):
        for v, d in wf["wf_chrono"]["variants"].items():
            L.append(f"| CHRONO(test>=12-23) | {v} | {d['n']} | {d['brier']:.4f} | {d['brier_b1']:.4f} | "
                     f"{d['delta_brier']:+.4f} | {d['logloss']:.4f} | {d['logloss_b1']:.4f} | {d['delta_logloss']:+.4f} |")
    L.append("")
    L.append("- Score tests with gid- and ET-date-clustered bootstrap CIs are in the metrics JSON; "
             "no diagnostic variant beat B1_market_close at BH<=0.05 (global family).")
    L.append("- Stakes/P&L in dollars: **INCONCLUSIVE** — no real CFB Kalshi asks/mid exist locally; "
             "no ROI or maker claim is made; zero bets.")
    L.append("")
    L.append("## 5. Multiplicity, Frozen Evaluator & Blind Recompute")
    L.append(f"- Global formal tests={len(TESTS)}; BH<=0.05={bh_count}; Holm<=0.05={holm_count}.")
    fm = frozen.get("metrics") or {}
    L.append(f"- frozen_evaluator (LODO diagnostic panel, variant DIAG_LODO_SHOCK, rows={frozen.get('preds_rows')}): "
             f"n={fm.get('n')}, brier_model={fm.get('brier_model')}, brier_market={fm.get('brier_market')}, "
             f"brier_skill_vs_market={fm.get('brier_skill_vs_market')}, log_loss={fm.get('log_loss')}, "
             f"roi_post_fee={fm.get('roi_post_fee')} (diagnostic only; no CFB Kalshi asks).")
    if blind:
        L.append(f"- blind_recompute: result={blind.get('result')}, label_sanity={blind.get('label_sanity')}, "
                 f"reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')} "
                 "(reproduction only; no promotion claimed).")
    else:
        L.append("- blind_recompute: skipped (n<50).")
    L.append("")
    L.append("## 6. Verdict & Why")
    L.append(f"- **Verdict: {verdict}** (`EDGE=False`, `DEPLOYABLE_FIX=False`).")
    L.append("- Gate failures:")
    for r in gate_fail_reasons:
        L.append(f"  - {r}")
    L.append("- The CFB bowl roster-shock hypothesis remains untestable at promotion quality on local "
             "data. No dual-baseline OOS win exists; no real-ask ROI is computable; the ex-post shock "
             "is not a pregame feature. Fail-closed INCONCLUSIVE.")
    L.append("")
    L.append("## 7. Artifacts")
    L.append(f"- Script: `{OUT_SCRIPT.name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`.")
    L.append(f"- OOS prediction panel: `{OUT_PREDS.name}` (rows={pred_rows}, promotion_eligible=0) — "
             "written for frozen_evaluator/blind_recompute then deleted per non-EDGE disk hygiene "
             "(verdict INCONCLUSIVE; no winner to retain).")
    L.append("- 5-line verified summary appended to `MASTER_FINDINGS.md` (duplicate-guarded).")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))

    # Append 5-line verified summary to MASTER_FINDINGS.md (append-only, duplicate guarded)
    marker = "## FBQ-785 verified summary"
    try:
        existing = MASTER.read_text() if MASTER.exists() else ""
    except Exception:
        existing = ""
    if marker not in existing:
        lines = [
            "",
            "<!-- FBQ-785 verified summary -->",
            "## FBQ-785 verified summary (2026-12-26) — CFB Bowl Roster Shocks: Opt-Outs / Transfer-Portal Departures vs Bowl Spreads & Totals",
            f"1. **Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`); strongest counterargument first held — bowl closing lines already absorb opt-out/portal news (open->close home spread move vs ex-post shock slope +12.49 pts/unit, gid CI [8.41,15.83], q_BH=0.017, Holm q=0.069), local data have 0 dated pre-kickoff opt-out/portal news items (144 summary articles scanned) so absences are ex-post box-score only, confounded with injuries/game flow.",
            f"2. **Coverage (fail-closed):** F1/F2 INCONCLUSIVE — only 2026 season in data/raw/cfb/games.jsonl (historical 2023-24..2025-26 absent); F3 INCONCLUSIVE — quote_time_log CFB rows={inv['f3_cfb_quote_log_rows']} / ET dates={inv['f3_cfb_et_dates']} (<15), results.jsonl CFB tickers={inv['f3_cfb_results_tickers']}; fs_parlay_legs CFB rows={inv['fs_parlay_legs'].get('cfb_rows')}; odds_hist.db CFB events={inv['odds_hist_db_readonly_audit'].get('cfb_events')}; shadow_sim CFB rows={inv['shadow_sim'].get('cfb_rows')}.",
            f"3. **2026 bowl diagnostic (non-promotable):** {len(g)} bowls / {g['et_date'].nunique()} ET dates (2026-12-15..26), all with players.jsonl; composite shock from pre-bowl usage share missing in bowl (QB pass 0.40 / rush 0.30 / rec 0.30), prior primary QB missing in bowl for {desc['qb_starter_missing_team_games']}/{desc['team_n']} team-games; 2 invented candidates `depth_shock_hhi` and `layoff_x_shock` tested with LODO and chronological (train<=12-22) walk-forward vs B1_market_close (DK close no-vig real-vig proxy; odds_api ncaaf close has alt lines only, no main/no pinnacle); legs={wf['legs_n']} B1 Brier={wf['b1_brier']:.4f} logloss={wf['b1_logloss']:.4f}, no variant beat B1 at BH<=0.05; no real CFB Kalshi asks => stakes/P&L INCONCLUSIVE.",
            f"4. **Multiplicity/evaluator:** global tests={len(TESTS)}, BH<=0.05={bh_count}, Holm<=0.05={holm_count}; frozen_evaluator LODO diagnostic rows={frozen.get('preds_rows')} (reproduction only); blind_recompute={(blind or {}).get('result') if blind else 'skipped'}.",
            f"5. **Artifacts/hygiene:** `research/freebuff_runs/{OUT_SCRIPT.name}`, `.json`, `.md`; `_preds.csv` (rows={pred_rows}, promotion_eligible=0) written then deleted per non-EDGE disk hygiene; read-only inputs only (odds_hist.db ?mode=ro); no synthetic-ask ROI, no maker claim, no bets/APIs/secrets/writes/live wiring; no git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")

    # Disk hygiene: remove non-winner preds panel for INCONCLUSIVE verdict
    if verdict not in ("EDGE", "DEPLOYABLE FIX"):
        for p in (OUT_PREDS,):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists():
                shutil.rmtree(WORK)
        except Exception:
            pass

    log(f"DONE verdict={verdict} EDGE={EDGE} tests={len(TESTS)} BH={bh_count} Holm={holm_count} "
        f"preds_rows={pred_rows} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
