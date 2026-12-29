#!/usr/bin/env python3
"""FBQ-771: Live scoring hazards under foul bonus and substitutions.

Research only.  Read-only inputs.  No bets, no trading APIs, no live wiring,
no credential reads, no SQLite writes, no git push.  Outputs only under
research/freebuff_runs/.

Hypotheses
  H1 foul bonus: player scoring hazard changes when the opponent/own team is
     in the team-foul penalty (bonus).
  H2 bench state: player scoring hazard drops immediately after substitution
     and recovers on re-entry; modelling bench state improves remaining-stat
     forecasts.
  H3 late intentional fouling: late close-game regimes raise FT and turnover
     hazards; a competing-risk specification improves live predictions.

Data
  Historical prop panel: fs_nba_base.parquet (main lines) joined to
    fs_parlay_legs.parquet real-vig consensus_main YES rows (translated_main_fair
    is never used).
  PBP:
    2023-24, 2024-25: research/matchup_features/cos095b_impact/cache/
      play_by_play_2024.parquet / play_by_play_2025.parquet (rich parsed ESPN PBP)
    2025-26: data/nba_factors/summary_slim/*.json
    2026-27 (F3 Dec-2026): union of data/raw/nba_v2/summary/*.json,
      research/nba_specialist/blowout_mixture/cache/summary/*,
      research/live_game/forward/*/espn_summary/*
  F3 market: research/model_continuous/quote_time_log/log/snap_*.parquet
    joined by ticker to research/forward_tracker/results.jsonl (real Kalshi asks,
    spread<=0.05, latest valid pregame snapshot, ET slate dates, full 15+ date
    coverage; Nov 28-29 excluded).
  Auction audit: data/odds_hist.db opened read-only via ?mode=ro.
  Maker diagnostic: research/freebuff_runs/maker_fill_simulator.py against
    fbq404_work/shadow_sim.parquet (shadow_quotes.db 0 bytes; 10 ET dates <15 ->
    diagnostic only; no maker ROI/EDGE claim).

Outputs
  fbq771_prob_live_scoring_hazard_foul_bonus.py
  fbq771_prob_live_scoring_hazard_foul_bonus.json
  fbq771_prob_live_scoring_hazard_foul_bonus.md
  fbq771_prob_live_scoring_hazard_foul_bonus_preds.csv (kept only for
    EDGE/DEPLOYABLE FIX per disk hygiene, otherwise deleted after frozen checks)
  5-line append to MASTER_FINDINGS.md
"""
from __future__ import annotations

import gc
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
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(HERE))
try:
    import maker_fill_simulator as mfs  # noqa: E402
except Exception:  # pragma: no cover
    mfs = None

STEM = "fbq771_prob_live_scoring_hazard_foul_bonus"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq771_work"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

ET = ZoneInfo("America/New_York")
SEED = 7712026
B_BOOT = 1000
SPREAD_MAX = 0.0501
MID_LO, MID_HI = 0.05, 0.95
TAKER_RATE = 0.07
STUDY = "FBQ-771"
FAMILY = "fbq771_live_hazard"
BAD_MD = {"11-28", "11-29"}
GRID_STEP = 120
SEASONS = ["2023-24", "2024-25", "2025-26"]
SEASON_RICH = {
    "2023-24": ROOT / "research/matchup_features/cos095b_impact/cache/play_by_play_2024.parquet",
    "2024-25": ROOT / "research/matchup_features/cos095b_impact/cache/play_by_play_2025.parquet",
}
SLIM_DIR = ROOT / "data/nba_factors/summary_slim"
STATS = ["pts", "reb", "ast", "tpm"]
STAT_IDX = {s: i for i, s in enumerate(STATS)}
F3_SERIES_TO_STAT = {
    "KXNBAPTS": "pts",
    "KXNBAREB": "reb",
    "KXNBAAST": "ast",
    "KXNBA3PT": "tpm",
}

T0 = time.time()
TESTS = []


def log(*a):
    print("[%6.1fs]" % (time.time() - T0), *a, flush=True)


def rss_mb():
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"):
                return round(int(l.split()[1]) / 1024.0, 1)
    except Exception:
        pass
    return None


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def untracked_path(p: Path) -> Path:
    """No-overwrite guard: never overwrite a git-tracked report/json."""
    try:
        r = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
            capture_output=True, text=True)
        tracked = (r.returncode == 0)
    except Exception:
        tracked = p.exists()
    if not tracked:
        return p
    for i in range(2, 50):
        cand = p.with_name(f"{p.stem}_v{i}{p.suffix}")
        try:
            r2 = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(cand.relative_to(ROOT))],
                capture_output=True, text=True)
            tracked2 = (r2.returncode == 0)
        except Exception:
            tracked2 = cand.exists()
        if not tracked2:
            return cand
    raise RuntimeError("no untracked output path")


def parse_clock(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    if ":" in s:
        p = s.split(":")
        if len(p) != 2:
            return None
        try:
            return int(p[0]) * 60 + float(p[1])
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


def period_len(p):
    return 720.0 if p <= 4 else 300.0


def period_start(p):
    return 720.0 * (p - 1) if p <= 4 else 2880.0 + 300.0 * (p - 5)


def period_end(p):
    return 720.0 * min(p, 4) if p <= 4 else 2880.0 + 300.0 * (p - 4)


def norm_name(s):
    s = str(s or "").strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = s.replace(".", "").replace("'", "")
    return s


def num_str(x):
    if x is None:
        return None
    try:
        if pd.isna(x):
            return None
    except Exception:
        pass
    try:
        return str(int(float(x)))
    except Exception:
        s = str(x).strip()
        return s if s and s.lower() != "nan" else None


def kalshi_fee_taker(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    out = np.empty(m)
    out[order] = np.clip(vals, 0.0, 1.0)
    return out


def cluster_boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    clusters = pd.factorize(pd.Series(clusters).astype(str))[0]
    k = int(clusters.max()) + 1
    sums = np.bincount(clusters, weights=vals, minlength=k)
    cnts = np.bincount(clusters, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    means = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(means, [2.5, 97.5])
    p_pos = (1.0 + np.sum(means <= 0.0)) / (B + 1.0)
    return {
        "mean": float(vals.mean()) if len(vals) else None,
        "ci_lo": float(lo), "ci_hi": float(hi),
        "p_one_sided": float(min(1.0, p_pos)),
        "n_clusters": int(k), "B": int(B),
    }


def add_test(name, family, metric, dvals, gid, date, extra=None):
    dvals = np.asarray(dvals, dtype=float)
    ok = np.isfinite(dvals)
    dvals = dvals[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    if len(dvals) < 10:
        return
    bg = cluster_boot_mean(dvals, gid, B=B_BOOT, seed=SEED + len(TESTS))
    bd = cluster_boot_mean(dvals, date, B=B_BOOT, seed=SEED + 10000 + len(TESTS))
    rec = {
        "key": name, "family": family, "metric": metric,
        "n": int(len(dvals)), "mean_d": float(dvals.mean()),
        "ci_gid": [bg["ci_lo"], bg["ci_hi"]], "ci_date": [bd["ci_lo"], bd["ci_hi"]],
        "p_used": float(max(bg["p_one_sided"], bd["p_one_sided"])),
        "p_gid": bg["p_one_sided"], "p_date": bd["p_one_sided"],
        "n_gid": bg["n_clusters"], "n_date": bd["n_clusters"],
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)


# ---------------------------------------------------------------------------
# Historical prop panel + leak-free prior player rates
# ---------------------------------------------------------------------------
def prior_rates_for_panel(box, rows, use_same_season=True):
    """Compute leak-free player per-minute stat rates and minutes/game.

    rows: DataFrame with season, pid, date (ET date for the prop row).
    Prior pool = full prior seasons + same-season games strictly before date
    (same-season disabled for F3 frozen prior-season fit).
    """
    box = box.copy()
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box = box[box["min"].fillna(0) > 0].copy()
    for s in STATS:
        box[s] = pd.to_numeric(box[s], errors="coerce").fillna(0.0)
    box["min"] = pd.to_numeric(box["min"], errors="coerce").fillna(0.0)
    box["date_et"] = pd.to_datetime(box["date_et"]).dt.strftime("%Y-%m-%d")
    order = ["2023-24", "2024-25", "2025-26", "2026-27"]

    # full-season player totals
    se = box.groupby(["season_label", "pid"]).agg(
        min=("min", "sum"), pts=("pts", "sum"), reb=("reb", "sum"),
        ast=("ast", "sum"), tpm=("tpm", "sum"), games=("gid", "nunique")).reset_index()
    # league average per-minute rate and minutes per game by prior season pool
    league = box.groupby("season_label").agg(
        min=("min", "sum"), pts=("pts", "sum"), reb=("reb", "sum"),
        ast=("ast", "sum"), tpm=("tpm", "sum"), games=("gid", "nunique")).reset_index()
    tot_min = float(box["min"].sum())
    league_rate_all = {s: (float(box[s].sum()) / tot_min if tot_min > 0 else 0.0) for s in STATS}
    league_min_pg = 20.0

    # prior seasons full sums keyed by target season
    prior_season_tot = {}
    for i, target in enumerate(order):
        psum = {s: 0.0 for s in STATS}
        pmin = 0.0
        pgames = 0.0
        ok = se[se["season_label"].isin(order[:i])]
        psum = {s: float(ok[s].sum()) if len(ok) else 0.0 for s in STATS}
        # per-player prior-season totals
        d = {}
        for r in ok.itertuples(index=False):
            d[r.pid] = (float(r.min), float(r.pts), float(r.reb), float(r.ast), float(r.tpm), float(r.games))
        prior_season_tot[target] = d

    # same-season daily prior sums
    daily = box.groupby(["season_label", "pid", "date_et"]).agg(
        min=("min", "sum"), pts=("pts", "sum"), reb=("reb", "sum"),
        ast=("ast", "sum"), tpm=("tpm", "sum"), games=("gid", "nunique")).reset_index()
    daily = daily.sort_values(["season_label", "pid", "date_et"])
    same_lookup = {}
    for (S, pid), g in daily.groupby(["season_label", "pid"], sort=False):
        g = g.sort_values("date_et")
        vals = g[["min", "pts", "reb", "ast", "tpm", "games"]].to_numpy(float)
        cum = np.vstack([np.zeros((1, 6)), np.cumsum(vals, axis=0)])
        dates = g["date_et"].to_numpy()
        # for each row date, prior = cum before that date (same date excluded)
        for j, dt in enumerate(dates):
            same_lookup[(S, pid, dt)] = tuple(cum[j].tolist())
    # For dates with multiple games? box dates unique per game; prop rows date matches box date.
    # Build unique (season,pid,date) keys in rows to index lookup
    out = []
    pseudo_min = 250.0
    pseudo_games = 10.0
    for r in rows.itertuples(index=False):
        S = str(r.season)
        pid = str(r.pid)
        dt = str(r.date)
        base = prior_season_tot.get(S, {}).get(pid)
        bm = float(base[0]) if base else 0.0
        bstat = np.array(base[1:5], dtype=float) if base else np.zeros(4)
        bg = float(base[5]) if base else 0.0
        if use_same_season and S in SEASONS:
            sm = same_lookup.get((S, pid, dt))
            if sm is not None:
                bm += sm[0]
                bstat = bstat + np.array(sm[1:5], dtype=float)
                bg += sm[5]
        rates = {}
        for k, s in enumerate(STATS):
            lr = league_rate_all[s]
            rates[s] = (bstat[k] + pseudo_min * lr) / (bm + pseudo_min) if (bm + pseudo_min) > 0 else lr
        min_pg = (bm + pseudo_games * league_min_pg) / (bg + pseudo_games) if (bg + pseudo_games) > 0 else league_min_pg
        out.append((pid, S, dt, rates, min_pg, bm, bg))
    return out


def load_hist_panel(box):
    log("loading historical prop panel (fs_nba_base + real-vig consensus_main)")
    cols = ["gid", "pid", "date_et", "season", "stat", "line", "nv_over", "po", "pu",
            "over", "actual", "min", "player", "team", "opp", "home",
            "rest_days", "b2b", "travel_miles", "tz_shift", "altitude_visitor",
            "p_pf36", "pf_actual", "pace_game", "blowout_proxy", "has_move",
            "move", "open_med", "max_span", "open_lead", "nbooks_all",
            "n_prior", "mean_stat", "min_mean", "p_min_lt24", "starter_pf", "posg_pf"]
    f = pd.read_parquet(HERE / "fs_nba_base.parquet", columns=cols)
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["pkey"] = f["player"].map(norm_name)
    f["player_key"] = f["pkey"]
    f["date"] = pd.to_datetime(f["date_et"]).dt.strftime("%Y-%m-%d")
    f = f[~f["date"].str[5:].isin(BAD_MD)].copy()
    f = f[f["stat"].isin(STATS)].copy()
    # real-vig consensus_main YES legs only; translated_main_fair never loaded
    pl = pd.read_parquet(HERE / "fs_parlay_legs.parquet",
                         columns=["sport", "season", "date", "gid", "player_key",
                                  "market", "side", "line", "alt_dist", "ask", "fair",
                                  "hit", "price_source"])
    raw_n = len(pl)
    trans_n = int((pl["price_source"] == "translated_main_fair").sum())
    p = pl[(pl["sport"] == "NBA") & (pl["price_source"] == "consensus_main") &
           (pl["side"] == "YES") & (pl["alt_dist"] == 0)].copy()
    p["pkey"] = p["player_key"].map(norm_name)
    p = p[["gid", "season", "market", "line", "ask", "fair", "hit", "pkey"]].rename(
        columns={"ask": "mkt_ask", "fair": "mkt_fair", "hit": "mkt_hit"})
    p["gid"] = p["gid"].astype(str)
    f = f.merge(p, left_on=["gid", "season", "stat", "line", "pkey"],
                right_on=["gid", "season", "market", "line", "pkey"], how="left")
    audit = {
        "fs_base_rows": int(len(f)),
        "parlay_rows_total": int(raw_n),
        "translated_main_fair_rows_present_in_source": trans_n,
        "translated_main_fair_rows_used": 0,
        "real_vig_consensus_main_yes_legs": int(len(p)),
        "matched_market_rows": int(f["mkt_fair"].notna().sum()),
        "unmatched_examples": int(f["mkt_fair"].isna().sum()),
    }
    f = f[f["mkt_fair"].notna() & f["mkt_hit"].isin([0, 1])].copy()
    # DNP exclusion and box merge
    b = box[["gid", "pid", "team", "starter", "dnp", "min", "pts", "reb", "ast", "tpm"]].copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b = b.rename(columns={"min": "min_box", "team": "team_box",
                          "starter": "starter_box", "dnp": "dnp_box",
                          "pts": "pts_box", "reb": "reb_box",
                          "ast": "ast_box", "tpm": "tpm_box"})
    f = f.merge(b, on=["gid", "pid"], how="left")
    before = len(f)
    f = f[f["min_box"].fillna(0) > 0].copy()
    f = f[f["dnp_box"].fillna(0) == 0].copy()
    audit["dnp_or_unmatched_rows_excluded"] = int(before - len(f))
    # home side from fs_nba_base home flag (1 = player's team home)
    f["side"] = np.where(pd.to_numeric(f["home"], errors="coerce").fillna(0) == 1, 0, 1).astype(int)
    f["starter"] = pd.to_numeric(f["starter_box"], errors="coerce").fillna(0).astype(float)
    # outcome
    f["y"] = f["over"].astype(int)
    f["threshold"] = np.floor(pd.to_numeric(f["line"], errors="coerce")).astype(int) + 1
    # p_market = real-vig consensus_main fair (YES over side)
    f["p_market_fair"] = pd.to_numeric(f["mkt_fair"], errors="coerce").clip(1e-6, 1 - 1e-6)
    f["p_market_ask"] = pd.to_numeric(f["mkt_ask"], errors="coerce").clip(1e-6, 1 - 1e-6)
    f = f.rename(columns={"mkt_ask": "market_ask", "mkt_fair": "market_fair"})
    # candidate pregame features (pregame, from fs_nba_base / DuckDB tables)
    f["c_fatigue_b2b_travel"] = (pd.to_numeric(f["b2b"], errors="coerce").fillna(0) *
                                 pd.to_numeric(f["travel_miles"], errors="coerce").fillna(0) / 1000.0)
    f["c_phys_prior_pf36"] = pd.to_numeric(f["p_pf36"], errors="coerce").fillna(0)
    f["c_market_steam_span"] = (pd.to_numeric(f["max_span"], errors="coerce").fillna(0) *
                                pd.to_numeric(f["has_move"], errors="coerce").fillna(0))
    f["c_market_open_lead"] = pd.to_numeric(f["open_lead"], errors="coerce").fillna(0)
    # prior rates
    pr = prior_rates_for_panel(box, f[["season", "pid", "date"]], use_same_season=True)
    prdf = pd.DataFrame(pr, columns=["pid", "season", "date", "rates", "prior_min_pg", "prior_min_sum", "prior_games"])
    # join in row order (pr built from f rows in same order)
    f["prior_min_pg"] = prdf["prior_min_pg"].to_numpy(float)
    rate_vals = []
    for rr, s in zip(prdf["rates"], f["stat"]):
        rate_vals.append(float(rr.get(s, 0.0)))
    f["prior_rate"] = np.asarray(rate_vals, dtype=float)
    f["stat_code"] = f["stat"].map(STAT_IDX)
    f["leg_id"] = f["gid"] + "|" + f["pid"].astype(str) + "|" + f["stat"] + "|" + f["line"].astype(str)
    f["season"] = f["season"].astype(str)
    audit["panel_rows"] = int(len(f))
    audit["by_season"] = {str(k): int(v) for k, v in f["season"].value_counts().sort_index().items()}
    audit["by_stat"] = {str(k): int(v) for k, v in f["stat"].value_counts().items()}
    audit["games"] = int(f["gid"].nunique())
    audit["dates"] = int(f["date"].nunique())
    audit["hit_rate"] = float(f["y"].mean())
    audit["oracle_actual_gt_line_match"] = float(((f["actual"] > f["line"]).astype(int) == f["y"]).mean())
    return f, audit


# ---------------------------------------------------------------------------
# F3 (Dec-2026) real Kalshi prop panel + quote_time_log coverage audit
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            v = r.get("result")
            if tk and v in ("yes", "no"):
                res[tk] = v
    return res


def full_summary_paths():
    paths = {}
    for pat in [str(ROOT / "data/raw/nba_v2/summary/*.json"),
                str(ROOT / "research/nba_specialist/blowout_mixture/cache/summary/*"),
                str(ROOT / "research/live_game/forward/*/espn_summary/*")]:
        for f in sorted(glob.glob(pat)):
            key = os.path.basename(f).split(".")[0]
            paths.setdefault(key, f)
    return paths


def load_json_any(path):
    if str(path).endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            return json.load(fh)
    with open(path) as fh:
        return json.load(fh)


def parse_boxscore_summary(obj):
    """Return dict pid -> info(team_abbr, team_id, starter, dnp, pts, reb, ast, tpm, name)
    plus team side map home/away."""
    hdr = obj.get("header") or {}
    comps = (hdr.get("competitions") or [{}])
    comp = comps[0] if comps else {}
    home_abbr = away_abbr = None
    home_id = away_id = None
    game_dt = comp.get("date")
    for c in comp.get("competitors") or []:
        tm = c.get("team") or {}
        ha = c.get("homeAway")
        ab = tm.get("abbreviation")
        tid = str(tm.get("id")) if tm.get("id") is not None else None
        if ab:
            ab = ab.upper()
        if ha == "home":
            home_abbr, home_id = ab, tid
        elif ha == "away":
            away_abbr, away_id = ab, tid
    players = {}
    for t in (obj.get("boxscore") or {}).get("players") or []:
        tm = t.get("team") or {}
        ab = (tm.get("abbreviation") or "").upper() or None
        tid = str(tm.get("id")) if tm.get("id") is not None else None
        for st in t.get("statistics") or []:
            names = st.get("names") or []
            for a in st.get("athletes") or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id")) if ath.get("id") is not None else None
                if not pid:
                    continue
                dd = dict(zip(names, a.get("stats") or []))
                def _int(x):
                    try:
                        return int(float(str(x)))
                    except Exception:
                        return 0
                def _min(x):
                    try:
                        return float(str(x).split(":")[0]) + (float(str(x).split(":")[1]) / 60.0 if ":" in str(x) else 0.0)
                    except Exception:
                        return 0.0
                tpm = 0
                try:
                    tpm = int(str(dd.get("3PT", "0-0")).split("-")[0])
                except Exception:
                    pass
                players[pid] = {
                    "team_abbr": ab, "team_id": tid, "starter": bool(a.get("starter")),
                    "dnp": bool(a.get("didNotPlay")), "min": _min(dd.get("MIN", 0)),
                    "pts": _int(dd.get("PTS", 0)), "reb": _int(dd.get("REB", 0)),
                    "ast": _int(dd.get("AST", 0)), "tpm": tpm,
                    "name": ath.get("displayName") or "",
                }
    return {
        "gid": str(hdr.get("id") or ""), "date": game_dt,
        "home_abbr": home_abbr, "away_abbr": away_abbr,
        "home_id": home_id, "away_id": away_id,
        "starters": {
            0: {p for p, v in players.items() if v["starter"] and v["team_abbr"] == home_abbr},
            1: {p for p, v in players.items() if v["starter"] and v["team_abbr"] == away_abbr},
        },
        "players": players,
    }


def load_f3_panel(results_map):
    log("auditing quote_time_log and building F3 Dec-2026 real-ask prop panel")
    con = duckdb.connect()
    snap_glob = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
    # global coverage audit (all sports/series) mirrors FBQ-739 guardrail
    q_glob = f"""
    SELECT count(*) n, count(distinct ticker) tickers,
           count(distinct ticker || '|' || side) legs,
           count(distinct strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d')) et_dates,
           min(game_start_utc) min_start, max(game_start_utc) max_start,
           sum(CASE WHEN ask_valid THEN 1 ELSE 0 END) valid_ask_rows,
           sum(CASE WHEN pregame THEN 1 ELSE 0 END) pregame_rows
    FROM read_parquet('{snap_glob}', union_by_name=true)
    """
    summ = con.execute(q_glob).fetchdf().to_dict("records")[0]
    # latest valid pregame ticker-side baseline across all sports (real asks)
    q_base = f"""
    WITH q AS (
      SELECT ticker, side, sport, bid, ask, ask_valid, game_start_utc, snapshot_ts_utc,
             (ask - bid) AS spread, (ask + bid) / 2.0 AS mid,
             timezone('America/New_York', cast(game_start_utc as timestamptz)) AS et_ts,
             row_number() OVER (PARTITION BY ticker, side ORDER BY cast(snapshot_ts_utc as timestamp) DESC) rn
      FROM read_parquet('{snap_glob}', union_by_name=true)
      WHERE ask_valid AND pregame AND bid > 0 AND ask < 1 AND bid <= ask
        AND (ask - bid) <= {SPREAD_MAX}
        AND (ask + bid) / 2.0 BETWEEN {MID_LO} AND {MID_HI}
    )
    SELECT ticker, side, sport, bid, ask, mid, spread,
           strftime(et_ts, '%Y-%m-%d') AS et_date
    FROM q WHERE rn = 1
    """
    base_all = con.execute(q_base).fetchdf()
    base_all["result"] = base_all["ticker"].map(results_map)
    base_all = base_all[base_all["result"].isin(["yes", "no"])].copy()
    base_all["y"] = np.where(
        ((base_all["side"] == "yes") & (base_all["result"] == "yes")) |
        ((base_all["side"] == "no") & (base_all["result"] == "no")), 1.0, 0.0)
    base_all = base_all[~base_all["et_date"].str[5:].isin(BAD_MD)]
    base_audit = {
        "n_legs": int(len(base_all)), "et_dates": int(base_all["et_date"].nunique()),
        "min_date": base_all["et_date"].min() if len(base_all) else None,
        "max_date": base_all["et_date"].max() if len(base_all) else None,
        "hit_rate": float(base_all["y"].mean()) if len(base_all) else None,
        "mean_mid": float(base_all["mid"].mean()) if len(base_all) else None,
        "mean_ask": float(base_all["ask"].mean()) if len(base_all) else None,
        "brier_mid": float(np.mean((base_all["mid"] - base_all["y"]) ** 2)) if len(base_all) else None,
        "brier_ask": float(np.mean((base_all["ask"] - base_all["y"]) ** 2)) if len(base_all) else None,
        "by_sport_legs": {str(k): int(v) for k, v in base_all.groupby("sport").size().items()},
    }
    # NBA prop rows
    q_prop = f"""
    WITH q AS (
      SELECT ticker, side, series, market_type, line, strike_type, game_id,
             player, team, ask, bid, mid, ask_valid, pregame,
             game_start_utc, snapshot_ts_utc, minutes_to_tip,
             (ask - bid) AS spread,
             row_number() OVER (PARTITION BY ticker, side ORDER BY cast(snapshot_ts_utc as timestamp) DESC) rn
      FROM read_parquet('{snap_glob}', union_by_name=true)
      WHERE sport = 'NBA' AND market_type LIKE 'prop%' AND ask_valid AND pregame
        AND bid > 0 AND ask < 1 AND bid <= ask
        AND (ask - bid) <= {SPREAD_MAX}
        AND (ask + bid) / 2.0 BETWEEN {MID_LO} AND {MID_HI}
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    d = con.execute(q_prop).fetchdf()
    con.close()
    d["game_id"] = d["game_id"].astype(str)
    d["series"] = d["series"].astype(str)
    d["stat"] = d["series"].map(F3_SERIES_TO_STAT)
    d = d[d["stat"].notna()].copy()
    d["result"] = d["ticker"].map(results_map)
    d["settled"] = d["result"].isin(["yes", "no"])
    d["y_yes"] = (d["result"] == "yes").astype(float)
    d["y_side"] = np.where(d["side"] == "yes", d["y_yes"], 1.0 - d["y_yes"])
    d["et_date"] = pd.to_datetime(d["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["date"] = d["et_date"]
    d = d[~d["date"].str[5:].isin(BAD_MD)].copy()
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d[d["line"].notna()].copy()
    d["threshold"] = np.floor(d["line"]).astype(int) + 1
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["mid"] = pd.to_numeric(d["mid"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    # map game summaries (names->pid, starters, DNP, actual stats)
    paths = full_summary_paths()
    box_maps = {}
    for gid in sorted(d["game_id"].unique()):
        if gid in paths:
            try:
                box_maps[gid] = parse_boxscore_summary(load_json_any(paths[gid]))
            except Exception:
                pass
    audit = {
        "quote_summary": {k: clean(v) for k, v in summ.items()},
        "baseline_latest_pregame_all_sports": base_audit,
        "nba_prop_rows_valid": int(len(d)),
        "nba_prop_tickers": int(d["ticker"].nunique()),
        "nba_prop_et_dates_all": int(d["date"].nunique()),
        "nba_prop_settled_rows_both_sides": int(d["settled"].sum()),
        "nba_prop_settled_dates": int(d.loc[d["settled"], "date"].nunique()),
        "nba_prop_settled_yes_rows": int(((d["side"] == "yes") & d["settled"]).sum()),
        "pbp_games_available": int(len(box_maps)),
    }
    # Keep settled rows only
    d = d[d["settled"]].copy()
    # Map player names -> pid and attach actual stats / DNP
    rows = []
    missing_player = 0
    missing_game = 0
    dnp_excluded = 0
    outcome_mismatch = 0
    maps_checked = 0
    name_map_cache = {}
    for r in d.itertuples(index=False):
        gid = str(r.game_id)
        bm = box_maps.get(gid)
        if bm is None:
            missing_game += 1
            continue
        team_s = str(r.team).upper() if isinstance(r.team, str) else ""
        key = (gid, norm_name(r.player), team_s)
        if key not in name_map_cache:
            cand = [pid for pid, v in bm["players"].items()
                    if norm_name(v["name"]) == norm_name(r.player) and
                    (not team_s or v["team_abbr"] == team_s)]
            name_map_cache[key] = cand[0] if len(cand) == 1 else None
        pid = name_map_cache[key]
        if pid is None:
            missing_player += 1
            continue
        info = bm["players"][pid]
        if info["dnp"] or info["min"] <= 0:
            dnp_excluded += 1
            continue
        actual = info[r.stat]
        over = 1.0 if actual > r.line else 0.0
        # verify Kalshi settlement agrees with box-score actual>line on YES side
        if r.side == "yes":
            maps_checked += 1
            if int(over) != int(r.y_side):
                outcome_mismatch += 1
        side = 0 if info["team_abbr"] == bm["home_abbr"] else 1
        rows.append({
            "ticker": r.ticker, "side": r.side, "pid": pid, "gid": gid,
            "date": r.date, "season": "2026-27", "stat": r.stat,
            "line": float(r.line), "threshold": int(r.threshold),
            "actual": float(actual), "y_over": float(over), "y_side": float(r.y_side),
            "ask": float(r.ask), "mid": float(r.mid), "bid": float(r.bid),
            "spread": float(r.spread), "player": r.player, "team": info["team_abbr"],
            "side_ha": int(side), "starter": float(info["starter"]),
            "starter_box": int(info["starter"]), "dnp_box": int(info["dnp"]),
            "min_box": float(info["min"]),
            "player_key": norm_name(r.player), "pkey": norm_name(r.player),
            "snapshot_ts_utc": r.snapshot_ts_utc,
            "game_start_utc": r.game_start_utc,
        })
    f3 = pd.DataFrame(rows)
    audit["name_map_missing_player_rows"] = int(missing_player)
    audit["missing_game_rows"] = int(missing_game)
    audit["dnp_excluded_rows"] = int(dnp_excluded)
    audit["settlement_vs_box_mismatch_rows"] = int(outcome_mismatch)
    audit["settlement_vs_box_checked_yes_rows"] = int(maps_checked)
    # Main line selection per (game, stat, player): closest to 0.5 mid on YES side
    yes = f3[f3["side"] == "yes"].copy()
    if len(yes):
        yes["dist"] = (yes["mid"] - 0.5).abs()
        idx = yes.groupby(["gid", "stat", "pid"])["dist"].idxmin()
        main_tickers = set(yes.loc[idx, "ticker"])
        f3["is_main_line"] = f3["ticker"].isin(main_tickers)
    else:
        f3["is_main_line"] = False
    f3["p_market_fair"] = f3["mid"].clip(1e-6, 1 - 1e-6)
    f3["p_market_ask"] = f3["ask"].clip(1e-6, 1 - 1e-6)
    f3["market_ask"] = f3["ask"]
    f3["market_fair"] = f3["mid"]
    f3["y"] = f3["y_side"]
    f3["stat_code"] = f3["stat"].map(STAT_IDX)
    f3["leg_id"] = f3["ticker"] + "|" + f3["side"]
    f3["c_fatigue_b2b_travel"] = 0.0
    f3["c_phys_prior_pf36"] = 0.0
    f3["c_market_steam_span"] = 0.0
    f3["c_market_open_lead"] = 0.0
    audit["settled_rows_after_mapping"] = int(len(f3))
    audit["settled_yes_rows_after_mapping"] = int((f3["side"] == "yes").sum())
    audit["settled_dates_after_mapping"] = int(f3["date"].nunique())
    audit["main_line_yes_rows"] = int((f3["is_main_line"] & (f3["side"] == "yes")).sum())
    audit["main_line_dates"] = int(f3.loc[f3["is_main_line"] & (f3["side"] == "yes"), "date"].nunique())
    audit["games"] = int(f3["gid"].nunique())
    audit["session_note"] = "quote_time_log is pregame only; no live executable prop quotes in F1/F2/F3; no live ROI claim"
    return f3, audit


# ---------------------------------------------------------------------------
# PBP parsing helpers -> standardized event lists per game
# ---------------------------------------------------------------------------
RICH_COLS = [
    "game_id", "game_play_number", "period_number", "clock_display_value",
    "home_score", "away_score", "home_team_id", "away_team_id",
    "home_team_abbrev", "away_team_abbrev", "team_id", "type_text", "text",
    "scoring_play", "score_value", "shooter_player_id", "athlete_id_1",
    "rebound_player_id", "assist_player_id", "turnover_player_id",
    "foul_player_id", "is_foul", "is_offensive_foul", "is_technical",
    "is_substitution", "sub_in_player_id", "sub_out_player_id",
    "is_field_goal", "is_made_shot", "is_missed_shot", "is_free_throw",
    "shooting_play", "points_attempted", "shot_distance", "is_rebound",
    "is_turnover", "is_live_ball_turnover", "is_three_point_attempt" if False else "shot_family",
]


def parse_events_rich(g):
    """g: DataFrame slice already sorted by game_play_number for one gid."""
    ev = []
    prev_h = prev_a = 0
    for r in g.itertuples(index=False):
        per = int(r.period_number) if pd.notna(r.period_number) else 1
        clk = parse_clock(r.clock_display_value)
        if clk is None:
            continue
        el = period_start(per) + (period_len(per) - clk)
        tm = num_str(r.team_id)
        hid = num_str(r.home_team_id)
        aid = num_str(r.away_team_id)
        side = 0 if (tm is not None and tm == hid) else (1 if (tm is not None and tm == aid) else -1)
        h = float(r.home_score) if pd.notna(r.home_score) else prev_h
        a = float(r.away_score) if pd.notna(r.away_score) else prev_a
        prev_h, prev_a = h, a
        typ = str(r.type_text or "")
        tl = typ.lower()
        txt = str(r.text or "")
        xl = txt.lower()
        score = None
        if bool(r.scoring_play) and pd.notna(r.score_value) and float(r.score_value) > 0:
            pid = num_str(r.shooter_player_id) if pd.notna(r.shooter_player_id) else num_str(r.athlete_id_1)
            if pid:
                pts = int(float(r.score_value))
                is_ft = bool(r.is_free_throw)
                is3 = (pts == 3) and (not is_ft)
                score = (pid, pts, is3, is_ft)
        reb_pid = num_str(r.rebound_player_id) if pd.notna(r.rebound_player_id) else None
        ast_pid = num_str(r.assist_player_id) if pd.notna(r.assist_player_id) else None
        foul_pid = num_str(r.foul_player_id) if pd.notna(r.foul_player_id) else None
        foul_flag = bool(r.is_foul) and not bool(r.is_offensive_foul) and not bool(r.is_technical) and "turnover" not in tl
        sub_in = num_str(r.sub_in_player_id) if pd.notna(r.sub_in_player_id) else None
        sub_out = num_str(r.sub_out_player_id) if pd.notna(r.sub_out_player_id) else None
        is_sub = bool(r.is_substitution) and sub_in is not None and sub_out is not None
        is_ft = bool(r.is_free_throw)
        fga = bool(r.shooting_play) and (not is_ft)
        fga_pts = 0
        if fga and score is not None and not score[3]:
            fga_pts = score[1]
        is3a = False
        dist = None
        try:
            dist = float(r.shot_distance) if pd.notna(r.shot_distance) else None
        except Exception:
            pass
        if fga:
            pts_att = None
            try:
                pts_att = int(float(r.points_attempted)) if pd.notna(r.points_attempted) else None
            except Exception:
                pass
            is3a = (pts_att == 3) or ("three" in xl) or (dist is not None and dist >= 23.5)
        xp = 1.08 if is3a else (1.8 if (dist is not None and dist <= 4) or any(k in tl for k in ("layup", "dunk", "tip", "putback")) else 1.0)
        fta = is_ft and ("free throw" in tl or "free throw" in xl)
        tov = ("turnover" in tl) and ("offensive foul turnover" not in tl)
        live_tov = tov and ("steals" in xl)
        ev.append((el, per, clk, side, h, a, typ, txt, score, reb_pid, ast_pid,
                   foul_pid, foul_flag, is_sub, sub_in, sub_out,
                   fga, fga_pts, is3a, xp, fta, tov, live_tov))
    return ev


def parse_events_slim(o):
    ev = []
    ph = pa = 0
    home_id = away_id = None
    for c in o.get("competitors") or []:
        tid = str(c.get("id")) if c.get("id") is not None else None
        if c.get("homeAway") == "home":
            home_id = tid
        elif c.get("homeAway") == "away":
            away_id = tid
    for pl in o.get("plays") or []:
        try:
            per = int(pl.get("p"))
        except Exception:
            continue
        clk = parse_clock(pl.get("c"))
        if clk is None:
            continue
        el = period_start(per) + (period_len(per) - clk)
        tm = str(pl.get("tm")) if pl.get("tm") is not None else None
        side = 0 if (tm is not None and tm == home_id) else (1 if (tm is not None and tm == away_id) else -1)
        h = float(pl.get("h")) if pl.get("h") is not None else ph
        a_ = float(pl.get("a")) if pl.get("a") is not None else pa
        dh, da = h - ph, a_ - pa
        ph, pa = h, a_
        typ = str(pl.get("t") or "")
        txt = str(pl.get("x") or "")
        tl, xl = typ.lower(), txt.lower()
        ath = [str(x) for x in (pl.get("ath") or []) if x is not None]
        score = None
        if "make" in xl and ath:
            diff = dh if dh > 0 else da
            is_ft = ("free throw" in tl) or ("free throw" in xl)
            if diff not in (1.0, 2.0, 3.0):
                if is_ft:
                    diff = 1.0
                else:
                    m = re.search(r"(\d+)-foot", xl)
                    dist = float(m.group(1)) if m else 99.0
                    diff = 3.0 if ("three" in xl or dist >= 23.5) else 2.0
            pts = int(diff)
            is3 = (pts == 3) and (not is_ft)
            score = (ath[0], pts, is3, is_ft)
        reb_pid = ath[0] if ("rebound" in tl and "rebound" in xl and "team rebound" not in xl and ath) else None
        ast_pid = ath[1] if ("assists)" in xl and "make" in xl and len(ath) >= 2) else None
        foul_pid = ath[0] if ("foul" in tl and "offensive" not in tl and "technical" not in tl and ath) else None
        foul_flag = ("foul" in tl and "offensive" not in tl and "technical" not in tl and
                     "turnover" not in tl and "technical" not in xl)
        is_sub = (tl == "substitution" and len(ath) >= 2)
        sub_in = ath[0] if is_sub else None
        sub_out = ath[1] if is_sub else None
        is_ft = ("free throw" in tl) or ("free throw" in xl)
        fga = (("make" in xl) or ("miss" in xl)) and (not is_ft) and any(
            k in tl for k in ("shot", "layup", "dunk", "tip", "jump", "hook", "fade", "runner", "bank", "alley", "finger", "heave", "floater"))
        is3a = False
        dist = None
        if fga:
            m = re.search(r"(\d+)-foot", xl)
            dist = float(m.group(1)) if m else None
            is3a = ("three" in xl) or (dist is not None and dist >= 23.5)
        fga_pts = score[1] if (fga and score is not None and not score[3]) else 0
        xp = 1.08 if is3a else (1.8 if (dist is not None and dist <= 4) or any(k in tl for k in ("layup", "dunk", "tip", "putback")) else 1.0)
        fta = is_ft and ("make" in xl or "miss" in xl)
        tov = ("turnover" in tl) and ("offensive foul turnover" not in tl)
        live_tov = tov and ("steals" in xl)
        ev.append((el, per, clk, side, h, a_, typ, txt, score, reb_pid, ast_pid,
                   foul_pid, foul_flag, is_sub, sub_in, sub_out,
                   fga, fga_pts, is3a, xp, fta, tov, live_tov))
    return ev


def parse_events_raw(o):
    ev = []
    hdr = o.get("header") or {}
    comps = (hdr.get("competitions") or [{}])
    comp = comps[0] if comps else {}
    home_id = away_id = None
    for c in comp.get("competitors") or []:
        tm = c.get("team") or {}
        tid = str(tm.get("id")) if tm.get("id") is not None else None
        if c.get("homeAway") == "home":
            home_id = tid
        elif c.get("homeAway") == "away":
            away_id = tid
    ph = pa = 0
    for pl in o.get("plays") or []:
        per = ((pl.get("period") or {}).get("number"))
        clk = parse_clock((pl.get("clock") or {}).get("displayValue"))
        if per is None or clk is None:
            continue
        per = int(per)
        el = period_start(per) + (period_len(per) - clk)
        tm = (pl.get("team") or {})
        tid = str(tm.get("id")) if isinstance(tm, dict) and tm.get("id") is not None else None
        side = 0 if (tid is not None and tid == home_id) else (1 if (tid is not None and tid == away_id) else -1)
        h = float(pl.get("homeScore")) if pl.get("homeScore") is not None else ph
        a_ = float(pl.get("awayScore")) if pl.get("awayScore") is not None else pa
        ph, pa = h, a_
        typ = str((pl.get("type") or {}).get("text") or "")
        txt = str(pl.get("text") or "")
        tl, xl = typ.lower(), txt.lower()
        parts = pl.get("participants") or []
        def pid(i):
            if len(parts) > i and isinstance(parts[i], dict):
                a = (parts[i].get("athlete") or {}).get("id")
                return str(a) if a is not None else None
            return None
        is_ft = ("free throw" in tl) or ("free throw" in xl)
        score = None
        if bool(pl.get("scoringPlay")) and pl.get("scoreValue"):
            p0 = pid(0)
            if p0:
                pts = int(pl.get("scoreValue"))
                score = (p0, pts, pts == 3 and not is_ft, is_ft)
        reb_pid = pid(0) if ("rebound" in tl and "rebound" in xl and "team rebound" not in xl) else None
        ast_pid = pid(1) if ("assists)" in xl and len(parts) >= 2 and bool(pl.get("scoringPlay"))) else None
        foul_pid = pid(0) if ("foul" in tl and "offensive" not in tl and "technical" not in tl) else None
        foul_flag = ("foul" in tl and "offensive" not in tl and "technical" not in tl and "turnover" not in tl)
        is_sub = (tl == "substitution" and len(parts) >= 2)
        sub_in = pid(0) if is_sub else None
        sub_out = pid(1) if is_sub else None
        fga = bool(pl.get("shootingPlay")) and (not is_ft)
        dist = None
        if fga:
            m = re.search(r"(\d+)-foot", xl)
            dist = float(m.group(1)) if m else None
        pa_att = pl.get("pointsAttempted")
        is3a = False
        if fga:
            try:
                is3a = (int(pa_att) == 3) if pa_att is not None else False
            except Exception:
                is3a = False
            is3a = is3a or ("three" in xl) or (dist is not None and dist >= 23.5)
        fga_pts = score[1] if (fga and score is not None and not score[3]) else 0
        xp = 1.08 if is3a else (1.8 if (dist is not None and dist <= 4) or any(k in tl for k in ("layup", "dunk", "tip", "putback")) else 1.0)
        fta = is_ft
        tov = ("turnover" in tl) and ("offensive foul turnover" not in tl)
        live_tov = tov and ("steals" in xl)
        ev.append((el, per, clk, side, h, a_, typ, txt, score, reb_pid, ast_pid,
                   foul_pid, foul_flag, is_sub, sub_in, sub_out,
                   fga, fga_pts, is3a, xp, fta, tov, live_tov))
    return ev


# ---------------------------------------------------------------------------
# Snapshot builder
# ---------------------------------------------------------------------------
EV_COLS = ["elapsed", "period", "clock", "side", "home_score", "away_score",
           "typ", "txt", "score", "reb_pid", "ast_pid", "foul_pid",
           "foul_flag", "is_sub", "sub_in", "sub_out", "fga", "fga_pts",
           "is3a", "xp", "fta", "tov", "live_tov"]


def _window_arrays(ev):
    """Build per-side event-time cumulative arrays for candidate window features."""
    out = {}
    for side in (0, 1):
        d = {k: [] for k in ("foul_t", "foul_v", "fta_t", "fta_v", "fga_t",
                             "fga_xp", "fga_pts", "fga_n", "fga3_n", "sub_t",
                             "sub_v", "tov_t", "tov_v")}
        for e in ev:
            el, per, clk, sd = e[0], e[1], e[2], e[3]
            if sd != side:
                continue
            if e[12]:  # foul_flag
                d["foul_t"].append(el); d["foul_v"].append(1.0)
            if e[20]:  # fta
                d["fta_t"].append(el); d["fta_v"].append(1.0)
            if e[16]:  # fga
                d["fga_t"].append(el)
                d["fga_xp"].append(float(e[19]))
                d["fga_pts"].append(float(e[17]))
                d["fga_n"].append(1.0)
                d["fga3_n"].append(1.0 if e[18] else 0.0)
            if e[13]:  # sub
                d["sub_t"].append(el); d["sub_v"].append(1.0)
            if e[21]:  # tov
                d["tov_t"].append(el); d["tov_v"].append(1.0)
        aa = {}
        for base_t, vals in [("foul", ("foul_t", "foul_v")), ("fta", ("fta_t", "fta_v")),
                             ("fga", ("fga_t", "fga_xp")), ("fga2", ("fga_t", "fga_pts")),
                             ("fga3", ("fga_t", "fga3_n")), ("sub", ("sub_t", "sub_v")),
                             ("tov", ("tov_t", "tov_v"))]:
            tname = vals[0]
            t = np.asarray(d[tname], dtype=float)
            v = np.asarray(d[vals[1]], dtype=float)
            # for fga count separate
            aa[base_t + "_t"] = t
            aa[base_t + "_c"] = np.concatenate([[0.0], np.cumsum(v)]) if len(v) else np.zeros(1)
        # fga count & fga3 count arrays
        fga_t = np.asarray(d["fga_t"], dtype=float)
        aa["fga_cnt_c"] = np.concatenate([[0.0], np.cumsum(np.ones(len(fga_t)))]) if len(fga_t) else np.zeros(1)
        aa["fga3_cnt_c"] = np.concatenate([[0.0], np.cumsum(np.asarray(d["fga3_n"], dtype=float))]) if len(fga_t) else np.zeros(1)
        out[side] = aa
    return out


def _win_sum(aa, name, t, W):
    tarr = aa.get(name + "_t")
    carr = aa.get(name + "_c")
    if tarr is None or carr is None or len(tarr) == 0:
        return 0.0
    hi = np.searchsorted(tarr, t, side="right")
    lo = np.searchsorted(tarr, t - W, side="right")
    return float(carr[hi] - carr[lo])


def build_snapshots_for_games(panel, season, gids, box, source, rich_df=None,
                              full_paths=None, box_maps=None, smoke_limit=None):
    """Build prop-snapshot dataframe for one season's prop panel rows."""
    panel = panel[panel["gid"].isin(set(map(str, gids)))].copy()
    if len(panel) == 0:
        return pd.DataFrame(), {"games": 0, "rows": 0}
    panel["gid"] = panel["gid"].astype(str)
    panel["pid"] = panel["pid"].astype(str)
    # starter / side from panel where available; for F3 panel has side_ha & starter
    if "side_ha" in panel.columns:
        panel["side"] = panel["side_ha"].astype(int)
    if "starter" not in panel.columns:
        panel["starter"] = np.nan
    # box lookups: gid,pid -> actual/final and gid,team,starter
    b = box.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b_idx = b.set_index(["gid", "pid"])
    if source == "rich":
        rich_df = rich_df[rich_df["game_id"].astype(str).isin(set(gids))].copy()
        rich_df["game_id"] = rich_df["game_id"].astype(str)
        rich_groups = {k: v.sort_values("game_play_number") for k, v in rich_df.groupby("game_id", sort=False)}
        # load metadata per game from rich rows
        meta = {}
        for gid, g in rich_groups.items():
            r0 = g.iloc[0]
            meta[gid] = {
                "home_abbr": str(r0["home_team_abbrev"]).upper(),
                "away_abbr": str(r0["away_team_abbrev"]).upper(),
                "home_id": num_str(r0["home_team_id"]),
                "away_id": num_str(r0["away_team_id"]),
            }
    chunks = []
    audit = {"games": 0, "rows": 0, "games_no_events": 0, "games_no_starters": 0,
             "player_stat_match": {"pts": [0, 0], "reb": [0, 0], "ast": [0, 0], "tpm": [0, 0]}}
    game_list = sorted(set(panel["gid"].unique()))
    if smoke_limit is not None:
        game_list = game_list[:smoke_limit]
    for gi, gid in enumerate(game_list):
        pgame = panel[panel["gid"] == gid]
        wanted = list(dict.fromkeys(pgame["pid"].astype(str).tolist()))
        # metadata/starters/teams
        home_abbr = away_abbr = None
        starters = {0: set(), 1: set()}
        events = None
        if source == "rich":
            m = meta.get(gid)
            if m is None or gid not in rich_groups:
                audit["games_no_events"] += 1
                continue
            home_abbr, away_abbr = m["home_abbr"], m["away_abbr"]
            # starters from box
            bg = b[b["gid"] == gid]
            for st, ab in ((0, home_abbr), (1, away_abbr)):
                s = set(bg[(bg["team"].astype(str).str.upper() == ab) & (pd.to_numeric(bg["starter"], errors="coerce") == 1)]["pid"].astype(str))
                starters[st] = s
            events = parse_events_rich(rich_groups[gid])
        elif source == "slim":
            path = SLIM_DIR / f"{gid}.json"
            if not path.exists():
                audit["games_no_events"] += 1
                continue
            try:
                o = json.load(open(path))
            except Exception:
                audit["games_no_events"] += 1
                continue
            for c in o.get("competitors") or []:
                ab = (c.get("abbr") or "").upper()
                if c.get("homeAway") == "home":
                    home_abbr = ab
                elif c.get("homeAway") == "away":
                    away_abbr = ab
            bg = b[b["gid"] == gid]
            for st, ab in ((0, home_abbr), (1, away_abbr)):
                s = set(bg[(bg["team"].astype(str).str.upper() == ab) & (pd.to_numeric(bg["starter"], errors="coerce") == 1)]["pid"].astype(str))
                starters[st] = s
            events = parse_events_slim(o)
        else:  # raw full summary F3
            if box_maps is not None and gid in box_maps:
                bm = box_maps[gid]
                home_abbr, away_abbr = bm["home_abbr"], bm["away_abbr"]
                starters = bm["starters"]
            else:
                path = full_paths.get(gid) if full_paths else None
                if not path:
                    audit["games_no_events"] += 1
                    continue
                try:
                    o = load_json_any(path)
                except Exception:
                    audit["games_no_events"] += 1
                    continue
                bm = parse_boxscore_summary(o)
                home_abbr, away_abbr = bm["home_abbr"], bm["away_abbr"]
                starters = bm["starters"]
                if box_maps is not None:
                    box_maps[gid] = bm
            path = full_paths.get(gid) if full_paths else None
            if path is None:
                audit["games_no_events"] += 1
                continue
            try:
                o = load_json_any(path)
            except Exception:
                audit["games_no_events"] += 1
                continue
            events = parse_events_raw(o)
        if not events or len(events) < 5:
            audit["games_no_events"] += 1
            continue
        if len(starters[0]) < 5 or len(starters[1]) < 5:
            # fallback: starters from box_all (2026-27 may have dnp; use min>0 top 5?)
            bg = b[b["gid"] == gid]
            if len(bg):
                for st, ab in ((0, home_abbr), (1, away_abbr)):
                    s = set(bg[(bg["team"].astype(str).str.upper() == ab) & (pd.to_numeric(bg["starter"], errors="coerce") == 1)]["pid"].astype(str))
                    if len(s) >= 5:
                        starters[st] = s
            if len(starters[0]) < 5 or len(starters[1]) < 5:
                audit["games_no_starters"] += 1
                continue
        # player side mapping from pgame (side_ha or side); fallback box/historical home flag
        side_map = {}
        for pid, gsub in pgame.groupby("pid"):
            if "side" in gsub.columns and pd.notna(gsub["side"].iloc[0]):
                side_map[str(pid)] = int(gsub["side"].iloc[0])
            elif "side_ha" in gsub.columns and pd.notna(gsub["side_ha"].iloc[0]):
                side_map[str(pid)] = int(gsub["side_ha"].iloc[0])
            else:
                pid = str(pid)
                if pid in starters[0]:
                    side_map[pid] = 0
                elif pid in starters[1]:
                    side_map[pid] = 1
                elif (gid, pid) in b_idx.index:
                    tm = str(b_idx.loc[(gid, pid), "team"]).upper()
                    side_map[pid] = 0 if tm == (home_abbr or "") else 1
                else:
                    side_map[pid] = int(gsub["side"].iloc[0]) if "side" in gsub.columns else 0
        # final parsed stats validation (all events, not grid)
        final = {pid: [0, 0, 0, 0] for pid in wanted}
        # stats update helper
        def apply_event(e, final_or_state, on_court, last_sub, stint_start, pf):
            el, per, clk, sd, h, a, typ, txt, score, reb_pid, ast_pid, foul_pid, foul_flag, is_sub, sub_in, sub_out = e[:16]
            if score is not None:
                pid, pts, is3, is_ft = score
                if pid in final_or_state:
                    final_or_state[pid][0] += pts
                    if is3:
                        final_or_state[pid][3] += 1
            if reb_pid in final_or_state:
                final_or_state[reb_pid][1] += 1
            if ast_pid in final_or_state:
                final_or_state[ast_pid][2] += 1
            if foul_pid in final_or_state and foul_flag:
                pf[foul_pid] = pf.get(foul_pid, 0) + 1
            if is_sub:
                if sub_in in final_or_state:
                    on_court[sub_in] = True
                    last_sub[sub_in] = el
                    stint_start[sub_in] = el
                if sub_out in final_or_state:
                    on_court[sub_out] = False
                    last_sub[sub_out] = el
                    stint_start[sub_out] = None
        for e in events:
            apply_event(e, final, {}, {}, {}, {})
        # validation against box_all actual stats (historical) or summary boxscore
        for pid in wanted:
            if (gid, pid) in b_idx.index and "pts" in b_idx.columns:
                row = b_idx.loc[(gid, pid)]
                try:
                    exp = [float(row["pts"]), float(row["reb"]), float(row["ast"]), float(row["tpm"])]
                except Exception:
                    continue
                got = final[pid]
                for k, s in enumerate(STATS):
                    if pd.notna(exp[k]):
                        audit["player_stat_match"][s][1] += 1
                        # F3 box_all may have stats for 2026-27 too; compare
                        if int(got[k]) == int(exp[k]):
                            audit["player_stat_match"][s][0] += 1
        # precompute arrays
        ev_times = np.array([e[0] for e in events], dtype=float)
        ev_period = np.array([e[1] for e in events], dtype=int)
        ev_side = np.array([e[3] for e in events], dtype=int)
        ev_hs = np.array([e[4] for e in events], dtype=float)
        ev_as = np.array([e[5] for e in events], dtype=float)
        # forward fill scores (should be all filled)
        ev_hs = pd.Series(ev_hs).ffill().fillna(0).to_numpy(float)
        ev_as = pd.Series(ev_as).ffill().fillna(0).to_numpy(float)
        # team fouls per period cumulative after each event
        tf_home = np.zeros(len(events), dtype=float)
        tf_away = np.zeros(len(events), dtype=float)
        cur_per = None
        th = ta = 0.0
        for i, e in enumerate(events):
            per = e[1]
            if per != cur_per:
                cur_per = per
                th = ta = 0.0
            if e[12] and e[3] == 0:
                th += 1.0
            elif e[12] and e[3] == 1:
                ta += 1.0
            tf_home[i] = th
            tf_away[i] = ta
        win = _window_arrays(events)
        # grid
        max_per = int(ev_period.max()) if len(ev_period) else 4
        nominal_end = period_end(max_per)
        grid = list(np.arange(GRID_STEP, nominal_end, GRID_STEP))
        if nominal_end - 60.0 > (grid[-1] if grid else 0):
            grid.append(nominal_end - 60.0)
        grid = [float(t) for t in grid if t > 0]
        # initialize player runtime
        on_court = {}
        last_sub = {}
        stint_start = {}
        pf = {}
        cur_stats = {pid: [0, 0, 0, 0] for pid in wanted}
        for pid in wanted:
            side = side_map.get(pid, 0)
            on_court[pid] = pid in starters.get(side, set())
            last_sub[pid] = None
            stint_start[pid] = 0.0 if on_court[pid] else None
            pf[pid] = 0
        ei = 0
        n_ev = len(events)
        team_rows = []
        player_rows = []
        for t in grid:
            while ei < n_ev and ev_times[ei] <= t + 1e-9:
                e = events[ei]
                el = e[0]
                if e[8] is not None:  # score
                    pid, pts, is3, is_ft = e[8]
                    if pid in cur_stats:
                        cur_stats[pid][0] += pts
                        if is3:
                            cur_stats[pid][3] += 1
                if e[9] in cur_stats:  # reb
                    cur_stats[e[9]][1] += 1
                if e[10] in cur_stats:  # ast
                    cur_stats[e[10]][2] += 1
                if e[12] and e[11] in cur_stats:  # foul
                    pf[e[11]] += 1
                if e[13]:  # sub
                    sin, sout = e[14], e[15]
                    if sin in cur_stats:
                        on_court[sin] = True
                        last_sub[sin] = el
                        stint_start[sin] = el
                    if sout in cur_stats:
                        on_court[sout] = False
                        last_sub[sout] = el
                        stint_start[sout] = None
                ei += 1
            j = ei - 1
            # period determined by elapsed game time (boundary-safe)
            if t <= 2880.0:
                p_cur = int(min(4, max(1, math.floor((t - 1e-9) / 720.0) + 1)))
            else:
                p_cur = int(min(max(max_per, 5), 5 + math.floor((t - 2880.0) / 300.0)))
            if j >= 0:
                h = float(ev_hs[j]); a_ = float(ev_as[j])
                if int(ev_period[j]) == p_cur:
                    tfh = float(tf_home[j]); tfa = float(tf_away[j])
                else:
                    tfh = tfa = 0.0
            else:
                h = a_ = 0.0
                tfh = tfa = 0.0
            clk_rem = max(0.0, period_len(p_cur) - (t - period_start(p_cur)))
            game_nominal_end = 2880.0 if p_cur <= 4 else 2880.0 + 300.0 * (p_cur - 4)
            rem_sec = max(0.0, game_nominal_end - t)
            margin_home = h - a_
            # team snapshot rows for both sides
            for side in (0, 1):
                own_tf = tfh if side == 0 else tfa
                opp_tf = tfa if side == 0 else tfh
                off_bonus = 1.0 if (opp_tf >= 5.0 or (clk_rem <= 120.0 and opp_tf >= 2.0)) else 0.0
                def_bonus = 1.0 if (own_tf >= 5.0 or (clk_rem <= 120.0 and own_tf >= 2.0)) else 0.0
                aa_own, aa_opp = win[side], win[1 - side]
                team_fouls_120 = _win_sum(aa_own, "foul", t, 120.0)
                opp_fouls_120 = _win_sum(aa_opp, "foul", t, 120.0)
                team_fta_120 = _win_sum(aa_own, "fta", t, 120.0)
                opp_fta_120 = _win_sum(aa_opp, "fta", t, 120.0)
                team_tov_120 = _win_sum(aa_own, "tov", t, 120.0)
                opp_tov_120 = _win_sum(aa_opp, "tov", t, 120.0)
                team_sub_120 = _win_sum(aa_own, "sub", t, 120.0)
                fga_t = aa_own.get("fga_t")
                if fga_t is not None and len(fga_t):
                    hi = np.searchsorted(fga_t, t, side="right")
                    lo = np.searchsorted(fga_t, t - 120.0, side="right")
                    nc = float(aa_own["fga_cnt_c"][hi] - aa_own["fga_cnt_c"][lo])
                    n3 = float(aa_own["fga3_cnt_c"][hi] - aa_own["fga3_cnt_c"][lo])
                    team_3pa_share_120 = n3 / nc if nc > 0 else 0.0
                else:
                    team_3pa_share_120 = 0.0
                team_xp_lag = _win_sum(aa_own, "fga", t, 180.0) - _win_sum(aa_own, "fga2", t, 180.0)
                opp_xp_lag = _win_sum(aa_opp, "fga", t, 180.0) - _win_sum(aa_opp, "fga2", t, 180.0)
                margin_p = margin_home if side == 0 else -margin_home
                late_close = 1.0 if (p_cur >= 4 and clk_rem <= 300.0 and abs(margin_p) <= 8) else 0.0
                clutch = 1.0 if (p_cur >= 4 and clk_rem <= 120.0 and abs(margin_p) <= 6) else 0.0
                team_rows.append((
                    t, side, p_cur, clk_rem, rem_sec, margin_p,
                    own_tf, opp_tf, off_bonus, def_bonus,
                    team_fouls_120, opp_fouls_120, team_fta_120, opp_fta_120,
                    team_tov_120, opp_tov_120, team_sub_120, team_3pa_share_120,
                    team_xp_lag, opp_xp_lag, late_close, clutch,
                ))
            # player rows for wanted pids (only those with prop rows)
            for pid in wanted:
                side = side_map.get(pid, 0)
                st = cur_stats[pid]
                oc = 1.0 if on_court.get(pid, False) else 0.0
                ls = last_sub.get(pid)
                secs_since_sub = (t - ls) if (ls is not None and t >= ls) else t
                stint_sec = (t - stint_start[pid]) if (on_court.get(pid, False) and stint_start.get(pid) is not None) else 0.0
                player_rows.append((pid, t, side, float(st[0]), float(st[1]), float(st[2]), float(st[3]),
                                    oc, secs_since_sub, stint_sec, float(pf.get(pid, 0))))
        team_cols = ["t", "side", "period", "clock_rem", "rem_sec", "margin_player",
                     "team_tf", "opp_tf", "off_bonus", "def_bonus",
                     "team_fouls_120", "opp_fouls_120", "team_fta_120", "opp_fta_120",
                     "team_tov_120", "opp_tov_120", "team_sub_120", "team_3pa_share_120",
                     "team_shot_xp_lag_180", "opp_shot_xp_lag_180", "late_close", "clutch"]
        tdf = pd.DataFrame(team_rows, columns=team_cols)
        tdf["gid"] = gid
        pcols = ["pid", "t", "side", "pts", "reb", "ast", "tpm", "on_court",
                 "secs_since_sub", "stint_sec", "player_pf"]
        pdf = pd.DataFrame(player_rows, columns=pcols)
        pdf = pdf.rename(columns={s: "st_" + s for s in STATS})
        pdf["gid"] = gid
        # select stat columns per prop row
        pgame2 = pgame.copy()
        pgame2["pid"] = pgame2["pid"].astype(str)
        pgame2["side"] = pgame2["pid"].map(lambda p: side_map.get(p, 0)).astype(int)
        # merge player states with prop rows
        m = pgame2.merge(pdf.drop(columns=["side"]), on=["gid", "pid"], how="inner")
        if len(m) == 0:
            continue
        # cur_stat by stat
        stat_arr = m["stat"].to_numpy()
        cur_vals = np.empty(len(m), dtype=float)
        for s in STATS:
            mask = stat_arr == s
            if mask.any():
                cur_vals[mask] = m.loc[mask, "st_" + s].to_numpy(float)
        m["cur_stat"] = cur_vals
        m = m.drop(columns=["st_" + s for s in STATS])
        # merge team state on gid, t, side
        m = m.merge(tdf, on=["gid", "t", "side"], how="left")
        # derived player features
        m["secs_since_sub_min"] = np.minimum(m["secs_since_sub"].fillna(0), 900.0) / 60.0
        m["stint_min"] = np.minimum(m["stint_sec"].fillna(0), 900.0) / 60.0
        m["bench_recent"] = ((m["on_court"] == 0) & (m["secs_since_sub"] <= 120.0) & (m["secs_since_sub"] < m["t"] - 1e-6)).astype(float)
        m["reentry_recent"] = ((m["on_court"] == 1) & (m["secs_since_sub"] <= 120.0) &
                               (m["secs_since_sub"] < m["t"] - 1e-6)).astype(float)
        try:
            m = add_derived_features(m)
            m = m[(m["deficit"] >= 1) & (m["rem_sec"] >= 120)].copy()
            m = subset_keep(m)
        except NameError:
            pass
        chunks.append(m)
        audit["games"] += 1
        if (gi + 1) % 200 == 0:
            log(f"  snapshots {season} games {gi+1}/{len(game_list)} rows={sum(len(c) for c in chunks)}")
    if not chunks:
        return pd.DataFrame(), audit
    df = pd.concat(chunks, ignore_index=True)
    audit["rows"] = int(len(df))
    audit["player_stat_match"] = {k: (int(v[0]), int(v[1]), round(v[0] / max(v[1], 1), 4)) for k, v in audit["player_stat_match"].items()}
    return df, audit


# ---------------------------------------------------------------------------
# Feature builder and models
# ---------------------------------------------------------------------------
BASE_FEATS = ["deficit", "rem_min", "log_rem", "exp_rem_stat", "deficit_ratio",
              "deficit_log", "prior_rate", "prior_min_pg", "starter", "stat_reb",
              "stat_ast", "stat_tpm", "period", "line_prior_ratio"]
H1_FEATS = ["off_bonus", "def_bonus", "team_tf_norm", "opp_tf_norm",
            "off_bonus_x_rem", "def_bonus_x_rem"]
H2_FEATS = ["on_court", "secs_since_sub_min", "stint_min", "bench_recent",
            "reentry_recent", "on_court_x_rem", "bench_x_rem", "player_pf"]
H3_FEATS = ["late_close", "clutch", "trailing", "abs_margin_norm",
            "late_x_off_bonus", "late_x_def_bonus", "late_x_trailing",
            "late_x_trailing_on_court", "team_fouls_120", "opp_fouls_120",
            "team_fta_120", "opp_fta_120", "team_tov_120", "opp_tov_120"]
CANDIDATES = [
    ("c_rot_team_subs_120", "coach/rotation", ["team_sub_120"]),
    ("c_rot_team_tov_120", "scheme/live-ball-turnover", ["team_tov_120"]),
    ("c_scheme_team_3pa_share_120", "scheme/shot-diet-geometry", ["team_3pa_share_120"]),
    ("c_luck_team_shot_xp_lag_180", "opportunity-quality/hidden-shooting-luck", ["team_shot_xp_lag_180"]),
    ("c_luck_opp_shot_xp_lag_180", "opportunity-quality/opp-hidden-shooting-luck", ["opp_shot_xp_lag_180"]),
    ("c_fatigue_b2b_travel", "schedule/fatigue-physicality", ["c_fatigue_b2b_travel"]),
    ("c_phys_prior_pf36", "physicality/foul-proneness", ["c_phys_prior_pf36"]),
    ("c_market_steam_span", "market-microstructure/line-move", ["c_market_steam_span"]),
    ("c_market_open_lead", "market-microstructure/open-lead", ["c_market_open_lead"]),
]
ALL_FEATS = BASE_FEATS + H1_FEATS + H2_FEATS + H3_FEATS
BASE_MKT_FEATS = BASE_FEATS + ["market_logit"]


def add_derived_features(df):
    df = df.copy()
    for c in ["cur_stat", "threshold", "line", "rem_sec", "t", "period", "clock_rem",
              "margin_player", "team_tf", "opp_tf", "off_bonus", "def_bonus",
              "team_fouls_120", "opp_fouls_120", "team_fta_120", "opp_fta_120",
              "team_tov_120", "opp_tov_120", "team_sub_120", "team_3pa_share_120",
              "team_shot_xp_lag_180", "opp_shot_xp_lag_180", "late_close", "clutch",
              "on_court", "secs_since_sub", "stint_sec", "secs_since_sub_min",
              "stint_min", "bench_recent", "reentry_recent", "player_pf",
              "prior_rate", "prior_min_pg", "starter", "y", "p_market_fair",
              "p_market_ask", "market_ask", "market_fair"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    df["deficit"] = (df["threshold"] - df["cur_stat"]).clip(lower=0.0)
    df["rem_min"] = (df["rem_sec"] / 60.0).clip(lower=0.0)
    df["log_rem"] = np.log1p(df["rem_min"])
    active_share = np.clip(df["prior_min_pg"] / 48.0, 0.15, 1.15)
    df["exp_rem_stat"] = (df["prior_rate"] * active_share * df["rem_min"]).clip(lower=0.0)
    df["deficit_ratio"] = df["deficit"] / (df["exp_rem_stat"] + 0.5)
    df["deficit_log"] = np.log1p(df["deficit"])
    df["line_prior_ratio"] = df["threshold"] / np.maximum(df["prior_rate"] * df["prior_min_pg"], 0.5)
    df["stat_reb"] = (df["stat"] == "reb").astype(float)
    df["stat_ast"] = (df["stat"] == "ast").astype(float)
    df["stat_tpm"] = (df["stat"] == "tpm").astype(float)
    df["team_tf_norm"] = df["team_tf"] / 5.0
    df["opp_tf_norm"] = df["opp_tf"] / 5.0
    df["off_bonus_x_rem"] = df["off_bonus"] * df["rem_min"]
    df["def_bonus_x_rem"] = df["def_bonus"] * df["rem_min"]
    df["on_court_x_rem"] = df["on_court"] * df["rem_min"]
    df["bench_x_rem"] = (1.0 - df["on_court"]) * df["rem_min"]
    df["trailing"] = (df["margin_player"] < 0).astype(float)
    df["abs_margin_norm"] = df["margin_player"].abs() / 10.0
    df["late_x_off_bonus"] = df["late_close"] * df["off_bonus"]
    df["late_x_def_bonus"] = df["late_close"] * df["def_bonus"]
    df["late_x_trailing"] = df["late_close"] * df["trailing"]
    df["late_x_trailing_on_court"] = df["late_close"] * df["trailing"] * df["on_court"]
    for c in ["c_fatigue_b2b_travel", "c_phys_prior_pf36", "c_market_steam_span", "c_market_open_lead"]:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    if "p_market_fair" in df.columns:
        pm = np.clip(pd.to_numeric(df["p_market_fair"], errors="coerce").fillna(0.5), 1e-4, 1 - 1e-4)
        df["market_logit"] = np.log(pm / (1.0 - pm))
    else:
        df["market_logit"] = 0.0
    return df


def fit_logit(df, feats):
    from sklearn.linear_model import LogisticRegression
    X = df[feats].to_numpy(dtype=np.float32)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    y = df["y"].to_numpy(dtype=int)
    mu = X.mean(axis=0, dtype=np.float64)
    sd = X.std(axis=0, dtype=np.float64)
    sd[sd < 1e-8] = 1.0
    Xs = ((X.astype(np.float64) - mu) / sd).astype(np.float32)
    lr = LogisticRegression(max_iter=120, tol=1e-3, solver="lbfgs", C=1.0)
    lr.fit(Xs, y)
    return {"feats": list(feats), "mu": mu, "sd": sd,
            "coef": lr.coef_[0].astype(float), "intercept": float(lr.intercept_[0])}


def predict_logit(model, df):
    feats = model["feats"]
    X = df[feats].to_numpy(dtype=np.float32)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    z = ((X.astype(np.float64) - model["mu"]) / model["sd"]) @ model["coef"] + model["intercept"]
    z = np.clip(z, -30.0, 30.0)
    p = 1.0 / (1.0 + np.exp(-z))
    return np.clip(p, 0.001, 0.999)


def brier_ll(y, p):
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return brier, ll


def eval_snapshot_panel(test_df, models, mkt_cols=("p_market_fair", "p_market_ask")):
    y = test_df["y"].to_numpy(dtype=int)
    out = {"n_rows": int(len(test_df)), "n_props": int(test_df["leg_id"].nunique()),
           "n_games": int(test_df["gid"].nunique()), "n_dates": int(test_df["date"].nunique())}
    preds = {}
    for name, md in models.items():
        p = predict_logit(md, test_df)
        preds[name] = p
        br, ll = brier_ll(y, p)
        out[name] = {"brier": br, "logloss": ll, "mean_p": float(p.mean())}
    for mc in mkt_cols:
        if mc in test_df.columns:
            p = test_df[mc].to_numpy(dtype=float)
            br, ll = brier_ll(y, p)
            out[mc] = {"brier": br, "logloss": ll, "mean_p": float(p.mean())}
    return out, preds


def compare_to_ref(test_df, p_model, p_ref, name, family, metric_name, extra=None):
    y = test_df["y"].to_numpy(dtype=float)
    if metric_name == "brier":
        d = (p_ref - y) ** 2 - (p_model - y) ** 2
    else:
        pr = np.clip(p_ref, 1e-6, 1 - 1e-6)
        pm = np.clip(p_model, 1e-6, 1 - 1e-6)
        l_ref = -(y * np.log(pr) + (1 - y) * np.log(1 - pr))
        l_mod = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        d = l_ref - l_mod  # positive = model improves over reference
    add_test(name, family, metric_name, d,
             test_df["gid"].astype(str).to_numpy(), test_df["date"].astype(str).to_numpy(), extra=extra)
    return float(np.mean(d))


def pregame_rows(panel_unique):
    """Synthetic t=0 pregame state for each unique prop leg (real pregame market price)."""
    d = panel_unique.copy()
    d["cur_stat"] = 0.0
    d["deficit"] = d["threshold"].astype(float)
    d["rem_sec"] = 2880.0
    d["t"] = 0.0
    d["period"] = 1.0
    d["clock_rem"] = 720.0
    d["margin_player"] = 0.0
    d["team_tf"] = 0.0
    d["opp_tf"] = 0.0
    d["off_bonus"] = 0.0
    d["def_bonus"] = 0.0
    d["team_fouls_120"] = 0.0
    d["opp_fouls_120"] = 0.0
    d["team_fta_120"] = 0.0
    d["opp_fta_120"] = 0.0
    d["team_tov_120"] = 0.0
    d["opp_tov_120"] = 0.0
    d["team_sub_120"] = 0.0
    d["team_3pa_share_120"] = 0.0
    d["team_shot_xp_lag_180"] = 0.0
    d["opp_shot_xp_lag_180"] = 0.0
    d["late_close"] = 0.0
    d["clutch"] = 0.0
    d["on_court"] = pd.to_numeric(d.get("starter", 0), errors="coerce").fillna(0.0)
    d["secs_since_sub"] = 0.0
    d["stint_sec"] = 0.0
    d["secs_since_sub_min"] = 0.0
    d["stint_min"] = 0.0
    d["bench_recent"] = 0.0
    d["reentry_recent"] = 0.0
    d["player_pf"] = 0.0
    return add_derived_features(d)


def cluster_boot_ratio(net, stake, clusters, B=B_BOOT, seed=SEED):
    net = np.asarray(net, dtype=float)
    stake = np.asarray(stake, dtype=float)
    clusters = pd.factorize(pd.Series(clusters).astype(str))[0]
    k = int(clusters.max()) + 1
    ns = np.bincount(clusters, weights=net, minlength=k)
    ss = np.bincount(clusters, weights=stake, minlength=k)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    ratios = ns[idx].sum(axis=1) / np.maximum(ss[idx].sum(axis=1), 1e-9)
    lo, hi = np.percentile(ratios, [2.5, 97.5])
    p_pos = (1.0 + np.sum(ratios <= 0.0)) / (B + 1.0)
    return {"roi": float(net.sum() / max(stake.sum(), 1e-9)),
            "ci_lo": float(lo), "ci_hi": float(hi),
            "p_one_sided": float(min(1.0, p_pos)), "n_clusters": int(k),
            "mean_net_per_bet": float(net.mean()) if len(net) else None}


def roi_report(df_pred, thresh, price_col="market_ask", p_col="p_model"):
    d = df_pred.copy()
    ask = pd.to_numeric(d[price_col], errors="coerce").to_numpy(float)
    p = pd.to_numeric(d[p_col], errors="coerce").to_numpy(float)
    y = pd.to_numeric(d["y"], errors="coerce").to_numpy(float)
    fee = kalshi_fee_taker(ask)
    ok = np.isfinite(ask) & np.isfinite(p) & np.isfinite(y) & (ask > 0) & (ask < 1)
    edge = p - ask - fee
    sel = ok & (edge > thresh)
    n = int(sel.sum())
    out = {"threshold": float(thresh), "n_bets": n, "n_total": int(ok.sum())}
    if n == 0:
        return out
    net = y[sel] - ask[sel] - fee[sel]
    stake = ask[sel] + fee[sel]
    gid = d.loc[sel, "gid"].astype(str).to_numpy()
    date = d.loc[sel, "date"].astype(str).to_numpy()
    bg = cluster_boot_ratio(net, stake, gid, B=B_BOOT, seed=SEED + 200)
    bd = cluster_boot_ratio(net, stake, date, B=B_BOOT, seed=SEED + 300)
    out.update({
        "profit": float(net.sum()), "stake": float(stake.sum()),
        "roi": float(net.sum() / max(stake.sum(), 1e-9)),
        "ci_gid": [bg["ci_lo"], bg["ci_hi"]],
        "ci_date": [bd["ci_lo"], bd["ci_hi"]],
        "p_gid": bg["p_one_sided"], "p_date": bd["p_one_sided"],
        "hit_rate": float(y[sel].mean()), "mean_ask": float(ask[sel].mean()),
        "n_games": int(d.loc[sel, "gid"].nunique()),
        "n_dates": int(d.loc[sel, "date"].nunique()),
    })
    return out


def tune_threshold(val_pred, price_col="market_ask", p_col="p_model"):
    grid = [0.005, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12]
    best = None
    for th in grid:
        r = roi_report(val_pred, th, price_col=price_col, p_col=p_col)
        if r.get("n_bets", 0) < 30:
            continue
        score = r.get("roi", -9)
        if best is None or score > best[0]:
            best = (score, th, r)
    if best is None:
        return 0.05, {"note": "validation n<30 for all thresholds; fallback 0.05"}
    return best[1], best[2]


def main_smoke():
    log("SMOKE RUN: loading panels and building 2023-24 first 5 games")
    box = pd.read_pickle(HERE / "fbq491_work/box_all.pkl")
    hist, audit = load_hist_panel(box)
    log("historical panel", audit)
    rich = pd.read_parquet(SEASON_RICH["2023-24"], columns=RICH_COLS)
    sub = hist[hist["season"] == "2023-24"]
    gids = sorted(sub["gid"].unique())[:5]
    snaps, sa = build_snapshots_for_games(sub, "2023-24", gids, box, "rich", rich_df=rich, smoke_limit=5)
    log("smoke snapshots", snaps.shape, sa)
    if len(snaps):
        print(snaps[["gid", "pid", "stat", "line", "t", "cur_stat", "on_court",
                     "period", "clock_rem", "rem_sec", "off_bonus", "def_bonus",
                     "late_close", "team_fouls_120"]].head(12).to_string())


if __name__ == "__main__":
    if "--smoke" in sys.argv:
        main_smoke()


# ---------------------------------------------------------------------------
# Snapshot build / cache helpers
# ---------------------------------------------------------------------------
KEEP_COLS = ["gid", "pid", "stat", "line", "threshold", "date", "season", "leg_id",
             "side", "starter", "player_key", "player", "team", "y",
             "market_ask", "market_fair", "p_market_fair", "p_market_ask",
             "prior_rate", "prior_min_pg", "t", "cur_stat", "period", "clock_rem",
             "rem_sec", "margin_player", "team_tf", "opp_tf", "off_bonus",
             "def_bonus", "team_fouls_120", "opp_fouls_120", "team_fta_120",
             "opp_fta_120", "team_tov_120", "opp_tov_120", "team_sub_120",
             "team_3pa_share_120", "team_shot_xp_lag_180", "opp_shot_xp_lag_180",
             "late_close", "clutch", "on_court", "secs_since_sub_min", "stint_min",
             "bench_recent", "reentry_recent", "player_pf",
             "c_fatigue_b2b_travel", "c_phys_prior_pf36", "c_market_steam_span",
             "c_market_open_lead", "deficit", "rem_min", "log_rem", "exp_rem_stat",
             "deficit_ratio", "deficit_log", "line_prior_ratio", "stat_reb",
             "stat_ast", "stat_tpm", "team_tf_norm", "opp_tf_norm",
             "off_bonus_x_rem", "def_bonus_x_rem", "on_court_x_rem", "bench_x_rem",
             "trailing", "abs_margin_norm", "late_x_off_bonus", "late_x_def_bonus",
             "late_x_trailing", "late_x_trailing_on_court", "market_logit", "is_main_line"]


def subset_keep(df):
    cols = [c for c in KEEP_COLS if c in df.columns]
    out = df[cols].copy()
    for c in out.columns:
        if pd.api.types.is_float_dtype(out[c]):
            out[c] = out[c].astype(np.float32)
    return out


EVAL_STATE_COLS = ["t", "late_close", "on_court", "reentry_recent", "off_bonus",
                   "def_bonus", "is_main_line"]
EVAL_FEATURE_COLS = sorted(set(BASE_FEATS + H1_FEATS + H2_FEATS + H3_FEATS +
                               ["market_logit"] + [c for _, _, cf in CANDIDATES for c in cf]))
EVAL_KEEP_COLS = ["gid", "date", "leg_id", "stat", "y", "p_market_fair",
                  "p_market_ask", "market_ask"] + EVAL_STATE_COLS + EVAL_FEATURE_COLS


def load_test_compact(work, season):
    path = work / f"snap_{season}.parquet"
    try:
        import pyarrow.parquet as pq
        avail = set(pq.read_schema(path).names)
    except Exception:
        avail = set(pd.read_parquet(path).columns)
    cols = sorted(set(c for c in EVAL_KEEP_COLS if c in avail))
    df = pd.read_parquet(path, columns=cols)
    for c in ["gid", "date", "leg_id", "stat"]:
        if c in df.columns:
            df[c] = df[c].astype("category")
    return df


def build_or_load_season(season, box, hist, work, force=False):
    path = work / f"snap_{season}.parquet"
    if path.exists() and not force:
        df = pd.read_parquet(path)
        return df, {"cached": True, "rows_at_risk": int(len(df)),
                    "props": int(df["leg_id"].nunique()) if len(df) else 0,
                    "games": int(df["gid"].nunique()) if len(df) else 0}
    sub = hist[hist["season"] == season].copy()
    gids = sorted(sub["gid"].unique())
    source = "rich" if season in SEASON_RICH else "slim"
    rich = pd.read_parquet(SEASON_RICH[season], columns=RICH_COLS) if source == "rich" else None
    snaps, sa = build_snapshots_for_games(sub, season, gids, box, source, rich_df=rich)
    del rich
    if len(snaps) == 0:
        raise RuntimeError(f"no snapshots for {season}")
    if "deficit" not in snaps.columns:
        snaps = add_derived_features(snaps)
        snaps = snaps[(snaps["deficit"] >= 1) & (snaps["rem_sec"] >= 120)].copy()
        snaps = subset_keep(snaps)
    snaps.to_parquet(path, index=False, compression="zstd")
    sa["rows_raw"] = int(sa.get("rows", 0))
    sa["rows_at_risk"] = int(len(snaps))
    sa["props"] = int(snaps["leg_id"].nunique())
    sa["games_at_risk"] = int(snaps["gid"].nunique())
    return snaps, sa


def build_or_load_f3(box, work, force=False):
    f3_path = work / "f3_panel.parquet"
    snap_path = work / "snap_f3.parquet"
    if f3_path.exists() and snap_path.exists() and not force:
        f3 = pd.read_parquet(f3_path)
        s3 = pd.read_parquet(snap_path)
        cached_audit = {"cached": True, "rows_at_risk": int(len(s3)),
                        "props": int(s3["leg_id"].nunique()) if len(s3) else 0,
                        "games": int(s3["gid"].nunique()) if len(s3) else 0}
        ap = work / "f3_audit.json"
        if ap.exists():
            try:
                cached_audit["f3_panel"] = json.load(open(ap))
            except Exception:
                pass
        return f3, s3, cached_audit
    f3, f3audit = load_f3_panel(load_results_map())
    # leak-free prior rates: seasons before 2026-27 only
    pr = prior_rates_for_panel(box, f3[["season", "pid", "date"]], use_same_season=False)
    prdf = pd.DataFrame(pr, columns=["pid", "season", "date", "rates", "prior_min_pg",
                                     "prior_min_sum", "prior_games"])
    f3["prior_min_pg"] = prdf["prior_min_pg"].to_numpy(float)
    rate_vals = []
    for rr, s in zip(prdf["rates"], f3["stat"]):
        rate_vals.append(float(rr.get(s, 0.0)))
    f3["prior_rate"] = np.asarray(rate_vals, dtype=float)
    f3.to_parquet(f3_path, index=False, compression="zstd")
    yes = f3[f3["side"] == "yes"].copy()
    paths = full_summary_paths()
    box_maps = {}
    for gid in sorted(yes["gid"].unique()):
        p = paths.get(gid)
        if p is None:
            continue
        try:
            box_maps[gid] = parse_boxscore_summary(load_json_any(p))
        except Exception:
            continue
    gids = sorted(yes["gid"].unique())
    snaps, sa = build_snapshots_for_games(yes, "2026-27", gids, box, "raw",
                                          full_paths=paths, box_maps=box_maps)
    if len(snaps):
        if "deficit" not in snaps.columns:
            snaps = add_derived_features(snaps)
            snaps = snaps[(snaps["deficit"] >= 1) & (snaps["rem_sec"] >= 120)].copy()
            snaps = subset_keep(snaps)
        snaps.to_parquet(snap_path, index=False, compression="zstd")
    else:
        snaps = pd.DataFrame()
    sa["rows_at_risk"] = int(len(snaps))
    sa["props"] = int(snaps["leg_id"].nunique()) if len(snaps) else 0
    sa["games_at_risk"] = int(snaps["gid"].nunique()) if len(snaps) else 0
    sa["f3_panel"] = f3audit
    try:
        with open(work / "f3_audit.json", "w") as fh:
            json.dump(clean(f3audit), fh, indent=1)
    except Exception:
        pass
    return f3, snaps, sa


def fold_pregame_panel(hist_unique):
    d = hist_unique.copy()
    # ensure unique by leg_id
    d = d.drop_duplicates("leg_id").reset_index(drop=True)
    return pregame_rows(d)


CAND_FEATURE_COLS = sorted(set(c for _, _, cf in CANDIDATES for c in cf))
TRAIN_NUM_COLS = sorted(set(BASE_FEATS + H1_FEATS + H2_FEATS + H3_FEATS +
                            ["market_logit", "y", "t"] + CAND_FEATURE_COLS))


def load_train_numeric(work, seasons):
    dfs = [pd.read_parquet(work / f"snap_{s}.parquet", columns=TRAIN_NUM_COLS) for s in seasons]
    df = dfs[0] if len(dfs) == 1 else pd.concat(dfs, ignore_index=True)
    # deterministic 4-minute (every second 2-min snapshot) training grid to bound memory;
    # evaluation still uses every 2-minute snapshot.
    df = df[(df["t"].to_numpy() % 240.0) == 0.0].reset_index(drop=True)
    return df


def fit_models_for_fold(train_df, test_df, feats_list, fit_mkt=True):
    models = {}
    base = fit_logit(train_df, BASE_FEATS)
    models["base"] = base
    models["h1"] = fit_logit(train_df, BASE_FEATS + H1_FEATS)
    models["h2"] = fit_logit(train_df, BASE_FEATS + H2_FEATS)
    models["h3"] = fit_logit(train_df, BASE_FEATS + H3_FEATS)
    models["all"] = fit_logit(train_df, ALL_FEATS)
    if fit_mkt:
        models["base_mkt"] = fit_logit(train_df, BASE_MKT_FEATS)
        models["h1_mkt"] = fit_logit(train_df, BASE_MKT_FEATS + H1_FEATS)
        models["h2_mkt"] = fit_logit(train_df, BASE_MKT_FEATS + H2_FEATS)
        models["h3_mkt"] = fit_logit(train_df, BASE_MKT_FEATS + H3_FEATS)
        models["all_mkt"] = fit_logit(train_df, BASE_MKT_FEATS + ALL_FEATS)
    for cname, fam, cf in feats_list:
        use = [c for c in cf if c in train_df.columns and train_df[c].std() > 1e-12]
        if not use:
            continue
        models["cand__" + cname] = fit_logit(train_df, BASE_FEATS + use)
    return models


def run_fold_metrics(fold, train_df, test_df, models):
    y = test_df["y"].to_numpy(dtype=int)
    out, preds = eval_snapshot_panel(test_df, models)
    # primary hypothesis tests vs BASE and vs market
    for mname in ["h1", "h2", "h3", "all"]:
        if mname not in models:
            continue
        for metric in ["brier", "logloss"]:
            compare_to_ref(test_df, preds[mname], preds["base"],
                           f"{fold}_{mname}_vs_base_{metric}", f"{fold}_{mname}_{metric}",
                           metric, extra={"fold": fold, "model": mname, "ref": "base"})
            compare_to_ref(test_df, preds[mname], test_df["p_market_fair"].to_numpy(float),
                           f"{fold}_{mname}_vs_market_fair_{metric}", f"{fold}_{mname}_{metric}",
                           metric, extra={"fold": fold, "model": mname, "ref": "market_fair"})
        if "all" == mname:
            compare_to_ref(test_df, preds[mname], test_df["p_market_ask"].to_numpy(float),
                           f"{fold}_{mname}_vs_market_ask_brier", f"{fold}_{mname}_brier",
                           "brier", extra={"fold": fold, "model": mname, "ref": "market_ask"})
    # counterargument: market logit as baseline
    if "base_mkt" in models:
        for mname in ["h1_mkt", "h2_mkt", "h3_mkt", "all_mkt"]:
            if mname not in models:
                continue
            for metric in ["brier", "logloss"]:
                compare_to_ref(test_df, preds[mname], preds["base_mkt"],
                               f"{fold}_{mname}_vs_base_mkt_{metric}", f"{fold}_counterarg_mkt_{metric}",
                               metric, extra={"fold": fold, "model": mname, "ref": "base_mkt"})
    # candidate tests
    for cname, fam, cf in CANDIDATES:
        key = "cand__" + cname
        if key in models:
            for metric in ["brier", "logloss"]:
                compare_to_ref(test_df, preds[key], preds["base"],
                               f"{fold}_cand_{cname}_{metric}", "candidate_feature_discovery",
                               metric, extra={"fold": fold, "candidate": cname,
                                              "candidate_family": fam, "metric": metric})
    # fixed Q4 decision snapshot (first snapshot at/after t=2160 per leg)
    q4 = test_df[(test_df["t"] >= 2160) & (test_df["t"] <= 2280)].sort_values(["leg_id", "t"])
    q4 = q4.drop_duplicates("leg_id")
    if len(q4) > 20:
        q4_idx = q4.index.to_numpy()
        q4_models = {k: v[q4_idx] for k, v in preds.items()
                     if k in ["base", "h1", "h2", "h3", "all"]}
        for mname in ["h1", "h2", "h3", "all"]:
            if mname in q4_models:
                for metric in ["brier", "logloss"]:
                    compare_to_ref(q4, q4_models[mname], q4_models["base"],
                                   f"{fold}_q4fixed_{mname}_vs_base_{metric}",
                                   f"{fold}_fixed_decision_snapshot_{metric}", metric,
                                   extra={"fold": fold, "model": mname, "ref": "base"})
    # mechanism strata (predictive delta in hypothesized regimes)
    strata = {
        "h1_bonus": ("h1", (test_df["off_bonus"] == 1) | (test_df["def_bonus"] == 1)),
        "h1_no_bonus": ("h1", ~((test_df["off_bonus"] == 1) | (test_df["def_bonus"] == 1))),
        "h2_bench": ("h2", test_df["on_court"] == 0),
        "h2_reentry": ("h2", test_df["reentry_recent"] == 1),
        "h2_oncourt": ("h2", test_df["on_court"] == 1),
        "h3_late_close": ("h3", test_df["late_close"] == 1),
        "h3_late_bonus": ("h3", (test_df["late_close"] == 1) & ((test_df["off_bonus"] == 1) | (test_df["def_bonus"] == 1))),
    }
    for sname, (mname, mask) in strata.items():
        m = mask.fillna(False).to_numpy()
        if m.sum() < 30 or mname not in preds:
            continue
        sub = test_df.loc[m]
        p_mod = preds[mname][m]
        p_ref = preds["base"][m]
        for metric in ["brier", "logloss"]:
            compare_to_ref(sub, p_mod, p_ref, f"{fold}_stratum_{sname}_{mname}_{metric}",
                           f"{fold}_mechanism_strata_{metric}", metric,
                           extra={"fold": fold, "stratum": sname, "model": mname, "ref": "base"})
    return out, preds


def empirical_direction(snap_all):
    """H1/H2/H3 directional audit using next 2-minute state change on pts props."""
    out = {}
    d = snap_all[snap_all["stat"] == "pts"].sort_values(["leg_id", "t"]).copy()
    d["next_cur"] = d.groupby("leg_id")["cur_stat"].shift(-1)
    d["next_t"] = d.groupby("leg_id")["t"].shift(-1)
    d["dt"] = d["next_t"] - d["t"]
    d = d[(d["dt"] == GRID_STEP) & d["next_cur"].notna()].copy()
    d["d_stat"] = d["next_cur"] - d["cur_stat"]
    if len(d):
        d["bonus_any"] = ((d["off_bonus"] == 1) | (d["def_bonus"] == 1)).astype(float)
        for col in ["on_court", "bench_recent", "reentry_recent", "off_bonus",
                    "def_bonus", "bonus_any", "late_close", "clutch"]:
            g = d.groupby(col)["d_stat"].agg(["mean", "count"])
            out[col] = {str(k): {"mean_next2min_pts": float(v["mean"]), "n": int(v["count"])}
                        for k, v in g.iterrows()}
        g = d.groupby(["late_close"])[["team_fta_120", "opp_fta_120", "team_tov_120",
                                        "opp_tov_120", "team_fouls_120", "opp_fouls_120"]].mean()
        out["team_window_rates_by_late_close"] = {
            str(k): {c: float(v) for c, v in row.items()} for k, row in g.iterrows()}
    return out


def main():
    t_start = time.time()
    work = HERE / "_fbq771_work"
    work.mkdir(parents=True, exist_ok=True)
    force = "--rebuild" in sys.argv
    log("loading box_all and historical real-vig panel")
    box = pd.read_pickle(HERE / "fbq491_work/box_all.pkl")
    hist, hist_audit = load_hist_panel(box)
    log("historical audit", clean(hist_audit))
    season_audits = {}
    for s in SEASONS:
        log("snapshot", s)
        df, au = build_or_load_season(s, box, hist, work, force=force)
        season_audits[s] = clean(au)
        log("season done", s, clean({k: au.get(k) for k in ["rows_at_risk", "props", "games", "games_no_events", "games_no_starters", "player_stat_match"]}))
        del df
    log("building/loading F3 real Kalshi panel + Dec-2026 raw PBP snapshots")
    f3, snap_f3, f3_build_audit = build_or_load_f3(box, work, force=force)
    log("F3 build", clean({k: f3_build_audit.get(k) for k in ["rows_at_risk", "props", "games", "games_no_events", "games_no_starters", "player_stat_match"]}))
    if "f3_panel" in f3_build_audit:
        f3_audit = clean(f3_build_audit["f3_panel"])
    else:
        f3_audit = {"cached": True, "settled_rows_both_sides": int(len(f3)),
                    "settled_yes_rows": int((f3["side"] == "yes").sum()),
                    "settled_dates": int(f3["date"].nunique()),
                    "main_line_yes_rows": int((f3["is_main_line"] & (f3["side"] == "yes")).sum()),
                    "main_line_dates": int(f3.loc[f3["is_main_line"] & (f3["side"] == "yes"), "date"].nunique()),
                    "games": int(f3["gid"].nunique())}
    log("F3 audit", clean(f3_audit))
    del snap_f3
    import gc
    gc.collect()

    hist_unique = hist.drop_duplicates("leg_id").reset_index(drop=True)
    hist_pg = fold_pregame_panel(hist_unique)
    del hist_unique, hist, box
    import gc as _gc
    _gc.collect()
    log("memory after pregame panel", rss_mb())
    # pregame snapshot panel only contains pregame features (candidate pregame cols present)
    results = {
        "study": STUDY, "generated_at": datetime.utcnow().isoformat() + "Z",
        "data_audit": {"historical_panel": clean(hist_audit),
                       "season_snapshots": season_audits,
                       "f3_build": clean({k: f3_build_audit.get(k) for k in
                                          ["games", "rows", "games_no_events", "games_no_starters",
                                           "player_stat_match", "rows_at_risk", "props", "games_at_risk"]}),
                       "f3_panel": f3_audit},
        "folds": {}, "roi": {}, "empirical_direction": {},
    }
    all_snaps = []
    fold_defs = [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]
    for fold, train_seasons, test_season in fold_defs:
        log("fold", fold, "train", train_seasons, "test", test_season)
        train_df = load_train_numeric(work, train_seasons)
        test_df = load_test_compact(work, test_season)
        models = fit_models_for_fold(train_df, test_df, CANDIDATES)
        metrics, preds = run_fold_metrics(fold, train_df, test_df, models)
        results["folds"][fold] = clean(metrics)
        # pregame model + ROI diagnostic (paper only; real-vig consensus_main ask)
        tr_pg = hist_pg[hist_pg["season"].isin(train_seasons)].copy()
        te_pg = hist_pg[hist_pg["season"] == test_season].copy()
        # initial threshold tuning on chronological validation:
        if fold == "F1":
            val_season = "2023-24"
            d23 = sorted(hist_pg.loc[hist_pg["season"] == "2023-24", "date"].astype(str).unique())
            cut23 = d23[max(0, int(0.7 * len(d23)) - 1)]
            tr_sel = hist_pg[(hist_pg["season"] == "2023-24") &
                             (hist_pg["date"].astype(str) <= cut23)].copy()
            val_pg = hist_pg[(hist_pg["season"] == val_season) &
                             (hist_pg["date"].astype(str) > cut23)].copy()
        elif fold == "F2":
            tr_sel = hist_pg[hist_pg["season"] == "2023-24"].copy()
            val_pg = hist_pg[hist_pg["season"] == "2024-25"].copy()
        mod_sel = fit_logit(tr_sel, ALL_FEATS)
        val_pg = val_pg.copy()
        val_pg["p_model"] = predict_logit(mod_sel, val_pg)
        th_sel, th_val = tune_threshold(val_pg, price_col="market_ask", p_col="p_model")
        mod_pg = fit_logit(tr_pg, ALL_FEATS)
        te_pg = te_pg.copy()
        te_pg["p_model"] = predict_logit(mod_pg, te_pg)
        roi_fold = {
            "selected_threshold": th_sel,
            "validation_selection": clean(th_val),
            "pregame_test_all_legs": clean({
                "threshold_grid": {str(th): clean(roi_report(te_pg, th, "market_ask")) for th in [0.0, 0.02, 0.05, 0.08]},
                "selected_threshold": clean(roi_report(te_pg, th_sel, "market_ask")),
            }),
            "note": "paper pregame diagnostic using real-vig consensus_main ask and exact ceil fee; not live executable; no live ROI claim",
        }
        results["roi"][fold] = roi_fold
        log("fold metrics", fold, clean({k: metrics.get(k) for k in ["n_rows", "n_props", "n_games", "base", "all", "p_market_fair", "p_market_ask"]}))
        log("fold roi", fold, clean({"th": th_sel, "selected": roi_report(te_pg, th_sel, "market_ask").get("roi"),
                                     "n": roi_report(te_pg, th_sel, "market_ask").get("n_bets")}))
        # keep only compact test predictions for primary model? store later for frozen eval canonical
        # write canonical OOS preds chunk for frozen evaluator (test rows, primary ALL model)
        # use compact row-level: p_model=ALL, p_market=p_market_fair, outcome=y, date, gid, fee_type
        chunk = pd.DataFrame({
            "outcome": test_df["y"].astype(int).to_numpy(),
            "date": test_df["date"].astype(str).to_numpy(),
            "p_model": preds["all"],
            "p_market": test_df["p_market_fair"].to_numpy(float),
            "gid": test_df["gid"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        chunk.to_parquet(work / f"canonical_{fold}.parquet", index=False)
        del train_df, test_df, models, preds, chunk
        import gc
        gc.collect()
    # F3 fold
    log("fold F3 frozen prior-season fit -> Dec-2026 real Kalshi")
    train_df = load_train_numeric(work, SEASONS)
    test_df = load_test_compact(work, "f3")
    models = fit_models_for_fold(train_df, test_df, CANDIDATES)
    metrics, preds = run_fold_metrics("F3", train_df, test_df, models)
    results["folds"]["F3"] = clean(metrics)
    # pregame frozen model for F3 (all seasons pregame, all sides via merge to yes rows)
    mod_pg_frozen = fit_logit(hist_pg, ALL_FEATS)
    f3_pg_yes = pregame_rows(f3[f3["side"] == "yes"].drop_duplicates("ticker").reset_index(drop=True))
    f3_pg_yes["p_over_model"] = predict_logit(mod_pg_frozen, f3_pg_yes)
    p_map = f3_pg_yes.set_index("ticker")["p_over_model"]
    f3_pg = f3.copy()
    f3_pg["p_over_model"] = f3_pg["ticker"].map(p_map).astype(float)
    f3_pg["p_model"] = np.where(f3_pg["side"] == "yes", f3_pg["p_over_model"], 1.0 - f3_pg["p_over_model"])
    f3_pg["p_model"] = np.clip(f3_pg["p_model"], 0.001, 0.999)
    # F3 evaluation on YES side snapshots (all lines, main-line subset)
    y3 = test_df["y"].to_numpy(dtype=int)
    f3_snap_eval = {}
    for label, mask in [("all_yes", np.ones(len(test_df), dtype=bool)),
                        ("main_line_yes", test_df["is_main_line"].to_numpy(dtype=bool)
                         if "is_main_line" in test_df.columns else np.zeros(len(test_df), dtype=bool))]:
        sub = test_df[mask]
        if len(sub) < 50:
            f3_snap_eval[label] = {"n_rows": int(len(sub)), "note": "insufficient"}
            continue
        p_all = preds["all"][mask]
        p_base = preds["base"][mask]
        p_mkt = sub["p_market_fair"].to_numpy(float)
        p_ask = sub["p_market_ask"].to_numpy(float)
        ev = {"n_rows": int(len(sub)), "n_props": int(sub["leg_id"].nunique()),
              "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
              "base_brier_ll": brier_ll(sub["y"], p_base),
              "all_brier_ll": brier_ll(sub["y"], p_all),
              "market_fair_brier_ll": brier_ll(sub["y"], p_mkt),
              "market_ask_brier_ll": brier_ll(sub["y"], p_ask)}
        for metric in ["brier", "logloss"]:
            compare_to_ref(sub, p_all, p_base, f"F3_{label}_all_vs_base_{metric}",
                           f"F3_{label}_all_{metric}", metric,
                           extra={"fold": "F3", "model": "all", "ref": "base", "subset": label})
            compare_to_ref(sub, p_all, p_mkt, f"F3_{label}_all_vs_market_fair_{metric}",
                           f"F3_{label}_all_{metric}", metric,
                           extra={"fold": "F3", "model": "all", "ref": "market_fair", "subset": label})
        f3_snap_eval[label] = clean(ev)
    results["folds"]["F3_snapshot_eval"] = f3_snap_eval
    # F3 pregame paper ROI (main-line both sides and all-lines both sides)
    f3_roi = {}
    for label, dsub in [("main_line_both_sides", f3_pg[f3_pg["is_main_line"]]),
                        ("all_lines_both_sides", f3_pg)]:
        r = {}
        for th in [0.0, 0.02, 0.05, 0.08]:
            rr = roi_report(dsub, th, price_col="market_ask", p_col="p_model")
            r[str(th)] = clean(rr)
            if rr.get("n_bets", 0) > 0:
                r[str(th)]["stake_usd_100_per_bet"] = float(rr["stake"] * 100.0)
                r[str(th)]["profit_usd_100_per_bet"] = float(rr["profit"] * 100.0)
        f3_roi[label] = r
    results["roi"]["F3"] = {"pregame_paper": clean(f3_roi),
                            "note": "paper pregame diagnostic using real Kalshi asks (quote_time_log) and exact ceil fee; no live executable prop quotes, no live ROI claim; threshold grid reported without test tuning; F3 secondary"}
    # F3 snapshot primary ALL preds canonical chunk (YES side)
    chunk = pd.DataFrame({
        "outcome": test_df["y"].astype(int).to_numpy(),
        "date": test_df["date"].astype(str).to_numpy(),
        "p_model": preds["all"],
        "p_market": test_df["p_market_fair"].to_numpy(float),
        "gid": test_df["gid"].astype(str).to_numpy(),
        "fee_type": "taker",
    })
    chunk.to_parquet(work / "canonical_F3.parquet", index=False)
    del train_df, test_df, models, preds, chunk
    # empirical direction audit on all historical snapshots
    ed_cols = ["leg_id", "stat", "t", "cur_stat", "on_court", "bench_recent",
               "reentry_recent", "off_bonus", "def_bonus", "late_close", "clutch",
               "team_fta_120", "opp_fta_120", "team_tov_120", "opp_tov_120",
               "team_fouls_120", "opp_fouls_120"]
    ed_dfs = [pd.read_parquet(work / f"snap_{s}.parquet", columns=ed_cols) for s in SEASONS]
    ed = pd.concat(ed_dfs, ignore_index=True)
    ed = ed[ed["stat"] == "pts"].copy()
    del ed_dfs
    results["empirical_direction"] = clean(empirical_direction(ed))
    del ed
    # multiple testing correction across all collected tests
    keys = [t["key"] for t in TESTS]
    pv = np.array([t["p_used"] for t in TESTS], dtype=float)
    q_bh = bh_adjust(pv)
    q_holm = holm_adjust(pv)
    tests_out = []
    for i, t in enumerate(TESTS):
        rec = dict(t)
        rec["q_bh"] = float(q_bh[i])
        rec["q_holm"] = float(q_holm[i])
        tests_out.append(clean(rec))
    results["tests"] = tests_out
    results["n_tests"] = len(tests_out)
    results["candidate_tests"] = [t for t in tests_out if t["family"] == "candidate_feature_discovery"]
    # candidate family-specific correction
    if results["candidate_tests"]:
        cp = np.array([t["p_used"] for t in results["candidate_tests"]])
        cb = bh_adjust(cp)
        ch = holm_adjust(cp)
        for i, t in enumerate(results["candidate_tests"]):
            t["q_bh_candidate_family"] = float(cb[i])
            t["q_holm_candidate_family"] = float(ch[i])
    results["runtime_sec"] = round(time.time() - t_start, 1)
    with open(work / "results_core.json", "w") as fh:
        json.dump(clean(results), fh, indent=1)
    log("core done runtime", results["runtime_sec"], "tests", len(tests_out))
    # print compact summary
    for fold in ["F1", "F2", "F3"]:
        fm = results["folds"].get(fold, {})
        log(fold, json.dumps(clean({k: fm.get(k) for k in ["n_rows", "base", "h1", "h2", "h3", "all", "base_mkt", "p_market_fair", "p_market_ask"]}), sort_keys=True))
    log("F3 snapshot eval", json.dumps(clean(f3_snap_eval), sort_keys=True))
    log("roi", json.dumps(clean(results["roi"]), sort_keys=True)[:3000])


if __name__ == "__main__":
    if "--smoke" in sys.argv:
        main_smoke()
    else:
        main()
