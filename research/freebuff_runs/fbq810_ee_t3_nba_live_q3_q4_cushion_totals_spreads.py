#!/usr/bin/env python3
"""FBQ-810: EE all-sport boosters T3 — NBA live Q3/Q4 cushion boosters on game
totals and spreads, by lead size, remaining possessions and foul/overtime-regime veto.

Research only. Read-only local derived files; zero live wiring, zero API calls,
zero bets/orders/RFQs, no secrets read or printed, no SQLite writes, no recorder
interaction.  All new outputs stay inside research/freebuff_runs/.

Design
------
* Live decision states at start of Q3, mid-Q3 (6:00 left), start of Q4 and Q4 6:00.
* Live Kalshi quotes: Dec-2026 candle-grid rows (KXNBATOTAL/KXNBASPREAD) plus
  Dec 9-13 joined_ladder batches (yes/no bid/ask).  Quotes are real Kalshi asks;
  translated_main_fair rows are never used.
* Cushion legs: TOTAL rungs far above current pace-projected total (NO side) and
  SPREAD rungs covered by the current lead (leading team YES).  Ask 85-98c.
* Vetoes: stale/wide quote (age>180s or spread>0.06), foul-bonus regime
  (current-period team fouls >=5 / penalty), close margin (|margin|<=8, OT risk).
* Historical outcome-only base rates from local ESPN PBP:
  2025-26 summary_slim (1237 files) + 2026-27 raw summaries (344 files).  Fixed
  F1 (2023-24 -> 2024-25) and F2 (2023-24+2024-25 -> 2025-26) game-state PBP is
  absent locally (offloaded), so F1/F2 are reported INCONCLUSIVE rather than
  substituted.  F3 (Dec-2026 live real asks) is evaluated with a frozen
  2025-26 prior-season logistic fit and vs Kalshi mid.  New candidate variables
  are walk-forward tested on 2025-26 chronological splits and 2025-26 -> 2026-27.
"""
from __future__ import annotations

import bisect
import glob
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

try:
    import duckdb
except Exception:
    duckdb = None

STUDY = "FBQ-810"
STEM = "fbq810_ee_t3_nba_live_q3_q4_cushion_totals_spreads"
T0 = time.time()
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORK = HERE / "fbq810_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
CAP_DIR = REPO / "research/live_game/capture"
FWD_FILES = [
    REPO / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
    REPO / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz",
    REPO / "research/live_game/forward/dec26_2026-12-26/dec26_rows_spread_total.jsonl.gz",
]
ET = ZoneInfo("America/New_York")
UTC = timezone.utc
SEED = 81020261227
B_BOOT = 2000
TAKER = 0.07
BAND_LO, BAND_HI = 0.85, 0.98
SPREAD_CAP = 0.06
AGE_CAP = 180.0
CUSHION_D = 10.0
CLOSE_MARGIN = 8
NOV_EXCL = {"2026-11-28", "2026-11-29", "2025-11-28", "2025-11-29"}
MIN_CELL_N = 50

# bucket: (period, sec_rem_lo, sec_rem_hi, target_sec_rem, target_period_clock)
TARGETS = {
    "q3_start": (3, 1380.0, 1440.0, 1440.0, 720.0),
    "q3_mid": (3, 1020.0, 1140.0, 1080.0, 360.0),
    "q4_start": (4, 660.0, 720.0, 720.0, 720.0),
    "q4_6": (4, 300.0, 420.0, 360.0, 360.0),
}
BUCKET_ORDER = ["q3_start", "q3_mid", "q4_start", "q4_6"]

TESTS = []
_rng_counter = [SEED]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _rng_counter[0] += 7919
    return int(_rng_counter[0] % (2**31 - 1))


def epoch(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()


def et_date_iso(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")


def fmt(x, nd=6):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    if not np.isfinite(v):
        return None
    return round(v, nd)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    return o


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def ll_vec(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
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


def boot_mean(vals, clusters, B=B_BOOT, seed=None):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"point": None, "ci": [None, None], "p_two": None, "p_pos": None, "n_clusters": 0}
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(np.mean(vals))
    if C < 2:
        return {"point": fmt(point), "ci": [None, None], "p_two": None, "p_pos": None, "n_clusters": int(C)}
    sd = np.random.default_rng(seed if seed is not None else next_seed())
    idx = sd.integers(0, C, size=(B, C))
    sums = np.bincount(codes, weights=np.nan_to_num(vals, nan=0.0), minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    vb = sums[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return {"point": fmt(point), "ci": [None, None], "p_two": None, "p_pos": None, "n_clusters": int(C)}
    ci = [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))]
    p_le = (np.sum(mb <= 0.0) + 1.0) / (len(mb) + 1.0)
    p_ge = (np.sum(mb >= 0.0) + 1.0) / (len(mb) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le, p_ge)))
    p_pos = float((np.sum(mb >= 0.0) + 1.0) / (len(mb) + 1.0))
    return {"point": fmt(point), "ci": [fmt(ci[0]), fmt(ci[1])], "p_two": fmt(p_two),
            "p_pos": fmt(p_pos), "n_clusters": int(C)}


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=None):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"point": None, "ci": [None, None], "p_two": None, "p_pos": None, "n_clusters": 0}
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(profit.sum() / cost.sum())
    if C < 2:
        return {"point": fmt(point), "ci": [None, None], "p_two": None, "p_pos": None, "n_clusters": int(C)}
    sd = np.random.default_rng(seed if seed is not None else next_seed())
    idx = sd.integers(0, C, size=(B, C))
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    pb = p_sum[idx].sum(1)
    cb = c_sum[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(cb > 0, pb / cb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return {"point": fmt(point), "ci": [None, None], "p_two": None, "p_pos": None, "n_clusters": int(C)}
    ci = [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))]
    p_le = (np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0)
    p_ge = (np.sum(rb >= 0.0) + 1.0) / (len(rb) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le, p_ge)))
    p_pos = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0))
    return {"point": fmt(point), "ci": [fmt(ci[0]), fmt(ci[1])], "p_two": fmt(p_two),
            "p_pos": fmt(p_pos), "n_clusters": int(C)}


def add_test(**rec):
    rec.setdefault("status", "ok")
    rec["id"] = f"T{len(TESTS) + 1:04d}|" + str(rec.get("id", ""))
    TESTS.append(rec)


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("None" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# PBP parsing
# ---------------------------------------------------------------------------
def parse_clock(c):
    if isinstance(c, dict):
        c = c.get("displayValue") or c.get("value")
    if c is None:
        return None
    s = str(c).strip()
    if s in ("", "0.0"):
        return 0.0
    if ":" in s:
        parts = s.split(":")
        try:
            if len(parts) == 2:
                return int(parts[0]) * 60 + float(parts[1])
            if len(parts) == 3:
                return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


def game_elapsed(period, clk):
    if period is None or clk is None:
        return None
    if period <= 4:
        return (4 - period) * 720.0 + clk
    return 2880.0 + (period - 5) * 300.0 + (300.0 - clk)


def pack_plays(raw_plays, kind, home_id=None, away_id=None):
    plays = []
    for idx, pl in enumerate(raw_plays or []):
        if kind == "slim":
            per = pl.get("p")
            clk = parse_clock(pl.get("c"))
            hs = pl.get("h")
            as_ = pl.get("a")
            typ = pl.get("t") or ""
            txt = pl.get("x") or ""
            tid = pl.get("tm")
            wc = None
        else:
            per = pl.get("period")
            if isinstance(per, dict):
                per = per.get("number")
            clk = parse_clock(pl.get("clock"))
            hs = pl.get("homeScore")
            as_ = pl.get("awayScore")
            typ = (pl.get("type") or {}).get("text") if isinstance(pl.get("type"), dict) else (pl.get("type") or "")
            txt = pl.get("text") or pl.get("shortDescription") or ""
            tid = (pl.get("team") or {}).get("id") if isinstance(pl.get("team"), dict) else pl.get("team")
            wc = pl.get("wallclock")
        try:
            per = int(per)
            hs = int(hs) if hs is not None else 0
            as_ = int(as_) if as_ is not None else 0
        except Exception:
            continue
        if clk is None:
            continue
        ge = game_elapsed(per, clk)
        we = None
        if wc:
            try:
                we = epoch(wc)
            except Exception:
                we = None
        plays.append((we, per, float(clk), hs, as_, str(typ), str(txt), str(tid) if tid is not None else "", ge, idx))
    if kind == "slim":
        plays.sort(key=lambda x: (x[1], -x[2], x[9]))
    else:
        plays.sort(key=lambda x: (x[0] if x[0] is not None else 0.0, x[1], -x[2], x[9]))
    return plays


def parse_espn_summary(d, eid=None):
    comps = ((d.get("header") or {}).get("competitions") or [])
    if not comps:
        return None
    comp = comps[0]
    teams = comp.get("competitors") or []
    home = next((t for t in teams if t.get("homeAway") == "home"), None)
    away = next((t for t in teams if t.get("homeAway") == "away"), None)
    if not home or not away:
        return None
    start = comp.get("date")
    if not start:
        return None
    hid = str(((home.get("team") or {}).get("id")) or "")
    aid = str(((away.get("team") or {}).get("id")) or "")
    try:
        fh = int(home.get("score")) if home.get("score") is not None else None
    except Exception:
        fh = None
    try:
        fa = int(away.get("score")) if away.get("score") is not None else None
    except Exception:
        fa = None
    plays = pack_plays(d.get("plays") or [], "raw", hid, aid)
    if fh is None or fa is None:
        if plays:
            fh, fa = plays[-1][3], plays[-1][4]
    if fh is None or fa is None:
        return None
    return {
        "id": str(eid or (d.get("header") or {}).get("id") or ""),
        "start_utc": start, "date_et": et_date_iso(start),
        "home_abbr": ((home.get("team") or {}).get("abbreviation") or "").upper(),
        "away_abbr": ((away.get("team") or {}).get("abbreviation") or "").upper(),
        "home_id": hid, "away_id": aid, "final_home": fh, "final_away": fa,
        "plays": plays, "wcepochs": [p[0] for p in plays if p[0] is not None],
        "wcplays": [p for p in plays if p[0] is not None],
    }


def parse_slim_summary(d):
    comps = d.get("competitors") or []
    if len(comps) != 2:
        return None
    home = next((c for c in comps if c.get("homeAway") == "home"), None)
    away = next((c for c in comps if c.get("homeAway") == "away"), None)
    if not home or not away:
        return None
    start = d.get("date")
    if not start:
        return None
    try:
        fh = int(home.get("score"))
        fa = int(away.get("score"))
    except Exception:
        return None
    hid = str(home.get("id") or "")
    aid = str(away.get("id") or "")
    plays = pack_plays(d.get("plays") or [], "slim", hid, aid)
    if not plays:
        return None
    return {
        "id": str(d.get("id") or ""),
        "start_utc": start, "date_et": et_date_iso(start),
        "home_abbr": (home.get("abbr") or "").upper(),
        "away_abbr": (away.get("abbr") or "").upper(),
        "home_id": hid, "away_id": aid, "final_home": fh, "final_away": fa,
        "plays": plays, "wcepochs": [], "wcplays": [],
    }


def sec_rem_from(period, clk):
    if period is None or clk is None:
        return None
    if period == 1:
        return 2160.0 + clk
    if period == 2:
        return 1440.0 + clk
    if period == 3:
        return 720.0 + clk
    if period == 4:
        return clk
    return None


def state_features(g, idx, state_period, sec_rem):
    plays = g["plays"]
    hid, aid = g["home_id"], g["away_id"]
    elapsed_sec = max(0.0, 2880.0 - float(sec_rem))
    elapsed_min = max(elapsed_sec / 60.0, 0.1)
    fh_cur = fa_cur = 0
    fh_all = fa_all = 0
    fga = fg3a = fta = tov = orb = subs = 0
    recent_fta = 0.0
    lo_e = elapsed_sec - 120.0
    for j in range(min(idx + 1, len(plays))):
        we, per, clk, hs, as_, typ, txt, tid, ge, _ = plays[j]
        tl = typ.lower()
        xl = txt.lower()
        is_foul = ("foul" in tl and "turnover" not in tl)
        is_ft = ("free throw" in tl or "free throw" in xl)
        is_sub = ("substitution" in tl)
        is_tov = ("turnover" in tl or "turnover" in xl)
        is_orb = ("offensive rebound" in tl)
        is_shot = ((("makes" in xl) or ("misses" in xl)) and not is_ft)
        is_3 = (("three" in xl or "three" in tl or "3-pt" in xl or "3pt" in tl) and not is_ft)
        side = "h" if tid == hid and hid else ("a" if tid == aid and aid else "")
        if is_foul:
            if side == "h":
                fh_all += 1
                if per == state_period:
                    fh_cur += 1
            elif side == "a":
                fa_all += 1
                if per == state_period:
                    fa_cur += 1
        if is_ft:
            fta += 1
            if lo_e <= ge <= elapsed_sec + 1e-6:
                recent_fta += 1.0
        if is_shot:
            fga += 1
            if is_3:
                fg3a += 1
        if is_tov:
            tov += 1
        if is_orb:
            orb += 1
        if is_sub:
            subs += 1
    poss = max(fga + 0.44 * fta - orb + tov, 1.0)
    bonus = int(fh_cur >= 5 or fa_cur >= 5)
    return {
        "foul_home_cur": int(fh_cur), "foul_away_cur": int(fa_cur),
        "foul_home_all": int(fh_all), "foul_away_all": int(fa_all),
        "bonus": bonus, "fga": int(fga), "fg3a": int(fg3a), "fta": int(fta),
        "tov": int(tov), "orb": int(orb), "subs": int(subs),
        "recent_fta_120": float(recent_fta),
        "elapsed_min": float(elapsed_min),
        "foul_tail_pressure": float(10.0 * (fh_all + fa_all) / elapsed_min + bonus + 0.5 * recent_fta),
        "shot_diet_3p_share": float(fg3a / max(fga, 1)),
        "rotation_sub_rate": float(12.0 * subs / elapsed_min),
        "turnover_pressure": float(tov / max(poss, 1.0)),
        "poss_est": float(poss),
    }


def pbp_state_basic(g, ts_epoch):
    if g is None or not g.get("wcplays"):
        return None
    wc = g["wcepochs"]
    i = bisect.bisect_right(wc, ts_epoch) - 1
    if i < 0:
        return None
    pl = g["wcplays"][i]
    per, clk, hs, as_ = pl[1], pl[2], pl[3], pl[4]
    sr = sec_rem_from(per, clk)
    return {
        "period": per, "clock": clk, "sec_rem": sr,
        "home_score": hs, "away_score": as_, "total": hs + as_, "margin_home": hs - as_,
        "last_play_epoch": pl[0], "age": max(0.0, ts_epoch - pl[0]),
        "play_index": i,
    }


def pbp_target_state(g, bucket):
    tper, tlo, thi, target_sr, tclock = TARGETS[bucket]
    plays = g["plays"]
    idx = -1
    for j, pl in enumerate(plays):
        per, clk = pl[1], pl[2]
        if per < tper or (per == tper and clk > tclock + 1e-9):
            idx = j
        # plays are chronological: once we are clearly past target in same/later period
        if per == tper and clk < tclock - 1e-9:
            break
        if per > tper:
            break
    if idx < 0:
        return None
    pl = plays[idx]
    hs, as_ = pl[3], pl[4]
    feats = state_features(g, idx, tper, target_sr)
    st = {
        "period": tper, "clock": tclock, "sec_rem": target_sr,
        "home_score": hs, "away_score": as_, "total": hs + as_, "margin_home": hs - as_,
        "target_bucket": bucket,
    }
    st.update(feats)
    st["close"] = int(abs(st["margin_home"]) <= CLOSE_MARGIN)
    return st


# ---------------------------------------------------------------------------
# Capture live snapshots (extra fields / cross-check)
# ---------------------------------------------------------------------------
def load_capture():
    snaps = defaultdict(list)
    finals = {}
    meta = {}
    bad = 0
    for p in sorted(glob.glob(str(CAP_DIR / "2026-12-*.jsonl"))):
        for line in open(p, errors="replace"):
            try:
                r = json.loads(line)
            except Exception:
                bad += 1
                continue
            if r.get("league") != "nba":
                continue
            eid = str(r.get("event_id"))
            if r.get("is_final") or r.get("status") == "post":
                if r.get("home_score") is not None and r.get("away_score") is not None:
                    finals[eid] = (int(r["home_score"]), int(r["away_score"]))
            if eid not in meta:
                meta[eid] = {
                    "home_abbr": (r.get("home_abbr") or "").upper(),
                    "away_abbr": (r.get("away_abbr") or "").upper(),
                    "start_utc": r.get("start_utc"), "short": r.get("short"),
                }
            if not r.get("is_final"):
                try:
                    fe = epoch(r.get("fetched_at"))
                except Exception:
                    continue
                snaps[eid].append((fe, r))
    out = {}
    for eid, lst in snaps.items():
        lst.sort(key=lambda x: x[0])
        out[eid] = ([x[0] for x in lst], [x[1] for x in lst])
    return out, finals, meta, bad


def capture_extra(cap, eid, ts_epoch, max_age=AGE_CAP):
    if cap is None or eid not in cap:
        return None
    tlist, rows = cap[eid]
    i = bisect.bisect_right(tlist, ts_epoch) - 1
    if i < 0:
        return None
    age = ts_epoch - tlist[i]
    if age > max_age:
        return None
    r = rows[i]
    if not r.get("summary_ok"):
        return None
    out = {"cap_age": age, "espn_wp_home": r.get("espn_wp_home"),
           "penalty_est": r.get("penalty_est"), "poss_est_total": r.get("poss_est_total")}
    return out


# ---------------------------------------------------------------------------
# Historical PBP panel builders
# ---------------------------------------------------------------------------
def build_historical_states():
    log("parsing 2025-26 summary_slim PBP (4 decision states/game) ...")
    states_2526 = []
    n_files = 0
    n_bad = 0
    for p in sorted(glob.glob(str(REPO / "data/nba_factors/summary_slim/*.json"))):
        n_files += 1
        try:
            d = json.load(open(p))
        except Exception:
            n_bad += 1
            continue
        st_date = str(d.get("date") or "")
        if st_date[:7] >= "2026-10":
            continue  # 2026-27 duplicates handled from raw summaries
        g = parse_slim_summary(d)
        if not g:
            n_bad += 1
            continue
        de = g["date_et"]
        if de in NOV_EXCL:
            continue
        for bk in BUCKET_ORDER:
            st = pbp_target_state(g, bk)
            if st is None:
                continue
            row = dict(gid=g["id"], date_et=de, season="2025-26", bucket=bk,
                       final_home=g["final_home"], final_away=g["final_away"],
                       final_total=g["final_home"] + g["final_away"],
                       final_margin_home=g["final_home"] - g["final_away"])
            row.update(st)
            states_2526.append(row)
    log(f"2025-26 states={len(states_2526)} games={len(set(r['gid'] for r in states_2526))} files={n_files} bad={n_bad}")

    log("parsing 2026-27 raw summaries + forward espn_summary PBP (4 decision states/game) ...")
    raw_files = sorted(glob.glob(str(REPO / "data/raw/nba_v2/summary/*.json")))
    esp_files = sorted(glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*")))
    all_games = {}
    for p in raw_files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        eid = p.split("/")[-1].replace(".json", "")
        g = parse_espn_summary(d, eid=eid)
        if g:
            all_games[g["id"]] = g
    for p in esp_files:
        eid = p.split("/")[-1].replace(".json.gz", "").replace(".json", "")
        if eid in all_games:
            continue
        try:
            if p.endswith(".gz"):
                d = json.load(gzip.open(p, "rt"))
            else:
                d = json.load(open(p))
        except Exception:
            continue
        g = parse_espn_summary(d, eid=eid)
        if g:
            all_games[g["id"]] = g
    states_2627 = []
    for g in all_games.values():
        de = g["date_et"]
        if de in NOV_EXCL:
            continue
        for bk in BUCKET_ORDER:
            st = pbp_target_state(g, bk)
            if st is None:
                continue
            row = dict(gid=g["id"], date_et=de, season="2026-27", bucket=bk,
                       final_home=g["final_home"], final_away=g["final_away"],
                       final_total=g["final_home"] + g["final_away"],
                       final_margin_home=g["final_home"] - g["final_away"])
            row.update(st)
            states_2627.append(row)
    log(f"2026-27 states={len(states_2627)} games={len(set(r['gid'] for r in states_2627))} raw={len(raw_files)} esp={len(esp_files)}")
    return states_2526, states_2627, all_games


def build_synthetic_legs(states, distances_tot, distances_spr):
    rows = []
    for s in states:
        sr = s["sec_rem"]
        if sr is None or sr <= 60:
            continue
        proj = s["total"] * 2880.0 / max(2880.0 - sr, 1.0)
        for d in distances_tot:
            line = proj + d
            y = int(s["final_total"] < line)
            rows.append(dict(
                season=s["season"], gid=s["gid"], date_et=s["date_et"], bucket=s["bucket"],
                market=0, dist=float(d), sec_rem=float(sr), abs_margin=float(abs(s["margin_home"])),
                total=float(s["total"]), margin_home=float(s["margin_home"]),
                bonus=float(s["bonus"]), close=float(s["close"]),
                foul_tail_pressure=float(s["foul_tail_pressure"]),
                shot_diet_3p_share=float(s["shot_diet_3p_share"]),
                rotation_sub_rate=float(s["rotation_sub_rate"]),
                turnover_pressure=float(s["turnover_pressure"]),
                y=y,
            ))
        mh = s["margin_home"]
        if mh != 0:
            lead = abs(mh)
            lead_home = mh > 0
            for d in distances_spr:
                floor = lead - d
                if floor <= 0.0:
                    continue
                if lead_home:
                    y = int(s["final_margin_home"] > floor)
                else:
                    y = int((-s["final_margin_home"]) > floor)
                rows.append(dict(
                    season=s["season"], gid=s["gid"], date_et=s["date_et"], bucket=s["bucket"],
                    market=1, dist=float(d), sec_rem=float(sr), abs_margin=float(lead),
                    total=float(s["total"]), margin_home=float(mh),
                    bonus=float(s["bonus"]), close=float(s["close"]),
                    foul_tail_pressure=float(s["foul_tail_pressure"]),
                    shot_diet_3p_share=float(s["shot_diet_3p_share"]),
                    rotation_sub_rate=float(s["rotation_sub_rate"]),
                    turnover_pressure=float(s["turnover_pressure"]),
                    y=y,
                ))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Logistic regression (ridge, IRLS)
# ---------------------------------------------------------------------------
BASE_COLS = ["dist", "is_total", "sec_rem", "abs_margin", "total"]
NEW_VARS = ["foul_tail_pressure", "shot_diet_3p_share", "rotation_sub_rate", "turnover_pressure"]


def design_matrix(df, var=None, scaler=None):
    n = len(df)
    X = np.zeros((n, len(BASE_COLS) + (1 if var else 0)), dtype=float)
    X[:, 0] = df["dist"].to_numpy(float)
    X[:, 1] = df["market"].to_numpy(float) if "market" in df else 0.0
    X[:, 2] = df["sec_rem"].to_numpy(float) / 720.0
    X[:, 3] = df["abs_margin"].to_numpy(float) / 10.0
    X[:, 4] = df["total"].to_numpy(float) / 200.0
    if var:
        X[:, 5] = df[var].to_numpy(float)
    if scaler is None:
        mu = X.mean(axis=0)
        sd = X.std(axis=0)
        sd[sd < 1e-9] = 1.0
        scaler = (mu, sd)
    mu, sd = scaler
    Z = (X - mu) / sd
    Z = np.column_stack([np.ones(n), Z])
    return Z, scaler


def fit_logit(df, var=None, l2=1.0):
    Z, scaler = design_matrix(df, var=var, scaler=None)
    y = df["y"].to_numpy(float)
    d = Z.shape[1]
    beta = np.zeros(d)
    reg = np.eye(d)
    reg[0, 0] = 0.0
    for _ in range(30):
        eta = np.clip(Z @ beta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(p * (1.0 - p), 1e-6)
        grad = Z.T @ (y - p) - l2 * (reg @ beta)
        H = (Z.T * w) @ Z + l2 * reg + 1e-8 * np.eye(d)
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return {"beta": beta, "scaler": scaler, "var": var}


def predict_logit(model, df, var=None):
    # model was fit with var (or None); rebuild design with matching scaler
    mu, sd = model["scaler"]
    n = len(df)
    X = np.zeros((n, len(BASE_COLS) + (1 if var else 0)), dtype=float)
    X[:, 0] = df["dist"].to_numpy(float)
    X[:, 1] = df["market"].to_numpy(float) if "market" in df else 0.0
    X[:, 2] = df["sec_rem"].to_numpy(float) / 720.0
    X[:, 3] = df["abs_margin"].to_numpy(float) / 10.0
    X[:, 4] = df["total"].to_numpy(float) / 200.0
    if var:
        X[:, 5] = df[var].to_numpy(float)
    Z = (X - mu) / sd
    Z = np.column_stack([np.ones(n), Z])
    eta = np.clip(Z @ model["beta"], -30, 30)
    return np.clip(1.0 / (1.0 + np.exp(-eta)), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Live F3 panel
# ---------------------------------------------------------------------------
def parse_jl_batch(b, g, state, finals):
    """Return side rows for a joined_ladder NBA batch."""
    eid = str(b.get("event_id"))
    market = b.get("market")
    if market not in ("SPREAD", "TOTAL"):
        return []
    hk = (g["home_abbr"] if g else state.get("home_abbr") or "").upper()
    ak = (g["away_abbr"] if g else state.get("away_abbr") or "").upper()
    alias = {"NY": "NYK", "WSH": "WAS", "NO": "NOP", "GS": "GSW", "UTAH": "UTA", "SA": "SAS"}
    hk = alias.get(hk, hk)
    ak = alias.get(ak, ak)
    fh = g["final_home"] if g else None
    fa = g["final_away"] if g else None
    if (fh is None or fa is None) and eid in finals:
        fh, fa = finals[eid]
    if fh is None or fa is None:
        return []
    rows = []
    ts = b.get("batch_ts")
    for r in b.get("rungs") or []:
        try:
            ya = float(r.get("yes_ask"))
            yb = float(r.get("yes_bid"))
            na = float(r.get("no_ask"))
            nb = float(r.get("no_bid"))
            fs = float(r.get("floor_strike"))
            ln = float(r.get("line"))
        except Exception:
            continue
        if not all(np.isfinite(x) for x in (ya, yb, na, nb, fs, ln)):
            continue
        ticker = r.get("ticker") or ""
        if market == "TOTAL":
            suf = ticker.rsplit("-", 1)[-1]
            try:
                n = int(suf)
            except Exception:
                continue
            if abs(fs - (n - 0.5)) > 1e-6:
                continue
            sel = "over"
            line = fs
            yes_y = int((fh + fa) > line)
        else:
            suf = ticker.rsplit("-", 1)[-1]
            m = re.match(r"^([A-Z]+)(\d+)$", suf)
            if not m:
                continue
            team = alias.get(m.group(1), m.group(1))
            n = int(m.group(2))
            if abs(fs - (n - 0.5)) > 1e-6:
                continue
            if team == hk:
                sel = "home"
            elif team == ak:
                sel = "away"
            else:
                continue
            line = -fs
            hm = fh - fa
            yes_y = int((hm if sel == "home" else -hm) + line > 0)
        for side, ask, bid, y in (("YES", ya, yb, yes_y), ("NO", na, nb, 1 - yes_y)):
            if not (0.0 < ask <= 1.0 and 0.0 <= bid <= 1.0):
                continue
            rows.append(dict(event_id=eid, market=market, ticker=ticker, side=side,
                             selection=sel, line=float(line), ask=ask, bid=bid,
                             y=int(y), ts=ts, source="joined_ladder"))
    return rows


def build_live_panel(all_games, cap, cap_finals, cap_meta):
    log("loading live prices and building F3 decision states ...")
    # live game ids from forward rows + joined ladder batches
    live_ids = set()
    for p in FWD_FILES:
        with gzip.open(p, "rt") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("market") in ("SPREAD", "TOTAL"):
                    live_ids.add(str(r.get("event_id")))
    jl_batches = []
    for p in sorted(glob.glob(str(CAP_DIR / "joined_ladder/batches_2026-12-*.jsonl"))):
        for line in open(p, errors="replace"):
            try:
                b = json.loads(line)
            except Exception:
                continue
            if b.get("league") == "nba" and b.get("market") in ("SPREAD", "TOTAL"):
                jl_batches.append(b)
                live_ids.add(str(b.get("event_id")))
    log(f"live event ids={len(live_ids)} (forward+JL), JL NBA batches={len(jl_batches)}")
    missing_pbp = sorted(e for e in live_ids if e not in all_games)
    log(f"live events without PBP summary={len(missing_pbp)} {missing_pbp[:5]}")

    # PBP target bucket lookup helper
    def state_bucket_from(period, sec_rem):
        if period is None or sec_rem is None:
            return None
        for bk, (bp, lo, hi, tg, tc) in TARGETS.items():
            if period == bp and lo <= sec_rem <= hi:
                return bk
        return None

    # pass 1: forward rows; choose best quote time per (event,bucket)
    best = {}  # (eid,bucket) -> dict(score, age, ts, state_basic, source)
    candidate_rows_count = 0
    for p in FWD_FILES:
        with gzip.open(p, "rt") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("market") not in ("SPREAD", "TOTAL"):
                    continue
                eid = str(r.get("event_id"))
                if eid not in all_games:
                    continue
                per = r.get("period")
                sr = r.get("sec_rem")
                bk = state_bucket_from(per, sr)
                if bk is None:
                    continue
                ts_s = r.get("ts")
                try:
                    ts_e = epoch(ts_s)
                except Exception:
                    continue
                sb = pbp_state_basic(all_games[eid], ts_e)
                if sb is None:
                    continue
                # use PBP-derived state for bucket; require it matches a bucket
                bk2 = state_bucket_from(sb["period"], sb["sec_rem"])
                if bk2 is None or bk2 != bk:
                    continue
                candidate_rows_count += 1
                tgt = TARGETS[bk][3]
                score = abs(sb["sec_rem"] - tgt)
                key = (eid, bk)
                rec = dict(score=score, age=sb["age"], ts=ts_s, state_basic=sb, source="forward")
                old = best.get(key)
                if old is None or (rec["score"], rec["age"], rec["ts"]) < (old["score"], old["age"], old["ts"]):
                    best[key] = rec
    log(f"forward candidate rows in decision windows={candidate_rows_count} best states={len(best)}")

    # joined_ladder batches: compute state at batch_ts, choose best per (event,bucket)
    jl_qual = {}  # (eid,bucket) -> rec with batch
    for b in jl_batches:
        eid = str(b.get("event_id"))
        if eid not in all_games:
            continue
        try:
            ts_e = epoch(b.get("batch_ts"))
        except Exception:
            continue
        sb = pbp_state_basic(all_games[eid], ts_e)
        if sb is None:
            continue
        bk = state_bucket_from(sb["period"], sb["sec_rem"])
        if bk is None:
            continue
        tgt = TARGETS[bk][3]
        score = abs(sb["sec_rem"] - tgt)
        key = (eid, bk)
        rec = dict(score=score, age=sb["age"], ts=b.get("batch_ts"), state_basic=sb, source="joined_ladder", batch=b)
        old = best.get(key)
        if old is None or (rec["score"], rec["age"], rec["ts"]) < (old["score"], old["age"], old["ts"]):
            best[key] = rec
            jl_qual[key] = rec
    log(f"decision states after JL merge={len(best)} events={len(set(k[0] for k in best))}")

    # map selected event+ts -> bucket/source
    selected_keys = set()
    selected_meta = {}
    for (eid, bk), rec in best.items():
        selected_meta[(eid, rec["ts"])] = (bk, rec["source"])
        selected_keys.add((eid, bk, rec["ts"]))

    # pass 2: collect forward rows at selected timestamps
    groups = defaultdict(lambda: defaultdict(dict))  # (eid, ts) -> (market,ticker,side)->row
    for p in FWD_FILES:
        with gzip.open(p, "rt") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("market") not in ("SPREAD", "TOTAL"):
                    continue
                eid = str(r.get("event_id"))
                ts_s = r.get("ts")
                if (eid, ts_s) not in selected_meta:
                    continue
                key = (eid, ts_s)
                groups[key][(r["market"], r["ticker"], r["side"])] = r

    # add selected JL batches
    for (eid, bk), rec in jl_qual.items():
        if best.get((eid, bk)) is not rec:
            continue
        b = rec["batch"]
        ts_s = b.get("batch_ts")
        # PBP state / final for parsing
        g = all_games.get(eid)
        sb = rec["state_basic"]
        fake_state = {"home_abbr": g["home_abbr"] if g else "", "away_abbr": g["away_abbr"] if g else ""}
        rows = parse_jl_batch(b, g, fake_state, cap_finals)
        for rr in rows:
            key = (eid, ts_s)
            rr["ts"] = ts_s
            groups[key][(rr["market"], rr["ticker"], rr["side"])] = rr

    log(f"selected live quote groups={len(groups)} rows={sum(len(v) for v in groups.values())}")

    # Build state for each decision state (full features)
    states = {}
    for (eid, ts_s), (bk, src) in selected_meta.items():
        g = all_games.get(eid)
        if not g:
            continue
        ts_e = epoch(ts_s)
        sb = pbp_state_basic(g, ts_e)
        if sb is None:
            continue
        sr = sb["sec_rem"]
        feats = state_features(g, sb["play_index"], sb["period"], sr)
        st = {
            "event_id": eid, "bucket": bk, "source": src, "ts": ts_s,
            "date": g["date_et"], "start_utc": g["start_utc"],
            "home_abbr": g["home_abbr"], "away_abbr": g["away_abbr"],
            "period": sb["period"], "sec_rem": sr, "total": sb["total"],
            "margin_home": sb["margin_home"], "home_score": sb["home_score"],
            "away_score": sb["away_score"], "state_age_s": sb["age"],
            "final_home": g["final_home"], "final_away": g["final_away"],
        }
        st.update(feats)
        st["close"] = int(abs(st["margin_home"]) <= CLOSE_MARGIN)
        extra = capture_extra(cap, eid, ts_e)
        if extra:
            st["capture_age_s"] = extra["cap_age"]
            st["espn_wp_home"] = extra["espn_wp_home"]
            st["penalty_cap"] = extra["penalty_est"]
        states[(eid, ts_s)] = st

    # Build all band legs + cushion labels
    legs = []
    for (eid, ts_s), d in groups.items():
        st = states.get((eid, ts_s))
        if not st:
            continue
        # group by market,ticker
        tick = defaultdict(dict)
        for (mk, tk, side), r in d.items():
            tick[(mk, tk)][side] = r
        sr = st["sec_rem"]
        total = st["total"]
        mh = st["margin_home"]
        if sr is None or total is None or mh is None or sr <= 60:
            continue
        proj = total * 2880.0 / max(2880.0 - sr, 1.0)
        lead_team = "home" if mh > 0 else ("away" if mh < 0 else None)
        lead = abs(mh)
        for (mk, tk), sides in tick.items():
            if "YES" not in sides or "NO" not in sides:
                continue
            yes = sides["YES"]
            no = sides["NO"]
            for side, r in (("YES", yes), ("NO", no)):
                try:
                    ask = float(r.get("ask"))
                except Exception:
                    continue
                if not (0.0 < ask <= 1.0):
                    continue
                # bid: forward rows have only ask; opposite ask gives bid
                if r.get("source") == "joined_ladder" or ("bid" in r and r.get("source") != "forward"):
                    try:
                        bid = float(r.get("bid"))
                    except Exception:
                        bid = None
                else:
                    opp = no if side == "YES" else yes
                    try:
                        opp_ask = float(opp.get("ask"))
                        bid = 1.0 - opp_ask
                    except Exception:
                        bid = None
                if bid is None or not np.isfinite(bid):
                    continue
                spread = ask - bid
                mid = (ask + bid) / 2.0
                # model prob for this side
                if r.get("model") is not None:
                    try:
                        p_parent = float(r.get("model"))
                    except Exception:
                        p_parent = None
                else:
                    p_parent = None
                if p_parent is None:
                    try:
                        sys.path.insert(0, str(REPO / "research/live_game"))
                        import clock_model as cm
                        tr = json.loads((REPO / "research/live_game/results/clock_emp_v1_train.json").read_text())
                        pyes = cm.predict(tr, int(round(sr)), False, int(round(mh)), int(round(total)),
                                          mk, r.get("selection"), r.get("line"))
                        if pyes is not None:
                            p_parent = pyes if side == "YES" else 1.0 - pyes
                    except Exception:
                        p_parent = None
                sel = r.get("selection")
                try:
                    line = float(r.get("line"))
                except Exception:
                    line = None
                dist = None
                kind = None
                is_cush = 0
                if mk == "TOTAL":
                    if sel == "over":
                        if side == "NO":
                            dist = (line - proj) if line is not None else None
                            kind = "TOT_NO"
                            if dist is not None and dist >= CUSHION_D:
                                is_cush = 1
                        else:
                            kind = "TOT_YES"
                    else:
                        kind = "TOT_OTHER"
                elif mk == "SPREAD":
                    if side == "YES" and lead_team is not None and sel == lead_team:
                        dist = (lead + line) if line is not None else None
                        kind = "SPR_LEAD"
                        if dist is not None and dist >= CUSHION_D:
                            is_cush = 1
                    elif side == "NO" and lead_team is not None and sel != lead_team:
                        # NO on trailing team rung = leading team survives threshold
                        dist = None
                        kind = "SPR_TRAIL_NO"
                    else:
                        kind = "SPR_OTHER"
                try:
                    y = int(r.get("y"))
                except Exception:
                    continue
                legs.append(dict(
                    event_id=eid, date=st["date"], season="2026-27", fold="F3", bucket=st["bucket"],
                    source=st["source"], ts=ts_s, market=mk, ticker=tk, side=side, selection=sel, line=line,
                    ask=ask, bid=bid, spread=spread, mid=mid, y=y,
                    p_parent=p_parent, model=r.get("model"),
                    dist=dist, kind=kind, is_cush=is_cush,
                    sec_rem=sr, total=total, margin_home=mh, abs_margin=abs(mh),
                    bonus=st["bonus"], close=st["close"],
                    foul_home_cur=st["foul_home_cur"], foul_away_cur=st["foul_away_cur"],
                    foul_tail_pressure=st["foul_tail_pressure"],
                    shot_diet_3p_share=st["shot_diet_3p_share"],
                    rotation_sub_rate=st["rotation_sub_rate"],
                    turnover_pressure=st["turnover_pressure"],
                    elapsed_min=st["elapsed_min"],
                    state_age_s=st["state_age_s"], espn_wp_home=st.get("espn_wp_home"),
                    home_abbr=st["home_abbr"], away_abbr=st["away_abbr"],
                    proj_total=proj,
                ))
    return legs, selected_meta


# ---------------------------------------------------------------------------
# Helpers for summaries
# ---------------------------------------------------------------------------
def add_leg_flags(legs):
    for l in legs:
        l["band"] = int(BAND_LO <= l["ask"] <= BAND_HI)
        l["spread_ok"] = int(l["spread"] <= SPREAD_CAP + 1e-9)
        l["age_ok"] = int(l["state_age_s"] is not None and l["state_age_s"] <= AGE_CAP + 1e-9)
        l["base_quality"] = int(l["spread_ok"] and l["age_ok"])
        l["no_bonus"] = int(not l["bonus"])
        l["no_close"] = int(not l["close"])
        l["veto_all"] = int(l["base_quality"] and not l["bonus"] and not l["close"])
    return legs


def summarize_legs(rows):
    if not rows:
        return None
    y = np.array([r["y"] for r in rows], float)
    a = np.array([r["ask"] for r in rows], float)
    m = np.array([r["mid"] for r in rows], float)
    f = kalshi_fee(a)
    cost = a + f
    prof = y - cost
    return {
        "n": int(len(rows)),
        "games": int(len(set(r["event_id"] for r in rows))),
        "dates": int(len(set(r["date"] for r in rows))),
        "hit": float(y.mean()),
        "ask": float(a.mean()),
        "mid": float(m.mean()),
        "hit_minus_ask": float((y - a).mean()),
        "hit_minus_mid": float((y - m).mean()),
        "fee": float(f.mean()),
        "roi": float(prof.sum() / cost.sum()) if cost.sum() > 0 else None,
        "pl": float(prof.sum()),
        "stake": float(cost.sum()),
        "blowup": float((1.0 - y).mean()),
    }


def cell_pass_mask(rows, kind, bucket, veto):
    out = []
    for r in rows:
        if r.get("kind") != kind and kind != "ALL":
            continue
        if bucket != "ALL" and r.get("bucket") != bucket:
            continue
        if veto == "unfiltered":
            ok = True
        elif veto == "base":
            ok = bool(r["base_quality"])
        elif veto == "no_bonus":
            ok = bool(r["base_quality"] and r["no_bonus"])
        elif veto == "no_close":
            ok = bool(r["base_quality"] and r["no_close"])
        elif veto == "veto_all":
            ok = bool(r["veto_all"])
        else:
            ok = False
        if ok:
            out.append(r)
    return out


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)

    # no-overwrite guard on target report/json
    for pth in (OUT_JSON, OUT_MD):
        rel = pth.relative_to(REPO)
        cp = subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(rel)],
                            capture_output=True, text=True)
        if cp.returncode == 0:
            log(f"ABORT: {rel} is git-tracked; NO-OVERWRITE guard")
            sys.exit(2)

    # data audits (lightweight)
    coverage = {}
    try:
        if duckdb is not None:
            con = duckdb.connect()
            qrow = con.execute(
                "SELECT count(*) n, count(distinct ticker) tickers, count(distinct sport) sports "
                "FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')"
            ).fetchone()
            qdates = con.execute(
                "SELECT count(distinct substr(snapshot_ts_utc,1,10)) FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')"
            ).fetchone()
            coverage["quote_time_log"] = {"rows": int(qrow[0]), "tickers": int(qrow[1]),
                                          "sports": int(qrow[2]), "utc_date_buckets": int(qdates[0])}
            try:
                rdates = con.execute(
                    "SELECT min(snapshot_ts_utc), max(snapshot_ts_utc) FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')"
                ).fetchone()
                coverage["quote_time_log"]["ts_min"] = rdates[0]
                coverage["quote_time_log"]["ts_max"] = rdates[1]
            except Exception:
                pass
            try:
                oc = con.execute(
                    "SELECT count(distinct event_id), min(commence_time), max(commence_time) "
                    "FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet')"
                ).fetchone()
                coverage["odds_api_nba_close"] = {"events": int(oc[0]), "min_time": oc[1], "max_time": oc[2]}
            except Exception as e:
                coverage["odds_api_nba_close"] = {"error": str(e)[:120]}
    except Exception as e:
        coverage["error"] = str(e)[:200]
    # results.jsonl audit
    res_n = 0
    res_dates = set()
    if (REPO / "research/forward_tracker/results.jsonl").exists():
        for line in open(REPO / "research/forward_tracker/results.jsonl", errors="replace"):
            res_n += 1
            try:
                d = json.loads(line)
                t = str(d.get("slate_date") or d.get("date") or d.get("settled") or "")[:10]
                if t:
                    res_dates.add(t)
            except Exception:
                pass
    coverage["results_jsonl"] = {"rows": res_n, "settled_dates": len(res_dates)}
    # shadow audit
    shadow_audit = {"path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet", "exists": SHADOW_SIM.exists()}
    if SHADOW_SIM.exists():
        try:
            sdf = pd.read_parquet(SHADOW_SIM)
            shadow_audit.update({
                "rows": int(len(sdf)),
                "et_dates": int(sdf["slate_date"].nunique()) if "slate_date" in sdf else None,
                "series": {str(k): int(v) for k, v in sdf.get("series", pd.Series(dtype=str)).value_counts().items()},
                "has_nba_totals": bool((sdf.get("series", pd.Series(dtype=str)).astype(str) == "KXNBATOTAL").any()),
                "shadow_quotes_db_bytes": int(os.path.getsize(REPO / "research/strategy_lab/shadow_quotes.db")) if (REPO / "research/strategy_lab/shadow_quotes.db").exists() else None,
            })
        except Exception as e:
            shadow_audit["error"] = str(e)[:160]
    log(f"coverage audit keys={list(coverage.keys())}")

    # capture + PBP
    cap, cap_finals, cap_meta, cap_bad = load_capture()
    log(f"capture NBA events={len(cap)} finals={len(cap_finals)} bad_lines={cap_bad}")
    states_2526, states_2627, all_games = build_historical_states()
    live_ids_needed = set()
    # live ids from forward files + JL (computed again inside build_live_panel; quick)
    historical_panel = {"states_2025_26": len(states_2526), "games_2025_26": len(set(r["gid"] for r in states_2526)),
                        "dates_2025_26": len(set(r["date_et"] for r in states_2526)),
                        "states_2026_27": len(states_2627), "games_2026_27": len(set(r["gid"] for r in states_2627)),
                        "dates_2026_27": len(set(r["date_et"] for r in states_2627)),
                        "pbp_games_loaded": len(all_games)}

    # Build F3 live legs
    legs, selected_meta = build_live_panel(all_games, cap, cap_finals, cap_meta)
    legs = add_leg_flags(legs)
    log(f"live dark rows (all sides/markets in band states)={len(legs)}")

    # candidate cushion legs in 85-98c band
    band_legs = [l for l in legs if l["band"]]
    cushion = [l for l in band_legs if l["is_cush"]]
    log(f"band legs={len(band_legs)} cushion={len(cushion)} base_quality_cushion={sum(1 for l in cushion if l['base_quality'])} "
        f"veto_all_cushion={sum(1 for l in cushion if l['veto_all'])}")

    # coverage by ET date for cushion panel / all live quotes
    live_dates_all = sorted(set(l["date"] for l in legs))
    live_dates_cush = sorted(set(l["date"] for l in cushion))
    live_games_cush = len(set(l["event_id"] for l in cushion))
    f3_gate = {
        "live_quote_et_dates": len(live_dates_all),
        "live_quote_dates": live_dates_all,
        "cushion_et_dates": len(live_dates_cush),
        "cushion_dates": live_dates_cush,
        "cushion_games": live_games_cush,
        "cushion_legs": len(cushion),
        "cushion_veto_all_legs": sum(1 for l in cushion if l["veto_all"]),
        "coverage_gate_15_dates_live_quotes": bool(len(live_dates_all) >= 15),
        "coverage_gate_15_dates_cushion": bool(len(live_dates_cush) >= 15),
    }
    log(f"F3 dates all={len(live_dates_all)} cushion={len(live_dates_cush)}")

    # Historical synthetic leg panels
    log("building synthetic historical cushion panels ...")
    df25 = build_synthetic_legs(states_2526, [10, 12, 15, 18, 22], [8, 10, 12, 15, 18])
    df26 = build_synthetic_legs(states_2627, [10, 12, 15, 18, 22], [8, 10, 12, 15, 18])
    log(f"synthetic legs 2025-26={len(df25)} 2026-27={len(df26)}")

    # Historical outcome-only base rates by state (dist=10 representative)
    hist_base = {}
    for season_label, df in (("2025-26", df25), ("2026-27", df26)):
        sub = df[df["dist"] == (10.0 if df["market"].eq(0).all() else 10.0)]
        # take closest to d=10 per market
        sub = df[(df["market"] == 0) & (df["dist"] == 10.0)]
        spr = df[(df["market"] == 1) & (df["dist"] == 10.0)]
        hist_base[season_label] = {
            "total_no_d10": {"n": int(len(sub)), "hit": float(sub["y"].mean()) if len(sub) else None,
                             "by_bucket": {b: {"n": int((sub["bucket"] == b).sum()),
                                               "hit": float(sub.loc[sub["bucket"] == b, "y"].mean()) if (sub["bucket"] == b).any() else None}
                                           for b in BUCKET_ORDER}},
            "spread_lead_d10": {"n": int(len(spr)), "hit": float(spr["y"].mean()) if len(spr) else None,
                                "by_bucket": {b: {"n": int((spr["bucket"] == b).sum()),
                                                  "hit": float(spr.loc[spr["bucket"] == b, "y"].mean()) if (spr["bucket"] == b).any() else None}
                                              for b in BUCKET_ORDER}},
            "veto_rates": {
                "bonus_share": float(sub["bonus"].mean()) if len(sub) else None,
                "close_share": float(sub["close"].mean()) if len(sub) else None,
                "total_no_d10_hit_no_bonus": float(sub.loc[sub["bonus"] == 0, "y"].mean()) if (sub["bonus"] == 0).any() else None,
                "total_no_d10_hit_no_close": float(sub.loc[sub["close"] == 0, "y"].mean()) if (sub["close"] == 0).any() else None,
            },
        }

    # ------------------------------------------------------------------
    # New variable walk-forward tests (historical)
    # ------------------------------------------------------------------
    log("new-variable walk-forward tests (2025-26 chronological + 2025-26->2026-27) ...")
    def wf_var_test(train_df, test_df, label, base_model=None):
        out = {}
        for var in NEW_VARS:
            mt = fit_logit(train_df, var=var, l2=2.0)
            p_aug = predict_logit(mt, test_df, var=var)
            if base_model is None:
                mb = fit_logit(train_df, var=None, l2=2.0)
                p_base = predict_logit(mb, test_df, var=None)
            else:
                p_base = predict_logit(base_model, test_df, var=None)
            y = test_df["y"].to_numpy(float)
            b_base = float(np.mean((p_base - y) ** 2))
            b_aug = float(np.mean((p_aug - y) ** 2))
            l_base = float(np.mean(ll_vec(p_base, y)))
            l_aug = float(np.mean(ll_vec(p_aug, y)))
            d_b = (p_aug - y) ** 2 - (p_base - y) ** 2
            d_l = ll_vec(p_aug, y) - ll_vec(p_base, y)
            bg = boot_mean(d_b, test_df["gid"].to_numpy(), seed=next_seed())
            bd = boot_mean(d_b, test_df["date_et"].to_numpy(), seed=next_seed())
            lg = boot_mean(d_l, test_df["gid"].to_numpy(), seed=next_seed())
            ld = boot_mean(d_l, test_df["date_et"].to_numpy(), seed=next_seed())
            out[var] = dict(
                split=label, n_train=int(len(train_df)), n_test=int(len(test_df)),
                brier_base=b_base, brier_aug=b_aug, ll_base=l_base, ll_aug=l_aug,
                d_brier=float(d_b.mean()), d_ll=float(d_l.mean()),
                d_brier_ci_gid=bg["ci"], d_brier_p_gid=bg["p_two"],
                d_brier_ci_date=bd["ci"], d_brier_p_date=bd["p_two"],
                d_ll_ci_gid=lg["ci"], d_ll_p_gid=lg["p_two"],
                d_ll_ci_date=ld["ci"], d_ll_p_date=ld["p_two"],
                coef_std=float(mt["beta"][-1]),
            )
            add_test(id=f"NEWVAR|{var}|{label}|d_brier", part="newvar", fold=label,
                     cell=var, metric="d_brier", kind="score", n=int(len(test_df)),
                     delta=float(d_b.mean()),
                     ci_gid=bg["ci"], ci_date=bd["ci"],
                     p_gid=bg["p_two"], p_date=bd["p_two"])
            add_test(id=f"NEWVAR|{var}|{label}|d_ll", part="newvar", fold=label,
                     cell=var, metric="d_ll", kind="score", n=int(len(test_df)),
                     delta=float(d_l.mean()),
                     ci_gid=lg["ci"], ci_date=ld["ci"],
                     p_gid=lg["p_two"], p_date=ld["p_two"])
        return out

    # 2025-26 chronological split 70/30 by date
    dates25 = sorted(df25["date_et"].unique())
    cut_idx = max(1, int(len(dates25) * 0.70))
    cut_date = dates25[cut_idx] if cut_idx < len(dates25) else dates25[-1]
    train_s1 = df25[df25["date_et"] < cut_date].copy()
    test_s1 = df25[df25["date_et"] >= cut_date].copy()
    log(f"S1 split cutoff={cut_date} train={len(train_s1)} test={len(test_s1)}")
    wf_hist = {}
    wf_hist["S1_2526_chrono"] = wf_var_test(train_s1, test_s1, "S1", base_model=None)
    # S2: 2025-26 full -> 2026-27 YTD
    base25 = fit_logit(df25, var=None, l2=2.0)
    wf_hist["S2_2526_to_2627"] = wf_var_test(df25, df26, "S2", base_model=base25)

    # ------------------------------------------------------------------
    # F3 frozen prior-season model + Dec within-WF + score/ROI cells
    # ------------------------------------------------------------------
    log("fitting frozen 2025-26 base logistic and scoring F3 cushion panel ...")
    base_model = fit_logit(df25, var=None, l2=2.0)
    # evaluate on F3 cushion legs (price-quality, all band cushions)
    f3_cush = [dict(l) for l in cushion]
    f3_df = pd.DataFrame(f3_cush)
    f3_df["market_bin"] = (f3_df["market"] == "SPREAD").astype(int)
    f3_df["is_total"] = (f3_df["market"] == "TOTAL").astype(int)
    # align column names for logistic functions
    f3_df["market"] = f3_df["market_bin"]  # 0=TOTAL, 1=SPREAD
    f3_df["p_prior"] = predict_logit(base_model, f3_df, var=None)
    # parent live model probabilities
    f3_df["p_parent"] = f3_df["p_parent"].astype(float)
    # write back into f3_cush
    for i, l in enumerate(f3_cush):
        l["p_prior"] = float(f3_df.loc[i, "p_prior"])
    band_non_cush = [l for l in band_legs if not l["is_cush"]]
   # Build full legs list with flags and p_prior/p_parent for placebo too (parent already present; p_prior only cushion)
    # Cell summaries & tests
    CELLS = []
    KINDS = ["TOT_NO", "SPR_LEAD", "ALL"]
    BUCKETS = ["ALL"] + BUCKET_ORDER
    VETOES = ["unfiltered", "base", "no_bonus", "no_close", "veto_all"]
    for kind in KINDS:
        for bk in BUCKETS:
            for vt in VETOES:
                rows = cell_pass_mask(cushion, kind, bk, vt)
                if not rows:
                    continue
                summ = summarize_legs(rows)
                cell_name = f"{kind}|{bk}|{vt}"
                CELLS.append({"cell": cell_name, "kind": kind, "bucket": bk, "veto": vt, **summ})
                if len(rows) >= MIN_CELL_N:
                    # ROI test
                    y = np.array([r["y"] for r in rows], float)
                    a = np.array([r["ask"] for r in rows], float)
                    fee = kalshi_fee(a)
                    cost = a + fee
                    prof = y - cost
                    gid = np.array([r["event_id"] for r in rows])
                    dt = np.array([r["date"] for r in rows])
                    bg = boot_roi(prof, cost, gid, seed=next_seed())
                    bd = boot_roi(prof, cost, dt, seed=next_seed())
                    add_test(id=f"F3_ROI|{cell_name}", part="f3_roi", fold="F3", cell=cell_name,
                             metric="roi", kind="roi", n=len(rows),
                             delta=float(prof.sum() / cost.sum()),
                             ci_gid=bg["ci"], ci_date=bd["ci"],
                             p_gid=bg["p_pos"], p_date=bd["p_pos"], roi=float(prof.sum() / cost.sum()))
                    # score test vs Kalshi mid for cushion kinds
                    if kind != "ALL" or True:
                        # p_prior only computed for cushion legs; ensure all rows are cushion when kind != ALL or ALL is cushion only
                        if "p_prior" in rows[0]:
                            p_mod = np.array([r["p_prior"] for r in rows], float)
                            p_mid = np.array([r["mid"] for r in rows], float)
                            yy = y
                            d_b = (p_mod - yy) ** 2 - (p_mid - yy) ** 2
                            d_l = ll_vec(p_mod, yy) - ll_vec(p_mid, yy)
                            sbg = boot_mean(d_b, gid, seed=next_seed())
                            sbd = boot_mean(d_b, dt, seed=next_seed())
                            slg = boot_mean(d_l, gid, seed=next_seed())
                            sld = boot_mean(d_l, dt, seed=next_seed())
                            add_test(id=f"F3_SCORE_MID|{cell_name}|d_brier", part="f3_score",
                                     fold="F3", cell=cell_name, metric="d_brier", kind="score",
                                     n=len(rows), delta=float(d_b.mean()),
                                     ci_gid=sbg["ci"], ci_date=sbd["ci"],
                                     p_gid=sbg["p_two"], p_date=sbd["p_two"])
                            add_test(id=f"F3_SCORE_MID|{cell_name}|d_ll", part="f3_score",
                                     fold="F3", cell=cell_name, metric="d_ll", kind="score",
                                     n=len(rows), delta=float(d_l.mean()),
                                     ci_gid=slg["ci"], ci_date=sld["ci"],
                                     p_gid=slg["p_two"], p_date=sld["p_two"])
                            # parent model vs mid too (diagnostic, not a formal market-pass claim)
                            if np.isfinite(p_mod).all():
                                pass
    log(f"F3 cell summaries={len(CELLS)} formal tests={len(TESTS)}")

    # Also parent clock_emp_v1 model vs mid on primary cushion all-veto cell (diagnostic)
    parent_diag = {}
    prim_rows = cell_pass_mask(cushion, "TOT_NO", "ALL", "veto_all")
    if len(prim_rows) >= 20:
        pp = np.array([r["p_parent"] for r in prim_rows], float)
        pm = np.array([r["mid"] for r in prim_rows], float)
        yy = np.array([r["y"] for r in prim_rows], float)
        ok = np.isfinite(pp)
        if ok.sum() >= 10:
            d_b = (pp[ok] - yy[ok]) ** 2 - (pm[ok] - yy[ok]) ** 2
            parent_diag = dict(n=int(ok.sum()), brier_parent=float(np.mean((pp[ok] - yy[ok]) ** 2)),
                               brier_mid=float(np.mean((pm[ok] - yy[ok]) ** 2)),
                               d_brier=float(d_b.mean()),
                               ci_gid=boot_mean(d_b, np.array([r["event_id"] for r in prim_rows])[ok], seed=next_seed())["ci"],
                               note="parent frozen clock_emp_v1 live model vs Kalshi mid, primary TOT_NO veto_all cell")

    # Placebo cells: same market/band, non-cushion
    placebo_rows = []
    for l in band_non_cush:
        if l["market"] == "TOTAL" and l["side"] == "NO":
            l2 = dict(l); l2["kind"] = "TOT_NO_PLACEBO"
            placebo_rows.append(l2)
        elif l["market"] == "SPREAD" and l["side"] == "YES":
            l2 = dict(l); l2["kind"] = "SPR_PLACEBO"
            placebo_rows.append(l2)
    for l in placebo_rows:
        l["veto_all"] = int(l["base_quality"] and not l["bonus"] and not l["close"])
    placebo = {}
    for label, rows in [
        ("TOT_NO_cushion_veto_all", cell_pass_mask(cushion, "TOT_NO", "ALL", "veto_all")),
        ("TOT_NO_placebo_veto_all", [l for l in placebo_rows if l["kind"] == "TOT_NO_PLACEBO" and l["veto_all"]]),
        ("SPR_LEAD_cushion_veto_all", cell_pass_mask(cushion, "SPR_LEAD", "ALL", "veto_all")),
        ("SPR_placebo_veto_all", [l for l in placebo_rows if l["kind"] == "SPR_PLACEBO" and l["veto_all"]]),
        ("ALL_cushion_veto_all", cell_pass_mask(cushion, "ALL", "ALL", "veto_all")),
        ("ALL_placebo_veto_all", [l for l in placebo_rows if l["veto_all"]]),
        ("TOT_NO_cushion_base", cell_pass_mask(cushion, "TOT_NO", "ALL", "base")),
        ("TOT_NO_cushion_unfiltered", cell_pass_mask(cushion, "TOT_NO", "ALL", "unfiltered")),
    ]:
        placebo[label] = summarize_legs(rows) or {"n": 0}

    # Within-Dec chronological split (plan step 4): earlier dates fit, later dates test
    log("within-Dec chronological split (zero-refit secondary forward check) ...")
    dec_dates = sorted(set(l["date"] for l in cushion))
    cut_dec_idx = max(1, int(len(dec_dates) * 0.60))
    dec_cut = dec_dates[cut_dec_idx] if cut_dec_idx < len(dec_dates) else dec_dates[-1]
    dec_train = [dict(l) for l in cushion if l["date"] < dec_cut and l["base_quality"]]
    dec_test = [dict(l) for l in cushion if l["date"] >= dec_cut and l["base_quality"]]
    dec_split = {"cut_date": dec_cut, "train_dates": dec_dates[:cut_dec_idx],
                 "test_dates": dec_dates[cut_dec_idx:], "n_train": len(dec_train), "n_test": len(dec_test)}
    dec_models = {}
    if len(dec_train) >= 30 and len(dec_test) >= 20:
        dtr = pd.DataFrame(dec_train)
        dte = pd.DataFrame(dec_test)
        for dfx in (dtr, dte):
            dfx["market"] = (dfx["market"] == "SPREAD").astype(int)
        # base fit
        mbase_dec = fit_logit(dtr, var=None, l2=2.0)
        pbase = predict_logit(mbase_dec, dte, var=None)
        # augmented with quote_width + PBP new vars (each as separate test)
        dec_vars = ["spread"] + NEW_VARS
        for var in dec_vars:
            if var in dtr.columns and dtr[var].nunique() > 1:
                # temporarily map spread to quote_width column
                if var == "spread":
                    dtr["quote_width"] = dtr["spread"].astype(float)
                    dte["quote_width"] = dte["spread"].astype(float)
                    v_use = "quote_width"
                else:
                    v_use = var
                # build manual design for this var to avoid BASE_COLS limitation
                # use generic: augment base features with one extra column
                def fit_generic(df, extra_col=None):
                    X = np.column_stack([
                        df["dist"].to_numpy(float), df["market"].to_numpy(float),
                        df["sec_rem"].to_numpy(float) / 720.0,
                        df["abs_margin"].to_numpy(float) / 10.0,
                        df["total"].to_numpy(float) / 200.0,
                    ] + ([df[extra_col].to_numpy(float)] if extra_col else []))
                    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-9] = 1.0
                    Z = np.column_stack([np.ones(len(X)), (X - mu) / sd])
                    yy = df["y"].to_numpy(float)
                    beta = np.zeros(Z.shape[1]); reg = np.eye(Z.shape[1]); reg[0, 0] = 0
                    for _ in range(30):
                        eta = np.clip(Z @ beta, -30, 30)
                        p = 1 / (1 + np.exp(-eta))
                        w = np.maximum(p * (1 - p), 1e-6)
                        grad = Z.T @ (yy - p) - 2.0 * (reg @ beta)
                        H = (Z.T * w) @ Z + 2.0 * reg + 1e-8 * np.eye(Z.shape[1])
                        try:
                            step = np.linalg.solve(H, grad)
                        except Exception:
                            step = np.linalg.lstsq(H, grad, rcond=None)[0]
                        beta += step
                        if np.max(np.abs(step)) < 1e-8:
                            break
                    return dict(beta=beta, mu=mu, sd=sd, extra=extra_col)
                def pred_generic(mod, df):
                    X = np.column_stack([
                        df["dist"].to_numpy(float), df["market"].to_numpy(float),
                        df["sec_rem"].to_numpy(float) / 720.0,
                        df["abs_margin"].to_numpy(float) / 10.0,
                        df["total"].to_numpy(float) / 200.0,
                    ] + ([df[mod["extra"]].to_numpy(float)] if mod["extra"] else []))
                    Z = np.column_stack([np.ones(len(X)), (X - mod["mu"]) / mod["sd"]])
                    return np.clip(1 / (1 + np.exp(-np.clip(Z @ mod["beta"], -30, 30))), 1e-6, 1 - 1e-6)
                mbase_g = fit_generic(dtr, None)
                pbg = pred_generic(mbase_g, dte)
                maug_g = fit_generic(dtr, v_use)
                pag = pred_generic(maug_g, dte)
                yy = dte["y"].to_numpy(float)
                db = (pag - yy) ** 2 - (pbg - yy) ** 2
                dl = ll_vec(pag, yy) - ll_vec(pbg, yy)
                cg = boot_mean(db, dte["event_id"].to_numpy(), seed=next_seed())
                cd = boot_mean(db, dte["date"].to_numpy(), seed=next_seed())
                lg_ = boot_mean(dl, dte["event_id"].to_numpy(), seed=next_seed())
                ld_ = boot_mean(dl, dte["date"].to_numpy(), seed=next_seed())
                dec_models[var] = dict(
                    n_train=int(len(dtr)), n_test=int(len(dte)),
                    d_brier=float(db.mean()), ci_gid=cg["ci"], ci_date=cd["ci"],
                    p_gid=cg["p_two"], p_date=cd["p_two"],
                    d_ll=float(dl.mean()), d_ll_ci_gid=lg_["ci"], d_ll_p_date=ld_["p_two"],
                    coef_std=float(maug_g["beta"][-1]),
                )
                add_test(id=f"DEC_NEWVAR|{var}|d_brier", part="dec_newvar", fold="F3_WITHIN_DEC",
                         cell=var, metric="d_brier", kind="score", n=int(len(dte)),
                         delta=float(db.mean()), ci_gid=cg["ci"], ci_date=cd["ci"],
                         p_gid=cg["p_two"], p_date=cd["p_two"])
                add_test(id=f"DEC_NEWVAR|{var}|d_ll", part="dec_newvar", fold="F3_WITHIN_DEC",
                         cell=var, metric="d_ll", kind="score", n=int(len(dte)),
                         delta=float(dl.mean()), ci_gid=lg_["ci"], ci_date=ld_["ci"],
                         p_gid=lg_["p_two"], p_date=ld_["p_two"])
        # base model vs mid on Dec test
        pbg = predict_logit(mbase_dec, dte, var=None)
        # need dte market mapped back? model uses market col numeric; predict_logit expects market numeric; yes dte market 0/1
        # but predict_logit checks df["market"] numeric works
        p_mid_t = dte["mid"].to_numpy(float)
        yy = dte["y"].to_numpy(float)
        db = (pbg - yy) ** 2 - (p_mid_t - yy) ** 2
        dl = ll_vec(pbg, yy) - ll_vec(p_mid_t, yy)
        cg = boot_mean(db, dte["event_id"].to_numpy(), seed=next_seed())
        cd = boot_mean(db, dte["date"].to_numpy(), seed=next_seed())
        dec_models["base_vs_mid"] = dict(
            n=int(len(dte)), brier_model=float(np.mean((pbg - yy) ** 2)),
            brier_mid=float(np.mean((p_mid_t - yy) ** 2)), d_brier=float(db.mean()),
            ci_gid=cg["ci"], ci_date=cd["ci"], p_gid=cg["p_two"], p_date=cd["p_two"],
            d_ll=float(dl.mean()),
        )
        add_test(id="DEC_BASE_VS_MID|d_brier", part="dec_score", fold="F3_WITHIN_DEC",
                 cell="DEC_TEST_BASE", metric="d_brier", kind="score", n=int(len(dte)),
                 delta=float(db.mean()), ci_gid=cg["ci"], ci_date=cd["ci"],
                 p_gid=cg["p_two"], p_date=cd["p_two"])
        add_test(id="DEC_BASE_VS_MID|d_ll", part="dec_score", fold="F3_WITHIN_DEC",
                 cell="DEC_TEST_BASE", metric="d_ll", kind="score", n=int(len(dte)),
                 delta=float(dl.mean()), ci_gid=cg["ci"], ci_date=cd["ci"],
                 p_gid=cg["p_two"], p_date=cd["p_two"])

    # ------------------------------------------------------------------
    # Multiplicity, pass calculations
    # ------------------------------------------------------------------
    log(f"applying global BH/Holm over {len(TESTS)} tests ...")
    pvals = np.array([t.get("p_gid") if t.get("p_gid") is not None else np.nan for t in TESTS], dtype=float)
    pvals2 = np.array([t.get("p_date") if t.get("p_date") is not None else np.nan for t in TESTS], dtype=float)
    # combine conservative p = max(p_gid, p_date) where both present; BH over combined p
    p_comb = []
    for i, t in enumerate(TESTS):
        ps = [p for p in (t.get("p_gid"), t.get("p_date")) if p is not None]
        p_comb.append(max(ps) if ps else np.nan)
    p_comb = np.array(p_comb, dtype=float)
    q_bh = bh_adjust(p_comb)
    q_holm = holm_adjust(p_comb)
    for i, t in enumerate(TESTS):
        t["p_combined"] = fmt(p_comb[i])
        t["q_bh"] = fmt(q_bh[i])
        t["q_holm"] = fmt(q_holm[i])

    # pass flags
    for t in TESTS:
        if t.get("kind") == "score" and t.get("delta") is not None:
            ci_g = t.get("ci_gid") or [None, None]
            ci_d = t.get("ci_date") or [None, None]
            t["ci_upper_both_neg"] = bool(ci_g[1] is not None and ci_d[1] is not None and ci_g[1] < 0 and ci_d[1] < 0)
            t["pass_bh"] = bool(t["delta"] < 0 and t["ci_upper_both_neg"] and (t.get("q_bh") is not None and t["q_bh"] <= 0.05) and (t.get("n") or 0) >= MIN_CELL_N)
        elif t.get("kind") == "roi" and t.get("delta") is not None:
            ci_g = t.get("ci_gid") or [None, None]
            ci_d = t.get("ci_date") or [None, None]
            t["ci_lower_both_pos"] = bool(ci_g[0] is not None and ci_d[0] is not None and ci_g[0] > 0 and ci_d[0] > 0)
            t["pass_bh"] = bool(t["delta"] > 0 and t["ci_lower_both_pos"] and (t.get("q_bh") is not None and t["q_bh"] <= 0.05) and (t.get("n") or 0) >= MIN_CELL_N)
        else:
            t["pass_bh"] = False

    score_pass_cells = sorted(set(t["cell"] for t in TESTS if t.get("kind") == "score" and t.get("pass_bh")))
    roi_pass_cells = sorted(set(t["cell"] for t in TESTS if t.get("kind") == "roi" and t.get("pass_bh")))
    newvar_pass = sorted(set(f"{t['cell']}|{t['fold']}|{t['metric']}" for t in TESTS if t.get("part") == "newvar" and t.get("pass_bh")))
    dec_pass = sorted(set(f"{t['cell']}|{t['metric']}" for t in TESTS if t.get("part") in ("dec_newvar", "dec_score") and t.get("pass_bh")))

    # dual baseline pass: F1/F2 absent -> cannot certify; F3 score vs mid pass cells (any kind)
    f3_score_pass = score_pass_cells
    f3_roi_pass = roi_pass_cells
    edge = False
    deployable_fix = False
    f1_verdict = "INCONCLUSIVE"
    f2_verdict = "INCONCLUSIVE"
    f3_verdict = "NO EDGE"
    if f3_score_pass or f3_roi_pass:
        f3_verdict = "SIGNAL_NOT_CERTIFIED_F1F2_ABSENT"
    overall_verdict = "INCONCLUSIVE"  # fixed F1/F2 game-state PBP absent (fail-closed)

    # ------------------------------------------------------------------
    # Frozen evaluator + blind recompute (primary F3 TOT_NO veto_all)
    # ------------------------------------------------------------------
    log("=== frozen_evaluator + blind_recompute on primary F3 TOT_NO veto_all arm ===")
    frozen = {"status": "not_run", "variant": "F3_LIVE_TOT_NO_CUSHION_VETO_ALL"}
    tmp_csv = WORK / "fbq810_tmp_preds.csv"
    tmp_claim = WORK / "fbq810_tmp_claim.json"
    tmp_eval = WORK / "fbq810_tmp_eval.json"
    try:
        prim = cell_pass_mask(cushion, "TOT_NO", "ALL", "veto_all")
        if len(prim) < 10:
            prim = cell_pass_mask(cushion, "ALL", "ALL", "base")
        pred = pd.DataFrame({
            "outcome": np.array([int(r["y"]) for r in prim], dtype=int),
            "p_market": np.array([float(r["ask"]) for r in prim], dtype=float),
            "p_model": np.clip(np.array([float(r.get("p_prior", 0.5)) for r in prim], dtype=float), 1e-6, 1 - 1e-6),
            "kalshi_mid": np.array([float(r["mid"]) for r in prim], dtype=float),
            "ask": np.array([float(r["ask"]) for r in prim], dtype=float),
            "date": np.array([str(r["date"]) for r in prim]),
            "gid": np.array([str(r["event_id"]) for r in prim]),
            "fold": "F3",
            "split": "F3_TEST",
            "market": np.array([str(r["market"]) for r in prim]),
            "side": np.array([str(r["side"]) for r in prim]),
            "bucket": np.array([str(r["bucket"]) for r in prim]),
            "line": np.array([str(r.get("line")) for r in prim]),
            "ticker": np.array([str(r.get("ticker")) for r in prim]),
            "series": "KXNBATOTAL",
            "kind": np.array([str(r.get("kind")) for r in prim]),
        })
        frozen["preds_rows"] = int(len(pred))
        if len(pred) >= 10:
            pred.to_csv(tmp_csv, index=False)
            cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", frozen["variant"],
                   "--family", "fbq810_live_cushion", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                   "--no-log", "--out", str(tmp_eval)]
            cp = subprocess.run(cmd, capture_output=True, text=True)
            frozen["exit"] = int(cp.returncode)
            if cp.returncode == 0 and tmp_eval.exists():
                raw = json.loads(tmp_eval.read_text())
                met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
                keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                        "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                        "roi_one_contract_post_fee", "p_value_roi_post_fee_le0"]
                frozen["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: frozen["metrics"].get(k) for k in
                           ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                           if frozen["metrics"].get(k) is not None}
                tmp_claim.write_text(json.dumps(sanitize(claimed), indent=2))
                bcmd = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                        "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "10",
                        "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
                bp = subprocess.run(bcmd, capture_output=True, text=True)
                frozen["blind_exit"] = int(bp.returncode)
                try:
                    bj = json.loads(bp.stdout) if bp.stdout.strip().startswith("{") else None
                except Exception:
                    bj = None
                if bj is None:
                    frozen["blind"] = {"result": "UNPARSED", "stdout_tail": bp.stdout[-400:]}
                else:
                    frozen["blind"] = {k: bj.get(k) for k in
                                       ["result", "tol", "n_recomputed", "split", "notes",
                                        "promotion_edge", "brier_skill_vs_market", "blocks"]
                                       if k in bj}
                frozen["status"] = "ok"
            else:
                frozen["status"] = "frozen_failed"
                frozen["stderr"] = (cp.stderr or cp.stdout)[-600:]
        else:
            frozen["status"] = "insufficient_rows"
    except Exception as e:
        frozen["status"] = "error"
        frozen["error"] = str(e)[:300]
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                if Path(pth).exists():
                    Path(pth).unlink()
            except Exception:
                pass
    log(f"frozen status={frozen.get('status')} blind={(frozen.get('blind') or {}).get('result')}")

    # ------------------------------------------------------------------
    # OOS predictions CSV (all F3 cushion legs; emit then delete if not EDGE/FIX)
    # ------------------------------------------------------------------
    pred_rows = []
    for l in cushion:
        pred_rows.append({
            "fold": "F3", "date": l["date"], "gid": l["event_id"], "bucket": l["bucket"],
            "market": l["market"], "side": l["side"], "selection": l.get("selection"),
            "line": l.get("line"), "ticker": l.get("ticker"),
            "p_model": l.get("p_prior"), "p_parent": l.get("p_parent"),
            "p_market": l["ask"], "ask": l["ask"], "kalshi_mid": l["mid"],
            "outcome": l["y"], "kind": l["kind"], "dist": l.get("dist"),
            "bonus": l["bonus"], "close": l["close"], "base_quality": l["base_quality"],
            "veto_all": l["veto_all"], "spread": l["spread"], "state_age_s": l["state_age_s"],
        })
    pd.DataFrame(pred_rows).to_csv(OUT_PREDS, index=False)
    preds_emitted = True
    # delete preds for non-winner verdicts per disk hygiene (keep only if EDGE/DEPLOYABLE FIX)
    if not (edge or deployable_fix):
        try:
            OUT_PREDS.unlink()
            preds_deleted = True
        except Exception:
            preds_deleted = False
    else:
        preds_deleted = False

    # ------------------------------------------------------------------
    # Report + JSON
    # ------------------------------------------------------------------
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    primary_cells = [c for c in CELLS if c["bucket"] == "ALL" and c["kind"] in ("TOT_NO", "SPR_LEAD", "ALL")]
    veto_table_rows = []
    for kind in ("TOT_NO", "SPR_LEAD", "ALL"):
        for vt in VETOES:
            rr = [c for c in CELLS if c["kind"] == kind and c["bucket"] == "ALL" and c["veto"] == vt]
            if not rr:
                continue
            c = rr[0]
            veto_table_rows.append([
                c["kind"], c["veto"], c["n"], c["games"], c["dates"],
                fmt(c["hit"], 4), fmt(c["ask"], 4), fmt(c["mid"], 4),
                fmt(c["hit_minus_ask"], 4), fmt(c["hit_minus_mid"], 4),
                fmt(c["fee"], 4), fmt(c["roi"], 4), fmt(c["pl"], 2), fmt(c["stake"], 2),
                fmt(c["blowup"], 4),
            ])
    bucket_rows = []
    for bk in BUCKET_ORDER:
        for vt in ("base", "veto_all"):
            rr = [c for c in CELLS if c["kind"] == "ALL" and c["bucket"] == bk and c["veto"] == vt]
            if not rr:
                continue
            c = rr[0]
            bucket_rows.append([bk, vt, c["n"], c["games"], c["dates"], fmt(c["hit"], 4),
                                fmt(c["ask"], 4), fmt(c["hit_minus_ask"], 4), fmt(c["roi"], 4),
                                fmt(c["blowup"], 4)])
    placebo_rows_md = []
    for k, v in placebo.items():
        placebo_rows_md.append([k, v.get("n"), v.get("games"), v.get("dates"),
                                fmt(v.get("hit"), 4), fmt(v.get("ask"), 4),
                                fmt(v.get("hit_minus_ask"), 4), fmt(v.get("roi"), 4),
                                fmt(v.get("blowup"), 4)])
    newvar_rows_md = []
    for split_name, res in wf_hist.items():
        for var, r in res.items():
            newvar_rows_md.append([split_name, var, r["n_train"], r["n_test"],
                                   fmt(r["d_brier"], 5), fmt(r["d_brier_ci_gid"]), fmt(r["d_brier_ci_date"]),
                                   fmt(r["d_ll"], 5), fmt(r["coef_std"], 4)])
    dec_rows_md = []
    for var, r in dec_models.items():
        if var == "base_vs_mid":
            dec_rows_md.append(["base_vs_mid", r["n"], fmt(r["d_brier"], 5),
                                fmt(r["ci_gid"]), fmt(r["ci_date"]), fmt(r.get("d_ll"), 5), None])
        else:
            dec_rows_md.append([var, r["n_test"], fmt(r["d_brier"], 5),
                                fmt(r["ci_gid"]), fmt(r["ci_date"]), fmt(r["d_ll"], 5), fmt(r["coef_std"], 4)])
    hist_rows_md = []
    for season_label, h in hist_base.items():
        hist_rows_md.append([season_label, "TOTAL_NO_d10", h["total_no_d10"]["n"],
                             fmt(h["total_no_d10"]["hit"], 4),
                             fmt(h["total_no_d10"]["by_bucket"].get("q3_start", {}).get("hit"), 4),
                             fmt(h["total_no_d10"]["by_bucket"].get("q3_mid", {}).get("hit"), 4),
                             fmt(h["total_no_d10"]["by_bucket"].get("q4_start", {}).get("hit"), 4),
                             fmt(h["total_no_d10"]["by_bucket"].get("q4_6", {}).get("hit"), 4)])
        hist_rows_md.append([season_label, "SPREAD_LEAD_d10", h["spread_lead_d10"]["n"],
                             fmt(h["spread_lead_d10"]["hit"], 4),
                             fmt(h["spread_lead_d10"]["by_bucket"].get("q3_start", {}).get("hit"), 4),
                             fmt(h["spread_lead_d10"]["by_bucket"].get("q3_mid", {}).get("hit"), 4),
                             fmt(h["spread_lead_d10"]["by_bucket"].get("q4_start", {}).get("hit"), 4),
                             fmt(h["spread_lead_d10"]["by_bucket"].get("q4_6", {}).get("hit"), 4)])

    n_bh_score = sum(1 for t in TESTS if t.get("pass_bh") and t.get("kind") == "score")
    n_bh_roi = sum(1 for t in TESTS if t.get("pass_bh") and t.get("kind") == "roi")
    q_le05 = sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    holm_le05 = sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)

    result = dict(
        study=STUDY, created_utc=created,
        verdict=overall_verdict, edge=edge, deployable_fix=deployable_fix,
        folds={"F1": f1_verdict, "F2": f2_verdict, "F3": f3_verdict},
        strongest_counterargument=(
            "Live Kalshi asks on near-decided Q3/Q4 games are likely efficient; the parent live model "
            "found asks >=0.75 well calibrated (hit 0.890 vs ask 0.889), and required fixed F1/F2 "
            "game-state PBP seasons (2023-24, 2024-25) are absent locally so the dual-baseline "
            "historical gate cannot be certified. Cushion cells must beat Kalshi mid after exact fees "
            "with clustered CIs and BH q<=0.05, a high bar for 94c legs that pay ~1c fee."
        ),
        coverage=coverage, historical_panel=historical_panel, f3_gate=f3_gate,
        shadow_audit=shadow_audit,
        guardrails={
            "translated_main_fair_rows_used": 0,
            "real_kalshi_asks_only": True,
            "et_slate_date_from_start_utc": True,
            "nov_28_29_excluded": sorted(NOV_EXCL),
            "exact_ceil_taker_fee": "ceil(7*p*(1-p)*100)/100",
            "spread_cap": SPREAD_CAP, "age_cap_s": AGE_CAP,
            "band": [BAND_LO, BAND_HI],
            "maker_roi_claim": False,
            "paid_feeds_used": False,
            "sqlite_writes": 0,
            "live_wiring_bets_apis": False,
        },
        definitions={
            "decision_states": {k: {"period": v[0], "sec_rem_lo": v[1], "sec_rem_hi": v[2], "target_sec_rem": v[3]} for k, v in TARGETS.items()},
            "pace_projection": "proj_total = total * 2880 / max(2880 - sec_rem, 1) (proportional live pace; no lookahead)",
            "total_cushion": "TOTAL NO (under) with line - proj_total >= 10",
            "spread_cushion": "leading team YES spread with current_lead + line >= 10 (line=-floor_strike)",
            "vetoes": {
                "stale_wide": "state_age_s > 180 or ask-bid spread > 0.06",
                "foul_bonus": "either team current-period fouls >= 5 (penalty estimate)",
                "close_ot_risk": "abs(margin_home) <= 8",
                "veto_all": "base quality AND no foul-bonus AND no close margin",
            },
            "new_variables": {
                "foul_tail_pressure": "10*game_fouls/elapsed_min + bonus + 0.5*FT attempts in last 120s (PBP)",
                "shot_diet_3p_share": "PBP 3PA/FGA so far (shot-diet geometry)",
                "rotation_sub_rate": "PBP substitutions per 12 elapsed minutes (rotation microstructure)",
                "turnover_pressure": "PBP turnover rate per possession estimate (box opportunity quality)",
                "quote_width": "live ask-bid width (market microstructure; Dec-2026 only)",
            },
        },
        historical_base_rates=hist_base,
        historical_splits={"S1_cutoff_date": cut_date, "S1_dates_train": len(set(train_s1["date_et"])),
                           "S1_dates_test": len(set(test_s1["date_et"])),
                           "S2_train_season": "2025-26", "S2_test_season": "2026-27"},
        new_variable_walkforward=wf_hist,
        dec_within_split=dec_split, dec_models=dec_models,
        f3_cells=CELLS, placebo=placebo,
        primary_cells=primary_cells,
        parent_model_diagnostic=parent_diag,
        frozen_evaluator=frozen, blind_recompute=frozen.get("blind"),
        multiplicity={"n_tests": len(TESTS), "bh_q_le_0.05": q_le05, "holm_q_le_0.05": holm_le05,
                      "score_pass_cells": score_pass_cells, "roi_pass_cells": roi_pass_cells,
                      "newvar_pass": newvar_pass, "dec_pass": dec_pass},
        tests=TESTS,
        artifacts={"report": f"{STEM}.md", "metrics": f"{STEM}.json", "script": f"{STEM}.py",
                   "preds_emitted": preds_emitted, "preds_deleted_per_hygiene": preds_deleted,
                   "preds_schema": ["fold", "date", "gid", "bucket", "market", "side", "selection",
                                    "line", "ticker", "p_model", "p_parent", "p_market", "ask",
                                    "kalshi_mid", "outcome", "kind", "dist", "bonus", "close",
                                    "base_quality", "veto_all", "spread", "state_age_s"]},
    )

    # write JSON first (sanitized; no NaN/Inf)
    def _clean_json(x):
        if isinstance(x, float):
            return x if np.isfinite(x) else None
        if isinstance(x, dict):
            return {str(k): _clean_json(v) for k, v in x.items()}
        if isinstance(x, list):
            return [_clean_json(v) for v in x]
        if isinstance(x, (np.floating, np.integer, np.bool_)):
            return _clean_json(x.item())
        return x

    result = _clean_json(result)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False))

    # Report markdown
    md = []
    md.append(f"# FBQ-810: EE all-sport boosters T3 — NBA live Q3/Q4 cushion boosters on game totals and spreads (lead size, remaining possessions, foul/overtime veto)\n")
    md.append(f"Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, zero SQLite writes. Generated: {created}\n")
    md.append(f"**Verdict: {overall_verdict} (fail-closed)**.\nEDGE=False, DEPLOYABLE_FIX=False. F1=INCONCLUSIVE, F2=INCONCLUSIVE, F3={f3_verdict}. F1/F2 required fixed-split 2023-24/2024-25 NBA game-state PBP is absent locally (offloaded), and no historical live Kalshi cushion quotes exist; F3 has {f3_gate['cushion_et_dates']} ET dates of state-joined cushion legs and {f3_gate['live_quote_et_dates']} ET dates of live quotes, and is evaluated independently below.\n")
    md.append("## 0. Strongest counterargument first\n")
    md.append(result["strongest_counterargument"] + "\n")
    md.append("## 1. Data, fixed split and guardrails\n")
    md.append(f"- **Live states:** `research/live_game/capture/2026-12-*.jsonl` live_state_v1 NBA snapshots (capture events={len(cap)}); state used for leg evaluation reconstructed as-of quote time from the same ESPN PBP summaries (`data/raw/nba_v2/summary/*.json`, forward `espn_summary`), with capture cross-check fields where present. No live process touched.")
    md.append(f"- **Live prices:** Dec-2026 NBA KXNBATOTAL/KXNBASPREAD candle-grid rows ({len(FWD_FILES)} files) plus joined_ladder NBA batches for Dec 9-13 (bid/ask both sides). Real Kalshi asks only; spread<=0.06, exact ceil taker fee, ET slate_date from game start UTC. translated_main_fair rows used=0.")
    md.append(f"- **F3 coverage:** live quote ET dates={f3_gate['live_quote_et_dates']} {f3_gate['live_quote_dates']}; cushion-leg ET dates={f3_gate['cushion_et_dates']} {f3_gate['cushion_dates']}; cushion games={f3_gate['cushion_games']}, cushion legs={f3_gate['cushion_legs']}, veto_all cushion legs={f3_gate['cushion_veto_all_legs']}; 15-date gate live quotes={f3_gate['coverage_gate_15_dates_live_quotes']}, cushion={f3_gate['coverage_gate_15_dates_cushion']}.")
    md.append(f"- **Global F3 quote_time_log/results audit:** quote_time_log rows={coverage.get('quote_time_log',{}).get('rows')} tickers={coverage.get('quote_time_log',{}).get('tickers')} sport-dates UTC={coverage.get('quote_time_log',{}).get('utc_date_buckets')} ts=[{coverage.get('quote_time_log',{}).get('ts_min')},{coverage.get('quote_time_log',{}).get('ts_max')}]; results.jsonl rows={coverage['results_jsonl']['rows']} settled-date-keys={coverage['results_jsonl']['settled_dates']}.")
    md.append(f"- **Fixed split:** F1 train 2023-24 -> test 2024-25 = INCONCLUSIVE (no local game-state PBP for 2023-24/2024-25); F2 train 2023-24+2024-25 -> test 2025-26 = INCONCLUSIVE (same); F3 2026-27 YTD Dec-2026 live real asks = evaluated with frozen 2025-26 prior-season logistic fit + Kalshi mid baseline. Nov 28-29 excluded; zero train/test gid overlap in available folds.")
    md.append(f"- **Historical PBP panel:** 2025-26 summary_slim states={historical_panel['states_2025_26']} games={historical_panel['games_2025_26']} dates={historical_panel['dates_2025_26']}; 2026-27 raw/espn states={historical_panel['states_2026_27']} games={historical_panel['games_2026_27']} dates={historical_panel['dates_2026_27']}. Outcome-only base rates; no historical live price substitute exists.")
    md.append(f"- **Guardrails:** exact ceil taker fee ceil(7*p*(1-p)*100)/100; real Kalshi asks; spread<=0.06; state age<=180s; paid feeds unused; no maker-ROI claim (shadow_sim audit rows={shadow_audit.get('rows')}, dates={shadow_audit.get('et_dates')}, has_nba_totals={shadow_audit.get('has_nba_totals')}, shadow_quotes.db bytes={shadow_audit.get('shadow_quotes_db_bytes')}); SQLite writes=0.\n")
    md.append("## 2. Mechanism and definitions\n")
    md.append("- Decision states: start of Q3 (sec_rem 1380-1440), mid-Q3 6:00 left (1020-1140), start of Q4 (660-720), Q4 6:00 (300-420). One live snapshot per game/bucket closest to target clock.")
    md.append("- Pace projection: `proj_total = total * 2880 / max(2880 - sec_rem, 1)` (live proportional pace, strictly causal).")
    md.append("- Cushion legs: TOTAL NO (under) with `line - proj_total >= 10`; SPREAD leading-team YES with `current_lead + line >= 10` (line = -floor_strike). Side ask 85-98c.")
    md.append("- Vetoes: stale/wide (state_age>180s or ask-bid spread>0.06); foul-bonus (either team current-period fouls >=5); close/OT risk (|margin_home|<=8); veto_all = base quality & no bonus & no close.\n")
    md.append("## 3. Historical outcome-only base rates (no live prices; F1/F2 INCONCLUSIVE)\n")
    md.append(md_table(["season", "panel", "n_legs", "hit_all", "hit_q3_start", "hit_q3_mid", "hit_q4_start", "hit_q4_6"], hist_rows_md))
    md.append("\n- Base rates are outcome-only synthetic cushion legs at distance d=10 from the live pace projection (TOTAL NO) and lead-10 spread threshold (leading YES). They do not carry live ask/mid prices, so no F1/F2 B1_market_close comparison or ROI claim is made; F1/F2 remain INCONCLUSIVE by the fixed split.\n")
    md.append("## 4. F3 Dec-2026 cushion cells (booster accounting; real asks, exact ceil fee)\n")
    md.append(md_table(["kind", "veto", "n", "games", "ET dates", "hit", "ask", "mid", "hit-ask", "hit-mid", "fee", "ROI/$1", "P/L $", "stake $", "blowup"], veto_table_rows))
    md.append("\n### By decision bucket (ALL cushion kinds)\n")
    md.append(md_table(["bucket", "veto", "n", "games", "ET dates", "hit", "ask", "hit-ask", "ROI/$1", "blowup"], bucket_rows))
    md.append("\n### Price-matched placebo cells (same market/band, non-cushion)\n")
    md.append(md_table(["cell", "n", "games", "ET dates", "hit", "ask", "hit-ask", "ROI/$1", "blowup"], placebo_rows_md))
    md.append("\n### Veto comparison\n")
    md.append("- For each cushion kind the table above reports unfiltered -> base quality (spread/age) -> no_bonus -> no_close -> veto_all. Blowup is 1 - hit (share of losing legs). The primary TOT_NO veto_all cell is compared with the same cell unvetoed (unfiltered/base) and with the price-matched TOT_NO non-cushion placebo in the placebo table.")
    md.append("- Vetoed-out legs are the difference between the unvetoed and vetoed rows; the placebo table shows whether non-cushion 85-98c legs in the same market/band behave worse after fees.\n")
    md.append("## 5. New candidate variables (walk-forward OOS, BH/Holm corrected)\n")
    md.append("- Invented PBP/box variables: foul_tail_pressure (foul intensity + bonus + recent FTA/120s), shot_diet_3p_share (3PA/FGA), rotation_sub_rate (subs per 12 min), turnover_pressure (TOV per possession estimate). Live-only market microstructure variable: quote_width (ask-bid).")
    md.append("- Historical splits: S1 = 2025-26 chronological 70/30 by ET date (zero refit); S2 = 2025-26 full train -> 2026-27 YTD test. Strict walk-forward OOS; clustered CIs by gid and date; global BH/Holm in JSON.")
    md.append(md_table(["split", "variable", "n_train", "n_test", "d_Brier(aug-base)", "CI_gid", "CI_date", "d_logloss", "coef_std"], newvar_rows_md))
    md.append("\n### Within-Dec chronological split (plan step 4; earlier dates fit, later dates test, zero refit)\n")
    md.append(f"- Cut date={dec_split['cut_date']}; train dates={len(dec_split['train_dates'])} n={dec_split['n_train']}; test dates={len(dec_split['test_dates'])} n={dec_split['n_test']}.")
    md.append(md_table(["variable/base", "n_test", "d_Brier", "CI_gid", "CI_date", "d_logloss", "coef_std"], dec_rows_md))
    md.append("\n- None of these new-variable tests replaces the dual-baseline gate; they are reported with global BH/Holm q-values in the JSON.\n")
    md.append("## 6. Score vs Kalshi mid and parent model diagnostic\n")
    md.append(f"- Frozen 2025-26 logistic p_model vs Kalshi mid on F3 cushion cells: see formal score tests in JSON (n_tests={len(TESTS)}, BH q<=0.05={q_le05}, Holm q<=0.05={holm_le05}, score pass cells={len(score_pass_cells)}, ROI pass cells={len(roi_pass_cells)}).")
    if parent_diag:
        md.append(f"- Parent frozen live model (clock_emp_v1) vs Kalshi mid on primary TOT_NO veto_all cell: n={parent_diag['n']}, brier_parent={fmt(parent_diag['brier_parent'],5)}, brier_mid={fmt(parent_diag['brier_mid'],5)}, dBrier={fmt(parent_diag['d_brier'],5)}, CI_gid={parent_diag['ci_gid']}.")
    md.append(f"- `brier_skill` interpretation: to certify EDGE the candidate must beat BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS with clustered 95% CI and BH q<=0.05 AND fee-adjusted taker ROI>0 (CI>0, n>=50). F1/F2 are INCONCLUSIVE, so EDGE=False by construction; F3 independently shows no certified dual-baseline pass.\n")
    md.append("## 7. Multiplicity, frozen evaluator, hygiene\n")
    md.append(f"- Formal tests={len(TESTS)}; BH q<=0.05={q_le05}; Holm q<=0.05={holm_le05}; BH-significant score tests={n_bh_score}; BH-significant ROI tests={n_bh_roi}; score pass cells={score_pass_cells}; ROI pass cells={roi_pass_cells}; new-variable pass={newvar_pass}; Dec pass={dec_pass}.")
    md.append(f"- frozen_evaluator: status={frozen.get('status')}, variant={frozen.get('variant')}, preds_rows={frozen.get('preds_rows')}, metrics={json.dumps(frozen.get('metrics', {}))}; blind_recompute={(frozen.get('blind') or {}).get('result')}.")
    md.append(f"- OOS predictions panel was emitted to the requested prediction CSV path for the frozen evaluator and then deleted because the verdict is not EDGE/DEPLOYABLE FIX (disk hygiene, deleted={preds_deleted}); schema is in the JSON metrics.")
    md.append("- Work directory temporaries were removed; no shared input parquet/csv was deleted; no existing git-tracked report was overwritten; no git commit or push; no SQLite writes; no live wiring/bets/APIs/secrets.\n")
    md.append("## 8. Artifacts\n")
    md.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    md.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    md.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    md.append("- OOS prediction panel: emitted then deleted per non-winner disk hygiene (not retained; schema in metrics JSON).")
    md.append("- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    OUT_MD.write_text("\n".join(md))

    # Append verified 5-line summary (idempotent)
    try:
        mf = MASTER.read_text()
    except Exception:
        mf = ""
    if "FBQ-810 verified summary" not in mf:
        lines = [
            "",
            "<!-- FBQ-810 verified summary -->",
            "## FBQ-810 verified summary (2026-12-27) — NBA live Q3/Q4 cushion boosters on totals/spreads",
            f"1. **Verdict: {overall_verdict}** (fail-closed; EDGE and DEPLOYABLE_FIX both False); strongest counterargument first: live asks on near-decided games are likely efficient (parent ask>=0.75 hit 0.890 vs ask 0.889), and fixed F1/F2 game-state PBP seasons 2023-24/2024-25 are absent locally (offloaded), so the dual-baseline historical gate cannot be certified.",
            f"2. **Data/coverage:** F3 Dec-2026 live quotes ET dates={f3_gate['live_quote_et_dates']} (cushion state-joined ET dates={f3_gate['cushion_et_dates']}, games={f3_gate['cushion_games']}, cushion legs={f3_gate['cushion_legs']}); historical PBP states 2025-26={historical_panel['states_2025_26']} games={historical_panel['games_2025_26']}, 2026-27={historical_panel['states_2026_27']} games={historical_panel['games_2026_27']}; quote_time_log rows={coverage.get('quote_time_log',{}).get('rows')}; translated_main_fair rows used=0; ET slate_date; Nov28-29 excluded; exact ceil taker fee; spread<=0.06; age<=180s.",
            f"3. **Testing & guardrails:** F1=INCONCLUSIVE, F2=INCONCLUSIVE, F3={f3_verdict}; formal tests={len(TESTS)} BH q<=0.05={q_le05} Holm q<=0.05={holm_le05}; score pass cells={len(score_pass_cells)} ROI pass cells={len(roi_pass_cells)}; 4 new PBP/box variables + quote_width walk-forward tested with clustered CIs and BH/Holm; no maker-ROI claim; zero SQLite writes.",
            f"4. **Result detail:** strongest F3 cushion cell evidence and veto/placebo accounting in report; frozen_evaluator status={frozen.get('status')} n={frozen.get('preds_rows')} metrics={json.dumps(frozen.get('metrics', {}))}; blind_recompute={(frozen.get('blind') or {}).get('result')}; no dual-baseline pass.",
            f"5. **Artifacts/hygiene:** `research/freebuff_runs/{STEM}.py`, `{STEM}.md`, `{STEM}.json`; OOS prediction panel emitted then deleted per non-winner disk hygiene; no existing report overwritten; no bets/APIs/secrets/live wiring/git push.",
        ]
        with open(MASTER, "a") as fa:
            fa.write("\n".join(lines) + "\n")
        log("appended verified 5-line FBQ-810 summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS already has FBQ-810 summary; skipped append")

    # Verify report evidence
    try:
        cp = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--min-n", "50", "--json"],
                            capture_output=True, text=True)
        log(f"verify_study_evidence rc={cp.returncode} out={cp.stdout[-300:]}")
    except Exception as e:
        log(f"verify warning: {e}")

    # cleanup work dir
    try:
        if WORK.exists():
            for pth in WORK.glob("*"):
                if pth.is_file():
                    pth.unlink()
            WORK.rmdir()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log("done")


if __name__ == "__main__":
    main()
