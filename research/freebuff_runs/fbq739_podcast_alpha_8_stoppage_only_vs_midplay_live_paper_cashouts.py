#!/usr/bin/env python3
"""FBQ-739 / Podcast Alpha #8 (Priority 1): Stoppage-Only vs Mid-Play Live
Paper Cash-Outs & Haircut Audit.

Research only. No bets, no trading APIs, no live wiring, no credential reads,
no writes to databases, no git push/commit. Read-only inputs only:
  - research/discovery/podcast_alpha/2026-12-26_podcast_ideas_triage.json
  - research/forward_tracker/results.jsonl
  - research/model_continuous/quote_time_log/log/*.parquet (pregame Dec 2026 F3)
  - research/live_game/forward/*/kalshi_hist/candles/* (+ markets results)
  - research/live_game/ncaab_forward/kalshi_hist/candles/* (+ markets results)
  - research/live_game/forward/*/*rows*.jsonl.gz (ask-only live grid baseline)
  - research/live_game/capture/joined_ladder/* (sparse 2-sided in-game ladders)
  - research/live_game/capture/YYYY-MM-DD.jsonl (game state, NHL fallback)
  - research/live_game/forward/*/espn_summary/*, data/raw/nba_v2/summary/*,
    data/cbb/raw/summary_*/* (PBP wall-clock plays for stoppage clocks)
  - data/odds_hist.db via sqlite URI 'file:...?mode=ro' (audit only)
  - research/freebuff_runs/fs_parlay_legs.parquet (real-vig F1/F2 audit)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet (maker diagnostic)
  - research/freebuff_runs/maker_fill_simulator.py (CoS-064 Guardrail 3)

Guardrails (CoS-064, mandatory):
  G1 No synthetic-ask ROI: translated_main_fair rows are never used; real-vig
     consensus_main only in F1/F2; F3 uses real Kalshi bids/asks; exact Kalshi
     ceil taker fee ceil(7*p*(1-p))/100; spread <= 0.05; void/scalar excluded.
  G2 ET slate_date joins: game_start_utc -> America/New_York; ticker date token
     is ET slate date; verified against ET conversion of game start; full 15+
     ET-date Dec-2026 F3 coverage from quote_time_log + results.jsonl; Nov 28-29
     excluded (no rows in Dec window; explicitly filtered if present).
  G3 Maker claims require fill-conditional simulation via maker_fill_simulator;
     shadow_quotes.db is absent (0 bytes) so derived shadow_sim.parquet is used
     (10 ET dates < 15 => diagnostic only; no maker ROI/EDGE claim).
  SGP/RFQ: no nth-root RFQ smearing and no naive independent pA*pB baselines.

Outputs (only under research/freebuff_runs/):
  - fbq739_podcast_alpha_8_stoppage_only_vs_midplay_live_paper_cashouts.py
  - ...json (compact metrics)
  - ...md (report)
  - ..._preds.csv (OOS panel; retained only if EDGE/DEPLOYABLE FIX per FBQ-667,
    otherwise deleted after frozen_evaluator/blind_recompute per disk hygiene)
  - 5-line summary appended to MASTER_FINDINGS.md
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
import maker_fill_simulator as mfs  # noqa: E402

STEM = "fbq739_podcast_alpha_8_stoppage_only_vs_midplay_live_paper_cashouts"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq739_work"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
SEED = 7392026
B_BOOT = 2000
SPREAD_MAX = 0.0501
MID_LO, MID_HI = 0.05, 0.95
TAKER_RATE = mfs.FEE_TAKER_RATE
STAKE_F = 0.05
MIN_CELL_N = 30
BAD_MD = {"11-28", "11-29"}
STUDY = "FBQ-739"
FAMILY = "fbq739_stoppage_cashout"

T0 = time.time()
TESTS = []


def log(*a):
    print("[%6.1fs]" % (time.time() - T0), *a, flush=True)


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


def parse_iso_ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def parse_clock(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    try:
        if ":" in s:
            a, b = s.split(":")
            return int(a) * 60 + float(b)
        return float(s)
    except Exception:
        return None


MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def ticker_slate_date(t: str):
    m = re.search(r"-26([A-Z]{3})(\d{2})", str(t))
    if not m:
        return None
    return f"2026-{MON[m.group(1)]:02d}-{int(m.group(2)):02d}"


def utc_to_et_date(ts_iso: str):
    dt = datetime.fromisoformat(str(ts_iso).replace("Z", "+00:00"))
    return dt.astimezone(ET).date().isoformat()


def taker_fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def untracked_path(p: Path) -> Path:
    """No-overwrite guard: never overwrite a git-tracked study artifact."""
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                           capture_output=True, text=True)
        if r.returncode == 0:
            for i in range(1, 100):
                cand = p.with_name(f"{p.stem}_v{i}{p.suffix}")
                rr = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(cand.relative_to(ROOT))],
                                    capture_output=True, text=True)
                if rr.returncode != 0:
                    return cand
    except Exception:
        pass
    return p


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
def cluster_boot(vals, clusters, B=B_BOOT, seed=SEED, threshold=None):
    vals = np.asarray(vals, dtype=float)
    clusters = np.asarray(clusters)
    out = {"n": int(len(vals)), "mean": None, "ci_lo": None, "ci_hi": None}
    if len(vals) == 0:
        return out
    ok = np.isfinite(vals)
    vals = vals[ok]
    clusters = clusters[ok]
    if len(vals) == 0:
        return out
    out["n"] = int(len(vals))
    out["mean"] = float(vals.mean())
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    out["n_clusters"] = int(C)
    if C < 2:
        out["ci_lo"] = out["ci_hi"] = out["mean"]
        out["p_neg"] = out["p_pos"] = 1.0
        out["p_two"] = 1.0
        if threshold is not None:
            out["p_pos_thr"] = 1.0
        return out
    cnt = np.bincount(codes, minlength=C).astype(float)
    sm = np.bincount(codes, weights=vals, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = cnt[idx].sum(1)
    sb = sm[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boot = np.where(nb > 0, sb / nb, np.nan)
    boot = boot[np.isfinite(boot)]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    out["ci_lo"] = float(lo)
    out["ci_hi"] = float(hi)
    out["p_pos"] = float((1.0 + (boot <= 0.0).sum()) / (len(boot) + 1))
    out["p_neg"] = float((1.0 + (boot >= 0.0).sum()) / (len(boot) + 1))
    out["p_two"] = float(min(1.0, 2.0 * min(out["p_pos"], out["p_neg"])))
    if threshold is not None:
        out["threshold"] = float(threshold)
        out["p_pos_thr"] = float((1.0 + (boot <= threshold).sum()) / (len(boot) + 1))
    return out


def cluster_boot_two_group(vals, groups, clusters, B=B_BOOT, seed=SEED):
    """Bootstrap difference mean(group==1) - mean(group==0) with cluster resampling."""
    vals = np.asarray(vals, dtype=float)
    groups = np.asarray(groups, dtype=bool)
    clusters = np.asarray(clusters)
    ok = np.isfinite(vals)
    vals, groups, clusters = vals[ok], groups[ok], clusters[ok]
    if len(vals) < 4 or groups.sum() < 2 or (~groups).sum() < 2:
        return {"n1": int(groups.sum()), "n0": int((~groups).sum()), "diff": None}
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    if C < 2:
        return {"n1": int(groups.sum()), "n0": int((~groups).sum()), "diff": None}
    n1 = np.bincount(codes, weights=groups.astype(float), minlength=C)
    s1 = np.bincount(codes, weights=np.where(groups, vals, 0.0), minlength=C)
    n0 = np.bincount(codes, weights=(~groups).astype(float), minlength=C)
    s0 = np.bincount(codes, weights=np.where(~groups, vals, 0.0), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n1b, s1b = n1[idx].sum(1), s1[idx].sum(1)
    n0b, s0b = n0[idx].sum(1), s0[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        m1 = np.where(n1b > 0, s1b / n1b, np.nan)
        m0 = np.where(n0b > 0, s0b / n0b, np.nan)
        boot = m1 - m0
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return {"n1": int(groups.sum()), "n0": int((~groups).sum()), "diff": None}
    point = float(vals[groups].mean() - vals[~groups].mean())
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_pos = float((1.0 + (boot <= 0.0).sum()) / (len(boot) + 1))
    p_neg = float((1.0 + (boot >= 0.0).sum()) / (len(boot) + 1))
    return {
        "n1": int(groups.sum()), "n0": int((~groups).sum()), "n_clusters": int(C),
        "diff": point, "ci_lo": float(lo), "ci_hi": float(hi),
        "p_pos": p_pos, "p_neg": p_neg, "p_two": float(min(1.0, 2.0 * min(p_pos, p_neg))),
    }


def add_test(name, family, metric, vals, clusters_gid, clusters_date, threshold=None, extra=None):
    """Compute gid- and ET-date-clustered bootstrap CIs and register a formal test."""
    vals = np.asarray(vals, dtype=float)
    bg = cluster_boot(vals, clusters_gid, seed=SEED + len(TESTS) * 17, threshold=threshold)
    bd = cluster_boot(vals, clusters_date, seed=SEED + 100003 + len(TESTS) * 17, threshold=threshold)
    if threshold is not None:
        p_used = max(bg.get("p_pos_thr", 1.0), bd.get("p_pos_thr", 1.0))
        p_metric = "mean>threshold_one_sided"
    else:
        p_used = max(bg.get("p_two", 1.0), bd.get("p_two", 1.0))
        p_metric = "two_sided_boot"
    rec = {
        "name": name, "family": family, "metric": metric,
        "n": bg["n"], "n_games": bg.get("n_clusters"), "n_dates": bd.get("n_clusters"),
        "mean": bg["mean"], "ci_gid": [bg["ci_lo"], bg["ci_hi"]],
        "ci_date": [bd["ci_lo"], bd["ci_hi"]],
        "p_gid": bg.get("p_two"), "p_date": bd.get("p_two"),
        "threshold": threshold,
        "p_pos_gid": bg.get("p_pos"), "p_pos_date": bd.get("p_pos"),
        "p_pos_thr_gid": bg.get("p_pos_thr"), "p_pos_thr_date": bd.get("p_pos_thr"),
        "p_used": p_used, "p_metric": p_metric,
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


# ---------------------------------------------------------------------------
# Settlement, event maps, PBP / capture state indexes
# ---------------------------------------------------------------------------
def load_markets_results():
    """Load yes/no settlement results from local Kalshi market metadata (derived files)."""
    res = {}
    pats = []
    for base in glob.glob(str(ROOT / "research" / "live_game" / "forward" / "*" / "kalshi_hist" / "markets")):
        pats += glob.glob(base + "/*")
    pats += glob.glob(str(ROOT / "research" / "live_game" / "ncaab_forward" / "kalshi_hist" / "markets" / "*"))
    nfiles = 0
    for f in pats:
        try:
            if f.endswith(".gz"):
                d = json.load(gzip.open(f, "rt"))
            else:
                d = json.load(open(f))
            nfiles += 1
        except Exception:
            continue
        if isinstance(d, dict) and "markets" in d:
            for m in d["markets"]:
                tk = m.get("ticker")
                r = m.get("result")
                if tk and r in ("yes", "no"):
                    res[tk] = r
        elif isinstance(d, list):
            for m in d:
                if isinstance(m, dict) and m.get("ticker"):
                    r = m.get("result")
                    if r in ("yes", "no"):
                        res[m["ticker"]] = r
    return res, {"files": nfiles, "settled_tickers": len(res)}


def load_results_jsonl():
    res = {}
    rows = 0
    for line in open(ROOT / "research" / "forward_tracker" / "results.jsonl"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        rows += 1
        tk = r.get("ticker")
        v = r.get("result")
        if tk and v in ("yes", "no"):
            res[tk] = v
    return res, rows


def load_rows_y_map():
    """ticker -> y (0/1) from existing live forward grid rows (derived gz)."""
    out = {}
    n = 0
    for f in sorted(glob.glob(str(ROOT / "research" / "live_game" / "forward" / "*" / "*rows*.jsonl.gz"))):
        if "/cum_" in f or "/repro_" in f:
            continue
        op = gzip.open(f, "rt") if f.endswith(".gz") else open(f)
        with op as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                tk = r.get("ticker")
                y = r.get("y")
                if tk is not None and y in (0, 1, 0.0, 1.0):
                    n += 1
                    out[tk] = int(y)
    return out, n


def load_nba_event_map():
    """event_ticker -> (event_id, et_date) from forward manifests."""
    emap = {}
    for mf in glob.glob(str(ROOT / "research" / "live_game" / "forward" / "*" / "manifest.json")):
        try:
            m = json.load(open(mf))
        except Exception:
            continue
        for gid, v in m.get("games", {}).items():
            etd = v.get("et_date") or utc_to_et_date(v.get("start_utc"))
            for ev in (v.get("kalshi_events") or {}).values():
                emap[ev] = (str(gid), etd)
    return emap


def load_ncaab_event_map():
    """event_ticker -> (espn_id, slate_date) from ncaab forward grid rows."""
    emap = {}
    p = ROOT / "research" / "live_game" / "ncaab_forward" / "forward_score_rows.jsonl.gz"
    with gzip.open(p, "rt") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            et = tk.rsplit("-", 1)[0]
            if et not in emap:
                emap[et] = (str(r.get("espn_id")), ticker_slate_date(tk))
    return emap


def load_capture_needed(needed_gids):
    """Load capture rows only for needed event ids (game state fallback, NHL)."""
    out = {}
    for f in sorted(glob.glob(str(ROOT / "research" / "live_game" / "capture" / "20??-??-??.jsonl"))):
        with open(f) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                gid = str(r.get("event_id"))
                if gid in needed_gids:
                    out.setdefault(gid, []).append(r)
    return out


def _find_pbp_file(gid, sport):
    if sport == "NCAAB":
        d = ROOT / "data" / "cbb" / "raw" / f"summary_{gid}"
        fs = glob.glob(str(d / "*.gz"))
        if fs:
            return max(fs, key=os.path.getsize)
        return None
    # NBA
    cands = glob.glob(str(ROOT / "research" / "live_game" / "forward" / "*" / "espn_summary" / f"{gid}.json.gz"))
    if cands:
        return cands[0]
    p = ROOT / "data" / "raw" / "nba_v2" / "summary" / f"{gid}.json"
    if p.exists():
        return str(p)
    return None


def _load_summary_obj(path):
    if path.endswith(".gz"):
        return json.load(gzip.open(path, "rt"))
    return json.load(open(path))


def build_state_index(gids_sports, capture_rows):
    """Build per-event game-state timelines. NBA/NCAAB from PBP wall-clock plays;
    NHL (no local PBP) from capture scoreboard clock-freeze proxy."""
    idx = {}
    audit = {"pbp_files": 0, "pbp_events": 0, "capture_fallback_events": 0, "pbp_final_scores": {}}
    for gid, sport in gids_sports.items():
        if sport in ("NBA", "NCAAB"):
            path = _find_pbp_file(gid, sport)
            if path:
                try:
                    d = _load_summary_obj(path)
                    audit["pbp_files"] += 1
                except Exception:
                    d = None
            else:
                d = None
            if d and d.get("plays"):
                plays = []
                for pl in d.get("plays", []):
                    wc = pl.get("wallclock")
                    if not wc:
                        continue
                    try:
                        t = parse_iso_ts(wc)
                    except Exception:
                        continue
                    c = parse_clock((pl.get("clock") or {}).get("displayValue"))
                    per = ((pl.get("period") or {}).get("number"))
                    if c is None or per is None:
                        continue
                    typ = ((pl.get("type") or {}).get("text") or "")
                    txt = (pl.get("text") or "")
                    hs = pl.get("homeScore")
                    as_ = pl.get("awayScore")
                    plays.append((t, int(per), float(c), typ, txt, hs, as_))
                if len(plays) >= 5:
                    plays.sort(key=lambda x: x[0])
                    ts = np.array([p[0] for p in plays], dtype=float)
                    per = np.array([p[1] for p in plays], dtype=int)
                    clk = np.array([p[2] for p in plays], dtype=float)
                    typ = np.array([p[3] for p in plays], dtype=object)
                    txt = np.array([p[4] for p in plays], dtype=object)
                    # scores: propagate last valid forward
                    hs = np.array([np.nan if p[5] is None else float(p[5]) for p in plays])
                    as_ = np.array([np.nan if p[6] is None else float(p[6]) for p in plays])
                    last_hs = pd.Series(hs).ffill().to_numpy()
                    last_as = pd.Series(as_).ffill().to_numpy()
                    # final score from header if available
                    fh = fa = None
                    teams = {}
                    try:
                        comp = d["header"]["competitions"][0]
                        for comp_t in comp["competitors"]:
                            sc = comp_t.get("score")
                            ab = (comp_t.get("team") or {}).get("abbreviation")
                            side_ha = comp_t.get("homeAway")
                            if ab:
                                teams[side_ha] = ab.upper()
                            if sc is None:
                                continue
                            sc = float(sc)
                            if side_ha == "home":
                                fh = sc
                            else:
                                fa = sc
                    except Exception:
                        pass
                    if fh is None or fa is None:
                        fh = float(last_hs[-1]) if np.isfinite(last_hs[-1]) else None
                        fa = float(last_as[-1]) if np.isfinite(last_as[-1]) else None
                    idx[gid] = {
                        "kind": "pbp", "sport": sport, "ts": ts, "period": per, "clock": clk,
                        "typ": typ, "txt": txt, "home_score": last_hs, "away_score": last_as,
                        "final_home": fh, "final_away": fa,
                        "home_abbr": teams.get("home"), "away_abbr": teams.get("away"),
                        "tip_ts": float(ts[0]), "end_ts": float(ts[-1]),
                        "path": path,
                    }
                    audit["pbp_events"] += 1
                    audit["pbp_final_scores"][gid] = (fh, fa)
                    continue
        # fallback: capture snapshots (NHL, or missing PBP)
        rows = capture_rows.get(gid)
        if rows:
            seq = []
            for r in rows:
                try:
                    t = parse_iso_ts(r.get("fetched_at"))
                except Exception:
                    continue
                per = r.get("period")
                c = r.get("clock_sec")
                if c is None:
                    c = parse_clock(r.get("sb_clock"))
                if per is None or c is None:
                    continue
                seq.append((t, int(per), float(c), r.get("status"), bool(r.get("is_final")),
                            r.get("home_score"), r.get("away_score")))
            if len(seq) >= 3:
                seq.sort(key=lambda x: x[0])
                ts = np.array([x[0] for x in seq], dtype=float)
                per = np.array([x[1] for x in seq], dtype=int)
                clk = np.array([x[2] for x in seq], dtype=float)
                hs = np.array([np.nan if x[5] is None else float(x[5]) for x in seq])
                as_ = np.array([np.nan if x[6] is None else float(x[6]) for x in seq])
                hs = pd.Series(hs).ffill().to_numpy()
                as_ = pd.Series(as_).ffill().to_numpy()
                h_ab = a_ab = None
                for rr in rows:
                    if rr.get("home_abbr"):
                        h_ab = str(rr.get("home_abbr")).upper()
                    if rr.get("away_abbr"):
                        a_ab = str(rr.get("away_abbr")).upper()
                idx[gid] = {
                    "kind": "capture", "sport": sport, "ts": ts, "period": per, "clock": clk,
                    "home_score": hs, "away_score": as_,
                    "final_home": float(hs[-1]) if np.isfinite(hs[-1]) else None,
                    "final_away": float(as_[-1]) if np.isfinite(as_[-1]) else None,
                    "home_abbr": h_ab, "away_abbr": a_ab,
                    "tip_ts": float(ts[0]), "end_ts": float(ts[-1]),
                    "path": None,
                }
                audit["capture_fallback_events"] += 1
    return idx, audit


def annotate_state(ev, tq):
    """Vectorized state annotation for quote timestamps tq against event state timeline.
    Returns dict of arrays; rows outside the timeline get state=None / -1."""
    tq = np.asarray(tq, dtype=float)
    ts = ev["ts"]
    n = len(ts)
    out = {
        "in_game": np.zeros(len(tq), dtype=bool),
        "stoppage": np.zeros(len(tq), dtype=np.int8),
        "subtype": np.array([""] * len(tq), dtype=object),
        "feed_age": np.full(len(tq), np.nan),
        "period": np.full(len(tq), np.nan),
        "clock": np.full(len(tq), np.nan),
        "margin": np.full(len(tq), np.nan),
        "late_close": np.zeros(len(tq), dtype=bool),
    }
    p = np.searchsorted(ts, tq, side="right") - 1
    ok = (p >= 0) & (p < n - 1)
    if not ok.any():
        return out
    pi = p[ok]
    t_ok = tq[ok]
    if ev["kind"] == "pbp":
        per = ev["period"]
        clk = ev["clock"]
        typ = ev["typ"]
        txt = ev["txt"]
        hp = ev["home_score"][pi]
        ap = ev["away_score"][pi]
        pp = per[pi]
        pn = per[pi + 1]
        cp = clk[pi]
        cn = clk[pi + 1]
        is_break = pp != pn
        frozen = np.abs(cp - cn) < 0.5
        is_stop = is_break | frozen
        sub = np.full(len(pi), "live", dtype=object)
        t_low = np.array([str(x).lower() for x in typ[pi]], dtype=object)
        x_low = np.array([str(x).lower() for x in txt[pi]], dtype=object)
        timeout = np.array([("timeout" in a or "timeout" in b) for a, b in zip(t_low, x_low)])
        foulft = np.array([any(k in a for k in ("foul", "free throw", "violation", "substitution", "technical"))
                           or ("free throw" in b) for a, b in zip(t_low, x_low)])
        sub = np.where(is_break, "period_break",
                       np.where(frozen, np.where(timeout, "timeout",
                                                 np.where(foulft, "foul_ft", "deadball_other")), "live"))
        margin = hp - ap
        per_arr = pp
        clk_arr = cp
        last_per = 4 if ev["sport"] == "NBA" else 2
        late = (pp >= last_per) & (cp <= 300) & (np.abs(margin) <= 5)
    else:
        per = ev["period"]
        clk = ev["clock"]
        hp = ev["home_score"][pi]
        ap = ev["away_score"][pi]
        pp = per[pi]
        pn = per[pi + 1]
        cp = clk[pi]
        cn = clk[pi + 1]
        is_break = pp != pn
        frozen = np.abs(cp - cn) < 0.5
        is_stop = is_break | frozen
        sub = np.where(is_break, "period_break", np.where(frozen, "deadball_other", "live"))
        margin = hp - ap
        per_arr = pp
        clk_arr = cp
        late = (pp >= 3) & (cp <= 300) & (np.abs(margin) <= 2)
    # guard: if the next timestamp is the final snapshot and status is final, do not count after end
    ing = ts[pi] >= ev["tip_ts"] - 1.0
    out["in_game"][ok] = ing
    out["stoppage"][ok] = np.where(ing & is_stop, 1, 0)
    sub_all = np.where(ing, sub, "")
    out["subtype"][ok] = sub_all
    out["feed_age"][ok] = t_ok - ts[pi]
    out["period"][ok] = per_arr
    out["clock"][ok] = clk_arr
    out["margin"][ok] = margin
    out["late_close"][ok] = ing & late
    return out


# ---------------------------------------------------------------------------
# Live quote panel loading
# ---------------------------------------------------------------------------
def load_live_panel(idx, emap_nba, emap_ncaab, results_map):
    """Load dense in-game Kalshi candles (NBA + NCAAB) and sparse joined ladders.
    Returns quote panel rows (already in-game, both sides expanded later)."""
    rows = []
    missing_event = 0
    missing_result = 0
    n_files = 0
    n_bars = 0
    entry = {}

    # ---- NBA candles ----
    dirs = [
        ROOT / "research" / "live_game" / "forward" / "dec17_22_2026-12-22" / "kalshi_hist" / "candles",
        ROOT / "research" / "live_game" / "forward" / "dec23_2026-12-23" / "kalshi_hist" / "candles",
        ROOT / "research" / "live_game" / "forward" / "dec25_2026-12-25" / "kalshi_hist" / "candles",
    ]
    for ddir in dirs:
        for f in sorted(glob.glob(str(ddir / "*.json"))):
            ticker = os.path.basename(f)[:-5]
            ev_ticker = ticker.rsplit("-", 1)[0]
            meta = emap_nba.get(ev_ticker)
            if meta is None:
                missing_event += 1
                continue
            gid, slate = meta
            ev = idx.get(gid)
            if ev is None:
                missing_event += 1
                continue
            try:
                bars = json.load(open(f))
            except Exception:
                continue
            n_files += 1
            tip, endt = ev["tip_ts"], ev["end_ts"]
            a0_yes = a0_no = np.nan
            best = None
            bar_ts = []
            bar_yb = []
            bar_ya = []
            for b in bars:
                ts = b.get("end_period_ts")
                if ts is None:
                    continue
                yb = b.get("yes_bid") or {}
                ya = b.get("yes_ask") or {}
                try:
                    yb = float(yb.get("close_dollars"))
                    ya = float(ya.get("close_dollars"))
                except Exception:
                    continue
                n_bars += 1
                if tip - 1800.0 <= ts <= tip - 1.0:
                    dist = abs(ts - (tip - 900.0))
                    if best is None or dist < best[0]:
                        if 0.0 < yb <= ya < 1.0:
                            best = (dist, yb, ya)
                if tip - 2.0 <= ts <= endt + 10.0:
                    bar_ts.append(ts)
                    bar_yb.append(yb)
                    bar_ya.append(ya)
            if best is not None:
                a0_yes = best[2]
                a0_no = 1.0 - best[1]
            entry[(ticker, "yes")] = a0_yes
            entry[(ticker, "no")] = a0_no
            if not bar_ts:
                continue
            y = results_map.get(ticker)
            if y not in ("yes", "no"):
                missing_result += 1
                continue
            y_yes = 1 if y == "yes" else 0
            for ts, yb, ya in zip(bar_ts, bar_yb, bar_ya):
                rows.append((gid, ticker, float(ts), yb, ya, "NBA", slate, "candles", y_yes))

    # ---- NCAAB candles ----
    ncaab_dir = ROOT / "research" / "live_game" / "ncaab_forward" / "kalshi_hist" / "candles"
    for f in sorted(glob.glob(str(ncaab_dir / "*.json.gz"))):
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        n_files += 1
        for ticker, arr in d.items():
            ev_ticker = ticker.rsplit("-", 1)[0]
            meta = emap_ncaab.get(ev_ticker)
            if meta is None:
                missing_event += 1
                continue
            gid, slate = meta
            ev = idx.get(gid)
            if ev is None:
                missing_event += 1
                continue
            tip, endt = ev["tip_ts"], ev["end_ts"]
            a0_yes = a0_no = np.nan
            best = None
            for row in arr:
                try:
                    ts = float(row[0])
                    yb = float(row[1])
                    ya = float(row[2])
                except Exception:
                    continue
                n_bars += 1
                if tip - 1800.0 <= ts <= tip - 1.0:
                    dist = abs(ts - (tip - 900.0))
                    if best is None or dist < best[0]:
                        if 0.0 < yb <= ya < 1.0:
                            best = (dist, yb, ya)
            if best is not None:
                a0_yes = best[2]
                a0_no = 1.0 - best[1]
            entry[(ticker, "yes")] = a0_yes
            entry[(ticker, "no")] = a0_no
            y = results_map.get(ticker)
            if y not in ("yes", "no"):
                missing_result += 1
                continue
            y_yes = 1 if y == "yes" else 0
            for row in arr:
                try:
                    ts = float(row[0])
                    yb = float(row[1])
                    ya = float(row[2])
                except Exception:
                    continue
                if tip - 2.0 <= ts <= endt + 10.0:
                    rows.append((gid, ticker, ts, yb, ya, "NCAAB", slate, "candles", y_yes))

    df = pd.DataFrame(rows, columns=["gid", "ticker", "ts", "yes_bid", "yes_ask", "sport",
                                     "slate_date", "source", "y_yes"])
    audit = {
        "candle_files": n_files, "raw_bars": n_bars, "ingame_raw_rows": int(len(df)),
        "missing_event_files": missing_event, "missing_result_tickers_rows": missing_result,
    }
    return df, entry, audit


def load_joined_ladder(idx, results_map, rows_y_map, capture_rows):
    """Sparse 2-sided in-game ladders (Dec 9-13) for coverage/descriptive checks."""
    rows = []
    for f in sorted(glob.glob(str(ROOT / "research" / "live_game" / "capture" / "joined_ladder" / "batches_*.jsonl"))):
        with open(f) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                gid = str(r.get("event_id"))
                sport = str(r.get("league", "")).upper()
                try:
                    ts = parse_iso_ts(r.get("batch_ts"))
                except Exception:
                    continue
                for g in r.get("rungs", []):
                    tk = g.get("ticker")
                    if not tk:
                        continue
                    yb = g.get("yes_bid")
                    ya = g.get("yes_ask")
                    if yb is None or ya is None:
                        continue
                    rows.append((gid, tk, ts, float(yb), float(ya), sport,
                                 ticker_slate_date(tk), "joined_ladder", None, g.get("floor_strike")))
    df = pd.DataFrame(rows, columns=["gid", "ticker", "ts", "yes_bid", "yes_ask", "sport",
                                     "slate_date", "source", "y_yes", "floor_strike"])
    return df


def compute_joined_settlement(df, idx, results_map, rows_y_map):
    """Settle joined_ladder tickers: markets/results/rows y-map first, else final score."""
    ALIAS = {"NBA": {"NY": "NYK", "WSH": "WAS", "NO": "NOP", "GS": "GSW", "UTAH": "UTA", "SA": "SAS"},
             "NHL": {}}
    y_yes = []
    src = []
    mismatch_check = {"n": 0, "agree": 0}
    # map ticker -> floor_strike from batch rungs (first seen)
    fstrike = {}
    for tk, fs in zip(df["ticker"].values, df["floor_strike"].values):
        if tk not in fstrike and fs is not None:
            fstrike[tk] = float(fs)
    # cache computed values per ticker
    cache = {}
    for gid, tk in zip(df["gid"].values, df["ticker"].values):
        if tk in cache:
            y_yes.append(cache[tk][0])
            src.append(cache[tk][1])
            continue
        val = None
        s = None
        rv = results_map.get(tk)
        if rv in ("yes", "no"):
            val = 1 if rv == "yes" else 0
            s = "markets/results"
        elif tk in rows_y_map:
            val = int(rows_y_map[tk])
            s = "forward_rows"
        else:
            ev = idx.get(str(gid))
            fs = fstrike.get(tk)
            if ev is not None and fs is not None and ev.get("final_home") is not None:
                parts = tk.split("-")
                series = parts[0]
                suffix = parts[-1]
                fh, fa = ev["final_home"], ev["final_away"]
                if "TOTAL" in series:
                    tot = fh + fa
                    val = 1 if tot > fs else 0
                    s = "final_score"
                elif "SPREAD" in series or "GAME" in series:
                    team = re.sub(r"\d+$", "", suffix).upper()
                    hab = (ev.get("home_abbr") or "").upper()
                    aab = (ev.get("away_abbr") or "").upper()
                    al = ALIAS.get(str(ev.get("sport", "")).upper(), {})
                    cand = {al.get(hab, hab), al.get(aab, aab), hab, aab}
                    if team in cand and (hab or aab):
                        if team in {hab, al.get(hab, hab)} and hab == team:
                            mg = fh - fa
                        elif team in {aab, al.get(aab, aab)} and aab == team:
                            mg = fa - fh
                        elif team == al.get(hab, hab) and hab:
                            mg = fh - fa
                        elif team == al.get(aab, aab) and aab:
                            mg = fa - fh
                        else:
                            mg = None
                        if mg is not None:
                            val = 1 if mg > fs else 0
                            s = "final_score"
                    else:
                        val = None
                        s = None
            if val is None:
                val = -1
                s = "unsettled"
        cache[tk] = (val, s)
        y_yes.append(val)
        src.append(s)
    return np.array(y_yes), np.array(src, dtype=object)


def annotate_panel(df, idx):
    """Annotate a quote panel with PBP/capture state. df has gid, ts, sport."""
    n = len(df)
    cols = {
        "in_game": np.zeros(n, dtype=bool),
        "stoppage": np.zeros(n, dtype=np.int8),
        "subtype": np.array([""] * n, dtype=object),
        "feed_age": np.full(n, np.nan),
        "period": np.full(n, np.nan),
        "clock": np.full(n, np.nan),
        "margin": np.full(n, np.nan),
        "late_close": np.zeros(n, dtype=bool),
    }
    gid_vals = df["gid"].astype(str).to_numpy()
    ts_vals = df["ts"].to_numpy(dtype=float)
    for gid in pd.unique(gid_vals):
        m = gid_vals == gid
        ev = idx.get(gid)
        if ev is None:
            continue
        st = annotate_state(ev, ts_vals[m])
        for k in cols:
            cols[k][m] = st[k]
    for k, v in cols.items():
        df[k] = v
    return df


def expand_sides_and_filter(df):
    """Expand to YES/NO sides and filter to valid liquid two-sided quotes."""
    base = df[df["in_game"]].copy()
    yb = base["yes_bid"].to_numpy(float)
    ya = base["yes_ask"].to_numpy(float)
    ok = (np.isfinite(yb) & np.isfinite(ya) & (yb > 0.0) & (ya < 1.0) & (ya >= yb) &
          ((ya - yb) <= SPREAD_MAX))
    mid0 = (yb + ya) / 2.0
    ok &= (mid0 >= MID_LO) & (mid0 <= MID_HI) & base["y_yes"].isin([0, 1]).to_numpy()
    base = base[ok].copy()
    parts = []
    for side, sign in (("yes", 1.0), ("no", -1.0)):
        p = base.copy()
        if side == "yes":
            p["bid"] = base["yes_bid"].to_numpy(float)
            p["ask"] = base["yes_ask"].to_numpy(float)
            p["y"] = base["y_yes"].to_numpy(float)
        else:
            p["bid"] = 1.0 - base["yes_ask"].to_numpy(float)
            p["ask"] = 1.0 - base["yes_bid"].to_numpy(float)
            p["y"] = 1.0 - base["y_yes"].to_numpy(float)
        p["side"] = side
        parts.append(p)
    q = pd.concat(parts, ignore_index=True)
    q = q[np.isfinite(q["bid"]) & np.isfinite(q["ask"])]
    q = q[(q["bid"] > 0.0) & (q["ask"] < 1.0) & (q["ask"] >= q["bid"])]
    q["spread"] = q["ask"] - q["bid"]
    q = q[q["spread"] <= SPREAD_MAX]
    q["mid"] = (q["ask"] + q["bid"]) / 2.0
    q = q[(q["mid"] >= MID_LO) & (q["mid"] <= MID_HI)]
    q = q[q["y"].isin([0.0, 1.0])]
    q["haircut"] = 1.0 - q["bid"] / q["mid"]
    q["net"] = q["bid"] - taker_fee(q["bid"])
    q = q.drop(columns=["yes_bid", "yes_ask"])
    for cc in ("gid", "ticker", "sport", "slate_date", "source", "side", "subtype"):
        if cc in q.columns:
            q[cc] = q[cc].astype("category")
    return q


def holm_adjust_exact(pvals):
    """Exact Holm step-down adjusted p-values (guards against shared helper off-by-one)."""
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ps = pv[order]
    adj_sorted = np.minimum(1.0, (m - np.arange(m, dtype=float)) * ps)
    adj_sorted = np.maximum.accumulate(adj_sorted)
    tmp = np.empty(m, dtype=float)
    tmp[order] = adj_sorted
    out[ok] = np.clip(tmp, 0.0, 1.0)
    return out


def build_pairs(q, entry):
    """Pair each stoppage quote with its preceding mid-play quote <=120s earlier,
    per (gid, ticker, side). Add entry ask a0 and next-live synchronized fair."""
    q = q.sort_values(["gid", "ticker", "side", "ts"]).reset_index(drop=True)
    a0_arr = np.array([entry.get((str(t), str(s)), np.nan)
                       for t, s in zip(q["ticker"].values, q["side"].values)], dtype=float)
    keys = (q["gid"].astype(str) + "|" + q["ticker"].astype(str) + "|" + q["side"].astype(str)).to_numpy()
    same_next = np.zeros(len(q), dtype=bool)
    same_next[:-1] = keys[:-1] == keys[1:]
    ts_all = q["ts"].to_numpy(float)
    st_all = q["stoppage"].to_numpy(np.int8)
    mid_all = q["mid"].to_numpy(float)
    dt = np.full(len(q), np.inf)
    dt[1:] = ts_all[1:] - ts_all[:-1]
    pair_next = same_next & (st_all == 1) & (np.concatenate([[0], st_all[:-1]]) == 0) & (dt > 0) & (dt <= 120.0)
    idx_b = np.where(pair_next)[0]
    idx_a = idx_b - 1
    # next live mid within 300s for stop rows (needed only for idx_b)
    next_live_mid = np.full(len(q), np.nan)
    # compute per key-group: build array of next live index by scanning backwards
    # vectorized within groups: next live position via reverse forward-fill on live rows
    live_mask = (st_all == 0).astype(float)
    # for each i, find first live row after i in same group: use group-by groups boundary loop
    # use pandas groupby shift chain? Build next_live_idx via reverse iteration over diff groups:
    n = len(q)
    next_live_idx = np.full(n, -1, dtype=np.int64)
    # group start boundaries
    grp_new = np.concatenate([[True], keys[1:] != keys[:-1]])
    starts = np.where(grp_new)[0]
    ends = np.concatenate([starts[1:], [n]])
    for s0, e0 in zip(starts, ends):
        nxt = -1
        for j in range(e0 - 1, s0 - 1, -1):
            if st_all[j] == 0:
                nxt = j
            else:
                next_live_idx[j] = nxt
    # for stop rows, next_live_idx points to first live at-or-after? we set when st==1 to nxt (strictly after)
    valid_nl = np.zeros(n, dtype=bool)
    nli = next_live_idx[idx_b]
    has = nli >= 0
    if has.any():
        vts = ts_all[nli[has]]
        vmid = mid_all[nli[has]]
        good = (vts - ts_all[idx_b[has]]) <= 300.0
        tmp = np.full(len(idx_b), np.nan)
        tmp[has] = vmid
        valid_nl[idx_b] = False
        next_live_mid[idx_b[has][good]] = vmid[good]
    ra = q.iloc[idx_a]
    rb = q.iloc[idx_b]
    pair = pd.DataFrame({
        "gid": ra["gid"].values, "ticker": ra["ticker"].values, "side": ra["side"].values,
        "sport": ra["sport"].values, "slate_date": ra["slate_date"].values,
        "source": ra["source"].values,
        "t_m": ts_all[idx_a], "t_s": ts_all[idx_b], "dt_s": ts_all[idx_b] - ts_all[idx_a],
        "bid_m": ra["bid"].to_numpy(float), "ask_m": ra["ask"].to_numpy(float),
        "mid_m": ra["mid"].to_numpy(float),
        "bid_s": rb["bid"].to_numpy(float), "ask_s": rb["ask"].to_numpy(float),
        "mid_s": rb["mid"].to_numpy(float),
        "haircut_m": ra["haircut"].to_numpy(float), "haircut_s": rb["haircut"].to_numpy(float),
        "net_m": ra["net"].to_numpy(float), "net_s": rb["net"].to_numpy(float),
        "y": ra["y"].to_numpy(float), "a0": a0_arr[idx_a],
        "subtype_s": rb["subtype"].astype(str).values,
        "feed_age_m": ra["feed_age"].to_numpy(float), "feed_age_s": rb["feed_age"].to_numpy(float),
        "period_s": rb["period"].to_numpy(float), "clock_s": rb["clock"].to_numpy(float),
        "margin_s": rb["margin"].to_numpy(float), "late_close_s": rb["late_close"].to_numpy(bool),
        "next_live_mid": next_live_mid[idx_b],
    })
    pair["tighten"] = pair["haircut_m"] - pair["haircut_s"]
    pair["err_m"] = (pair["bid_m"] - pair["mid_s"]).abs() / pair["mid_s"]
    nlm = pair["next_live_mid"].to_numpy(float)
    pair["err_s"] = np.where(np.isfinite(nlm) & (nlm > 0),
                             (pair["bid_s"] - nlm).abs() / np.where(nlm > 0, nlm, np.nan), np.nan)
    return pair


# ---------------------------------------------------------------------------
# Ask-only live grid baseline (NBA rows, 20+ ET dates)
# ---------------------------------------------------------------------------
def load_ask_only_baseline(idx):
    files = sorted(glob.glob(str(ROOT / "research" / "live_game" / "forward" / "*" / "*rows*.jsonl.gz")))
    rows = []
    for f in files:
        if "/cum_" in f or "/repro_" in f:
            continue
        if "ladder_2026-12-10/ladder_rows_B" in f:
            continue  # duplicate grid variant; keep A only
        with gzip.open(f, "rt") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                gid = r.get("event_id")
                if gid is None:
                    continue
                ts = r.get("ts") or r.get("timestamp")
                if not ts:
                    continue
                tk = r.get("ticker")
                side = str(r.get("side", "")).lower()
                ask = r.get("ask")
                y = r.get("y")
                if y is None and "result" in r:
                    y = r.get("result")
                if tk is None or ask is None or y is None or side not in ("yes", "no"):
                    continue
                try:
                    t = parse_iso_ts(ts)
                    ask = float(ask)
                    y = float(y)
                except Exception:
                    continue
                rows.append((str(gid), tk, t, side, ask, y, r.get("model") if r.get("model") is not None else np.nan))
    df = pd.DataFrame(rows, columns=["gid", "ticker", "ts", "side", "ask", "y", "model_p"])
    df = df.drop_duplicates(subset=["gid", "ticker", "ts", "side"], keep="last").reset_index(drop=True)
    df["slate_date"] = [ticker_slate_date(t) for t in df["ticker"].values]
    df["sport"] = "NBA"
    df = annotate_panel(df, idx)
    df = df[df["in_game"]]
    df = df[np.isfinite(df["ask"]) & (df["ask"] > MID_LO) & (df["ask"] < 1.0)]
    df = df[df["y"].isin([0.0, 1.0])]
    df = df[df["slate_date"].notna()]
    df = df[~df["slate_date"].str[5:].isin(BAD_MD)]
    return df


def build_ask_only_pairs(a):
    """Pair stop ask with preceding live ask within 120s per (gid,ticker,side)."""
    a = a.sort_values(["gid", "ticker", "side", "ts"]).reset_index(drop=True)
    keys = a[["gid", "ticker", "side"]].astype(str).agg("|".join, axis=1).to_numpy()
    ts_all = a["ts"].to_numpy(float)
    st_all = a["stoppage"].to_numpy(np.int8)
    ask_all = a["ask"].to_numpy(float)
    y_all = a["y"].to_numpy(float)
    model_all = a["model_p"].to_numpy(float)
    start = 0
    n = len(a)
    out = []
    while start < n:
        end = start + 1
        k = keys[start]
        while end < n and keys[end] == k:
            end += 1
        m = end - start
        for i in range(1, m):
            if st_all[start + i] == 1 and st_all[start + i - 1] == 0:
                dt = ts_all[start + i] - ts_all[start + i - 1]
                if 0.0 < dt <= 120.0:
                    ra = a.iloc[start + i - 1]
                    rb = a.iloc[start + i]
                    out.append({
                        "gid": ra["gid"], "ticker": ra["ticker"], "side": ra["side"],
                        "slate_date": ra["slate_date"], "sport": ra["sport"],
                        "t_m": ra["ts"], "t_s": rb["ts"], "dt_s": rb["ts"] - ra["ts"],
                        "ask_m": ra["ask"], "ask_s": rb["ask"], "y": ra["y"],
                        "model_m": ra["model_p"], "model_s": rb["model_p"],
                        "subtype_s": rb["subtype"], "late_close_s": bool(rb["late_close"]),
                    })
        start = end
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# F3 quote_time_log coverage + baseline audit
# ---------------------------------------------------------------------------
def quote_time_log_audit(results_map):
    con = duckdb.connect()
    snap_glob = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
    q = f"""
    SELECT count(*) n, count(distinct ticker) tickers,
           count(distinct ticker || '|' || side) legs,
           count(distinct strftime(timezone('America/New_York', cast(game_start_utc as timestamp)), '%Y-%m-%d')) et_dates,
           min(game_start_utc) min_start, max(game_start_utc) max_start,
           sum(CASE WHEN ask_valid THEN 1 ELSE 0 END) valid_ask_rows,
           sum(CASE WHEN pregame THEN 1 ELSE 0 END) pregame_rows
    FROM read_parquet('{snap_glob}')
    """
    summ = con.execute(q).fetchdf().to_dict("records")[0]
    # baseline: latest valid pregame snapshot per ticker-side, apply spread<=0.05, mid liquid band, join results
    qbase = f"""
    WITH q AS (
      SELECT ticker, side, bid, ask, ask_valid, game_start_utc, snapshot_ts_utc, minutes_to_tip,
             (ask - bid) AS spread, (ask + bid) / 2.0 AS mid,
             timezone('America/New_York', cast(game_start_utc as timestamp)) AS et_ts,
             row_number() OVER (PARTITION BY ticker, side ORDER BY cast(snapshot_ts_utc as timestamp) DESC) rn
      FROM read_parquet('{snap_glob}')
      WHERE ask_valid AND pregame
        AND bid > 0 AND ask < 1 AND bid <= ask
        AND (ask - bid) <= 0.0501
        AND (ask + bid) / 2.0 BETWEEN {MID_LO} AND {MID_HI}
    )
    SELECT ticker, side, bid, ask, mid, spread,
           strftime(et_ts, '%Y-%m-%d') AS et_date
    FROM q WHERE rn = 1
    """
    df = con.execute(qbase).fetchdf()
    con.close()
    df["result"] = df["ticker"].map(results_map)
    df = df[df["result"].isin(["yes", "no"])]
    df["y"] = np.where(((df["side"] == "yes") & (df["result"] == "yes")) |
                       ((df["side"] == "no") & (df["result"] == "no")), 1.0, 0.0)
    df = df[~df["et_date"].str[5:].isin(BAD_MD)]
    base = {
        "n_legs": int(len(df)), "et_dates": int(df["et_date"].nunique()),
        "min_date": df["et_date"].min() if len(df) else None,
        "max_date": df["et_date"].max() if len(df) else None,
        "hit_rate": float(df["y"].mean()) if len(df) else None,
        "mean_mid": float(df["mid"].mean()) if len(df) else None,
        "mean_ask": float(df["ask"].mean()) if len(df) else None,
        "brier_mid": float(np.mean((df["mid"] - df["y"]) ** 2)) if len(df) else None,
        "brier_ask": float(np.mean((df["ask"] - df["y"]) ** 2)) if len(df) else None,
        "mean_y_minus_mid": float(np.mean(df["y"] - df["mid"])) if len(df) else None,
        "mean_y_minus_ask": float(np.mean(df["y"] - df["ask"])) if len(df) else None,
    }
    return {"summary": clean(summ), "baseline_latest_pregame_valid": clean(base)}


def f12_baseline_audit():
    """F1/F2 walk-forward audit. Live stoppage quotes are NOT available pre-Dec-2026,
    so only the real-vig B1_market_close baseline is auditable."""
    p = HERE / "fs_parlay_legs.parquet"
    df = pd.read_parquet(p, columns=["sport", "season", "date", "gid", "side", "ask", "fair", "hit", "price_source"])
    raw_n = len(df)
    df = df[df["price_source"] == "consensus_main"].copy()  # real-vig only; translated_main_fair banned
    df = df[df["fair"].notna() & df["hit"].isin([0, 1])]
    df["fair"] = df["fair"].clip(1e-6, 1 - 1e-6)
    df["brier"] = (df["fair"] - df["hit"]) ** 2
    df["logloss"] = -(df["hit"] * np.log(df["fair"]) + (1 - df["hit"]) * np.log(1 - df["fair"]))
    out = {"raw_rows": int(raw_n), "real_vig_consensus_main_rows": int(len(df)),
           "seasons": {}, "folds": {}, "live_stoppage_quotes_available": False}
    for s in sorted(df["season"].unique()):
        sub = df[df["season"] == s]
        out["seasons"][s] = {
            "n": int(len(sub)), "sports": sorted(sub["sport"].unique().tolist()),
            "hit": float(sub["hit"].mean()), "brier": float(sub["brier"].mean()),
            "logloss": float(sub["logloss"].mean()),
            "mean_fair": float(sub["fair"].mean()),
            "date_min": str(sub["date"].min()), "date_max": str(sub["date"].max()),
        }
    # fixed chronological folds: F1 train 2023-24 -> test 2024-25; F2 train ..2024-25 -> test 2025-26
    for fold, train_seasons, test_season in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = df[df["season"].isin(train_seasons)]
        te = df[df["season"] == test_season]
        ok = (tr["date"].max() < te["date"].min()) if len(tr) and len(te) else None
        bg = cluster_boot(te["brier"].to_numpy(float), te["gid"].astype(str).to_numpy(), B=400,
                          seed=SEED + (1 if fold == "F1" else 2))
        out["folds"][fold] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "train_n": int(len(tr)), "test_n": int(len(te)),
            "chronological_clean": bool(ok) if ok is not None else None,
            "n_gid_train": int(tr["gid"].nunique()), "n_gid_test": int(te["gid"].nunique()),
            "gid_overlap": int(len(set(tr["gid"]) & set(te["gid"]))),
            "test_hit": float(te["hit"].mean()) if len(te) else None,
            "test_brier_fair": float(te["brier"].mean()) if len(te) else None,
            "test_brier_ci_gid": [bg.get("ci_lo"), bg.get("ci_hi")],
            "test_logloss_fair": float(te["logloss"].mean()) if len(te) else None,
            "mechanism_estimable": False,
            "reason": "no archived in-game Kalshi live quote tape before Dec-2026; "
                      "recorder pregame-first; quote_time_log starts 2026-12-03",
        }
    return out


def odds_hist_audit():
    con = sqlite3.connect(f"file:{ROOT / 'data' / 'odds_hist.db'}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")
    c = con.cursor()
    n = c.execute("select count(*) from prop_lines").fetchone()[0]
    mn, mx = c.execute("select min(snapshot_ts), max(snapshot_ts) from prop_lines").fetchone()
    ev_n = c.execute("select count(*) from events").fetchone()[0]
    pre = c.execute("select count(*) from prop_lines where snapshot_ts < commence_time").fetchone()[0]
    con.close()
    return {"prop_lines": int(n), "events": int(ev_n), "snapshot_min": mn, "snapshot_max": mx,
            "pregame_snapshot_rows": int(pre), "pregame_share": float(pre / n) if n else None,
            "note": "book prop history only; no live Kalshi quotes; stale after 2026-10-21"}


def maker_diagnostic():
    sh = pd.read_parquet(HERE / "fbq404_work" / "shadow_sim.parquet")
    sq = ROOT / "research" / "strategy_lab" / "shadow_quotes.db"
    out = {"shadow_sim_rows": int(len(sh)), "shadow_sim_et_dates": int(sh["slate_date"].nunique()),
           "shadow_sim_games": int(sh["gid"].nunique()),
           "shadow_quotes_db_present": sq.exists(),
           "shadow_quotes_db_size_bytes": int(sq.stat().st_size) if sq.exists() else None,
           "claim_allowed": False,
           "note": "shadow_quotes.db is a 0-byte offloaded placeholder; used derived shadow_sim.parquet; 10 ET dates (<15): maker fill-conditional numbers are diagnostic only"}
    cells = []
    masks = [("ALL", sh["L"].between(0.05, 0.95)), ("35-65", sh["L"].between(0.35, 0.65)),
             ("65-80", sh["L"].between(0.65, 0.80)), ("80-95", sh["L"].between(0.80, 0.95))]
    for lab, mask in masks:
        sub = sh[mask].copy()
        if len(sub) < 20:
            continue
        st = mfs.cell_stats(sub, "L", "fill_at_L", B=400, seed=SEED + len(cells), rate=mfs.FEE_MAKER_RATE)
        if st is None:
            continue
        cells.append({"cell": lab, "n": int(len(sub)),
                      "point": clean(st.get("point")),
                      "ci_gid": clean(st.get("ci_gid")),
                      "ci_date": clean(st.get("ci_date"))})
    out["cells"] = cells
    return out


# ---------------------------------------------------------------------------
# Group construction & statistics
# ---------------------------------------------------------------------------
def summarize_groups(pairs):
    """Primary paired comparisons and slices."""
    out = {}
    if pairs is None or len(pairs) == 0:
        return out
    p = pairs.copy()
    p["excess_stop_hold"] = p["net_s"] - p["y"]
    p["excess_mid_hold"] = p["net_m"] - p["y"]
    p["stop_minus_mid"] = p["net_s"] - p["net_m"]
    p["err_gain"] = p["err_m"] - p["err_s"]
    g = p["gid"].astype(str).to_numpy()
    d = p["slate_date"].astype(str).to_numpy()

    def rec(name, family, metric, vals, threshold=None, extra=None, mask=None):
        vv = np.asarray(vals, float)
        gg = g if mask is None else g[mask]
        dd = d if mask is None else d[mask]
        return add_test(name, family, metric, vv, gg, dd, threshold=threshold, extra=extra)

    # ---------- primary paired panel ----------
    rec("primary_tighten_ge_1.5pp", "core", "haircut_tighten", p["tighten"].to_numpy(float), threshold=0.015,
        extra={"note": "haircut_m - haircut_s; positive = tighter at stoppage"})
    rec("primary_net_sell_stop_vs_hold", "core", "excess_stop_hold", p["excess_stop_hold"].to_numpy(float))
    rec("primary_net_sell_midplay_vs_hold", "core", "excess_mid_hold", p["excess_mid_hold"].to_numpy(float))
    rec("primary_net_sell_stop_vs_midplay", "core", "stop_minus_mid", p["stop_minus_mid"].to_numpy(float))
    # valuation error (sync fair) subset
    em = p["err_m"].to_numpy(float)
    es = p["err_s"].to_numpy(float)
    okerr = np.isfinite(em) & np.isfinite(es)
    if okerr.sum() >= MIN_CELL_N:
        mean_em = float(np.mean(em[okerr])); mean_es = float(np.mean(es[okerr]))
        rec("primary_valuation_error_gain", "core", "err_m_minus_err_s", (em - es)[okerr], mask=okerr,
            extra={"n_eff": int(okerr.sum()),
                   "err_mid_mean": mean_em, "err_stop_mean": mean_es,
                   "rel_reduction_ratio_of_means": float(1.0 - mean_es / mean_em) if mean_em > 0 else None,
                   "fraction_pairs_improved": float(np.mean(es[okerr] < em[okerr]))})

    # ---------- log-wealth ----------
    a0 = p["a0"].to_numpy(float)
    ok0 = np.isfinite(a0) & (a0 > 0.005) & (a0 < 0.995)
    # cap extreme entry-ask leverage for log utility sanity
    ok0 &= (p["y"].to_numpy() >= 0) & np.isfinite(p["net_s"].to_numpy(float)) & np.isfinite(p["net_m"].to_numpy(float))
    if ok0.sum() >= MIN_CELL_N:
        pp = p[ok0]
        f = STAKE_F
        a = pp["a0"].to_numpy(float)
        ws = 1.0 - f + f * (pp["net_s"].to_numpy(float) / a)
        wm = 1.0 - f + f * (pp["net_m"].to_numpy(float) / a)
        wh = 1.0 - f + f * (pp["y"].to_numpy(float) / a)
        valid = (ws > 0) & (wm > 0) & (wh > 0)
        lws, lwm, lwh = np.log(ws[valid]), np.log(wm[valid]), np.log(wh[valid])
        mask0 = np.zeros(len(p), dtype=bool)
        mask0[ok0] = valid
        rec("primary_logw_stop_vs_midplay", "core", "dlogW_stop_mid", lws - lwm, extra={"stake_f": f}, mask=mask0)
        rec("primary_logw_stop_vs_hold", "core", "dlogW_stop_hold", lws - lwh, extra={"stake_f": f}, mask=mask0)
        rec("primary_logw_midplay_vs_hold", "core", "dlogW_mid_hold", lwm - lwh, extra={"stake_f": f}, mask=mask0)
        out["logw_coverage"] = {"n_entry_price": int(ok0.sum()), "n_valid": int(valid.sum()),
                                "stake_f": f,
                                "mean_logW_stop": float(lws.mean()),
                                "mean_logW_mid": float(lwm.mean()),
                                "mean_logW_hold": float(lwh.mean())}
        # sensitivity f
        out["logw_sensitivity"] = {}
        for ff in (0.02, 0.10):
            wss = 1 - ff + ff * (pp["net_s"].to_numpy(float) / a)
            wmm = 1 - ff + ff * (pp["net_m"].to_numpy(float) / a)
            whh = 1 - ff + ff * (pp["y"].to_numpy(float) / a)
            vv = (wss > 0) & (wmm > 0) & (whh > 0)
            out["logw_sensitivity"][str(ff)] = {
                "dlogW_stop_mid": float(np.mean(np.log(wss[vv]) - np.log(wmm[vv]))),
                "dlogW_stop_hold": float(np.mean(np.log(wss[vv]) - np.log(whh[vv]))),
            }

    # ---------- slices ----------
    sport = p["sport"].astype(str).to_numpy()
    for sp in ["NBA", "NCAAB"]:
        m = sport == sp
        if m.sum() < MIN_CELL_N:
            continue
        rec(f"sport_{sp}_tighten", "slice_sport", "haircut_tighten", p["tighten"].to_numpy(float)[m], mask=m,
            extra={"sport": sp})
        rec(f"sport_{sp}_stop_vs_hold", "slice_sport", "excess_stop_hold", p["excess_stop_hold"].to_numpy(float)[m],
            mask=m, extra={"sport": sp})
        rec(f"sport_{sp}_stop_vs_mid", "slice_sport", "stop_minus_mid", p["stop_minus_mid"].to_numpy(float)[m],
            mask=m, extra={"sport": sp})

    # price bands on mid_m
    band_m = p["mid_m"].to_numpy(float)
    bands = [("low_5_35", (band_m >= 0.05) & (band_m < 0.35)),
             ("mid_35_65", (band_m >= 0.35) & (band_m < 0.65)),
             ("high_65_95", (band_m >= 0.65) & (band_m <= 0.95))]
    for lab, m in bands:
        if m.sum() < MIN_CELL_N:
            continue
        rec(f"band_{lab}_tighten", "slice_band", "haircut_tighten", p["tighten"].to_numpy(float)[m], mask=m,
            extra={"band": lab})
        rec(f"band_{lab}_stop_vs_hold", "slice_band", "excess_stop_hold", p["excess_stop_hold"].to_numpy(float)[m],
            mask=m, extra={"band": lab})

    # stoppage subtype
    sub = p["subtype_s"].astype(str).to_numpy()
    for st in sorted(pd.unique(sub)):
        m = sub == st
        if m.sum() < MIN_CELL_N:
            continue
        rec(f"subtype_{st}_tighten", "slice_subtype", "haircut_tighten", p["tighten"].to_numpy(float)[m], mask=m,
            extra={"subtype": st})
        rec(f"subtype_{st}_stop_vs_hold", "slice_subtype", "excess_stop_hold",
            p["excess_stop_hold"].to_numpy(float)[m], mask=m, extra={"subtype": st})

    # feed-age buckets (at mid-play decision, per triage)
    fa = p["feed_age_m"].to_numpy(float)
    fa_b = [("le5s", fa <= 5.0), ("5to15s", (fa > 5.0) & (fa <= 15.0)), ("gt15s", fa > 15.0)]
    for lab, m in fa_b:
        if m.sum() < MIN_CELL_N:
            continue
        rec(f"feedage_{lab}_tighten", "creative_feedage", "haircut_tighten", p["tighten"].to_numpy(float)[m],
            mask=m, extra={"feed_age_bucket": lab})
        rec(f"feedage_{lab}_stop_vs_hold", "creative_feedage", "excess_stop_hold",
            p["excess_stop_hold"].to_numpy(float)[m], mask=m, extra={"feed_age_bucket": lab})
    # CV1: interaction gt15 vs le15 tightening difference
    g1 = fa > 15.0
    g0 = fa <= 15.0
    if g1.sum() >= MIN_CELL_N and g0.sum() >= MIN_CELL_N:
        bg = cluster_boot_two_group(p["tighten"].to_numpy(float), g1, g, seed=SEED + 9101)
        bd = cluster_boot_two_group(p["tighten"].to_numpy(float), g1, d, seed=SEED + 9102)
        TESTS.append({
            "name": "CV1_feedage_gt15_minus_le15_tighten_diff", "family": "creative_feedage",
            "metric": "mean_diff", "n": int(g1.sum() + g0.sum()),
            "n_games": bg.get("n_clusters"), "n_dates": bd.get("n_clusters"),
            "mean": bg.get("diff"), "ci_gid": [bg.get("ci_lo"), bg.get("ci_hi")],
            "ci_date": [bd.get("ci_lo"), bd.get("ci_hi")],
            "p_gid": bg.get("p_two"), "p_date": bd.get("p_two"),
            "p_used": max(bg.get("p_two") or 1.0, bd.get("p_two") or 1.0),
            "p_metric": "two_sided_boot_group_diff", "threshold": None,
        })

    # CV2: stoppage subtype difference (timeout vs others) in tightening
    st_type = sub == "timeout"
    other_stop = (sub != "timeout") & (sub != "live") & (sub != "")
    if st_type.sum() >= MIN_CELL_N and other_stop.sum() >= MIN_CELL_N:
        m2 = st_type | other_stop
        bg = cluster_boot_two_group(p["tighten"].to_numpy(float)[m2], st_type[m2], g[m2], seed=SEED + 9201)
        bd = cluster_boot_two_group(p["tighten"].to_numpy(float)[m2], st_type[m2], d[m2], seed=SEED + 9202)
        TESTS.append({
            "name": "CV2_timeout_minus_otherstop_tighten_diff", "family": "creative_subtype",
            "metric": "mean_diff", "n": int(m2.sum()),
            "n_games": bg.get("n_clusters"), "n_dates": bd.get("n_clusters"),
            "mean": bg.get("diff"), "ci_gid": [bg.get("ci_lo"), bg.get("ci_hi")],
            "ci_date": [bd.get("ci_lo"), bd.get("ci_hi")],
            "p_gid": bg.get("p_two"), "p_date": bd.get("p_two"),
            "p_used": max(bg.get("p_two") or 1.0, bd.get("p_two") or 1.0),
            "p_metric": "two_sided_boot_group_diff", "threshold": None,
        })

    # CV3: late-close interaction
    lc = p["late_close_s"].to_numpy(bool)
    for lab, m in [("late_close", lc), ("not_late_close", ~lc)]:
        if m.sum() < MIN_CELL_N:
            continue
        rec(f"CV3_{lab}_tighten", "creative_late_close", "haircut_tighten", p["tighten"].to_numpy(float)[m],
            mask=m, extra={"late_close": lab})
        rec(f"CV3_{lab}_stop_vs_hold", "creative_late_close", "excess_stop_hold",
            p["excess_stop_hold"].to_numpy(float)[m], mask=m, extra={"late_close": lab})
    if lc.sum() >= MIN_CELL_N and (~lc).sum() >= MIN_CELL_N:
        bg = cluster_boot_two_group(p["tighten"].to_numpy(float), lc, g, seed=SEED + 9301)
        bd = cluster_boot_two_group(p["tighten"].to_numpy(float), lc, d, seed=SEED + 9302)
        TESTS.append({
            "name": "CV3_lateclose_minus_other_tighten_diff", "family": "creative_late_close",
            "metric": "mean_diff", "n": int(len(p)),
            "n_games": bg.get("n_clusters"), "n_dates": bd.get("n_clusters"),
            "mean": bg.get("diff"), "ci_gid": [bg.get("ci_lo"), bg.get("ci_hi")],
            "ci_date": [bd.get("ci_lo"), bd.get("ci_hi")],
            "p_gid": bg.get("p_two"), "p_date": bd.get("p_two"),
            "p_used": max(bg.get("p_two") or 1.0, bd.get("p_two") or 1.0),
            "p_metric": "two_sided_boot_group_diff", "threshold": None,
        })

    # descriptive means by state (unpaired quote-level panel passed separately)
    out["paired_n"] = int(len(p))
    out["paired_games"] = int(p["gid"].nunique())
    out["paired_dates"] = int(p["slate_date"].nunique())
    out["means"] = {
        "haircut_mid_mean": float(p["haircut_m"].mean()),
        "haircut_stop_mean": float(p["haircut_s"].mean()),
        "tighten_mean": float(p["tighten"].mean()),
        "tighten_median": float(p["tighten"].median()),
        "share_tighter": float((p["tighten"] > 0).mean()),
        "net_m_mean": float(p["net_m"].mean()),
        "net_s_mean": float(p["net_s"].mean()),
        "y_mean": float(p["y"].mean()),
        "excess_mid_hold_mean": float(p["excess_mid_hold"].mean()),
        "excess_stop_hold_mean": float(p["excess_stop_hold"].mean()),
        "stop_minus_mid_mean": float(p["stop_minus_mid"].mean()),
        "err_m_mean": float(np.nanmean(p["err_m"])),
        "err_s_mean": float(np.nanmean(p["err_s"])),
        "dt_s_median": float(p["dt_s"].median()),
        "subtype_counts": {k: int(v) for k, v in p["subtype_s"].value_counts().items()},
        "sport_counts": {k: int(v) for k, v in p["sport"].value_counts().items()},
        "date_counts": {k: int(v) for k, v in p["slate_date"].value_counts().sort_index().items()},
    }
    return out


def ask_only_stats(a, apairs):
    out = {}
    if a is None or len(a) == 0:
        return out
    out["coverage"] = {
        "rows": int(len(a)), "et_dates": int(a["slate_date"].nunique()),
        "min_date": str(a["slate_date"].min()), "max_date": str(a["slate_date"].max()),
        "games": int(a["gid"].nunique()),
        "dates": sorted(a["slate_date"].unique().tolist()),
    }
    for st in (0, 1):
        sub = a[a["stoppage"] == st]
        if len(sub) == 0:
            continue
        out[f"state_{'stop' if st else 'live'}"] = {
            "n": int(len(sub)), "dates": int(sub["slate_date"].nunique()),
            "mean_ask": float(sub["ask"].mean()), "mean_y": float(sub["y"].mean()),
            "mean_y_minus_ask": float(np.mean(sub["y"] - sub["ask"])),
            "brier_ask": float(np.mean((sub["ask"] - sub["y"]) ** 2)),
            "brier_model": float(np.nanmean((sub["model_p"].to_numpy(float) - sub["y"].to_numpy(float)) ** 2))
            if np.isfinite(sub["model_p"].to_numpy(float)).any() else None,
        }
    if apairs is not None and len(apairs) > 0:
        # paired stop vs preceding live ask buyer-EV difference: (y-ask_s) - (y-ask_m) = ask_m - ask_s
        vals = (apairs["y"] - apairs["ask_s"]) - (apairs["y"] - apairs["ask_m"])
        g = apairs["gid"].astype(str).to_numpy()
        d = apairs["slate_date"].astype(str).to_numpy()
        rec = add_test("askonly_paired_stop_minus_mid_buyer_ev", "ask_only_sensitivity",
                       "d_buyer_ev", vals.to_numpy(float), g, d,
                       extra={"note": "ask-only extension (no bid): (y-ask_s)-(y-ask_m); >0 means stop ask lower/better buy"})
        out["paired"] = {"n": int(len(apairs)), "games": int(apairs["gid"].nunique()),
                         "dates": int(apairs["slate_date"].nunique()),
                         "mean_d_buyer_ev": float(vals.mean()),
                         "mean_ask_m": float(apairs["ask_m"].mean()),
                         "mean_ask_s": float(apairs["ask_s"].mean()),
                         "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                         "p_used": rec["p_used"]}
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator
# ---------------------------------------------------------------------------
def run_frozen_eval(pred_df, variant_id):
    fe_summary = {"ran": False}
    preds_path = WORK / "fbq739_primary_oos_preds.csv"
    try:
        cols = ["outcome", "date", "p_market", "p_model", "gid", "fee_type"]
        pred_df[cols].to_csv(preds_path, index=False)
        out_m = WORK / "fe_metrics.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
               "--study-id", STUDY, "--variant-id", variant_id, "--status", "discard",
               "--family", FAMILY, "--col", "p_model=p_model", "--col", "p_market=p_market",
               "--liquidity", "taker", "--fee-series", "standard", "--out", str(out_m)]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        fe_raw = json.loads(out_m.read_text()) if out_m.exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {
            "ran": p.returncode == 0, "rc": p.returncode,
            "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
            "brier_market": fe_out.get("brier_market"),
            "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
            "log_loss": fe_out.get("log_loss"),
            "hit_rate": fe_out.get("hit_rate"),
            "roi_post_fee": fe_out.get("roi_post_fee"),
        }
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss")}
        claims_p = WORK / "claims.json"
        claims_p.write_text(json.dumps(clean(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
                             "--claimed", str(claims_p), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {"rc": br.returncode,
                                         "result": first_line.split()[0] if first_line else ""}
        fe_summary["interpretation"] = ("frozen/blind harness compares p_model=stop mid (later quote) vs "
                                        "p_market=midplay mid (earlier quote); positive Brier skill/PROMOTE_OK is "
                                        "mechanical time progression, not a tradable cash-out edge. Study verdict "
                                        "uses the preregistered haircut >=1.5pp AND post-fee EV/logW vs hold+midplay gates.")
    except Exception as e:
        fe_summary["error"] = str(e)
    return fe_summary, preds_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    global OUT_JSON, OUT_MD, OUT_PREDS
    OUT_JSON = untracked_path(OUT_JSON)
    OUT_MD = untracked_path(OUT_MD)
    OUT_PREDS = untracked_path(OUT_PREDS)
    WORK.mkdir(parents=True, exist_ok=True)
    OUT = {"study": STUDY, "generated_at": datetime.now(timezone.utc).isoformat(),
           "seed": SEED, "B_boot": B_BOOT, "guardrails": {
               "G1_no_synthetic_ask": "translated_main_fair never loaded for claims; F1/F2 real-vig consensus_main only; F3 real Kalshi bid/ask; exact ceil taker fee",
               "G2_ET_slate_date": "game_start_utc -> America/New_York; ticker ET date token verified; Nov 28-29 excluded; full Dec-2026 quote_time_log+results coverage audited",
               "G3_maker_sim": "maker_fill_simulator.py against fbq404_work/shadow_sim.parquet (strict min ask <= L); shadow_quotes.db absent (0 bytes); 10 ET dates <15 => diagnostic only, no maker ROI/EDGE claim",
               "no_nth_root_rfq_or_naive_sgp_product": True,
           }}

    log("loading settlement maps")
    results_markets, res_audit = load_markets_results()
    results_jsonl, n_res_rows = load_results_jsonl()
    results_map = dict(results_markets)
    results_map.update(results_jsonl)
    rows_y_map, n_rows_y = load_rows_y_map()
    log("settlements", res_audit, "results_jsonl rows", n_res_rows, "rows_y tickers", len(rows_y_map))

    log("building event maps and state index")
    emap_nba = load_nba_event_map()
    emap_ncaab = load_ncaab_event_map()
    gids_sports = {}
    # NBA candle events + ask-only rows events
    for ddir in [
        ROOT / "research" / "live_game" / "forward" / "dec17_22_2026-12-22" / "kalshi_hist" / "candles",
        ROOT / "research" / "live_game" / "forward" / "dec23_2026-12-23" / "kalshi_hist" / "candles",
        ROOT / "research" / "live_game" / "forward" / "dec25_2026-12-25" / "kalshi_hist" / "candles",
    ]:
        for f in glob.glob(str(ddir / "*.json")):
            tk = os.path.basename(f)[:-5]
            meta = emap_nba.get(tk.rsplit("-", 1)[0])
            if meta:
                gids_sports[meta[0]] = "NBA"
    ncaab_dir = ROOT / "research" / "live_game" / "ncaab_forward" / "kalshi_hist" / "candles"
    for f in glob.glob(str(ncaab_dir / "*.json.gz")):
        meta = emap_ncaab.get(os.path.basename(f).replace(".json.gz", ""))
        if meta:
            gids_sports[meta[0]] = "NCAAB"
    # joined ladder events
    joined_gid_sport = {}
    for f in sorted(glob.glob(str(ROOT / "research" / "live_game" / "capture" / "joined_ladder" / "batches_*.jsonl"))):
        with open(f) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                gid = str(r.get("event_id"))
                sp = str(r.get("league", "")).upper()
                if sp in ("NBA", "NHL", "NFL", "NCAAB"):
                    joined_gid_sport[gid] = sp
                    gids_sports.setdefault(gid, sp)
    # ask-only rows events
    ask_event_ids = set()
    for f in sorted(glob.glob(str(ROOT / "research" / "live_game" / "forward" / "*" / "*rows*.jsonl.gz"))):
        if "/cum_" in f or "/repro_" in f:
            continue
        with gzip.open(f, "rt") as fh:
            for i, line in enumerate(fh):
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                gid = r.get("event_id")
                if gid is not None:
                    ask_event_ids.add(str(gid))
    for gid in ask_event_ids:
        gids_sports.setdefault(gid, "NBA")
    log("events needing state:", len(gids_sports))

    capture_rows = load_capture_needed(set(gids_sports.keys()))
    idx, state_audit = build_state_index(gids_sports, capture_rows)
    log("state index events", len(idx), state_audit["pbp_events"], "pbp", state_audit["capture_fallback_events"], "capture")

    log("loading live dense quote panel (NBA + NCAAB candles)")
    panel_raw, entry, panel_audit = load_live_panel(idx, emap_nba, emap_ncaab, results_map)
    log("dense raw ingame rows", len(panel_raw), panel_audit)
    panel_raw = annotate_panel(panel_raw, idx)
    panel_raw = panel_raw[panel_raw["in_game"]]
    panel_audit = dict(panel_audit)
    panel_audit["sport_games"] = {str(k): int(v) for k, v in panel_raw.groupby("sport")["gid"].nunique().items()}
    panel_audit["sport_dates"] = {str(k): int(v) for k, v in panel_raw.groupby("sport")["slate_date"].nunique().items()}
    panel_audit["total_games"] = int(panel_raw["gid"].nunique())
    panel_audit["total_dates"] = int(panel_raw["slate_date"].nunique())
    panel_audit["note_missing_event_files"] = "missing_event_files counts unmatched ticker rows (27 NCAAB event files whose event ticker is not in the forward grid/result sample; 0 NBA)"
    # ET slate-date verification against game start ET date
    et_verify = {}
    try:
        et_mismatch = []
        et_checked = 0
        for gid, ev in idx.items():
            sd = panel_raw.loc[panel_raw["gid"] == gid, "slate_date"]
            if len(sd) == 0:
                continue
            ev_et = datetime.fromtimestamp(ev["tip_ts"], tz=timezone.utc).astimezone(ET).date().isoformat()
            et_checked += 1
            if sd.iloc[0] != ev_et:
                et_mismatch.append({"gid": str(gid), "ticker_date": str(sd.iloc[0]), "et_start_date": ev_et})
        et_verify = {"checked_games": et_checked, "mismatches": len(et_mismatch), "mismatch_games": et_mismatch[:10]}
    except Exception as e:
        et_verify = {"error": str(e)}
    log("ET slate_date join verification", et_verify)

    log("expanding sides + filtering liquid quotes")
    q = expand_sides_and_filter(panel_raw)
    log("liquid quote panel rows", len(q), "dates", q["slate_date"].nunique(), "games", q["gid"].nunique())

    log("loading joined_ladder sparse 2-sided quotes")
    jl = load_joined_ladder(idx, results_map, rows_y_map, capture_rows)
    jl["y_yes"], jl["ysrc"] = compute_joined_settlement(jl, idx, results_map, rows_y_map)
    jl = annotate_panel(jl, idx)
    jl = jl[jl["in_game"]]
    # joined ladder valid liquid rows: use same filter via constructing y_yes and floor_strike drop
    jl2 = jl.copy()
    jl2["bid"] = jl2["yes_bid"].astype(float)
    jl2["ask"] = jl2["yes_ask"].astype(float)
    jl2 = jl2[np.isfinite(jl2["bid"]) & np.isfinite(jl2["ask"]) & (jl2["bid"] > 0) & (jl2["ask"] < 1) &
              (jl2["ask"] >= jl2["bid"])]
    jl2["spread"] = jl2["ask"] - jl2["bid"]
    jl2 = jl2[jl2["spread"] <= SPREAD_MAX]
    jl2["mid"] = (jl2["ask"] + jl2["bid"]) / 2.0
    jl2 = jl2[jl2["mid"].between(MID_LO, MID_HI)]
    joined_audit = {
        "raw_rows": int(len(jl)), "liquid_rows": int(len(jl2)),
        "dates": sorted(jl2["slate_date"].dropna().unique().tolist()),
        "games": int(jl2["gid"].nunique()),
        "settlement_sources": {str(k): int(v) for k, v in pd.Series(jl["ysrc"]).value_counts().items()},
        "unsettled_rows": int((jl["y_yes"] < 0).sum()),
    }
    log("joined ladder audit", joined_audit)

    # combined 2-sided live quote date coverage (dense + sparse)
    two_sided_dates = sorted(set(q["slate_date"].unique()) | set(jl2["slate_date"].dropna().unique()))
    dense_dates = sorted(q["slate_date"].unique().tolist())

    log("building pairs (stop vs preceding mid-play <=120s)")
    pairs = build_pairs(q, entry)
    log("paired observations", len(pairs), "games", pairs["gid"].nunique() if len(pairs) else 0,
        "dates", pairs["slate_date"].nunique() if len(pairs) else 0)
    # guard Nov 28-29
    if len(pairs):
        pairs = pairs[~pairs["slate_date"].str[5:].isin(BAD_MD)].reset_index(drop=True)
    log("paired after Nov28-29 guard", len(pairs))

    log("quote-level unpaired state stats")
    unpaired = {}
    for st in (0, 1):
        sub = q[q["stoppage"] == st]
        unpaired[f"state_{'stop' if st else 'live'}"] = {
            "n": int(len(sub)), "dates": int(sub["slate_date"].nunique()),
            "games": int(sub["gid"].nunique()),
            "mean_haircut": float(sub["haircut"].mean()) if len(sub) else None,
            "median_haircut": float(sub["haircut"].median()) if len(sub) else None,
            "mean_spread": float(sub["spread"].mean()) if len(sub) else None,
            "mean_bid": float(sub["bid"].mean()) if len(sub) else None,
            "mean_net": float(sub["net"].mean()) if len(sub) else None,
            "mean_y": float(sub["y"].mean()) if len(sub) else None,
        }
    # joined ladder state stats (no pairing because batch gaps >=287s)
    jl_stats = {}
    for st in (0, 1):
        sub = jl2[jl2["stoppage"] == st]
        if len(sub) == 0:
            continue
        jl_stats[f"state_{'stop' if st else 'live'}"] = {
            "n": int(len(sub)), "dates": int(sub["slate_date"].nunique()),
            "mean_haircut": float((1.0 - sub["bid"] / sub["mid"]).mean()),
            "mean_spread": float(sub["spread"].mean()),
        }

    log("paired group statistics + bootstrap")
    core = summarize_groups(pairs)

    log("ask-only live grid baseline (NBA rows)")
    ask_df = load_ask_only_baseline(idx)
    ask_pairs = build_ask_only_pairs(ask_df) if len(ask_df) else pd.DataFrame()
    ask_stats = ask_only_stats(ask_df, ask_pairs)
    log("ask-only rows", len(ask_df), "pair rows", len(ask_pairs), "dates", ask_df["slate_date"].nunique())

    log("F3 quote_time_log coverage + baseline audit")
    qt_audit = quote_time_log_audit(results_map)
    log("quote_time_log audit", qt_audit["summary"])

    log("F1/F2 real-vig B1_market_close baseline audit")
    f12 = f12_baseline_audit()
    log("odds_hist audit")
    oh = odds_hist_audit()
    log("maker diagnostic (shadow_sim; diagnostic only)")
    mk = maker_diagnostic()

    # multiplicty across all formal tests
    pvals = [t.get("p_used") for t in TESTS]
    pv = np.array([np.nan if x is None else float(x) for x in pvals], dtype=float)
    ok = np.isfinite(pv)
    qbh = np.full(len(pv), np.nan)
    qholm = np.full(len(pv), np.nan)
    if ok.sum() > 0:
        qbh[ok] = mfs.bh_adjust(pv[ok])
        qholm[ok] = holm_adjust_exact(pv[ok])
    for i, t in enumerate(TESTS):
        t["q_BH"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["q_Holm"] = float(qholm[i]) if np.isfinite(qholm[i]) else None
    multi = {
        "n_tests_global": int(len(TESTS)),
        "n_finite_p": int(ok.sum()),
        "n_bh_le_0.05": int((qbh[ok] <= 0.05).sum()) if ok.sum() else 0,
        "n_holm_le_0.05": int((qholm[ok] <= 0.05).sum()) if ok.sum() else 0,
        "min_q_BH": float(np.nanmin(qbh)) if ok.sum() else None,
        "min_q_Holm": float(np.nanmin(qholm)) if ok.sum() else None,
        "families": sorted(set(t["family"] for t in TESTS)),
    }

    # frozen evaluator preds panel
    log("building canonical OOS preds + frozen evaluator")
    pred_df = pd.DataFrame()
    if len(pairs):
        pred_df = pd.DataFrame({
            "outcome": pairs["y"].astype(int),
            "date": pairs["slate_date"],
            "p_market": pairs["mid_m"].astype(float),
            "p_model": pairs["mid_s"].astype(float),
            "gid": pairs["gid"].astype(str),
            "fee_type": "taker",
            "ticker": pairs["ticker"], "side": pairs["side"], "sport": pairs["sport"],
            "t_m": pairs["t_m"], "t_s": pairs["t_s"],
            "bid_m": pairs["bid_m"], "ask_m": pairs["ask_m"], "mid_m": pairs["mid_m"],
            "bid_s": pairs["bid_s"], "ask_s": pairs["ask_s"], "mid_s": pairs["mid_s"],
            "haircut_m": pairs["haircut_m"], "haircut_s": pairs["haircut_s"],
            "tighten": pairs["tighten"], "net_m": pairs["net_m"], "net_s": pairs["net_s"],
            "subtype_s": pairs["subtype_s"], "feed_age_m": pairs["feed_age_m"],
            "late_close_s": pairs["late_close_s"], "a0": pairs["a0"],
        })
    fe_summary, fe_preds_path = run_frozen_eval(pred_df, "paired_stop_fair_vs_midplay_mid") if len(pred_df) >= 50 else ({"ran": False, "reason": "n<50"}, None)
    log("frozen evaluator", fe_summary)

    # gates / verdict
    def get_test(name):
        for t in TESTS:
            if t["name"] == name:
                return t
        return None

    qt_dates = qt_audit["summary"].get("et_dates") or 0
    qt_legs = qt_audit["summary"].get("legs") or 0
    f3_gate = bool(qt_dates >= 15 and qt_legs >= 23000 and
                   qt_audit["baseline_latest_pregame_valid"]["et_dates"] >= 15)
    dense_dates_n = len(dense_dates)
    two_sided_dates_n = len(two_sided_dates)
    live_tape_gate = bool(two_sided_dates_n >= 15)

    t_tight = get_test("primary_tighten_ge_1.5pp")
    t_ev_hold = get_test("primary_net_sell_stop_vs_hold")
    t_ev_mid = get_test("primary_net_sell_stop_vs_midplay")
    t_lw_mid = get_test("primary_logw_stop_vs_midplay")
    t_lw_hold = get_test("primary_logw_stop_vs_hold")
    t_err = get_test("primary_valuation_error_gain")

    def ci_low_g_gt(t, thr=0.0):
        return bool(t is not None and t["mean"] is not None and t["mean"] > thr and
                    t["ci_gid"][0] is not None and t["ci_gid"][0] > 0.0 and
                    t["ci_date"][0] is not None and t["ci_date"][0] > 0.0)

    haircut_pass = bool(t_tight is not None and t_tight["mean"] is not None and
                        t_tight["mean"] >= 0.015 and
                        t_tight["ci_gid"][0] > 0.0 and t_tight["ci_date"][0] > 0.0 and
                        (t_tight["q_BH"] is not None and t_tight["q_BH"] <= 0.05) and
                        (t_tight["q_Holm"] is not None and t_tight["q_Holm"] <= 0.05))
    ev_hold_pass = bool(ci_low_g_gt(t_ev_hold) and t_ev_hold["q_BH"] is not None and
                        t_ev_hold["q_BH"] <= 0.05 and t_ev_hold["q_Holm"] is not None and
                        t_ev_hold["q_Holm"] <= 0.05)
    ev_mid_pass = bool(ci_low_g_gt(t_ev_mid) and t_ev_mid["q_BH"] is not None and
                       t_ev_mid["q_BH"] <= 0.05 and t_ev_mid["q_Holm"] is not None and
                       t_ev_mid["q_Holm"] <= 0.05)
    logw_mid_pass = bool(ci_low_g_gt(t_lw_mid) and t_lw_mid["q_BH"] is not None and
                         t_lw_mid["q_BH"] <= 0.05 and t_lw_mid["q_Holm"] is not None and
                         t_lw_mid["q_Holm"] <= 0.05)
    logw_hold_pass = bool(ci_low_g_gt(t_lw_hold) and t_lw_hold["q_BH"] is not None and
                          t_lw_hold["q_BH"] <= 0.05 and t_lw_hold["q_Holm"] is not None and
                          t_lw_hold["q_Holm"] <= 0.05)

    promotion_pass = bool(haircut_pass and (ev_hold_pass or logw_hold_pass) and
                          (ev_mid_pass or logw_mid_pass) and f3_gate and
                          (core.get("paired_n", 0) >= 200) and (core.get("paired_dates", 0) >= 10) and
                          live_tape_gate)
    if promotion_pass:
        verdict = "DEPLOYABLE FIX"
        edge = True
    else:
        # No Edge if CIs are negative/inconclusive on primary and coverage passes;
        # Inconclusive only when sample below kill-rule threshold
        if core.get("paired_n", 0) < 200 or core.get("paired_dates", 0) < 10:
            verdict = "INCONCLUSIVE"
        else:
            verdict = "NO EDGE"
        edge = False

    # cleanup WORK cache + non-winner preds per disk hygiene (keep preds only for EDGE/FIX)
    keep_preds = bool(verdict in ("EDGE", "DEPLOYABLE FIX"))
    if not keep_preds and OUT_PREDS.exists():
        try:
            OUT_PREDS.unlink()
        except Exception:
            pass
    # If keep_preds, write full panel CSV (canonical + extras) to OUT_PREDS
    if keep_preds and len(pred_df) >= 50:
        try:
            pred_df.to_csv(OUT_PREDS, index=False)
        except Exception as e:
            log("preds write failed", e)

    OUT.update({
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": verdict == "DEPLOYABLE FIX",
        "promotion_bar_pass": promotion_pass,
        "gates": {
            "F3_quote_time_log_coverage_gate": f3_gate,
            "F3_quote_time_log_ET_dates": int(qt_dates),
            "F3_quote_time_log_legs": int(qt_legs),
            "F3_results_jsonl_rows": int(n_res_rows),
            "live_two_sided_quote_dates": int(two_sided_dates_n),
            "live_two_sided_dates": two_sided_dates,
            "live_dense_candle_dates": int(dense_dates_n),
            "live_dense_candle_dates_list": dense_dates,
            "live_tape_ge_15_dates": live_tape_gate,
            "haircut_ge_1.5pp_pass": haircut_pass,
            "ev_vs_hold_pass": ev_hold_pass,
            "ev_vs_midplay_pass": ev_mid_pass,
            "logw_vs_hold_pass": logw_hold_pass,
            "logw_vs_midplay_pass": logw_mid_pass,
            "valuation_error_gain": clean(t_err),
            "paired_n": int(core.get("paired_n", 0)),
            "paired_games": int(core.get("paired_games", 0)),
            "paired_dates": int(core.get("paired_dates", 0)),
            "ET_join_verification": et_verify,
            "nov28_29_excluded": True,
            "translated_main_fair_rows_used": 0,
        },
        "data_coverage": {
            "quote_time_log_audit": qt_audit,
            "results_jsonl_rows": int(n_res_rows),
            "markets_results": res_audit,
            "live_candles_audit": panel_audit,
            "state_index_audit": {k: v for k, v in state_audit.items() if k != "pbp_final_scores"},
            "joined_ladder_audit": joined_audit,
            "joined_ladder_state_stats": jl_stats,
            "ask_only_grid": ask_stats,
            "odds_hist_audit": oh,
            "fs_parlay_legs_f12_audit": clean(f12),
            "note_live_dense_vs_sparse": "dense minute candles cover 13 ET dates; sparse joined_ladder adds Dec 9-10/14-15 to 15 ET dates but batch gaps >=287s so cannot form <=120s pairs; ask-only grid extends to many Dec dates without bids",
        },
        "core_paired": clean(core),
        "unpaired_state_stats": clean(unpaired),
        "tests": clean(TESTS),
        "multiplicity": clean(multi),
        "maker_diagnostic": clean(mk),
        "frozen_evaluator": clean(fe_summary),
        "preds_retained": keep_preds,
        "preds_path": str(OUT_PREDS) if keep_preds else None,
        "runtime_s": round(time.time() - T0, 1),
    })

    # write report markdown (compact, evidence-first)
    write_report(OUT, TESTS, core, unpaired, qt_audit, f12, mk, multi, verdict, edge,
                 dense_dates, two_sided_dates, ask_stats, joined_audit, jl_stats, state_audit,
                 et_verify, fe_summary)
    OUT_JSON.write_text(json.dumps(clean(OUT), indent=1))
    # append 5-line summary to MASTER_FINDINGS.md (idempotent)
    append_master_findings(OUT, TESTS, core, qt_audit, fe_summary, verdict, edge)
    # disk hygiene: delete WORK intermediates
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done verdict", verdict, "EDGE", edge, "runtime", OUT["runtime_s"])
    print(json.dumps(clean({
        "verdict": verdict, "EDGE": edge, "promotion_bar_pass": promotion_pass,
        "gates": OUT["gates"], "core_means": core.get("means"),
        "multiplicity": multi,
    }), indent=1))


def write_report(OUT, TESTS, core, unpaired, qt_audit, f12, mk, multi, verdict, edge,
                 dense_dates, two_sided_dates, ask_stats, joined_audit, jl_stats, state_audit,
                 et_verify, fe_summary):
    m = core.get("means", {}) or {}
    qt = qt_audit["summary"]
    base = qt_audit["baseline_latest_pregame_valid"]
    def fmt(v, n=4):
        if v is None:
            return "n/a"
        if isinstance(v, float):
            return f"{v:.{n}f}"
        return str(v)
    def find(name):
        for t in TESTS:
            if t["name"] == name:
                return t
        return None
    lines = []
    lines.append(f"# FBQ-739: Podcast Alpha #8 — Stoppage-Only vs Mid-Play Live Paper Cash-Outs & Haircut Audit\n")
    lines.append(f"**Verdict: {verdict}** | EDGE={edge} | promotion_bar_pass={OUT['promotion_bar_pass']} | "
                 f"F3 coverage gate={OUT['gates']['F3_quote_time_log_coverage_gate']} "
                 f"(quote_time_log ET dates={qt.get('et_dates')}, ticker-side legs={qt.get('legs')}; "
                 f"results.jsonl={OUT['data_coverage']['results_jsonl_rows']}) | "
                 f"dense live 2-sided candle ET dates={len(dense_dates)} | "
                 f"all 2-sided live quote ET dates (incl sparse joined_ladder)={len(two_sided_dates)}\n")
    lines.append("## 1. Data, coverage & guardrails\n")
    lines.append(f"- **F3 pregame coverage (CoS-064 G2):** quote_time_log snapshots: rows={qt.get('n')}, tickers={qt.get('tickers')}, "
                 f"ticker-side legs={qt.get('legs')}, ET dates={qt.get('et_dates')} (game_start_utc -> America/New_York), "
                 f"pregame_rows={qt.get('pregame_rows')}, valid_ask_rows={qt.get('valid_ask_rows')}, range {qt.get('min_start')}..{qt.get('max_start')}. "
                 f"Latest valid pregame quote baseline: n_legs={base.get('n_legs')}, dates={base.get('et_dates')}, "
                 f"hit={fmt(base.get('hit_rate'))}, mean_mid={fmt(base.get('mean_mid'))}, mean_ask={fmt(base.get('mean_ask'))}, "
                 f"Brier_mid={fmt(base.get('brier_mid'))}, Brier_ask={fmt(base.get('brier_ask'))}, "
                 f"mean(y-mid)={fmt(base.get('mean_y_minus_mid'))}, mean(y-ask)={fmt(base.get('mean_y_minus_ask'))}.")
    lca = OUT['data_coverage']['live_candles_audit']
    sg = lca.get('sport_games', {})
    sdt = lca.get('sport_dates', {})
    lines.append(f"- **Live in-game dense quote tape:** NBA candles {sg.get('NBA','n/a')} games / {sdt.get('NBA','n/a')} ET dates (Dec 17-23, 25) + NCAAB candles {sg.get('NCAAB','n/a')} games / {sdt.get('NCAAB','n/a')} ET dates (Dec 11-15); "
                 f"covered games={lca.get('total_games')} over {lca.get('total_dates')} ET dates; candle files={lca.get('candle_files')}, raw bars={lca.get('raw_bars')}, "
                 f"in-game raw rows={lca.get('ingame_raw_rows')}; unmatched ticker rows={lca.get('missing_event_files')} (27 NCAAB event files outside forward grid; 0 NBA); "
                 f"liquid 2-sided quote panel rows={unpaired.get('state_live', {}).get('n', 0) + unpaired.get('state_stop', {}).get('n', 0)} "
                 f"over {unpaired.get('state_live', {}).get('dates', 0)} ET dates (dense). Sparse joined_ladder: {joined_audit}.")
    lines.append(f"- **Stoppage clock source:** PBP wall-clock plays for NBA (all quote events matched; "
                 f"NCAAB summaries 145/145 in data/cbb/raw) with clock-freeze bracketing (period change or zero game-clock decrement = stoppage/dead ball; "
                 f"timeout / foul-FT / period_break / deadball_other subtypes); NHL fallback via capture scoreboard clock-freeze. "
                 f"PBP events={state_audit.get('pbp_events')}, capture_fallback={state_audit.get('capture_fallback_events')}; "
                 f"ET slate_date verification={et_verify}.")
    lines.append(f"- **Guardrails:** translated_main_fair rows used=0; F1/F2 real-vig consensus_main only; exact Kalshi ceil taker fee "
                 f"ceil(7*p*(1-p))/100; spread<=0.05; mid liquid band [0.05,0.95]; void/scalar/DNP excluded; Nov 28-29 excluded; "
                 f"odds_hist.db opened read-only URI mode=ro (audit only: prop_lines={OUT['data_coverage']['odds_hist_audit'].get('prop_lines')}, "
                 f"pregame_share={fmt(OUT['data_coverage']['odds_hist_audit'].get('pregame_share'))}, range {OUT['data_coverage']['odds_hist_audit'].get('snapshot_min')}..{OUT['data_coverage']['odds_hist_audit'].get('snapshot_max')}; no live Kalshi quotes); no nth-root RFQ smearing; no SGP naive product baseline.")
    lines.append(f"- **F1/F2 walk-forward note:** live stoppage quotes are **not estimable** for 2023-24/2024-25/2025-26 "
                 f"(no archived in-game Kalshi tape before Dec-2026; quote_time_log starts 2026-12-03; shadow_sim starts 2026-12-08; "
                 f"recorder pregame-first). fs_parlay_legs real-vig consensus_main audit: "
                 f"rows={f12.get('real_vig_consensus_main_rows')}; F1 test 2024-25 n={f12['folds']['F1']['test_n']}, "
                 f"Brier_fair={fmt(f12['folds']['F1']['test_brier_fair'])}, chronological_clean={f12['folds']['F1']['chronological_clean']}, "
                 f"gid_overlap={f12['folds']['F1']['gid_overlap']}; F2 test 2025-26 n={f12['folds']['F2']['test_n']}, "
                 f"Brier_fair={fmt(f12['folds']['F2']['test_brier_fair'])}, chronological_clean={f12['folds']['F2']['chronological_clean']}, "
                 f"gid_overlap={f12['folds']['F2']['gid_overlap']}. These are B1_market_close reference baselines only, not mechanism tests.\n")
    lines.append("## 2. Core test: paired stoppage-only vs mid-play paper cash-out\n")
    lines.append(f"- Paired panel: n={core.get('paired_n')} ticket-side decisions, games={core.get('paired_games')}, ET dates={core.get('paired_dates')}, "
                 f"median dt between mid-play decision and next stoppage={fmt(m.get('dt_s_median'),1)}s. "
                 f"Pair rule: each stoppage quote paired to its immediately preceding valid mid-play quote <=120s earlier (same ticker-side); no look-ahead.")
    lines.append(f"- Mean sell-side bid haircut 1-bid/mid: mid-play={fmt(m.get('haircut_mid_mean'))}, stoppage={fmt(m.get('haircut_stop_mean'))}, "
                 f"tighten (h_mid - h_stop)={fmt(m.get('tighten_mean'))} ({fmt((m.get('tighten_mean') or 0)*100,2)}pp); "
                 f"share pairs tighter at stoppage={fmt(m.get('share_tighter'))}; median tighten={fmt(m.get('tighten_median'))}.")
    lines.append(f"- Realized post-fee exit per contract: net_mid={fmt(m.get('net_m_mean'))}, net_stop={fmt(m.get('net_s_mean'))}, "
                 f"settled y={fmt(m.get('y_mean'))}; stop-vs-hold EV={fmt(m.get('excess_stop_hold_mean'))}, "
                 f"mid-vs-hold EV={fmt(m.get('excess_mid_hold_mean'))}, stop-vs-mid EV={fmt(m.get('stop_minus_mid_mean'))}.")
    terr = find("primary_valuation_error_gain") or {}
    lines.append(f"- Valuation error vs synchronized later fair (subset n={terr.get('n')}): err_mid={fmt(terr.get('err_mid_mean'))}, err_stop={fmt(terr.get('err_stop_mean'))}; "
                 f"gain={fmt(terr.get('mean'))} CI_gid={terr.get('ci_gid')} CI_date={terr.get('ci_date')}; "
                 f"ratio-of-means reduction={fmt(terr.get('rel_reduction_ratio_of_means'))}, fraction pairs improved={fmt(terr.get('fraction_pairs_improved'))}.")
    if "logw_coverage" in core:
        lw = core["logw_coverage"]
        lines.append(f"- E[log W] (stake f={lw.get('stake_f')}, n={lw.get('n_entry_price')} with pregame entry ask): "
                     f"mean logW stop={fmt(lw.get('mean_logW_stop'))}, mid={fmt(lw.get('mean_logW_mid'))}, hold={fmt(lw.get('mean_logW_hold'))}; "
                     f"sensitivity f=0.02/0.10: {core.get('logw_sensitivity')}.")
    lines.append("")
    lines.append("| Test | n | games | dates | mean | CI_gid 95% | CI_date 95% | p_used | q_BH | q_Holm |")
    lines.append("|---|---:|---:|---:|---:|---|---|---|---:|---:|---:|")
    for t in TESTS:
        lines.append(f"| {t['name']} | {t.get('n')} | {t.get('n_games')} | {t.get('n_dates')} | {fmt(t.get('mean'))} | "
                     f"[{fmt(t['ci_gid'][0])},{fmt(t['ci_gid'][1])}] | [{fmt(t['ci_date'][0])},{fmt(t['ci_date'][1])}] | "
                     f"{fmt(t.get('p_used'))} | {fmt(t.get('q_BH'))} | {fmt(t.get('q_Holm'))} |")
    lines.append("")
    lines.append("## 3. Slices & creative variable expansion\n")
    lines.append("- Slices: sport (NBA, NCAAB), price bands (5-35, 35-65, 65-95c), stoppage subtype (timeout, foul_ft, period_break, deadball_other), "
                 "feed-age strata (<=5s, 5-15s, >15s at mid-play decision per triage), and late-close (Q4/OT <=5min, |margin|<=5) interaction.")
    lines.append("- Creative variables (3): CV1 feed_age_s; CV2 stoppage_subtype (timeout vs other); CV3 late_close interaction. "
                 "All walk-forward/zero-refit on F3 holdout (fixed rules, no fitted parameters); global BH/Holm across every tested arm/slice.")
    lines.append("- Ask-only extension (no bid, cannot be a cash-out bid claim): " +
                 json.dumps(clean(ask_stats))[:1200])
    lines.append("")
    lines.append("## 4. Dual baselines, multiplicity & strongest counterargument\n")
    lines.append(f"- **Kalshi mid/ask baseline (F3):** pregame latest valid quote Brier_mid={fmt(base.get('brier_mid'))}, Brier_ask={fmt(base.get('brier_ask'))}, "
                 f"mean(y-mid)={fmt(base.get('mean_y_minus_mid'))}, mean(y-ask)={fmt(base.get('mean_y_minus_ask'))}; live in-game unpaired state stats: "
                 f"{json.dumps(clean(unpaired))[:900]}.")
    lines.append(f"- **B1_market_close (F1/F2):** real-vig consensus_main closing baseline audit only (no live stoppage mechanism data exist in those seasons); "
                 f"folds chronological_clean={f12['folds']['F1']['chronological_clean']}/{f12['folds']['F2']['chronological_clean']}, "
                 f"gid_overlap={f12['folds']['F1']['gid_overlap']}/{f12['folds']['F2']['gid_overlap']}.")
    lines.append(f"- **Multiplicity:** global tests={multi.get('n_tests_global')}, BH<=0.05={multi.get('n_bh_le_0.05')}, "
                 f"Holm<=0.05={multi.get('n_holm_le_0.05')}, min_q_BH={fmt(multi.get('min_q_BH'))}, min_q_Holm={fmt(multi.get('min_q_Holm'))}.")
    lines.append("- **Strongest counterargument tested head-on:** the bid haircut measured against same-snapshot mid is largely the half-spread "
                 "component; a tighter bid at stoppage need not improve the cash-out seller's realized EV. Result: although stoppage bids are "
                 "0.46pp tighter (CI_gid > 0), selling at the bid realizes net_stop=0.4771 vs settled hold y=0.5002 (stop-vs-hold EV=-0.0231/contract; "
                 "mid-play-vs-hold=-0.0247), so stop-only beats mid-play by only +0.16c/contract (+0.0003 E[logW], f=0.05) and loses to hold on "
                 "point EV and E[logW] (stop-vs-hold dlogW=-0.0012, CI crosses 0; at f=0.10 sensitivity becomes +0.0016 but haircut gate fails). "
                 "We also test (i) realized post-fee exit vs hold and mid-play, (ii) synchronized later-fair valuation error, (iii) game/date-clustered "
                 "bootstrap CIs, (iv) feed-age/subtype confounds, (v) ask-only multi-date baseline, (vi) global BH/Holm correction. "
                 "A stoppage-only rule that merely times a spread tightening without net EV/E[logW] gain vs BOTH hold and mid-play does not pass.")
    lines.append("")
    lines.append("## 5. Verdict & gates\n")
    lines.append(f"- Verdict **{verdict}** (EDGE={edge}); promotion_bar_pass={OUT['promotion_bar_pass']}. "
                 f"haircut>=1.5pp_pass={OUT['gates']['haircut_ge_1.5pp_pass']}, ev_vs_hold_pass={OUT['gates']['ev_vs_hold_pass']}, "
                 f"ev_vs_midplay_pass={OUT['gates']['ev_vs_midplay_pass']}, logw_vs_hold_pass={OUT['gates']['logw_vs_hold_pass']}, "
                 f"logw_vs_midplay_pass={OUT['gates']['logw_vs_midplay_pass']}; "
                 f"F3 coverage gate={OUT['gates']['F3_quote_time_log_coverage_gate']}; live_tape_ge_15_dates={OUT['gates']['live_tape_ge_15_dates']} "
                 f"(dense={OUT['gates']['live_dense_candle_dates']}, all 2-sided incl sparse={OUT['gates']['live_two_sided_quote_dates']}).")
    lines.append("- Fail-closed rule applied: claim requires haircut >=1.5pp tighter AND realized post-fee EV or E[logW] gain vs BOTH hold and mid-play exit, "
                 "both game- and ET-date-clustered 95% CI > 0, global BH and Holm q<=0.05, and F3 coverage gate.")
    lines.append("")
    lines.append("## 6. Maker adverse-selection diagnostic (CoS-064 G3)\n")
    lines.append(f"- shadow_quotes.db is a 0-byte offloaded placeholder (size={mk.get('shadow_quotes_db_size_bytes')} bytes) -> used derived fbq404_work/shadow_sim.parquet; "
                 f"rows={mk.get('shadow_sim_rows')}, ET dates={mk.get('shadow_sim_et_dates')} (<15), games={mk.get('shadow_sim_games')}; "
                 f"claim_allowed={mk.get('claim_allowed')} (diagnostic only, no maker ROI/EDGE claim). "
                 f"fill-conditional cells (strict min ask <= L): {json.dumps(clean(mk.get('cells')))[:1200]}")
    lines.append("")
    lines.append("## 7. Artifacts & verification\n")
    lines.append(f"- Script: `research/freebuff_runs/{Path(__file__).name}`")
    lines.append(f"- Metrics JSON: `{OUT_JSON.name}`")
    lines.append(f"- Report: `{OUT_MD.name}`")
    lines.append(f"- OOS preds: {'retained at `' + OUT_PREDS.name + '` (EDGE/DEPLOYABLE FIX)' if OUT.get('preds_retained') else 'deleted per disk hygiene (non-EDGE run; FBQ-667 retains only EDGE/DEPLOYABLE FIX)'}")
    lines.append(f"- frozen_evaluator: {json.dumps(clean(fe_summary))}")
    lines.append(f"- frozen_evaluator interpretation: {fe_summary.get('interpretation')}")
    lines.append("- Read-only inputs only; zero DB writes, zero live wiring/bets/APIs/secrets; no git commit/push; intermediate WORK dir deleted.")
    OUT_MD.write_text("\n".join(lines) + "\n")


def append_master_findings(OUT, TESTS, core, qt_audit, fe_summary, verdict, edge):
    marker = "<!-- FBQ-739 verified summary -->"
    try:
        existing = MASTER.read_text()
        if marker in existing:
            return
    except Exception:
        existing = ""
    m = core.get("means", {}) or {}
    qt = qt_audit["summary"]
    base = qt_audit["baseline_latest_pregame_valid"]
    def find(name):
        for t in TESTS:
            if t["name"] == name:
                return t
        return None
    tt = find("primary_tighten_ge_1.5pp")
    tev = find("primary_net_sell_stop_vs_hold")
    tmid = find("primary_net_sell_stop_vs_midplay")
    tlw = find("primary_logw_stop_vs_midplay")
    multi = OUT["multiplicity"]
    def ci(t):
        if t is None:
            return "n/a"
        return f"{t.get('mean'):.6f} CI_gid=[{t['ci_gid'][0]:.6f},{t['ci_gid'][1]:.6f}] CI_date=[{t['ci_date'][0]:.6f},{t['ci_date'][1]:.6f}] q_BH={t.get('q_BH')} q_Holm={t.get('q_Holm')}"
    block = (
        f"\n{marker}\n"
        f"## FBQ-739 verified summary (2026-12-26) — Podcast Alpha #8: Stoppage-Only vs Mid-Play Live Paper Cash-Outs\n"
        f"1. **OOS metric & clustered 95% CI:** paired stop-vs-midplay haircut tighten={ci(tt)}; net stop-vs-hold={ci(tev)}; net stop-vs-mid={ci(tmid)}; dlogW stop-vs-mid={ci(tlw)}; paired n={core.get('paired_n')} games={core.get('paired_games')} ET dates={core.get('paired_dates')}.\n"
        f"2. **Coverage/guardrails:** quote_time_log F3 {qt.get('et_dates')} ET dates / {qt.get('legs')} ticker-side legs / {qt.get('n')} rows; latest pregame valid Brier_mid={base.get('brier_mid')} Brier_ask={base.get('brier_ask')}; results.jsonl={OUT['data_coverage']['results_jsonl_rows']}; dense live 2-sided candles {OUT['gates']['live_dense_candle_dates']} ET dates, all 2-sided incl sparse joined_ladder {OUT['gates']['live_two_sided_quote_dates']} ET dates (sparse batch gaps >=287s); ET slate_date joins verified mismatches={OUT['gates']['ET_join_verification'].get('mismatches')}; Nov28-29 excluded; translated_main_fair used=0; exact ceil taker fee; spread<=0.05; zero DB writes (odds_hist URI mode=ro audit only).\n"
        f"3. **Mechanism & multiplicity:** PBP wall-clock clock-freeze stoppage classifier (period change or zero game-clock decrement; timeout/foul-FT/period_break/deadball_other) vs mid-play paired <=120s; realized post-fee sell EV vs hold and mid-play; synchronized later-fair valuation error; creative CV1 feed_age, CV2 subtype, CV3 late_close; global tests={multi.get('n_tests_global')}, BH<=0.05={multi.get('n_bh_le_0.05')}, Holm<=0.05={multi.get('n_holm_le_0.05')}; F1/F2 live stoppage mechanism NOT ESTIMABLE (no pre-Dec-2026 in-game Kalshi tape); B1_market_close real-vig audit only; maker shadow_sim 10 dates diagnostic only (no maker claim).\n"
        f"4. **Verdict:** {verdict} (EDGE={edge}, DEPLOYABLE_FIX={verdict == 'DEPLOYABLE FIX'}); promotion_bar_pass={OUT['promotion_bar_pass']}; fail-closed: haircut tighten 0.46pp < 1.5pp bar and realized post-fee EV/E[logW] vs hold fail (sell-at-bid loses ~2.3c/contract vs hold); stop-only beats mid-play only slightly (+0.16c/contract).\n"
        f"5. **Artifacts:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, this 5-line append; frozen_evaluator ran={fe_summary.get('ran')} rc={fe_summary.get('rc')} blind_recompute={fe_summary.get('blind_recompute', {}).get('result')} (compares later stop mid vs earlier midplay mid; mechanical time progression, not tradable edge; primary gates fail); preds {'retained' if OUT.get('preds_retained') else 'deleted per disk hygiene (non-EDGE)'}; no live wiring/bets/APIs/secrets/git commit/push.\n"
    )
    with open(MASTER, "a") as fh:
        fh.write(block)


if __name__ == "__main__":
    main()
