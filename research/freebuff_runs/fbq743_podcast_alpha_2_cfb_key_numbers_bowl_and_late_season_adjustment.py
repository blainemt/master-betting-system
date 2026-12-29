#!/usr/bin/env python3
"""FBQ-743: Podcast Alpha #2 - CFB Key Numbers: Bowl & Late-Season Margin Distribution Adjustment.

Research only. Read-only inputs. No bets/orders/APIs/secrets/live wiring/SQLite writes.
All new files stay inside research/freebuff_runs/.

Design and fail-closed gates
-----------------------------
Fixed split requested: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 ->
test 2025-26; F3 zero-refit Dec-2026 real Kalshi asks from quote_time_log + results.jsonl.
Local audit shows:
  * Historical multi-season CFB games/odds 2023-2025 are not on this box. The only local
    CFB game outcomes/closing lines are the 2026-27 season in data/raw/cfb/games.jsonl
    (336 games, 309 completed). research/historical_trends/data/ is absent.
  * quote_time_log has zero NCAAF/CFB rows and results.jsonl has zero NCAAF/CFB tickers.
    Therefore official F1/F2 and F3 coverage gates FAIL (0 ET dates < 15; 0 legs < 23k).
  * Available-data diagnostics are still run and clearly labelled non-promotable:
      D1: train 2026 regular season through 2026-11-14 -> test late regular 2026-11-15..27
          (2026-11-28/29 excluded).
      D2: train 2026 regular season through 2026-11-27 -> test bowl/CFP ET >= 2026-12-12.
      KALSHI_BOWL_DIAG: real Kalshi KXNCAAFSPREAD asks parsed from the NCAAF Specialist
          ladder_log (16 PT dates, 9 completed ET game dates, 21 completed games).
    These diagnostics use one season and are NOT the fixed walk-forward split.

Model: discrete integer margin PMF anchored at the closing spread. Baseline B1_market_close
= closing-spread location + training empirical residual histogram by line fraction
(0.0 vs 0.5), with a small discrete-normal tail prior. Variants tilt location/scale by
pregame features:
  LOC      : ridge location tilt on basic features (implied_total, abs_spread)
  SCALE    : ridge variance tilt on basic features
  FULL     : LOC + SCALE basic
  CREATIVE : LOC + SCALE with 3 invented local-PBP features:
             rest_diff, pace_total (drives/plays), turnover_diff.
No variant is fit on bowl outcomes; bowl transfer is zero-refit.
Empirical key-number push-mass shifts (3/7/10/14), dispersion, and closing-line key
clustering are tested REG vs BOWL with game- and ET-date-clustered bootstraps (B=2000).
Real Kalshi ladder legs are scored vs B1_market_close and Kalshi mid/ask with exact
ceil taker fee ceil(7*p*(1-p))/100 and spread<=0.05. No maker ROI/EDGE claim is made
(shadow_sim has zero CFB rows and 10 dates < 15). Global BH + Holm correction across
all formal tests; fail-closed NO EDGE.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import os
import re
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
STUDY = "FBQ-743"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq743_podcast_alpha_2_cfb_key_numbers_bowl_and_late_season_adjustment"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq743_work"

GAMES_JSONL = ROOT / "data/raw/cfb/games.jsonl"
SUMMARY_DIR = ROOT / "data/raw/cfb/summary"
LADDER_GLOB = str(ROOT / "research/ncaaf_specialist/ladder_log/ladders_*.csv.gz")
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
HIST_CFB = ROOT / "research/historical_trends/data/games_cfb.parquet"

SEED = 743743
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
KEY_NUMBERS = [3, 7, 10, 14]
SPREAD_LINES = np.arange(1.5, 15.0, 1.0)
Y_MARGIN = np.arange(-80, 81)
D_GRID = np.arange(-60.0, 60.01, 0.5)
ET = ZoneInfo("America/New_York")

ALIASES = {"IND": "IU", "BSU": "BOIS", "MTU": "MTSU", "MOH": "M-OH",
           "ULL": "UL", "JVST": "JXST", "MIN": "MINN"}
REV_ALIAS = {}
for _k, _v in ALIASES.items():
    REV_ALIAS.setdefault(_v, set()).add(_k)

TESTS = []


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def num(x):
    if x is None:
        return np.nan
    s = str(x).strip().replace(",", "").replace("%", "")
    if s in ("", "-", "NA", "nan", "None"):
        return np.nan
    try:
        return float(s)
    except ValueError:
        return np.nan


def kalshi_fee(p, rate=TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def ll(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def _boot_mean_diff(v1, v0, c1, c0, seed):
    v1 = np.asarray(v1, float); v0 = np.asarray(v0, float)
    m1 = float(np.mean(v1)); m0 = float(np.mean(v0))
    delta = m1 - m0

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


def _boot_ratio(profits, costs, clusters, seed):
    profits = np.asarray(profits, float)
    costs = np.asarray(costs, float)
    u, inv = np.unique(np.asarray(clusters), return_inverse=True)
    sp = np.bincount(inv, weights=profits)
    sc = np.bincount(inv, weights=costs)
    roi = float(sp.sum() / max(sc.sum(), 1e-12))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), size=(B_BOOT, len(u)))
    boot = sp[idx].sum(axis=1) / np.maximum(sc[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1.0) / (B_BOOT + 1.0)
    p_hi = (np.sum(boot >= 0) + 1.0) / (B_BOOT + 1.0)
    return dict(roi=roi, ci=[float(lo), float(hi)],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))))


_SEED_COUNTER = [SEED]


def next_seed():
    _SEED_COUNTER[0] += 1
    return _SEED_COUNTER[0]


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
# Data inventory / gates
# ---------------------------------------------------------------------------
def audit_sources():
    log("Auditing input coverage and fail-closed gates")
    inv = {}
    # games local seasons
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
    inv["f1_f2_required_seasons_available"] = bool(all(s in seasons for s in (2023, 2024, 2025)) and HIST_CFB.exists())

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

    # quote_time_log CFB coverage via DuckDB (read-only parquet)
    q = {}
    try:
        con = duckdb.connect()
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
    except Exception as e:
        pass
    inv["results_jsonl"] = dict(rows=n, cfb_tickers=cfb,
                                top_prefixes=[list(x) for x in prefixes.most_common(10)])

    # shadow_sim audit (maker guardrail 3)
    sh = {}
    try:
        con = duckdb.connect()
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

    # historical odds API ncaaf coverage (current bowls only)
    hist = {}
    try:
        con = duckdb.connect()
        evp = ROOT / "data/odds_api_historical/events/sport=ncaaf/events.parquet"
        if evp.exists():
            r = con.execute(f"""
                select count(*), min(commence_time), max(commence_time)
                from read_parquet('{evp}')
            """).fetchone()
            hist["ncaaf_events"] = int(r[0]); hist["min_commence"] = str(r[1])
            hist["max_commence"] = str(r[2])
        snaps = sorted(glob.glob(str(ROOT / "data/odds_api_historical/game_snapshots/sport=ncaaf/*.parquet")))
        hist["ncaaf_snapshot_files"] = len(snaps)
        hist["ncaaf_snapshot_dates"] = sorted({os.path.basename(s).split("_")[1][:8] for s in snaps})
        con.close()
    except Exception as e:
        hist["error"] = str(e)
    inv["odds_api_historical_ncaaf"] = hist

    inv["f3_cfb_quote_log_rows"] = q.get("cfb_rows", 0)
    inv["f3_cfb_et_dates"] = q.get("cfb_pt_dates", 0)
    inv["f3_cfb_results_tickers"] = cfb
    inv["f3_coverage_gate_pass"] = False
    inv["historical_fold_gate_pass"] = False
    return inv


# ---------------------------------------------------------------------------
# Load games + summary features
# ---------------------------------------------------------------------------
def parse_summary_stats(event):
    p = SUMMARY_DIR / f"{event}.json"
    if not p.exists():
        return {}
    try:
        d = json.load(open(p))
    except Exception:
        return {}
    out = {}
    for t in d.get("boxscore", {}).get("teams", []):
        tid = str((t.get("team") or {}).get("id"))
        stats = {s.get("name"): s.get("displayValue") for s in t.get("statistics", [])}
        to = num(stats.get("turnovers"))
        ca = str(stats.get("completionAttempts") or "")
        pass_att = num(ca.split("/")[-1]) if "/" in ca else np.nan
        rush_att = num(stats.get("rushingAttempts"))
        fb = np.nansum([pass_att, rush_att]) if np.isfinite(pass_att) or np.isfinite(rush_att) else np.nan
        out[tid] = {"turnovers": 0.0 if not np.isfinite(to) else float(to),
                    "plays_fb": float(fb) if np.isfinite(fb) else np.nan}
    plays = defaultdict(float)
    for x in (d.get("drives", {}) or {}).get("previous", []) or []:
        tid = str((x.get("team") or {}).get("id"))
        op = x.get("offensivePlays")
        if op is not None:
            plays[tid] += float(num(op)) if np.isfinite(num(op)) else 0.0
    for tid, v in plays.items():
        if tid in out and v > 0:
            out[tid]["plays"] = v
    for tid, v in out.items():
        v["plays"] = v.get("plays", v["plays_fb"])
    return out


def load_games():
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
        et_dt = kot.astimezone(ET)
        et_date = et_dt.strftime("%Y-%m-%d")
        odds = d.get("odds") or []
        dk = [o for o in odds if ((o.get("provider") or {}).get("name") == "DraftKings")]
        o = dk[0] if dk else (odds[0] if odds else None)
        spread = num(o.get("spread")) if o else np.nan
        total = num(o.get("overUnder")) if o else np.nan
        home_sp = num(((o or {}).get("homeTeamOdds") or {}).get("spreadOdds"))
        away_sp = num(((o or {}).get("awayTeamOdds") or {}).get("spreadOdds"))
        completed = bool(d.get("completed")) and h.get("score") is not None and a.get("score") is not None
        hs = num(h.get("score")); as_ = num(a.get("score"))
        rows.append(dict(
            event=str(d.get("event")), et_date=et_date, pt_date=str(d.get("date") or ""),
            kickoff_utc=kot, kickoff_iso=kot.isoformat(),
            season=d.get("season"), completed=completed, state=d.get("state"),
            neutral=bool(d.get("neutral")),
            home_id=str(h.get("id")), away_id=str(a.get("id")),
            home=str(h.get("abbr")), away=str(a.get("abbr")),
            hs=hs, as_=as_,
            home_margin=(hs - as_) if completed else np.nan,
            winner_margin=abs(hs - as_) if completed else np.nan,
            total_pts=(hs + as_) if completed else np.nan,
            spread_line=spread, total_line=total,
            home_spread_odds=home_sp, away_spread_odds=away_sp,
        ))
    df = pd.DataFrame(rows)
    # Validate home spread sign: negative spread = home favored => positive home margin.
    ok = df["completed"] & df["spread_line"].notna()
    if ok.sum() > 20:
        corr = float(np.corrcoef(df.loc[ok, "spread_line"], df.loc[ok, "home_margin"])[0, 1])
    else:
        corr = np.nan
    if np.isfinite(corr) and corr > 0:
        df["spread_line"] = -df["spread_line"]
    return df, corr


def build_team_features(games_df):
    # Load all summary stats once
    stats = {}
    for ev in games_df["event"].tolist():
        stats[ev] = parse_summary_stats(ev)
    games = games_df.sort_values(["kickoff_utc", "event"]).to_dict("records")
    hist = defaultdict(list)
    out = []
    for g in games:
        d_obj = datetime.fromisoformat(g["et_date"])
        def tf(tid):
            h = hist.get(tid, [])
            if not h:
                return np.nan, np.nan, np.nan
            last = h[-1]
            rest = (d_obj - datetime.fromisoformat(last["et_date"])).days
            rec = h[-4:]
            pl = [x["plays"] for x in rec if np.isfinite(x.get("plays", np.nan))]
            tu = [x["turnovers"] for x in rec if np.isfinite(x.get("turnovers", np.nan))]
            pace = float(np.mean(pl)) if pl else np.nan
            turn = float(np.mean(tu)) if tu else np.nan
            return float(rest), pace, turn
        rh, ph, th = tf(g["home_id"])
        ra, pa, ta = tf(g["away_id"])
        g["rest_diff"] = rh - ra
        g["pace_total"] = ph + pa
        g["turnover_diff"] = th - ta
        g["implied_total"] = g["total_line"]
        g["abs_spread"] = abs(g["spread_line"]) if np.isfinite(g["spread_line"]) else np.nan
        out.append(g)
        if g["completed"]:
            st = stats.get(g["event"], {})
            for tid, score, oppscore in ((g["home_id"], g["hs"], g["as_"]),
                                         (g["away_id"], g["as_"], g["hs"])):
                s = st.get(tid, {})
                hist[tid].append(dict(et_date=g["et_date"],
                                      plays=float(s.get("plays", np.nan)),
                                      turnovers=float(s.get("turnovers", 0.0))))
    res = pd.DataFrame(out)
    res = res.sort_values(["et_date", "kickoff_utc", "event"]).reset_index(drop=True)
    return res


# ---------------------------------------------------------------------------
# Empirical key-number diagnostics REG vs BOWL
# ---------------------------------------------------------------------------
def empirical_key_number(games, tests):
    reg = games[(games["et_date"] <= "2026-11-27") & (~games["et_date"].isin(NOV_EXCL))].copy()
    bowl = games[(games["et_date"] >= "2026-12-12")].copy()
    reg = reg[reg["completed"] & reg["spread_line"].notna()].copy()
    bowl = bowl[bowl["completed"] & bowl["spread_line"].notna()].copy()
    summary = []
    for name, g in [("REG", reg), ("BOWL", bowl)]:
        wm = g["winner_margin"].to_numpy(float)
        hm = g["home_margin"].to_numpy(float)
        mu = -g["spread_line"].to_numpy(float)
        e = hm - mu
        row = dict(regime=name, n=int(len(g)), dates=int(g["et_date"].nunique()),
                   mean_abs_margin=float(np.mean(np.abs(hm))),
                   sd_abs_margin=float(np.std(np.abs(hm), ddof=1)) if len(g) > 1 else np.nan,
                   sd_resid=float(np.std(e, ddof=1)) if len(g) > 1 else np.nan,
                   mean_resid=float(np.mean(e)),
                   tail_ge21=float(np.mean(np.abs(hm) >= 21)),
                   key_any=float(np.mean(np.isin(wm.astype(int), KEY_NUMBERS))),
                   line_key_share=float(np.mean(np.isin(np.abs(g["spread_line"]).round(0).astype(int), KEY_NUMBERS) & np.isclose(np.abs(g["spread_line"]) % 1, 0))))
        for k in KEY_NUMBERS:
            row[f"p_abs_margin_{k}"] = float(np.mean(wm == k))
        summary.append(row)

    # Formal tests with game- and ET-date clustered bootstraps
    def add_group_test(tid, y_bowl, y_reg, metric, part="empirical", cluster_cols=("event", "et_date")):
        for cl in cluster_cols:
            res = _boot_mean_diff(y_bowl, y_reg,
                                  bowl[cl].astype(str).to_numpy(),
                                  reg[cl].astype(str).to_numpy(), next_seed())
            rec = dict(id=f"EMP|{metric}|{cl}", part=part, kind="empirical",
                       metric=metric, cluster=cl, n_bowl=int(len(y_bowl)),
                       n_reg=int(len(y_reg)), delta=res["delta"],
                       ci=res["ci"], p_value=res["p_two"], status="ok")
            tests.append(rec)

    for k in KEY_NUMBERS:
        add_group_test(f"key_{k}", (bowl["winner_margin"].to_numpy(int) == k).astype(float),
                       (reg["winner_margin"].to_numpy(int) == k).astype(float), f"p_abs_margin_{k}")
    add_group_test("key_any", np.isin(bowl["winner_margin"].astype(int), KEY_NUMBERS).astype(float),
                   np.isin(reg["winner_margin"].astype(int), KEY_NUMBERS).astype(float), "key_any")
    add_group_test("sd_abs", np.abs(bowl["home_margin"].to_numpy(float)),
                   np.abs(reg["home_margin"].to_numpy(float)), "mean_abs_margin")
    add_group_test("tail21", (np.abs(bowl["home_margin"].to_numpy(float)) >= 21).astype(float),
                   (np.abs(reg["home_margin"].to_numpy(float)) >= 21).astype(float), "tail_ge21")
    add_group_test("sd_resid", (bowl["home_margin"].to_numpy(float) + bowl["spread_line"].to_numpy(float)),
                   (reg["home_margin"].to_numpy(float) + reg["spread_line"].to_numpy(float)),
                   "mean_resid_abs_dispersion")
    add_group_test("line_key", (np.isin(np.abs(bowl["spread_line"]).round(0).astype(int), KEY_NUMBERS)
                                & np.isclose(np.abs(bowl["spread_line"]) % 1, 0)).astype(float),
                   (np.isin(np.abs(reg["spread_line"]).round(0).astype(int), KEY_NUMBERS)
                    & np.isclose(np.abs(reg["spread_line"]) % 1, 0)).astype(float), "line_key_share")
    # integer main-line push mass
    def push_rate(g):
        m = np.isclose(g["spread_line"] % 1, 0)
        if m.sum() == 0:
            return np.zeros(0)
        gg = g[m]
        return (gg["home_margin"].to_numpy(float) == -gg["spread_line"].to_numpy(float)).astype(float)
    pb, pr = push_rate(bowl), push_rate(reg)
    if len(pb) >= 5 and len(pr) >= 5:
        res = _boot_mean_diff(pb, pr, bowl.loc[np.isclose(bowl["spread_line"] % 1, 0), "event"].astype(str).to_numpy(),
                              reg.loc[np.isclose(reg["spread_line"] % 1, 0), "event"].astype(str).to_numpy(), next_seed())
        tests.append(dict(id="EMP|main_line_push|event", part="empirical", kind="empirical",
                          metric="main_line_push_rate", cluster="event", n_bowl=int(len(pb)),
                          n_reg=int(len(pr)), delta=res["delta"], ci=res["ci"],
                          p_value=res["p_two"], status="ok"))
    return dict(reg_n=int(len(reg)), bowl_n=int(len(bowl)),
                reg_dates=int(reg["et_date"].nunique()),
                bowl_dates=int(bowl["et_date"].nunique()),
                table=summary,
                bowl_by_date={str(d): int(n) for d, n in bowl["et_date"].value_counts().sort_index().items()},
                key_counts_reg={str(k): int(np.sum(reg["winner_margin"].astype(int) == k)) for k in KEY_NUMBERS},
                key_counts_bowl={str(k): int(np.sum(bowl["winner_margin"].astype(int) == k)) for k in KEY_NUMBERS})


# ---------------------------------------------------------------------------
# Discrete PMF model
# ---------------------------------------------------------------------------
FEATS_BASIC = ["implied_total", "abs_spread"]
FEATS_CREATIVE = ["implied_total", "abs_spread", "rest_diff", "pace_total", "turnover_diff"]
HIST_VARIANTS = ["LOC", "SCALE", "FULL", "CREATIVE"]
ALL_VARIANTS = ["B1"] + HIST_VARIANTS


def _hist_w(d, sd_prior=14.0):
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    bins = np.concatenate([D_GRID - 0.25, [D_GRID[-1] + 0.25]])
    h, _ = np.histogram(np.clip(d, D_GRID[0], D_GRID[-1]), bins=bins)
    h = h.astype(float)
    g = np.exp(-0.5 * (D_GRID / sd_prior) ** 2)
    g = g / g.sum()
    if h.sum() <= 0:
        return g
    w = 0.97 * (h / h.sum()) + 0.03 * g
    return w / w.sum()


def _ridge_fit(X, y, alpha):
    X = np.asarray(X, float); y = np.asarray(y, float)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    X = X[ok]; y = y[ok]
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Z = (X - mu) / sd
    ybar = float(np.mean(y))
    b = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y - ybar))
    return dict(mu=mu, sd=sd, b0=ybar, b=b, n=int(len(y)), alpha=float(alpha))


def _ridge_pred(fit, X):
    Z = (np.asarray(X, float) - fit["mu"]) / fit["sd"]
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return fit["b0"] + Z @ fit["b"]


def _feature_matrix(df, feats, medians=None):
    X = df[feats].to_numpy(float)
    if medians is None:
        medians = np.nanmedian(X, axis=0)
        medians = np.where(np.isfinite(medians), medians, 0.0)
    X = X.copy()
    for j in range(X.shape[1]):
        m = ~np.isfinite(X[:, j])
        X[m, j] = medians[j]
    return X, medians


def fit_model(train):
    L = -train["spread_line"].to_numpy(float)
    y = train["home_margin"].to_numpy(float)
    e = y - L
    frac = np.round((L - np.floor(L)), 1)
    w_base = _hist_w(e)
    w_frac = {}
    n_frac = {}
    for f in (0.0, 0.5):
        m = np.isclose(frac, f)
        n_frac[f] = int(m.sum())
        w_frac[f] = _hist_w(e[m]) if m.sum() >= 20 else w_base
    Xb, mb = _feature_matrix(train, FEATS_BASIC)
    Xc, mc = _feature_matrix(train, FEATS_CREATIVE)
    base_var = float(np.mean(e ** 2))
    return dict(w_base=w_base, w_frac=w_frac, n_frac=n_frac,
                med_basic=mb, med_creative=mc,
                loc_basic=_ridge_fit(Xb, e, 25.0),
                loc_creative=_ridge_fit(Xc, e, 25.0),
                var_basic=_ridge_fit(Xb, e ** 2, 60.0),
                var_creative=_ridge_fit(Xc, e ** 2, 60.0),
                base_var=base_var, n_train=int(len(train)),
                resid_sd=float(np.std(e, ddof=1)) if len(e) > 1 else np.nan)


def build_cdf_table(games_sub, art, variant):
    L = -games_sub["spread_line"].to_numpy(float)
    frac = np.round((L - np.floor(L)), 1)
    Xb, _ = _feature_matrix(games_sub, FEATS_BASIC, art["med_basic"])
    Xc, _ = _feature_matrix(games_sub, FEATS_CREATIVE, art["med_creative"])
    if variant == "B1":
        delta = np.zeros(len(games_sub))
        sigma = np.ones(len(games_sub))
    elif variant == "LOC":
        delta = _ridge_pred(art["loc_basic"], Xb); sigma = np.ones(len(games_sub))
    elif variant == "SCALE":
        delta = np.zeros(len(games_sub))
        pv = _ridge_pred(art["var_basic"], Xb)
        sigma = np.sqrt(np.clip(pv / max(art["base_var"], 1e-8), 0.85 ** 2, 1.15 ** 2))
    elif variant == "FULL":
        delta = _ridge_pred(art["loc_basic"], Xb)
        pv = _ridge_pred(art["var_basic"], Xb)
        sigma = np.sqrt(np.clip(pv / max(art["base_var"], 1e-8), 0.85 ** 2, 1.15 ** 2))
    elif variant == "CREATIVE":
        delta = _ridge_pred(art["loc_creative"], Xc)
        pv = _ridge_pred(art["var_creative"], Xc)
        sigma = np.sqrt(np.clip(pv / max(art["base_var"], 1e-8), 0.85 ** 2, 1.15 ** 2))
    else:
        raise ValueError(variant)
    n = len(games_sub)
    pmfs = np.zeros((n, len(Y_MARGIN)))
    for i in range(n):
        w = art["w_frac"][0.5] if np.isclose(frac[i], 0.5) else art["w_frac"][0.0]
        d = (Y_MARGIN - L[i] - delta[i]) / max(sigma[i], 1e-6)
        dens = np.interp(d, D_GRID, w, left=1e-9, right=1e-9) / max(sigma[i], 1e-6)
        s = dens.sum()
        pmfs[i] = dens / s if s > 0 else np.full(len(Y_MARGIN), 1.0 / len(Y_MARGIN))
    cdfs = np.cumsum(pmfs, axis=1)
    return Y_MARGIN, cdfs, pmfs


def cdf_gt(ygrid, cdfs, row_idx, lines):
    idx = np.searchsorted(ygrid, np.asarray(lines, float), side="right") - 1
    out = np.ones(len(lines), dtype=float)
    ok = idx >= 0
    out[ok] = 1.0 - cdfs[row_idx[ok], idx[ok]]
    return np.clip(out, 1e-6, 1.0 - 1e-6)


def cdf_lt(ygrid, cdfs, row_idx, bounds):
    idx = np.searchsorted(ygrid, np.asarray(bounds, float), side="left") - 1
    out = np.zeros(len(bounds), dtype=float)
    ok = idx >= 0
    out[ok] = cdfs[row_idx[ok], idx[ok]]
    return np.clip(out, 1e-6, 1.0 - 1e-6)


def build_alt_legs(te):
    g = te.reset_index(drop=True)
    rows = []
    for i, r in enumerate(g.itertuples(index=False)):
        hs, as_ = float(r.hs), float(r.as_)
        mh = hs - as_
        spread = float(r.spread_line)
        mu_home = -spread
        for team_home in (True, False):
            mu_team = mu_home if team_home else -mu_home
            margin_team = mh if team_home else -mh
            is_fav = mu_team > 0
            fav_line = abs(spread)
            for line in SPREAD_LINES:
                if is_fav and abs(line - fav_line) < 1e-6:
                    continue
                rows.append((i, str(r.event), str(r.et_date), "spread", bool(team_home),
                             float(line), float(margin_team > line)))
    legs = pd.DataFrame(rows, columns=["row", "gid", "date", "market", "team_home", "line", "y"])
    return g, legs


def predict_alt_legs(g, legs, art, variant):
    ygrid, cdfs, _ = build_cdf_table(g, art, variant)
    idx = legs["row"].to_numpy(int)
    lines = legs["line"].to_numpy(float)
    th = legs["team_home"].to_numpy(bool)
    pv = np.empty(len(legs))
    if th.any():
        pv[th] = cdf_gt(ygrid, cdfs, idx[th], lines[th])
    if (~th).any():
        pv[~th] = cdf_lt(ygrid, cdfs, idx[~th], -lines[~th])
    return np.clip(pv, 1e-6, 1.0 - 1e-6)


def add_score_tests(prefix, part, variant, fold, y, p_model, p_base, gids, dates, bands):
    for metric in ("brier", "logloss"):
        lm = (p_model - y) ** 2 if metric == "brier" else ll(p_model, y)
        lb = (p_base - y) ** 2 if metric == "brier" else ll(p_base, y)
        for band, lo, hi in bands:
            mask = np.ones(len(y), dtype=bool)
            if lo is not None:
                mask = (p_base >= lo) & (p_base <= hi)
            if int(mask.sum()) < MIN_CELL_N:
                continue
            dv = (lm - lb)[mask]
            clusters = [("gid", np.asarray(gids)[mask])]
            if band == "all_alt":
                clusters.append(("date", np.asarray(dates)[mask]))
            for cl_name, clv in clusters:
                bd = _boot_mean_delta(dv, clv, next_seed())
                TESTS.append(dict(
                    id=f"{prefix}|{variant}|{fold}|{metric}|{band}|{cl_name}",
                    part=part, kind="score", variant=variant, fold=fold, metric=metric,
                    band=band, cluster=cl_name, baseline="B1_market_close",
                    n=int(mask.sum()),
                    n_games=int(pd.Series(np.asarray(gids)[mask]).nunique()),
                    delta=bd["delta"], ci=bd["ci"], p_value=bd["p_two"],
                    base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                    status="ok"))


def run_fold_diagnostic(games, fold_name, train, te, tests):
    art = fit_model(train)
    g, legs = build_alt_legs(te)
    p_b1 = predict_alt_legs(g, legs, art, "B1")
    y = legs["y"].to_numpy(float)
    gids = legs["gid"].astype(str).to_numpy()
    dates = legs["date"].astype(str).to_numpy()
    bands = [("all_alt", None, None), ("band35_70", 0.35, 0.70), ("band75_90", 0.75, 0.90)]
    summaries = []
    all_p = {"B1": p_b1}
    for v in HIST_VARIANTS:
        pm = predict_alt_legs(g, legs, art, v)
        all_p[v] = pm
        add_score_tests("DIAG", "diag_score", v, fold_name, y, pm, p_b1, gids, dates, bands)
        summaries.append(dict(
            fold=fold_name, variant=v, n_legs=int(len(y)),
            n_games=int(pd.Series(gids).nunique()),
            brier=float(np.mean((pm - y) ** 2)),
            brier_b1=float(np.mean((p_b1 - y) ** 2)),
            delta_brier=float(np.mean((pm - y) ** 2 - (p_b1 - y) ** 2)),
            logloss=float(np.mean(ll(pm, y))),
            logloss_b1=float(np.mean(ll(p_b1, y))),
            delta_logloss=float(np.mean(ll(pm, y) - ll(p_b1, y))),
            delta_brier_ci_gid=_boot_mean_delta((pm - y) ** 2 - (p_b1 - y) ** 2, gids, next_seed())["ci"],
            delta_logloss_ci_gid=_boot_mean_delta(ll(pm, y) - ll(p_b1, y), gids, next_seed())["ci"],
        ))
    return dict(fold=fold_name, n_train=int(len(train)), n_test=int(len(te)),
                n_train_dates=int(train["et_date"].nunique()),
                n_test_dates=int(te["et_date"].nunique()),
                n_legs=int(len(legs)),
                train_max_date=str(train["et_date"].max()),
                test_date_min=str(te["et_date"].min()),
                test_date_max=str(te["et_date"].max()),
                n_frac_hist={str(k): int(v) for k, v in art["n_frac"].items()},
                resid_sd=art["resid_sd"],
                summaries=summaries, art=art, p_all=all_p, legs=legs)


# ---------------------------------------------------------------------------
# Kalshi NCAAF bowl ladder diagnostic (real yes_bid/yes_ask)
# ---------------------------------------------------------------------------
def parse_ladder_quotes():
    rows = []
    pass_meta = Counter()
    for f in sorted(glob.glob(LADDER_GLOB)):
        with gzip.open(f, "rt") as fh:
            ts_cur = None
            for ln in fh:
                if ln.startswith("#pass"):
                    parts = ln.strip().split(",")
                    ts_cur = datetime.fromisoformat(parts[1].replace("Z", "+00:00"))
                    pass_meta[os.path.basename(f)] += 1
                    continue
                if not ln.startswith("KXNCAAFSPREAD"):
                    continue
                p = ln.strip().split(",")
                if len(p) < 7 or ts_cur is None:
                    continue
                try:
                    strike = float(p[1])
                    bid = int(float(p[2]))
                    ask = int(float(p[3]))
                    last = num(p[4]); vol = num(p[5]); oi = num(p[6])
                except Exception:
                    continue
                ticker = p[0]
                ev = ticker.split("-")[1] if len(ticker.split("-")) > 1 else ""
                rows.append((ticker, ev, strike, bid, ask, last, vol, oi, ts_cur))
    return rows, pass_meta


def _codes_for(abbr):
    return {str(abbr)} | REV_ALIAS.get(str(abbr), set())


def _code_matches(code, abbr):
    if code == abbr:
        return True
    if ALIASES.get(code) == abbr:
        return True
    if code in REV_ALIAS.get(abbr, set()):
        return True
    return False


def build_kalshi_bowl_legs(games, tests):
    log("Parsing real Kalshi KXNCAAFSPREAD ladder_log quotes")
    raw_rows, pass_meta = parse_ladder_quotes()
    completed = games[games["completed"] & games["spread_line"].notna()].copy()
    # event code -> game matching by ET date and team alias
    monmap = {m: f"{i+1:02d}" for i, m in enumerate(
        ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
    by_date = defaultdict(list)
    for r in completed.to_dict("records"):
        by_date[r["et_date"]].append(r)

    def match_event(ev):
        m = re.match(r"(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$", str(ev))
        if not m:
            return None
        yy, mon, dd, teams = m.groups()
        dt = f"20{yy}-{monmap.get(mon, '01')}-{dd}"
        cands = []
        for g in by_date.get(dt, []):
            hc = any(x in teams for x in _codes_for(g["home"]))
            ac = any(x in teams for x in _codes_for(g["away"]))
            if hc and ac:
                cands.append(g)
        return cands[0] if len(cands) == 1 else None

    events = sorted({r[1] for r in raw_rows})
    ev_map = {ev: match_event(ev) for ev in events}
    matched_events = {ev: g for ev, g in ev_map.items() if g is not None}
    matched_tickers = {r[0] for r in raw_rows if r[1] in matched_events}
    # Collect best/last tight pregame quote per ticker
    cutoff_margin_s = 30 * 60
    latest = {}
    pregame_any = set()
    for ticker, ev, strike, bid, ask, last, vol, oi, ts in raw_rows:
        g = matched_events.get(ev)
        if g is None:
            continue
        ko = g["kickoff_utc"]
        if ts > ko - pd.Timedelta(seconds=cutoff_margin_s):
            continue
        pregame_any.add(ticker)
        if not (1 <= bid <= ask <= 99):
            continue
        if (ask - bid) / 100.0 > SPREAD_MAX + 1e-9:
            continue
        if ask <= bid:
            # zero spread allowed only if both positive; keep if strictly valid quote
            if ask == bid and ask > 0:
                pass
        cur = latest.get(ticker)
        if cur is None or ts > cur[0]:
            latest[ticker] = (ts, strike, bid, ask, ev)
    log(f"  ladder raw rows={len(raw_rows)} unique events={len(events)} matched_events={len(matched_events)} "
        f"matched_tickers={len(matched_tickers)} pregame_tight_tickers={len(latest)}")

    leg_rows = []
    for ticker, (ts, strike, bid, ask, ev) in latest.items():
        g = matched_events[ev]
        parts = ticker.split("-")
        rest = "-".join(parts[2:])
        m = re.match(r"^([A-Za-z0-9_]+?)(\d+(?:\.\d+)?)?$", rest)
        code = m.group(1) if m else rest
        if _code_matches(code, g["home"]):
            team_home = True
            team_score = g["hs"]; opp_score = g["as_"]
        elif _code_matches(code, g["away"]):
            team_home = False
            team_score = g["as_"]; opp_score = g["hs"]
        else:
            continue
        team_margin = team_score - opp_score
        y_yes = 1.0 if team_margin > strike else 0.0
        ko = g["kickoff_utc"]
        mins = (ko - ts).total_seconds() / 60.0
        leg_rows.append(dict(
            ticker=ticker, event=str(g["event"]), gid=str(g["event"]),
            sd=str(g["et_date"]), date=str(g["et_date"]), series="KXNCAAFSPREAD",
            market="spread", team_home=bool(team_home), team_code=code,
            line=float(strike), y_yes=y_yes,
            yb=bid / 100.0, ya=ask / 100.0,
            nb=1.0 - ask / 100.0, na=1.0 - bid / 100.0,
            mid=(bid + ask) / 200.0, spread_q=(ask - bid) / 100.0,
            snap_ts=ts.isoformat(), minutes_to_tip=float(mins),
            team_margin=float(team_margin),
        ))
    kdf = pd.DataFrame(leg_rows)
    # attach row index / predictions later
    test_games = completed[completed["event"].isin(kdf["event"].unique())].copy() if len(kdf) else completed.iloc[0:0].copy()
    cov = dict(
        raw_spread_rows=len(raw_rows),
        raw_unique_tickers=len({r[0] for r in raw_rows}),
        raw_unique_events=len(events),
        matched_completed_events=len(matched_events),
        matched_completed_tickers=len(matched_tickers),
        pregame_tickers_any=len(pregame_any),
        valid_pregame_tight_tickers=len(latest),
        scored_legs=int(len(kdf)),
        scored_games=int(kdf["gid"].nunique()) if len(kdf) else 0,
        scored_et_dates=int(kdf["date"].nunique()) if len(kdf) else 0,
        et_dates=sorted(kdf["date"].unique().tolist()) if len(kdf) else [],
        date_min=(str(kdf["date"].min()) if len(kdf) else None),
        date_max=(str(kdf["date"].max()) if len(kdf) else None),
        median_minutes_to_tip=float(kdf["minutes_to_tip"].median()) if len(kdf) else None,
        avg_spread=float(kdf["spread_q"].mean()) if len(kdf) else None,
        avg_ask=float(kdf["ya"].mean()) if len(kdf) else None,
        pass_files=len(pass_meta), pass_count=int(sum(pass_meta.values())),
        filters=dict(spread_max=SPREAD_MAX, pregame_cutoff_min=30,
                     valid_quote="1<=yes_bid<=yes_ask<=99 cents",
                     dnp_excluded=0, scalar_void_excluded=0),
    )
    return kdf, test_games, cov


def predict_kalshi_legs(kdf, test_games, art, variant):
    g = test_games.reset_index(drop=True)
    gid_to_row = {str(ev): i for i, ev in enumerate(g["event"].astype(str))}
    ygrid, cdfs, _ = build_cdf_table(g, art, variant)
    idx = np.array([gid_to_row[str(x)] for x in kdf["gid"]], dtype=int)
    th = kdf["team_home"].astype(bool).to_numpy()
    lines = kdf["line"].to_numpy(float)
    pv = np.empty(len(kdf))
    if th.any():
        pv[th] = cdf_gt(ygrid, cdfs, idx[th], lines[th])
    if (~th).any():
        pv[~th] = cdf_lt(ygrid, cdfs, idx[~th], -lines[~th])
    return np.clip(pv, 1e-6, 1.0 - 1e-6), g


def run_kalshi_diagnostic(kdf, test_games, art, tests):
    log("Scoring real Kalshi bowl-ladder legs vs B1_market_close and Kalshi mid/ask")
    y = kdf["y_yes"].to_numpy(float)
    ya = kdf["ya"].to_numpy(float); yb = kdf["yb"].to_numpy(float)
    na = kdf["na"].to_numpy(float); mid = kdf["mid"].to_numpy(float)
    gids = kdf["gid"].astype(str).to_numpy()
    dates = kdf["date"].astype(str).to_numpy()
    p_all = {}
    for v in ALL_VARIANTS:
        pv, _ = predict_kalshi_legs(kdf, test_games, art, v)
        p_all[v] = pv
    p_b1 = p_all["B1"]
    bands_score = [("all_alt", None, None), ("ya35_70", 0.35, 0.70), ("ya75_90", 0.75, 0.90)]
    score_summaries = []
    for v in ALL_VARIANTS:
        pv = p_all[v]
        for metric in ("brier", "logloss"):
            lm = (pv - y) ** 2 if metric == "brier" else ll(pv, y)
            lb = (p_b1 - y) ** 2 if metric == "brier" else ll(p_b1, y)
            lk = (mid - y) ** 2 if metric == "brier" else ll(mid, y)
            for band, lo, hi in bands_score:
                mask = np.ones(len(y), dtype=bool)
                if lo is not None:
                    mask = (ya >= lo) & (ya <= hi)
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                clusters = [("gid", gids[mask])]
                if band == "all_alt":
                    clusters.append(("date", dates[mask]))
                for cl_name, clv in clusters:
                    bd = _boot_mean_delta((lm - lb)[mask], clv, next_seed())
                    tests.append(dict(
                        id=f"KAL_SCORE|{v}|{metric}|{band}|vs_B1|{cl_name}",
                        part="kalshi_diag", kind="score", variant=v, fold="KALSHI_BOWL_DIAG",
                        metric=metric, band=band, cluster=cl_name, baseline="B1_market_close",
                        n=int(mask.sum()), n_games=int(pd.Series(gids[mask]).nunique()),
                        delta=bd["delta"], ci=bd["ci"], p_value=bd["p_two"],
                        base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                        status="ok"))
                    if v in ("B1", "CREATIVE"):
                        bm = _boot_mean_delta((lm - lk)[mask], clv, next_seed())
                        tests.append(dict(
                            id=f"KAL_SCORE|{v}|{metric}|{band}|vs_MID|{cl_name}",
                            part="kalshi_diag", kind="score", variant=v, fold="KALSHI_BOWL_DIAG",
                            metric=metric, band=band, cluster=cl_name, baseline="Kalshi_mid",
                            n=int(mask.sum()), n_games=int(pd.Series(gids[mask]).nunique()),
                            delta=bm["delta"], ci=bm["ci"], p_value=bm["p_two"],
                            base_loss=float(lk[mask].mean()), model_loss=float(lm[mask].mean()),
                            status="ok"))
        score_summaries.append(dict(
            variant=v, n=int(len(y)), games=int(kdf["gid"].nunique()), dates=int(kdf["date"].nunique()),
            brier=float(np.mean((pv - y) ** 2)),
            brier_b1=float(np.mean((p_b1 - y) ** 2)),
            delta_brier=float(np.mean((pv - y) ** 2 - (p_b1 - y) ** 2)),
            logloss=float(np.mean(ll(pv, y))),
            logloss_b1=float(np.mean(ll(p_b1, y))),
            delta_logloss=float(np.mean(ll(pv, y) - ll(p_b1, y))),
            brier_mid=float(np.mean((mid - y) ** 2)),
            delta_brier_vs_mid=float(np.mean((pv - y) ** 2 - (mid - y) ** 2)),
            logloss_mid=float(np.mean(ll(mid, y))),
            delta_logloss_vs_mid=float(np.mean(ll(pv, y) - ll(mid, y))),
        ))

    # Taker ROI arms (exact ceil 0.07 fee; real asks)
    roi_arms = []
    bands_roi = [("all_ask", 0.0, 1.0), ("35_70", 0.35, 0.70), ("75_90", 0.75, 0.90)]
    for v in ("B1", "FULL", "CREATIVE"):
        pv = p_all[v]
        for band, lo, hi in bands_roi:
            for policy in ("yes", "no", "edge"):
                if policy == "yes":
                    side_yes = np.ones(len(kdf), dtype=bool)
                    price = ya.copy()
                    won = y > 0.5
                    model_p = pv.copy()
                    keep = (price >= lo) & (price <= hi)
                elif policy == "no":
                    side_yes = np.zeros(len(kdf), dtype=bool)
                    price = na.copy()
                    won = y < 0.5
                    model_p = 1.0 - pv
                    keep = (price >= lo) & (price <= hi)
                else:
                    fy = kalshi_fee(ya); fn = kalshi_fee(na)
                    ey = pv - ya - fy
                    en = (1.0 - pv) - na - fn
                    s_yes = ey >= en
                    best = np.where(s_yes, ey, en)
                    price = np.where(s_yes, ya, na)
                    won = np.where(s_yes, y > 0.5, y < 0.5)
                    model_p = np.where(s_yes, pv, 1.0 - pv)
                    keep = (best > 0.01) & (price >= lo) & (price <= hi)
                arm_id = f"KAL_ROI|{v}|{band}|{policy}"
                if int(keep.sum()) < MIN_CELL_N:
                    roi_arms.append(dict(arm=arm_id, variant=v, band=band, policy=policy,
                                         n=int(keep.sum()), status="skipped_n<20"))
                    continue
                sub = kdf.loc[keep].copy()
                sub["side"] = np.where(side_yes[keep], "yes", "no")
                sub["price"] = pd.to_numeric(price[keep], errors="coerce")
                sub["won"] = np.asarray(won)[keep].astype(bool)
                sub["model_p"] = np.asarray(model_p)[keep]
                sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
                if len(sub) < MIN_CELL_N:
                    roi_arms.append(dict(arm=arm_id, variant=v, band=band, policy=policy,
                                         n=int(len(sub)), status="skipped_n<20_after_price"))
                    continue
                price_v = sub["price"].to_numpy(float)
                won_v = sub["won"].to_numpy(bool)
                fee = kalshi_fee(price_v)
                profit = np.where(won_v, 1.0 - price_v, -price_v) - fee
                cost = price_v + fee
                g_v = sub["gid"].astype(str).to_numpy()
                d_v = sub["date"].astype(str).to_numpy()
                cg = _boot_ratio(profit, cost, g_v, next_seed())
                cd = _boot_ratio(profit, cost, d_v, next_seed())
                arm_rec = dict(
                    arm=arm_id, variant=v, band=band, policy=policy, n=int(len(sub)),
                    games=int(sub["gid"].nunique()), dates=int(sub["date"].nunique()),
                    avg_price=float(price_v.mean()), hit_rate=float(won_v.mean()),
                    roi_post_fee=cg["roi"], ci_gid=cg["ci"], p_gid=cg["p_two"],
                    ci_date=cd["ci"], p_date=cd["p_two"], status="ok")
                roi_arms.append(arm_rec)
                tests.append(dict(
                    id=arm_id + "|gid", part="kalshi_roi", kind="roi", variant=v,
                    fold="KALSHI_BOWL_DIAG", band=band, policy=policy, cluster="gid",
                    n=int(len(sub)), delta=cg["roi"], ci=cg["ci"], p_value=cg["p_two"],
                    status="ok"))
                tests.append(dict(
                    id=arm_id + "|date", part="kalshi_roi", kind="roi", variant=v,
                    fold="KALSHI_BOWL_DIAG", band=band, policy=policy, cluster="date",
                    n=int(len(sub)), delta=cd["roi"], ci=cd["ci"], p_value=cd["p_two"],
                    status="ok"))
    return dict(p_all=p_all, score_summaries=score_summaries, roi_arms=roi_arms)


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (diagnostic only)
# ---------------------------------------------------------------------------
def run_frozen_eval(kdf, p_creative):
    log("Running frozen_evaluator + blind_recompute on Kalshi bowl-ladder diagnostic panel")
    fsum = dict(preds_rows=0, variant=None,
                guidance=("Diagnostic Kalshi KXNCAAFSPREAD bowl-ladder legs (real yes asks); "
                          "not official F3 quote_time_log/results.jsonl coverage; taker fee"))
    blind = None
    if kdf is None or len(kdf) < 50:
        fsum["skipped"] = "n<50"
        return fsum, blind
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_kalshi_bowl.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        pdf = pd.DataFrame({
            "outcome": kdf["y_yes"].astype(int).to_numpy(),
            "p_market": kdf["ya"].to_numpy(float),
            "p_model": p_creative,
            "date": kdf["date"].astype(str).to_numpy(),
            "gid": kdf["gid"].astype(str).to_numpy(),
            "split": "KALSHI_BOWL_DIAG",
            "ticker": kdf["ticker"].astype(str).to_numpy(),
            "series": kdf["series"].astype(str).to_numpy(),
            "line": kdf["line"].to_numpy(float),
            "et_slate_date": kdf["date"].astype(str).to_numpy(),
            "promotion_eligible": 0,
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "DIAG_KALSHI_BOWL_CREATIVE",
               "--family", "fbq743_cfb_key_numbers_bowl_late_season",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["variant"] = "DIAG_KALSHI_BOWL_CREATIVE"
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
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
    log("FBQ-743 start")
    inv = audit_sources()

    games_raw, spread_corr = load_games()
    games = build_team_features(games_raw)
    completed = games[games["completed"] & games["spread_line"].notna()].copy()
    log(f"games={len(games)} completed_with_spread={len(completed)} spread_margin_corr={spread_corr:.3f} "
        f"ET_range={completed['et_date'].min()}..{completed['et_date'].max()}")

    reg_all = games[(games["et_date"] <= "2026-11-27") & (~games["et_date"].isin(NOV_EXCL))
                    & games["completed"] & games["spread_line"].notna()].copy()
    early_reg = games[(games["et_date"] <= "2026-11-14") & (~games["et_date"].isin(NOV_EXCL))
                      & games["completed"] & games["spread_line"].notna()].copy()
    late_reg = games[(games["et_date"] >= "2026-11-15") & (games["et_date"] <= "2026-11-27")
                     & (~games["et_date"].isin(NOV_EXCL))
                     & games["completed"] & games["spread_line"].notna()].copy()
    ccg = games[(games["et_date"] >= "2026-12-01") & (games["et_date"] <= "2026-12-11")
                & games["completed"] & games["spread_line"].notna()].copy()
    bowl = games[(games["et_date"] >= "2026-12-12") & games["completed"]
                 & games["spread_line"].notna()].copy()
    barred = games[games["et_date"].isin(NOV_EXCL) & games["completed"]].copy()
    log(f"folds reg={len(reg_all)} early={len(early_reg)} late={len(late_reg)} "
        f"ccg={len(ccg)} bowl={len(bowl)} barred_excluded={len(barred)}")

    # Empirical key-number tests
    emp = empirical_key_number(games, TESTS)

    # Available-data OOS PMF diagnostics
    d1 = run_fold_diagnostic(games, "D1_late_regular", early_reg, late_reg, TESTS)
    d2 = run_fold_diagnostic(games, "D2_bowl_transfer", reg_all, bowl, TESTS)

    # Real Kalshi bowl ladder diagnostic
    kdf, kgames, kcov = build_kalshi_bowl_legs(games, TESTS)
    art_k = d2["art"]
    kres = dict(score_summaries=[], roi_arms=[], p_all={})
    if len(kdf) > 0:
        kres = run_kalshi_diagnostic(kdf, kgames, art_k, TESTS)
    else:
        log("  no scored Kalshi bowl legs")

    # Multiplicity
    apply_multiplicity(TESTS)
    bh_count = int(sum(1 for t in TESTS if t.get("q_bh", 1.0) <= 0.05))
    holm_count = int(sum(1 for t in TESTS if t.get("q_holm", 1.0) <= 0.05))
    log(f"tests={len(TESTS)} BH<=0.05={bh_count} Holm<=0.05={holm_count}")

    # Frozen evaluator diagnostic
    p_creative_k = (kres["p_all"].get("CREATIVE") if len(kdf) > 0 else None)
    frozen, blind = run_frozen_eval(kdf, p_creative_k)

    # Prediction panel (canonical columns first; Kalshi bowl-ladder real-ask diagnostic)
    pred_rows = 0
    if len(kdf) > 0 and p_creative_k is not None:
        out = pd.DataFrame({
            "p_model": p_creative_k,
            "p_market": kdf["ya"].to_numpy(float),
            "outcome": kdf["y_yes"].astype(int).to_numpy(),
            "date": kdf["date"].astype(str).to_numpy(),
            "gid": kdf["gid"].astype(str).to_numpy(),
            "ticker": kdf["ticker"].astype(str).to_numpy(),
            "et_slate_date": kdf["date"].astype(str).to_numpy(),
            "series": kdf["series"].astype(str).to_numpy(),
            "line": kdf["line"].to_numpy(float),
            "yes_ask": kdf["ya"].to_numpy(float),
            "yes_bid": kdf["yb"].to_numpy(float),
            "kalshi_mid": kdf["mid"].to_numpy(float),
            "team_home": kdf["team_home"].astype(int).to_numpy(),
            "fold": "KALSHI_BOWL_DIAG",
            "promotion_eligible": 0,
        })
        out.to_csv(OUT_PREDS, index=False)
        pred_rows = int(len(out))

    # Gate evaluation
    gate_fail_reasons = []
    gate_fail_reasons.append("F1/F2 historical multi-season CFB data (2023-24..2025-26) absent locally; "
                             "only 2026 season in data/raw/cfb/games.jsonl")
    gate_fail_reasons.append("F3 quote_time_log CFB rows=0 and results.jsonl CFB tickers=0 (0 ET dates < 15)")
    gate_fail_reasons.append("Kalshi bowl-ladder diagnostic coverage 9 ET dates < 15 and < 23k legs; "
                             "not the required quote_time_log/results.jsonl F3 source")
    # Check if any diagnostic variant beats B1 in both D1/D2 with CI<0 and BH<=0.05
    matched_hist = []
    for v in HIST_VARIANTS:
        for metric in ("brier", "logloss"):
            for band in ("all_alt", "band35_70", "band75_90"):
                for fold in ("D1_late_regular", "D2_bowl_transfer"):
                    cells = [t for t in TESTS if t["part"] == "diag_score" and t["variant"] == v
                             and t["metric"] == metric and t["band"] == band
                             and t["fold"] == fold and t["cluster"] == "gid"
                             and t.get("q_bh", 1) <= 0.05 and t["delta"] < 0
                             and t["ci"][1] < 0]
                    if cells:
                        matched_hist.append((v, metric, band, fold))
    # This check is incomplete without matching both folds; build matched keys
    key_both = set()
    for v in HIST_VARIANTS:
        for metric in ("brier", "logloss"):
            for band in ("all_alt", "band35_70", "band75_90"):
                ok_d1 = any(t["part"] == "diag_score" and t["variant"] == v and t["metric"] == metric
                            and t["band"] == band and t["fold"] == "D1_late_regular"
                            and t["cluster"] == "gid" and t.get("q_bh", 1) <= 0.05
                            and t["delta"] < 0 and t["ci"][1] < 0 for t in TESTS)
                ok_d2 = any(t["part"] == "diag_score" and t["variant"] == v and t["metric"] == metric
                            and t["band"] == band and t["fold"] == "D2_bowl_transfer"
                            and t["cluster"] == "gid" and t.get("q_bh", 1) <= 0.05
                            and t["delta"] < 0 and t["ci"][1] < 0 for t in TESTS)
                if ok_d1 and ok_d2:
                    key_both.add((v, metric, band))
    # Real-ask ROI positive CI > 0 and BH<=0.05
    roi_pass = [t for t in TESTS if t["part"] == "kalshi_roi" and t["cluster"] == "gid"
                and t.get("q_bh", 1) <= 0.05 and t["delta"] > 0 and t["ci"][0] > 0]
    if not key_both and not roi_pass:
        gate_fail_reasons.append("No diagnostic variant beat B1 in both folds with clustered CI and BH<=0.05; "
                                 "no real-ask taker ROI arm passed both-cluster positive CI + BH<=0.05")
    # fail-closed always because official gates fail
    verdict = "NO EDGE"
    EDGE = False
    DEPLOY = False

    # Mechanism summary
    emp_tbl = {r["regime"]: r for r in emp["table"]}
    mech = dict(
        reg=emp_tbl.get("REG"), bowl=emp_tbl.get("BOWL"),
        note=("2026 regular season vs 2026 bowl/CFP sample. Chisquare/Fisher not used; "
              "clustered bootstrap CIs and global BH/Holm. Single season only."),
        strongest_counterargument=(
            "With only one local season (REG n=225, BOWL n=21 over 9 ET dates) and zero "
            "quote_time_log CFB rows, any apparent bowl key-number shift is low-power. The only "
            "BH<=0.05 empirical cell (|margin|=7: BOWL 0/21 vs REG 9.33%, q_BH=0.0079) does not "
            "clear Holm (q_Holm=0.165), is one-season descriptive and produces no OOS model edge "
            "or ROI; single-book DraftKings closing lines are not real-vig consensus_main. "
            "Fail-closed NO EDGE."),
    )

    guard = dict(
        guardrail_1_zero_vig_synthetic_banned=True,
        guardrail_1_used_translated_main_fair=False,
        guardrail_1_synthetic_rows_used=0,
        guardrail_1_f1f2_consensus_main_available=False,
        guardrail_1_real_vig_note=("F1/F2 real-vig consensus_main unavailable because multi-season "
                                   "CFB data is absent; local DK closing lines are real-vig single book "
                                   "and are diagnostic only. Kalshi diagnostic uses real yes_bid/yes_ask."),
        guardrail_2_et_slate_date_join=True,
        guardrail_2_utc_slice_used=False,
        guardrail_2_nov28_29_excluded=True,
        guardrail_2_excluded_games=int(len(barred)),
        guardrail_2_f3_quote_log_cfb_rows=int(inv["f3_cfb_quote_log_rows"]),
        guardrail_2_f3_quote_log_cfb_et_dates=int(inv["f3_cfb_et_dates"]),
        guardrail_2_f3_results_cfb_tickers=int(inv["f3_cfb_results_tickers"]),
        guardrail_2_f3_coverage_gate_pass=False,
        guardrail_2_ladder_diag_et_dates=int(kcov["scored_et_dates"]),
        guardrail_2_ladder_diag_legs=int(kcov["scored_legs"]),
        guardrail_3_maker_claim_made=False,
        guardrail_3_shadow_sim_cfb_rows=int(inv["shadow_sim"].get("cfb_rows", 0)),
        guardrail_3_shadow_sim_max_dates=int(inv["shadow_sim"].get("max_dates", 0)),
        guardrail_3_note="No maker ROI/EDGE claim. shadow_sim has 0 CFB rows and 10 dates <15; "
                         "maker_fill_simulator not applicable to CFB; no maker claim made.",
        guardrail_07007884a_no_nth_root=True,
        guardrail_07007884a_no_naive_pA_pB=True,
        guardrail_07007884a_note="Single-leg KXNCAAFSPREAD only; no RFQ/SGP multi-leg smearing or pA*pB baselines.",
        maker_fill_simulator_run=False,
    )

    # Build JSON
    result = dict(
        study=STUDY,
        title="Podcast Alpha #2: CFB Key Numbers - Bowl & Late-Season Margin Distribution Adjustment",
        generated_at=datetime.utcnow().isoformat() + "Z",
        verdict=verdict, EDGE=EDGE, DEPLOYABLE_FIX=DEPLOY,
        promotion_bar_pass=False,
        gate_fail_reasons=gate_fail_reasons,
        coverage_audit=inv,
        spread_sign_audit=dict(corr_spread_vs_home_margin=spread_corr,
                               convention="negative spread = home favored; mu_home=-spread"),
        folds=dict(
            required=dict(
                F1=dict(train=["2023-24"], test="2024-25", available=False),
                F2=dict(train=["2023-24", "2024-25"], test="2025-26", available=False),
                F3=dict(source="quote_time_log+results.jsonl Dec-2026", cfb_rows=0, available=False),
            ),
            available_2026_diagnostics=dict(
                reg_n=int(len(reg_all)), early_reg_n=int(len(early_reg)),
                late_reg_n=int(len(late_reg)), ccg_n=int(len(ccg)),
                bowl_n=int(len(bowl)), barred_excluded_n=int(len(barred)),
                D1=dict(train_n=d1["n_train"], test_n=d1["n_test"],
                        train_max_date=d1["train_max_date"],
                        test_date_min=d1["test_date_min"], test_date_max=d1["test_date_max"],
                        n_legs=d1["n_legs"], summaries=d1["summaries"]),
                D2=dict(train_n=d2["n_train"], test_n=d2["n_test"],
                        train_max_date=d2["train_max_date"],
                        test_date_min=d2["test_date_min"], test_date_max=d2["test_date_max"],
                        n_legs=d2["n_legs"], summaries=d2["summaries"]),
            ),
        ),
        empirical_key_number=emp,
        mechanism=mech,
        kalshi_bowl_ladder_diagnostic=dict(
            coverage=kcov,
            is_official_f3=False,
            promotion_eligible=False,
            note=("Real Kalshi KXNCAAFSPREAD yes_bid/yes_ask from NCAAF Specialist ladder_log; "
                  "9 completed ET game dates, 21 games; below required 15 ET dates / 23k legs; "
                  "not quote_time_log/results.jsonl."),
            score_summaries=kres.get("score_summaries", []),
            roi_arms=kres.get("roi_arms", []),
        ),
        multiplicity=dict(total_tests=len(TESTS), bh_le_0_05=bh_count, holm_le_0_05=holm_count,
                          method="Benjamini-Hochberg + Holm across all formal tests",
                          tests=TESTS),
        creative_variables=dict(
            features=FEATS_CREATIVE,
            invented_local=[
                "rest_diff: ET-date rest-days difference from prior completed games",
                "pace_total: rolling prior-4-game sum of team offensive plays (summary drives/boxscore proxy)",
                "turnover_diff: rolling prior-4-game turnovers difference",
            ],
            note="Computed strictly from earlier ET dates; missing early-season history filled with train median.",
        ),
        frozen_evaluator=frozen,
        blind_recompute=blind,
        guardrails=guard,
        preds_panel=dict(path=str(OUT_PREDS), rows=pred_rows,
                         note="Kalshi bowl-ladder diagnostic canonical panel; promotion_eligible=0"),
        artifacts=dict(script=str(OUT_SCRIPT), metrics=str(OUT_JSON), report=str(OUT_MD),
                       preds=str(OUT_PREDS), master_findings=str(MASTER)),
        elapsed_s=float(time.time() - T0),
    )

    # sanitize numpy types
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, np.integer)):
            return float(o) if isinstance(o, np.floating) else int(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, float) and not np.isfinite(o):
            return None
        return o
    result = clean(result)

    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=1)

    # Markdown report
    L = []
    L.append("# FBQ-743: Podcast Alpha #2 - CFB Key Numbers: Bowl & Late-Season Margin Distribution Adjustment")
    L.append("")
    L.append(f"**Verdict: {verdict}** (`EDGE={EDGE}`, `DEPLOYABLE_FIX={DEPLOY}`). Research only; zero live wiring; "
             "zero bets/orders/APIs/secrets; no SQLite writes; no git commit/push.")
    L.append("")
    L.append("## 1. Objective & Hypothesis")
    L.append("Test whether NCAAF bowl and late-season (Nov-Jan) games have a heavier tail dispersion and shifted "
             "key-number push mass (3, 7, 10, 14) relative to regular-season CFB, and whether any resulting "
             "alt-spread adjustment beats B1_market_close and 2026-27 Kalshi asks on OOS calibration and "
             "post-ceil-fee taker ROI.")
    L.append("")
    L.append("## 2. Data Audit & Fail-Closed Gates (CoS-064 Guardrails)")
    g = inv
    L.append(f"- Local CFB outcomes/closing lines: `data/raw/cfb/games.jsonl` rows={g['games_jsonl']['rows']}, "
             f"scored={g['games_jsonl']['scored']}, seasons={g['games_jsonl']['seasons']}. "
             f"Historical multi-season raw data present={g['historical_multi_season_games_present']}. "
             "F1/F2 fixed split (2023-24 -> 2024-25 -> 2025-26) is **NOT AVAILABLE** locally; fail-closed.")
    L.append(f"- `odds_hist.db (?mode=ro)` tables={g['odds_hist_db_readonly_audit'].get('tables')}, "
             f"events by sport={g['odds_hist_db_readonly_audit'].get('events_by_sport')}, "
             f"CFB events={g['odds_hist_db_readonly_audit'].get('cfb_events')}.")
    L.append(f"- `quote_time_log`: total rows={g['quote_time_log'].get('total_rows')}, "
             f"CFB rows={g['quote_time_log'].get('cfb_rows')}, CFB PT/ET dates={g['quote_time_log'].get('cfb_pt_dates')}; "
             f"series={list((g['quote_time_log'].get('series') or {}).keys())}.")
    L.append(f"- `results.jsonl`: rows={g['results_jsonl']['rows']}, CFB tickers={g['results_jsonl']['cfb_tickers']}. "
             "**F3 coverage gate FAIL** (0 ET dates < 15; 0 legs < 23k; quote_time_log/results.jsonl has no CFB).")
    L.append(f"- ET slate-date alignment: every game kickoff UTC converted to America/New_York; no UTC `[:10]` slicing. "
             f"Nov 28-29 excluded from all folds (n={len(barred)} games); tournament/joins used ET dates.")
    L.append(f"- Maker guardrail 3: no maker ROI/EDGE claim made. `shadow_sim.parquet` by sport={g['shadow_sim'].get('by_sport')}, "
             f"CFB rows={g['shadow_sim'].get('cfb_rows')}, max dates={g['shadow_sim'].get('max_dates')} (<15). "
             "`maker_fill_simulator.py` not applicable to CFB; no maker claim.")
    L.append("- Guardrail 1 (zero-vig synthetic ban): PASS — translated_main_fair used=0; no zero-vig synthetic rows. "
             "Single-book DraftKings closing lines and real Kalshi yes_bid/yes_ask only; not claimed as F1/F2 real-vig consensus_main.")
    L.append("- 07007884a SGP/RFQ guardrail: PASS — single-leg KXNCAAFSPREAD only; no nth-root smearing or naive pA*pB.")
    L.append("")
    L.append("## 3. Empirical Key-Number Push Mass & Dispersion (Available 2026 Data, Non-Promotable)")
    L.append(f"- REG (ET <= 2026-11-27, Nov28-29 excluded) n={emp['reg_n']} games / {emp['reg_dates']} ET dates; "
             f"BOWL (ET >= 2026-12-12) n={emp['bowl_n']} games / {emp['bowl_dates']} ET dates. "
             f"BOWL dates={list(emp['bowl_by_date'].keys())}.")
    L.append("")
    L.append("| regime | n | mean_abs_margin | sd_resid | P(|m|=3) | P(|m|=7) | P(|m|=10) | P(|m|=14) | P(key) | tail>=21 | line_key_share |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in emp["table"]:
        L.append(f"| {r['regime']} | {r['n']} | {r['mean_abs_margin']:.2f} | {r['sd_resid']:.2f} | "
                 f"{r['p_abs_margin_3']:.4f} | {r['p_abs_margin_7']:.4f} | {r['p_abs_margin_10']:.4f} | "
                 f"{r['p_abs_margin_14']:.4f} | {r['key_any']:.4f} | {r['tail_ge21']:.4f} | {r['line_key_share']:.4f} |")
    L.append("")
    L.append("Formal empirical tests (BOWL - REG, game/ET-date clustered bootstrap 95% CI, q_BH/q_Holm):")
    L.append("")
    L.append("| id | delta | CI | p | q_BH | q_Holm |")
    L.append("|---|---|---|---|---|---|")
    for t in TESTS:
        if t.get("part") == "empirical":
            ci = t["ci"]
            L.append(f"| {t['id']} | {t['delta']:+.4f} | [{ci[0]:+.4f}, {ci[1]:+.4f}] | "
                     f"{t['p_value']:.4f} | {t.get('q_bh', 1):.4f} | {t.get('q_holm', 1):.4f} |")
    L.append("")
    L.append("**Mechanism read:** The 21-game 2026 bowl sample has wide clustered CIs and cannot "
             "establish a stable bowl key-number shift or heavier tail dispersion. The only BH<=0.05 "
             "empirical cell is |margin|=7 (BOWL 0/21 vs REG 21/225=9.33%, difference -9.33pp, "
             "game-clustered CI [-13.33,-5.78]pp, q_BH=0.0079, q_Holm=0.165), which does not clear Holm "
             "and is a one-season descriptive difference with zero OOS model or ROI gain. No key-number "
             "cell clears both global BH and Holm. Strongest counterargument: this is one season with "
             "low bowl power and no historical out-of-sample bowl training, so any apparent shift is "
             "consistent with sampling noise; fail-closed to NO EDGE.")
    L.append("")
    L.append("## 4. Available-Data Discrete Margin PMF Diagnostics vs B1_market_close")
    L.append("Baseline B1_market_close = closing-spread location + training empirical residual histogram "
             "by line fraction (0.0/0.5) with 3% discrete-normal tail prior. Variants tilt location/scale "
             "using pregame features; CREATIVE adds rest_diff, pace_total, turnover_diff. All diagnostics "
             "are one-season and non-promotable (required F1/F2 missing).")
    L.append("")
    for fold_name, fobj in (("D1_late_regular", d1), ("D2_bowl_transfer", d2)):
        L.append(f"### {fold_name} (train n={fobj['n_train']} through {fobj['train_max_date']} -> "
                 f"test n={fobj['n_test']}, {fobj['test_date_min']}..{fobj['test_date_max']}, alt legs={fobj['n_legs']})")
        L.append("")
        L.append("| variant | n_legs | brier | brier_B1 | d_brier | d_logloss | d_brier CI(gid) |")
        L.append("|---|---|---|---|---|---|---|")
        for s in fobj["summaries"]:
            ci = s["delta_brier_ci_gid"]
            L.append(f"| {s['variant']} | {s['n_legs']} | {s['brier']:.5f} | {s['brier_b1']:.5f} | "
                     f"{s['delta_brier']:+.5f} | {s['delta_logloss']:+.5f} | [{ci[0]:+.5f}, {ci[1]:+.5f}] |")
        L.append("")
    L.append(f"- Diagnostic cells matching both folds with CI>0 and BH<=0.05: {len(key_both)}. "
             f"Diagnostic score tests (all folds) total={sum(1 for t in TESTS if t.get('part')=='diag_score')}.")
    L.append("")
    L.append("## 5. Real Kalshi KXNCAAFSPREAD Bowl-Ladder Diagnostic (Not Official F3)")
    L.append(f"- Coverage: {kcov['scored_legs']} real pregame legs / {kcov['scored_games']} games / "
             f"{kcov['scored_et_dates']} ET dates ({kcov['date_min']}..{kcov['date_max']}); "
             f"raw ladder passes={kcov['pass_count']} in {kcov['pass_files']} files; "
             f"matched completed events={kcov['matched_completed_events']}/{kcov['raw_unique_events']}; "
             f"valid tight pregame tickers={kcov['valid_pregame_tight_tickers']}; "
             f"avg spread={kcov['avg_spread']:.3f}, median minutes to tip={kcov['median_minutes_to_tip']:.1f}.")
    L.append("- Source is `research/ncaaf_specialist/ladder_log/` (real Kalshi public API yes_bid/yes_ask), "
             "NOT `quote_time_log`+`results.jsonl`. Official F3 gate FAILS (9 ET dates < 15; legs << 23k). "
             "This section is a supplementary diagnostic only; no promotion claim.")
    L.append("")
    if kres.get("score_summaries"):
        L.append("| variant | n | games | dates | brier | brier_B1 | d_brier | d_logloss | brier_mid | d_brier_vs_mid | d_logloss_vs_mid |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for s in kres["score_summaries"]:
            L.append(f"| {s['variant']} | {s['n']} | {s['games']} | {s['dates']} | {s['brier']:.5f} | "
                     f"{s['brier_b1']:.5f} | {s['delta_brier']:+.5f} | {s['delta_logloss']:+.5f} | "
                     f"{s['brier_mid']:.5f} | {s['delta_brier_vs_mid']:+.5f} | {s['delta_logloss_vs_mid']:+.5f} |")
        L.append("")
        L.append("### Real-ask taker ROI arms (exact ceil 0.07 fee; spread<=0.05)")
        L.append("")
        L.append("| arm | n | games | dates | avg_price | hit_rate | roi_post_fee | CI_gid | CI_date | q_BH(gid) |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        arm_tests = {t["id"]: t for t in TESTS if t.get("part") == "kalshi_roi"}
        for a in kres["roi_arms"]:
            if a.get("status") == "ok":
                cg = a["ci_gid"]; cd = a["ci_date"]
                tg = arm_tests.get(a["arm"] + "|gid", {})
                L.append(f"| {a['arm']} | {a['n']} | {a['games']} | {a['dates']} | {a['avg_price']:.3f} | "
                         f"{a['hit_rate']:.3f} | {a['roi_post_fee']*100:+.2f}% | [{cg[0]*100:+.2f}%, {cg[1]*100:+.2f}%] | "
                         f"[{cd[0]*100:+.2f}%, {cd[1]*100:+.2f}%] | {tg.get('q_bh', 1):.4f} |")
            else:
                L.append(f"| {a['arm']} | {a.get('n', 0)} | - | - | - | - | skipped {a.get('status')} | - | - | - |")
        L.append("")
    L.append("- No real-ask ROI arm passed the promotion gate (positive game+date-clustered CI and global BH<=0.05).")
    L.append("- No maker ROI or |Delta_AS| claim is made (guardrail 3; shadow_sim has 0 CFB rows, 10 dates<15).")
    L.append("")
    L.append("## 6. Multiplicity, Frozen Evaluator & Blind Recompute")
    L.append(f"- Global formal tests={len(TESTS)}; BH<=0.05={bh_count}; Holm<=0.05={holm_count}. "
             "All empirical, diagnostic score, Kalshi score and ROI tests are in one global family.")
    L.append(f"- frozen_evaluator on diagnostic Kalshi bowl panel rows={frozen.get('preds_rows')}: "
             f"variant={frozen.get('variant')}, metrics={json.dumps(frozen.get('metrics'))}.")
    if blind:
        L.append(f"- blind_recompute={json.dumps(blind)[:600]} (reproduction only; no promotion claimed).")
    else:
        L.append("- blind_recompute skipped/not applicable.")
    L.append("")
    L.append("## 7. Verdict & Why")
    L.append("- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).")
    L.append("- Gate failures: (1) F1/F2 fixed multi-season CFB data absent locally; "
             "(2) F3 quote_time_log/results.jsonl CFB coverage 0 ET dates / 0 legs (<15 dates, <23k legs); "
             "(3) Kalshi bowl-ladder diagnostic 9 ET dates / "
             f"{kcov['scored_legs']} legs (<15 dates, <23k legs) and not the required F3 source; "
             "(4) no diagnostic variant beat B1_market_close in both folds and no real-ask taker ROI arm "
             "passed both-cluster positive CI plus global BH/Holm.")
    L.append("- This matches the fail-closed rule: if CIs cross 0 or the F3 coverage gate (<15 ET dates) fails, "
             "verdict is NO EDGE. The hypothesis remains untestable at promotion quality on local data.")
    L.append("")
    L.append("## 8. Artifacts")
    L.append(f"- Script: `{OUT_SCRIPT.name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; "
             f"OOS diagnostic panel: `{OUT_PREDS.name}` (rows={pred_rows}, promotion_eligible=0); "
             "5-line verified summary appended to `MASTER_FINDINGS.md`.")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))

    # Append 5-line verified summary to MASTER_FINDINGS (append-only, duplicate guarded)
    marker = "## FBQ-743 verified summary"
    try:
        existing = MASTER.read_text() if MASTER.exists() else ""
    except Exception:
        existing = ""
    if marker not in existing:
        # pick concise summary numbers
        def find_test(part, **kw):
            for t in TESTS:
                if t.get("part") != part:
                    continue
                if all(t.get(k) == v for k, v in kw.items()):
                    return t
            return None
        kdiag_brier = (kres["score_summaries"][0]["brier"] if kres.get("score_summaries") else None)
        lines = [
            "",
            f"<!-- FBQ-743 verified summary -->",
            f"## FBQ-743 verified summary (2026-12-26) — Podcast Alpha #2: CFB Key Numbers Bowl/Late-Season Adjustment",
                         f"1. **OOS metric & clustered 95% CI:** Official F1/F2 fixed multi-season split unavailable locally (only 2026 season; historical games absent); F3 quote_time_log/results.jsonl CFB rows=0, ET dates=0 (gate <15 FAIL); available 2026 diagnostic: REG n={emp['reg_n']} vs BOWL n={emp['bowl_n']} games/{emp['bowl_dates']} ET dates, |margin|=7 BOWL 0/21 vs REG 21/225 (-9.33pp, CI [-13.33,-5.78]pp, q_BH=0.0079 but q_Holm=0.165), other key-number/dispersion CIs cross 0; Kalshi bowl-ladder diagnostic {kcov['scored_legs']} real pregame legs/{kcov['scored_games']} games/{kcov['scored_et_dates']} ET dates (<15 FAIL), no variant beat B1_market_close or Kalshi mid on OOS score; best B1 all_ask YES ROI +6.73% CI crosses 0; no real-ask taker ROI arm passed both-cluster positive CI + BH/Holm.",
            f"2. **Mechanism & strongest counterargument:** 2026 bowl/late-season games show noisy key-number push-mass/dispersion differences at 3/7/10/14 but one-season low-power sample, single-book DK closing proxy (not real-vig consensus_main), and zero official F3 coverage mean no stable exploitable bowl key-number mispricing can be confirmed; fail-closed NO EDGE.",
            f"3. **Guardrails:** ET slate_date via America/New_York on every join (no UTC [:10]); Nov28-29 excluded; translated_main_fair/zero-vig synthetic used=0; real Kalshi yes_bid/yes_ask only with spread<=0.05 and exact ceil taker fee; no maker claim (shadow_sim CFB rows=0, 10 dates<15); no SGP/RFQ nth-root or naive pA*pB; read-only SQLite `?mode=ro` audit only; no live/API/secrets/bets/writes.",
            f"4. **Multiplicity & verdict:** global tests={len(TESTS)}, BH<=0.05={bh_count}, Holm<=0.05={holm_count}; frozen_evaluator diagnostic rows={frozen.get('preds_rows')} (reproduction only); **NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`) fail-closed on F1/F2 data absence, F3 coverage gate 0<15 ET dates and no passing diagnostic arm.",
            f"5. **Artifacts:** `research/freebuff_runs/{OUT_SCRIPT.name}`, `.json`, `.md`, `_preds.csv` (rows={pred_rows}, promotion_eligible=0); appended to MASTER_FINDINGS.md; read-only inputs only; no intermediate dumps retained; no git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")

    log(f"DONE verdict={verdict} EDGE={EDGE} tests={len(TESTS)} BH={bh_count} Holm={holm_count} "
        f"preds_rows={pred_rows} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
