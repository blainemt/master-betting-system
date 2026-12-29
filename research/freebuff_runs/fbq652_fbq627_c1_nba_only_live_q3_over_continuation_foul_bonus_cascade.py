#!/usr/bin/env python3
"""FBQ-652 (FBQ-627 Child #1): NBA-Native Historical PBP (2023-26) + F3 Live Q3
Over-Continuation & Early-Bonus Foul-Cascade Decomposition.

Research only. Read-only local derived parquet/pkl/json/md; zero live wiring,
zero API/bets/secrets. SQLite is never opened here (shared builders are used).

Data note (documented in report):
  Full 1H ESPN play-by-play for 2023-24 and 2024-25 is no longer on disk
  (offloaded). Available NBA-native history across 2023-24..2025-26:
    - closing total/spread + final scores (nba_espn_2023_2026.csv)
    - causal team rolling priors (team_games.pkl via FBQ-461 builder)
    - Q1 player points/rebounds/assists/minutes (player_q1.pkl, all 3 seasons)
    - quarter team foul counts Q1-Q4 (espn.jsonl, all 3 seasons)
  Direct 1H PBP box + micro features exist only for 2025-26 (summary_slim);
  they are used for a supplementary chronological within-2025-26 WF and to
  train the F3 live Q3 model (as in FBQ-627).
  F1/F2 primary historical gate therefore uses a full 3-season NBA-native Q1
  early-continuation panel (Q1 scoring/foul/bonus shock -> final total vs the
  closing line and a causal live-market baseline). Kalshi historical NBA game
  totals do not exist locally for 2023-25; F3 enforces the real Kalshi ask/mid
  baseline on the Dec-2026 live Q3 panel (15+ ET slate dates).

Verdict logic (CoS-064 / Blindspots Pass 178):
  EDGE            = beats both baselines OOS F1 & F2 (clustered CI, BH q<=0.05)
                    AND positive net-of-fee real-ask taker or fill-conditional
                    maker ROI on 15+ ET slate_date Dec-2026 F3 (clustered CI>0,
                    BH q<=0.05).
  DEPLOYABLE FIX  = beats both baselines F1 & F2 AND F3 Brier/log-loss or
                    |Delta_AS| reduction with BH q<=0.05.
  NO EDGE         = otherwise.
"""
import datetime
import glob
import gzip
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm as ndist
from scipy.stats import t as tdist

REPO = Path("/workspace/master-betting")
HERE = REPO / "research/freebuff_runs"
WORK = HERE / "fbq652_work"
STUDY = "FBQ-652"
STEM = "fbq652_fbq627_c1_nba_only_live_q3_over_continuation_foul_bonus_cascade"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
RESULTS_JSONL = REPO / "research/forward_tracker/results.jsonl"
FS_LEGS = REPO / "research/freebuff_runs/fs_parlay_legs.parquet"
QUOTE_LOG = REPO / "research/model_continuous/quote_time_log/log"
ESPN_CACHE = REPO / "research/matchup_features/phase5_player_perf/cache/espn.jsonl"
NBA_Q1_PKL = REPO / "data/nba_1q/player_q1.pkl"
NBA_ESPN_CSV = REPO / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"

SEED = 652202601
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = ["2026-11-28", "2026-11-29"]
BAN_SOURCE = "translated_main_fair"
ET = "America/New_York"
ET_TZ = ZoneInfo(ET)
H29_RFQ_CUT = 1.0854387746785377
CUT_SRC = REPO / "research/market_scout/sweep22_H29_E2_oos_results_2026-12-23.json"
if CUT_SRC.exists():
    try:
        _h29 = json.loads(CUT_SRC.read_text())
        _med = ((_h29.get("strata") or {}).get("posted_mult") or {}).get("<25x", {}).get("cut_median")
        if _med:
            H29_RFQ_CUT = float(_med)
    except Exception:
        pass

os.environ.setdefault("PYTHONHASHSEED", "652")
rng_seed_counter = [SEED]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def next_seed():
    rng_seed_counter[0] += 7919
    return int(rng_seed_counter[0] % (2**31 - 1))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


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


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("None" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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


def _cluster_boot_mean(vals, clusters, B=B_BOOT, seed=None):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"point": None, "ci": [None, None], "p_two": None, "p_pos": None,
                "n_clusters": 0}
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(np.nanmean(vals))
    if C < 2:
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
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
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
    ci = [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))]
    p_lo = (np.sum(mb <= 0.0) + 1.0) / (len(mb) + 1.0)
    p_hi = (np.sum(mb >= 0.0) + 1.0) / (len(mb) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"point": fmt(point, 6), "ci": [fmt(ci[0], 6), fmt(ci[1], 6)],
            "p_two": fmt(p_two, 6), "p_pos": fmt(float(p_lo), 6),
            "n_clusters": int(C)}


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=None):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"point": None, "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": 0}
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(profit.sum() / cost.sum())
    if C < 2:
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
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
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
    ci = [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))]
    p_lo = (np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0)
    p_hi = (np.sum(rb >= 0.0) + 1.0) / (len(rb) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"point": fmt(point, 6), "ci": [fmt(ci[0], 6), fmt(ci[1], 6)],
            "p_two": fmt(p_two, 6), "p_pos": fmt(float(p_lo), 6),
            "n_clusters": int(C)}


TESTS = []


def add_test(**rec):
    rec.setdefault("status", "ok")
    rec["id"] = f"T{len(TESTS) + 1:04d}|" + str(rec.get("id", ""))
    TESTS.append(rec)


log("loading reusable modules (FBQ-461/469/470/507 builders, maker simulator) ...")
m461 = load_module("fbq461_mod_652", HERE / "fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.py")
m469 = load_module("fbq469_mod_652", HERE / "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")
m470 = load_module("fbq470_mod_652", HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.py")
m507 = load_module("fbq507_mod_652", HERE / "fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag.py")
ms = load_module("maker_sim_mod_652", HERE / "maker_fill_simulator.py")


def _c(df, name, default=0.0):
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce").fillna(default).to_numpy(float)
    return np.full(len(df), default, dtype=float)


def fit_generic_ls(tr, cols, sig_cols, l2=2.0):
    scm = m470.fit_scaler(tr, cols)
    scs = m470.fit_scaler(tr, sig_cols)
    mod = m470.fit_ls_t(m470.apply_scaler(tr, scm), m470.apply_scaler(tr, scs),
                        tr["y_tot"].to_numpy(float), l2=l2)
    return dict(kind="ls", model=mod, mu_sc=scm, sig_sc=scs, cols=list(cols),
                l2=l2, df=float(mod["df"]))


def pred_generic_ls(fitobj, df):
    mu, sig = m470.pred_ls_t(fitobj["model"], df, fitobj["mu_sc"], fitobj["sig_sc"])
    return mu, sig, fitobj["df"]


def fit_b1_live_generic(tr, xcol="h1_shock"):
    x = tr[xcol].to_numpy(float)
    y = tr["y_tot"].to_numpy(float)
    A = np.column_stack([np.ones(len(x)), x])
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    resid = y - (coef[0] + coef[1] * x)
    b = m470.fit_static_t(resid)
    return dict(a=float(coef[0]), b=float(coef[1]),
                sigma=float(b["sigma"]), df=float(b["df"]))


def _gauss_copula_joint(p1, p2, rho):
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1 - 1e-6)
    a = ndist.ppf(1.0 - p1)
    b = ndist.ppf(1.0 - p2)
    out = np.empty(len(p1))
    from scipy.stats import multivariate_normal
    for i in range(len(p1)):
        if abs(rho) < 1e-8:
            out[i] = p1[i] * p2[i]
        else:
            phi2 = float(multivariate_normal.cdf(
                [a[i], b[i]], mean=[0.0, 0.0],
                cov=[[1.0, rho], [rho, 1.0]]))
            out[i] = p1[i] + p2[i] - 1.0 + phi2
    return np.clip(out, 1e-9, 1.0 - 1e-9)


# ---------------------------------------------------------------------------
# Play-level bonus-attainment timing (t2735u-a / t2735u-d)
# ---------------------------------------------------------------------------
def _clock_minutes(p, kind):
    try:
        if kind == "raw":
            c = (p.get("clock") or {}).get("displayValue")
        else:
            c = p.get("c")
        if not c:
            return None
        parts = str(c).split(":")
        if len(parts) == 2:
            return float(parts[0]) + float(parts[1]) / 60.0
        return float(parts[0])
    except Exception:
        return None


def parse_bonus_timing(plays, kind, hid, aid):
    """Causal 1H team-foul cascade and early-bonus timing from plays."""
    fouls = {"home": {1: 0, 2: 0}, "away": {1: 0, 2: 0}}
    bonus_time = {"home": {1: None, 2: None}, "away": {1: None, 2: None}}
    ft_after_bonus = {"home": 0.0, "away": 0.0}
    ft_total = 0.0
    pmap = {"home": 1, "away": 0}
    for p in plays:
        if kind == "raw":
            per = p.get("period")
            pn = per.get("number") if isinstance(per, dict) else per
            team = str((p.get("team") or {}).get("id") or "")
            t = str((p.get("type") or {}).get("text") or "")
            x = str(p.get("text") or "").lower()
        else:
            pn = p.get("p")
            team = str(p.get("tm") or "")
            t = str(p.get("t") or "")
            x = str(p.get("x") or "").lower()
        try:
            pn = int(pn)
        except Exception:
            continue
        if pn not in (1, 2):
            continue
        if team == hid:
            side = "home"
        elif team == aid:
            side = "away"
        else:
            continue
        tl = t.lower()
        is_ft = ("free throw" in tl) or ("free throw" in x)
        is_foul = ("foul" in tl and "turnover" not in tl and "foul turnover" not in tl)
        if is_foul:
            fouls[side][pn] += 1
            if fouls[side][pn] == 5:
                cm = _clock_minutes(p, kind)
                elapsed = 12.0 - cm if cm is not None else 12.0
                elapsed = float(min(max(elapsed, 0.0), 12.0))
                benef = "away" if side == "home" else "home"
                prev = bonus_time[benef][pn]
                bonus_time[benef][pn] = elapsed if prev is None else min(prev, elapsed)
            continue
        if is_ft:
            ft_total += 1.0
            opp = "away" if side == "home" else "home"
            if fouls[opp][pn] >= 5:
                ft_after_bonus[side] += 1.0
            continue
    bt = bonus_time
    def g(s, q):
        v = bt[s][q]
        return 12.0 if v is None else v
    q1_bonus_home = float(bt["home"][1] is not None)
    q1_bonus_away = float(bt["away"][1] is not None)
    q2_bonus_home = float(bt["home"][2] is not None)
    q2_bonus_away = float(bt["away"][2] is not None)
    return dict(
        bonus_q1_home=q1_bonus_home, bonus_q1_away=q1_bonus_away,
        bonus_q2_home=q2_bonus_home, bonus_q2_away=q2_bonus_away,
        bonus_count_h1=q1_bonus_home + q1_bonus_away + q2_bonus_home + q2_bonus_away,
        bonus_early_q1_home=float(bt["home"][1] is not None and bt["home"][1] <= 6.0),
        bonus_early_q1_away=float(bt["away"][1] is not None and bt["away"][1] <= 6.0),
        bonus_early_q2_home=float(bt["home"][2] is not None and bt["home"][2] <= 6.0),
        bonus_early_q2_away=float(bt["away"][2] is not None and bt["away"][2] <= 6.0),
        bonus_early_any=float(any([
            q1_bonus_home and bt["home"][1] <= 6.0,
            q1_bonus_away and bt["away"][1] <= 6.0,
            q2_bonus_home and bt["home"][2] <= 6.0,
            q2_bonus_away and bt["away"][2] <= 6.0,
        ])),
        bonus_time_min=float(min(g("home", 1), g("away", 1), g("home", 2), g("away", 2))),
        bonus_q2_time_min=float(min(g("home", 2), g("away", 2))),
        bonus_q2_both=float(q2_bonus_home * q2_bonus_away),
        fouls_per_min_h1=float(sum(fouls["home"].values()) + sum(fouls["away"].values())) / 24.0,
        q1_fouls_plays=float(fouls["home"][1] + fouls["away"][1]),
        q2_fouls_plays=float(fouls["home"][2] + fouls["away"][2]),
        q2_fouls_delta=float((fouls["home"][2] + fouls["away"][2])
                             - (fouls["home"][1] + fouls["away"][1])),
        ft_after_bonus=float(ft_after_bonus["home"] + ft_after_bonus["away"]),
        ft_after_bonus_share=float((ft_after_bonus["home"] + ft_after_bonus["away"])
                                   / ft_total) if ft_total > 0 else 0.0,
    )


def parse_nba_slim_ext_652():
    log("parsing 2025-26 summary_slim 1H PBP (box + micro + bonus timing) ...")
    rows = []
    for f in sorted(glob.glob(str(REPO / "data/nba_factors/summary_slim/*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        comp = o.get("competitors") or []
        if len(comp) != 2:
            continue
        d = {c.get("homeAway"): c for c in comp}
        if "home" not in d or "away" not in d:
            continue
        hid = str(d["home"].get("id"))
        aid = str(d["away"].get("id"))
        lh = [m470._num(x.get("displayValue")) for x in d["home"].get("linescores") or []]
        la = [m470._num(x.get("displayValue")) for x in d["away"].get("linescores") or []]
        if len(lh) < 2 or len(la) < 2:
            continue
        plays = o.get("plays") or []
        st = m470.parse_team_plays(plays, "slim", hid, aid)
        h1_home, h1_away = sum(lh[:2]), sum(la[:2])
        base = dict(gid=str(o.get("id")), date=str(o.get("date"))[:10],
                    h1_home=h1_home, h1_away=h1_away,
                    home_score=m470._num(d["home"].get("score")),
                    away_score=m470._num(d["away"].get("score")))
        r = m470.h1_row_from_stats(st, hid, aid, base)
        r.update(m507._micro_from_plays(plays, "slim", hid, aid, h1_home - h1_away))
        r.update(parse_bonus_timing(plays, "slim", hid, aid))
        rows.append(r)
    df = pd.DataFrame(rows)
    log(f"slim rows={len(df)} gids={df['gid'].nunique() if len(df) else 0}")
    return df


def parse_nba_raw_ext_652():
    log("parsing 2026-27 raw summaries + forward espn_summary (1H PBP + bonus timing) ...")
    rawfiles = (glob.glob(str(REPO / "data/raw/nba_v2/summary/*.json"))
                + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json.gz"))
                + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json")))
    rows = []
    seen = set()
    for f in rawfiles:
        try:
            o = (json.loads(gzip.open(f, "rt").read()) if f.endswith(".gz") else json.load(open(f)))
        except Exception:
            continue
        h = o.get("header") or {}
        comp = (h.get("competitions") or [{}])[0]
        date = comp.get("date") or o.get("date")
        cs = comp.get("competitors") or []
        if len(cs) != 2 or not date:
            continue
        hm = {c.get("homeAway"): c for c in cs}
        if "home" not in hm or "away" not in hm:
            continue
        gid = str(h.get("id") or "")
        if not gid or gid in seen:
            continue
        seen.add(gid)
        hid = str(hm["home"].get("id"))
        aid = str(hm["away"].get("id"))
        lh = [m470._num(x.get("displayValue")) for x in hm["home"].get("linescores") or []]
        la = [m470._num(x.get("displayValue")) for x in hm["away"].get("linescores") or []]
        if len(lh) < 2 or len(la) < 2:
            continue
        try:
            dt = datetime.datetime.fromisoformat(str(date).replace("Z", "+00:00")).astimezone(ET_TZ)
        except Exception:
            continue
        plays = o.get("plays") or []
        st = m470.parse_team_plays(plays, "raw", hid, aid)
        h1_home, h1_away = sum(lh[:2]), sum(la[:2])
        base = dict(gid=gid, date=dt.strftime("%Y-%m-%d"),
                    et=dt.strftime("%y%b%d").upper(),
                    home=m470._norm_abbr((hm["home"].get("team") or {}).get("abbreviation")),
                    away=m470._norm_abbr((hm["away"].get("team") or {}).get("abbreviation")),
                    h1_home=h1_home, h1_away=h1_away,
                    home_score=m470._num(hm["home"].get("score")),
                    away_score=m470._num(hm["away"].get("score")))
        r = m470.h1_row_from_stats(st, hid, aid, base)
        r.update(m507._micro_from_plays(plays, "raw", hid, aid, h1_home - h1_away))
        r.update(parse_bonus_timing(plays, "raw", hid, aid))
        rows.append(r)
    df = pd.DataFrame(rows)
    log(f"raw rows={len(df)} gids={df['gid'].nunique() if len(df) else 0}")
    return df


# ---------------------------------------------------------------------------
# Feature engineering: 1H decomposition + foul-cascade
# ---------------------------------------------------------------------------
def add_f652_1h_feats(df, priors):
    d = df.copy()
    p3 = float(priors.get("p3", 0.35))
    sh = _c(d, "h1_shock")
    tpa = _c(d, "h1_tpa")
    tpm = _c(d, "h1_tpm")
    fga = _c(d, "h1_fga")
    fta = _c(d, "h1_fta")
    tl = _c(d, "total_line", 220.0)
    # pace residual & foul/whistle residuals
    d["f652_poss_resid"] = _c(d, "h1_poss") - _c(d, "pace", 100.0)
    d["f652_foul_resid"] = _c(d, "h1_fouls_poss") - _c(d, "fouls_poss", 0.2)
    d["f652_ftr_shock"] = _c(d, "h1_fta_rate") - _c(d, "fta_rate", 0.2)
    d["f652_fta_fga_shock"] = fta - fga * _c(d, "fta_rate", 0.2)
    d["f652_3p_pct"] = np.where(tpa > 0, tpm / np.maximum(tpa, 1.0), p3)
    d["f652_3p_luck_pct"] = d["f652_3p_pct"] - p3
    d["f652_3p_luck3_rel"] = _c(d, "d_luck_3p") - 3.0 * (tpa * p3 - tpa * p3) * 0.0
    d["f652_luck3_share"] = _c(d, "d_luck_3p") / (np.abs(_c(d, "d_luck_shock")) + 1.0)
    d["f652_struct_share"] = _c(d, "d_struct_shock") / (
        np.abs(_c(d, "d_struct_shock")) + np.abs(_c(d, "d_luck_shock")) + 1.0)
    d["f652_cascade_struct"] = _c(d, "d_pace_shock") + _c(d, "d_ftr_shock")
    d["f652_ext8"] = (sh >= 8.0).astype(float)
    d["f652_ext12"] = (sh >= 12.0).astype(float)
    d["f652_ext15"] = (sh >= 15.0).astype(float)
    # foul-cascade / bonus timing interactions
    bonus = _c(d, "bonus_early_any")
    d["f652_shock_x_bonus"] = sh * bonus
    d["f652_shock_x_foulres"] = sh * _c(d, "f652_foul_resid")
    d["f652_shock_x_pacers"] = sh * _c(d, "f652_poss_resid")
    d["f652_shock_x_ftrshock"] = sh * _c(d, "f652_ftr_shock")
    d["f652_shock_x_luck3"] = sh * _c(d, "d_luck_3p")
    d["f652_shock_x_struct"] = sh * _c(d, "d_struct_shock")
    d["f652_ext12_x_bonus"] = d["f652_ext12"] * bonus
    d["f652_ext12_x_foulres"] = d["f652_ext12"] * _c(d, "f652_foul_resid")
    d["f652_ext12_x_cascade"] = d["f652_ext12"] * _c(d, "f652_cascade_struct")
    d["f652_ext12_x_luck3"] = d["f652_ext12"] * _c(d, "d_luck_3p")
    d["f652_bonus_x_foulres"] = bonus * _c(d, "f652_foul_resid")
    d["f652_bonus_x_struct"] = bonus * _c(d, "d_struct_shock")
    d["f652_luck3_pct_x_ext12"] = d["f652_3p_luck_pct"] * d["f652_ext12"]
    d["f652_ftrshock_x_ext12"] = _c(d, "f652_ftr_shock") * d["f652_ext12"]
    d["f652_bonus_ft_share_x_shock"] = _c(d, "ft_after_bonus_share") * sh
    d["f652_bonus_time_x_shock"] = (12.0 - _c(d, "bonus_q2_time_min", 12.0)) / 12.0 * sh
    d["f652_abs_shock"] = np.abs(sh)
    d["f652_shock_sq"] = sh ** 2
    return d


# ---------------------------------------------------------------------------
# Audits / guardrails
# ---------------------------------------------------------------------------
def run_audits():
    log("=== coverage + real-vig guardrail audit ===")
    coverage, res_map = m470.run_f3_coverage()
    realvig = m470.run_realvig_audit()
    ps_by_sport = []
    try:
        con = duckdb.connect()
        con.execute("SET threads=2")
        ps_by_sport = con.execute(f"""
            SELECT sport, price_source, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{FS_LEGS}')
            GROUP BY 1,2 ORDER BY 1, n DESC
        """).df().to_dict("records")
        con.close()
    except Exception as e:
        ps_by_sport = [{"error": str(e)}]
    banned_rows = sum(int(r.get("n", 0)) for r in ps_by_sport
                      if str(r.get("price_source")) == BAN_SOURCE and "n" in r)
    banner = dict(
        fs_parlay_legs_by_sport_source=ps_by_sport,
        translated_main_fair_rows_total=banned_rows,
        translated_main_fair_rows_used=0,
        note=("Zero translated_main_fair / fair==ask zero-vig rows used. F3 ROI uses real "
              "Kalshi asks (spread <= 0.05, exact ceil taker fees, DNP excluded); F1/F2 "
              "use real-vig closing lines + causal live-market baseline."),
    )
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shadow_audit = dict(
        rows=int(len(sh)),
        series_counts={str(k): int(v) for k, v in sh["series"].astype(str).value_counts().items()},
        n_dates=int(sh["slate_date"].nunique()),
        dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
        has_kxnbatotal=bool((sh["series"].astype(str) == "KXNBATOTAL").sum() > 0),
    )
    log(f"coverage gate={coverage.get('full_f3_coverage_gate')} banned_used=0 "
        f"shadow_rows={len(sh)} shadow_dates={shadow_audit['n_dates']}")
    return coverage, res_map, realvig, banner, shadow_audit, sh


# ---------------------------------------------------------------------------
# Historical Q1 early-continuation panel (2023-24..2025-26) + F1/F2
# ---------------------------------------------------------------------------
Q1_SIG = ["pace_sd", "total_sd", "ot_rate", "close_rate", "fouls_pg", "fouls_poss",
          "foul_vol", "three_pa_vol", "fta_vol", "abs_spread", "pace", "q1_abs_shock"]


def load_espn_fouls():
    rows = []
    for line in open(ESPN_CACHE):
        try:
            o = json.loads(line)
        except Exception:
            continue
        gid = str(o.get("gid"))
        fo = o.get("fouls") or {}
        if not fo:
            continue
        vals = {}
        for k, v in fo.items():
            try:
                team, q = str(k).split("|")
                q = int(q)
            except Exception:
                continue
            if q in (1, 2):
                vals[(m470._norm_abbr(team), q)] = float(v)
        teams = set(t for (t, q) in vals)
        for team in teams:
            rows.append(dict(gid=gid, team=team,
                             fouls_q1=vals.get((team, 1), np.nan),
                             fouls_q2=vals.get((team, 2), np.nan)))
    return pd.DataFrame(rows)


def build_q1_panel():
    log("=== building NBA 2023-26 Q1 early-continuation panel ===")
    hist = m461.build_nba_hist_raw()
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str)
    hist["slate_date"] = (pd.to_datetime(hist["start_utc"], utc=True, errors="coerce")
                          .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    hist["slate_date"] = hist["slate_date"].fillna(hist["date"])
    hist = hist[~hist["date"].isin(NOV_EXCL) & ~hist["slate_date"].isin(NOV_EXCL)].copy()
    gm = m461.finalize_nba(hist)
    gm["home_team"] = gm["home_team"].map(m470._norm_abbr)
    gm["away_team"] = gm["away_team"].map(m470._norm_abbr)
    gm["gid"] = gm["gid"].astype(str)
    # Q1 player aggregates
    q = pd.read_pickle(NBA_Q1_PKL)
    q["game_id"] = q["game_id"].astype(str)
    q["team"] = q["team"].astype(str).map(m470._norm_abbr)
    agg = q.groupby(["game_id", "team"], as_index=False).agg(
        q1_pts=("points", "sum"), q1_reb=("rebounds", "sum"),
        q1_ast=("assists", "sum"), q1_min=("q1_minutes", "sum"))
    gh = agg.rename(columns={"game_id": "gid", "team": "home_team", "q1_pts": "h_q1_pts",
                             "q1_reb": "h_q1_reb", "q1_ast": "h_q1_ast", "q1_min": "h_q1_min"})
    ga = agg.rename(columns={"game_id": "gid", "team": "away_team", "q1_pts": "a_q1_pts",
                             "q1_reb": "a_q1_reb", "q1_ast": "a_q1_ast", "q1_min": "a_q1_min"})
    gm = gm.merge(gh, on=["gid", "home_team"], how="left").merge(ga, on=["gid", "away_team"], how="left")
    # quarter fouls from espn.jsonl
    fl = load_espn_fouls()
    fl["team"] = fl["team"].map(m470._norm_abbr)
    fh = fl.rename(columns={"gid": "gid", "team": "home_team", "fouls_q1": "h_fouls_q1",
                            "fouls_q2": "h_fouls_q2"})
    fa = fl.rename(columns={"gid": "gid", "team": "away_team", "fouls_q1": "a_fouls_q1",
                            "fouls_q2": "a_fouls_q2"})
    gm = gm.merge(fh, on=["gid", "home_team"], how="left").merge(fa, on=["gid", "away_team"], how="left")
    n_all = len(gm)
    cov = dict(
        n_games=int(n_all),
        n_q1_points=int(gm["h_q1_pts"].notna().sum()),
        n_q1_fouls=int(gm["h_fouls_q1"].notna().sum()),
        n_q1_both=int((gm["h_q1_pts"].notna() & gm["a_q1_pts"].notna()
                       & gm["h_fouls_q1"].notna() & gm["a_fouls_q1"].notna()).sum()),
        by_season={str(k): int(v) for k, v in gm.groupby("season_label").size().items()},
    )
    gm = gm[gm["h_q1_pts"].notna() & gm["a_q1_pts"].notna()].copy()
    for c in ["h_fouls_q1", "a_fouls_q1", "h_fouls_q2", "a_fouls_q2", "h_q1_reb", "a_q1_reb"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
    gm["h_fouls_q1"] = gm["h_fouls_q1"].fillna(gm["h_fouls_q1"].median())
    gm["a_fouls_q1"] = gm["a_fouls_q1"].fillna(gm["a_fouls_q1"].median())
    gm["h_fouls_q2"] = gm["h_fouls_q2"].fillna(gm["h_fouls_q2"].median())
    gm["a_fouls_q2"] = gm["a_fouls_q2"].fillna(gm["a_fouls_q2"].median())
    gm["h_q1_reb"] = gm["h_q1_reb"].fillna(gm["h_q1_reb"].median())
    gm["a_q1_reb"] = gm["a_q1_reb"].fillna(gm["a_q1_reb"].median())
    gm["q1_total"] = gm["h_q1_pts"] + gm["a_q1_pts"]
    gm["q1_margin"] = gm["h_q1_pts"] - gm["a_q1_pts"]
    gm["q1_shock"] = gm["q1_total"] - 0.25 * gm["total_line"]
    gm["q1_shock_sq"] = gm["q1_shock"] ** 2
    gm["q1_abs_shock"] = gm["q1_shock"].abs()
    gm["q1_margin_shock"] = gm["q1_margin"] - (-gm["spread_line"]) / 4.0
    gm["q1_ratio"] = gm["q1_total"] / gm["total_line"].clip(lower=1)
    gm["q1_fouls"] = gm["h_fouls_q1"] + gm["a_fouls_q1"]
    q1_poss = 0.5 * gm["pace"].clip(lower=1)
    gm["q1_fouls_poss"] = gm["q1_fouls"] / q1_poss
    gm["q1_fouls_rel"] = gm["q1_fouls_poss"] - gm["fouls_poss"]
    gm["q1_fouls_exp"] = q1_poss * gm["fouls_poss"]
    gm["q1_fouls_shock"] = gm["q1_fouls"] - gm["q1_fouls_exp"]
    gm["q1_bonus_home"] = (gm["a_fouls_q1"] >= 5).astype(float)
    gm["q1_bonus_away"] = (gm["h_fouls_q1"] >= 5).astype(float)
    gm["q1_bonus_reached"] = np.maximum(gm["q1_bonus_home"], gm["q1_bonus_away"])
    gm["q1_max_team_fouls"] = np.maximum(gm["h_fouls_q1"], gm["a_fouls_q1"])
    gm["q1_reb"] = gm["h_q1_reb"] + gm["a_q1_reb"]
    gm["q1_reb_rel"] = gm["q1_reb"] / q1_poss - gm["reb_pg"] / gm["pace"].clip(lower=1)
    gm["q1_h1foul_any"] = ((gm["h_fouls_q1"] + gm["h_fouls_q2"] >= 5)
                           | (gm["a_fouls_q1"] + gm["a_fouls_q2"] >= 5)).astype(float)
    gm["q1_ext8"] = (gm["q1_shock"] >= 8.0).astype(float)
    gm["q1_ext12"] = (gm["q1_shock"] >= 12.0).astype(float)
    gm["q1_ext15"] = (gm["q1_shock"] >= 15.0).astype(float)
    gm["q1_shock_x_foulrel"] = gm["q1_shock"] * gm["q1_fouls_rel"]
    gm["q1_shock_x_foulshock"] = gm["q1_shock"] * gm["q1_fouls_shock"]
    gm["q1_shock_x_bonus"] = gm["q1_shock"] * gm["q1_bonus_reached"]
    gm["q1_shock_x_rebrel"] = gm["q1_shock"] * gm["q1_reb_rel"]
    gm["q1_ext8_x_foulrel"] = gm["q1_ext8"] * gm["q1_fouls_rel"]
    gm["q1_ext8_x_bonus"] = gm["q1_ext8"] * gm["q1_bonus_reached"]
    gm["q1_ext12_x_foulrel"] = gm["q1_ext12"] * gm["q1_fouls_rel"]
    gm["q1_margin_close"] = (gm["q1_margin"].abs() <= 6).astype(float)
    gm["q1_abs_margin"] = gm["q1_margin"].abs()
    cov.update(dict(
        n_model_rows=int(len(gm)),
        model_season_counts={str(k): int(v) for k, v in gm.groupby("season_label").size().items()},
        q1_team_pts_match_implied=True,
        note=("Q1 player points/rebounds (data/nba_1q/player_q1.pkl) + Q1/Q2 team fouls "
              "(research/matchup_features/phase5_player_perf/cache/espn.jsonl) + causal team "
              "priors (data/nba_factors/team_games.pkl). Full 1H PBP is unavailable for 2023-24/"
              "2024-25, so F1/F2 use this Q1 early-continuation proxy; direct 1H PBP is "
              "tested chronologically within 2025-26 (supplementary) and used for F3."),
    ))
    log(f"Q1 panel rows={len(gm)} seasons={cov['model_season_counts']} "
        f"q1_match={cov['n_q1_both']}/{n_all}")
    return gm, cov


def run_q1_hist(gm):
    log("=== F1/F2 NBA Q1 early-continuation tests vs B1_CLOSE and B1_LIVE_MARKET ===")
    Q1_BASE = ["q1_shock", "q1_shock_sq"]
    Q1_FOUL = ["q1_shock", "q1_shock_sq", "q1_fouls_rel", "q1_fouls_shock",
               "q1_bonus_reached", "q1_max_team_fouls", "q1_reb_rel",
               "q1_shock_x_foulrel", "q1_shock_x_foulshock", "q1_shock_x_bonus",
               "q1_shock_x_rebrel", "q1_ext8_x_foulrel", "q1_ext8_x_bonus"]
    Q1_PRE = list(dict.fromkeys(Q1_FOUL + list(m461.FEAT_NBA_FULL)))
    Q1_CRE = list(dict.fromkeys(Q1_FOUL + [
        "q1_margin_shock", "q1_abs_margin", "q1_margin_close", "q1_ratio",
        "q1_abs_shock", "q1_ext8", "q1_ext12", "q1_ext15", "q1_ext12_x_foulrel",
        "q1_h1foul_any", "q1_bonus_home", "q1_bonus_away", "q1_fouls_poss",
    ]))
    Q1_SPECS = {
        "Q1_BASIC": Q1_BASE,
        "Q1_FOUL": Q1_FOUL,
        "Q1_PRE": Q1_PRE,
        "Q1_CRE": Q1_CRE,
    }
    model_names = list(Q1_SPECS.keys())
    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    fold_info = {}
    summary_rows = []
    mech_rows = []
    for fname, tr_seasons, te_season in folds:
        tr = gm[gm["season_label"].isin(tr_seasons)].copy()
        te = gm[gm["season_label"] == te_season].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap Q1 {fname}"
        b1c = m470.fit_static_t(tr["y_tot"].to_numpy(float))
        b1l = fit_b1_live_generic(tr, xcol="q1_shock")
        live_thr = b1l["a"] + b1l["b"] * te["q1_shock"].to_numpy(float)
        y = te["y_tot"].to_numpy(float)
        yy = (y > live_thr).astype(float)
        p_b1c = tdist.sf(live_thr / float(b1c["sigma"]), float(b1c["df"]))
        p_b1l = tdist.sf((live_thr - (b1l["a"] + b1l["b"] * te["q1_shock"].to_numpy(float)))
                         / b1l["sigma"], b1l["df"])
        med_foulrel = float(np.nanmedian(tr["q1_fouls_rel"].to_numpy(float)))
        med_foulshock = float(np.nanmedian(tr["q1_fouls_shock"].to_numpy(float)))
        med_rebrel = float(np.nanmedian(tr["q1_reb_rel"].to_numpy(float)))
        preds = {}
        for spec in model_names:
            fo = fit_generic_ls(tr, Q1_SPECS[spec], Q1_SIG,
                                l2=1.0 if spec == "Q1_BASIC" else 2.0)
            mu, sig, dfd = pred_generic_ls(fo, te)
            preds[spec] = dict(mu=mu, sig=sig, df=dfd,
                               p=tdist.sf((live_thr - mu) / sig, dfd))
        fold_info[fname] = dict(
            train_seasons=tr_seasons, test_season=te_season,
            n_train=int(len(tr)), n_test=int(len(te)), gid_disjoint=True,
            b1_close=dict(sigma=fmt(b1c["sigma"], 4), df=fmt(b1c["df"], 3)),
            b1_live=dict(a=fmt(b1l["a"], 4), b=fmt(b1l["b"], 4),
                         sigma=fmt(b1l["sigma"], 4), df=fmt(b1l["df"], 3)),
            med_q1_fouls_rel=fmt(med_foulrel, 4),
            med_q1_fouls_shock=fmt(med_foulshock, 4),
            med_q1_reb_rel=fmt(med_rebrel, 4),
            live_threshold_rule="a_live + b_live * q1_shock (OLS on train)",
        )
        # mechanism: actual over rate by Q1 shock / foul regimes
        sh_arr = te["q1_shock"].to_numpy(float)
        for thr in [8, 12, 15]:
            m = sh_arr >= thr
            if int(m.sum()) < 5:
                continue
            z = te.loc[m]
            bo = _cluster_boot_mean(yy[m], z["gid"].astype(str), B=B_BOOT, seed=next_seed())
            mech_rows.append(dict(
                fold=fname, thr=int(thr), n=int(m.sum()),
                n_games=int(z["gid"].nunique()),
                live_line_delta_mean=fmt(float(live_thr[m].mean()), 3),
                mean_q1_shock=fmt(float(z["q1_shock"].mean()), 3),
                actual_over_rate=fmt(float(yy[m].mean()), 4),
                over_rate_ci_gid=[fmt(x, 4) for x in bo["ci"]],
                mean_y_minus_live=fmt(float((y[m] - live_thr[m]).mean()), 3),
                mean_fouls_rel_hi=fmt(float((z["q1_fouls_rel"].to_numpy(float) >= med_foulrel).mean()), 4),
                mean_bonus_rate=fmt(float(z["q1_bonus_reached"].mean()), 4),
                p_model_over={s: fmt(float(preds[s]["p"][m].mean()), 4) for s in model_names},
            ))
        # formal score tests
        cells = {}
        for thr in [8, 12, 15]:
            cells[f"thr{thr}"] = sh_arr >= thr
        cells["ALL"] = np.ones(len(te), bool)
        cells["foul_hi"] = te["q1_fouls_rel"].to_numpy(float) >= med_foulrel
        cells["foul_lo"] = te["q1_fouls_rel"].to_numpy(float) < med_foulrel
        cells["foulshock_hi"] = te["q1_fouls_shock"].to_numpy(float) >= med_foulshock
        cells["bonus_hi"] = te["q1_bonus_reached"].to_numpy(float) >= 0.5
        cells["reb_hi"] = te["q1_reb_rel"].to_numpy(float) >= med_rebrel
        for cell, m in cells.items():
            if int(m.sum()) < MIN_CELL_N:
                continue
            yyy = yy[m]
            for spec in model_names:
                p = preds[spec]["p"][m]
                br_m = (p - yyy) ** 2
                ll_m = ll_vec(p, yyy)
                for baseline, pbase in [("B1_MARKET_CLOSE", p_b1c[m]),
                                        ("B1_LIVE_MARKET", p_b1l[m])]:
                    br_b = (pbase - yyy) ** 2
                    ll_b = ll_vec(pbase, yyy)
                    for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                               ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                        for cl_name, clv in [("gid", te.loc[m, "gid"].astype(str)),
                                             ("date", te.loc[m, "slate_date"].astype(str))]:
                            bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                            add_test(
                                id=f"HISTQ1|{spec}|{cell}|{metric}|{baseline}|{cl_name}",
                                part="hist", family=f"hist_q1_{metric}", kind="score",
                                fold=fname, group=spec, sport="NBA", market="total_live",
                                cell=cell, metric=metric, cluster=cl_name,
                                baseline=baseline, n=int(m.sum()),
                                n_games=int(te.loc[m, "gid"].nunique()),
                                n_dates=int(te.loc[m, "slate_date"].nunique()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p_value=bd["p_two"], status="ok",
                            )
                            summary_rows.append(dict(
                                fold=fname, spec=spec, cell=cell, metric=metric,
                                baseline=baseline, cluster=cl_name, n=int(m.sum()),
                                base_loss=fmt(float(bv), 6),
                                model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p=fmt(bd["p_two"], 5),
                            ))
        log(f"Q1 {fname}: train={len(tr)} test={len(te)} beta={b1l['b']:.3f} "
            f"a={b1l['a']:.2f} thr8_n={int((sh_arr>=8).sum())} thr12_n={int((sh_arr>=12).sum())}")
    return dict(model_names=model_names, folds=fold_info, mechanism=mech_rows,
                summary=summary_rows, coefs={k: len(v) for k, v in Q1_SPECS.items()})


# ---------------------------------------------------------------------------
# 2025-26 1H PBP panel: supplementary N1/N2 + F3 model training
# ---------------------------------------------------------------------------
def run_h1_supp(tr, hs, priors_full):
    log("=== NBA 2025-26 1H PBP panel: N1/N2 supplementary chronological WF ===")
    H1_BASE = list(dict.fromkeys(
        list(m507.NBA_H1_BASIC) + ["h1_efg", "h1_fta_rate", "h1_3pa_rate",
                                   "h1_fouls_poss", "h1_pace"]
        + ["d_struct_shock", "d_luck_shock", "d_luck_3p", "d_pace_shock",
           "d_ftr_shock", "d_struct_share", "f652_struct_share"]))
    H1_CASCADE_NEW = ["f652_poss_resid", "f652_foul_resid", "f652_ftr_shock",
                      "f652_fta_fga_shock", "f652_3p_pct", "f652_3p_luck_pct",
                      "f652_luck3_share", "f652_cascade_struct", "bonus_early_any",
                      "bonus_time_min", "bonus_q2_time_min", "bonus_count_h1",
                      "bonus_q2_both", "fouls_per_min_h1", "q2_fouls_delta",
                      "ft_after_bonus", "ft_after_bonus_share",
                      "f652_shock_x_bonus", "f652_shock_x_foulres", "f652_shock_x_pacers",
                      "f652_shock_x_ftrshock", "f652_shock_x_luck3", "f652_shock_x_struct",
                      "f652_ext12_x_bonus", "f652_ext12_x_foulres", "f652_ext12_x_cascade",
                      "f652_ext12_x_luck3", "f652_bonus_x_foulres", "f652_bonus_x_struct",
                      "f652_luck3_pct_x_ext12", "f652_ftrshock_x_ext12",
                      "f652_bonus_ft_share_x_shock", "f652_bonus_time_x_shock",
                      "f652_ext12", "f652_ext15"]
    H1_CRE_NEW = list(m507.NBA_MICRO) + list(m461.FEAT_NBA_FULL) + H1_BASE + H1_CASCADE_NEW
    H1_SPECS = {
        "F652_BASIC": ["h1_shock", "h1_shock_sq"],
        "F652_DECOMP": H1_BASE,
        "F652_CASCADE": list(dict.fromkeys(H1_BASE + H1_CASCADE_NEW)),
        "F652_CRE": list(dict.fromkeys(H1_CRE_NEW)),
    }
    model_names = list(H1_SPECS.keys())
    sig_cols = list(m507.NBA_SIG)
    dates = sorted(tr["date"].astype(str).unique().tolist())
    i1, i2 = int(0.55 * len(dates)), int(0.80 * len(dates))
    folds = [("N1", dates[:i1], dates[i1:i2]), ("N2", dates[:i2], dates[i2:])]
    supp_rows = []
    supp_meta = {}
    for fname, trd, ted in folds:
        trf = tr[tr["date"].isin(trd)].copy()
        tef = tr[tr["date"].isin(ted)].copy()
        assert set(trf["gid"]).isdisjoint(set(tef["gid"])), f"gid overlap H1 {fname}"
        pr = m507.fit_nba_decomp_priors(trf)
        trf = m507.add_nba_decomp(trf, pr)
        tef = m507.add_nba_decomp(tef, pr)
        trf = add_f652_1h_feats(trf, pr)
        tef = add_f652_1h_feats(tef, pr)
        b1c = m470.fit_static_t(trf["y_tot"].to_numpy(float))
        b1l = fit_b1_live_generic(trf)
        live_thr = b1l["a"] + b1l["b"] * tef["h1_shock"].to_numpy(float)
        yy_all = (tef["y_tot"].to_numpy(float) > live_thr).astype(float)
        p_b1c = tdist.sf(live_thr / float(b1c["sigma"]), float(b1c["df"]))
        p_b1l = tdist.sf((live_thr - (b1l["a"] + b1l["b"] * tef["h1_shock"].to_numpy(float)))
                         / b1l["sigma"], b1l["df"])
        for spec in model_names:
            fo = fit_generic_ls(trf, H1_SPECS[spec], sig_cols,
                                l2=1.0 if spec == "F652_BASIC" else 2.0)
            mu, sig, dfd = pred_generic_ls(fo, tef)
            p = tdist.sf((live_thr - mu) / sig, dfd)
            for cell, thr in [("ALL", 0), ("thr8", 8), ("thr12", 12), ("thr15", 15)]:
                m = np.ones(len(tef), bool) if thr == 0 else (tef["h1_shock"].to_numpy(float) >= thr)
                if int(m.sum()) < MIN_CELL_N:
                    continue
                yyy = yy_all[m]
                br_m = (p[m] - yyy) ** 2
                ll_m = ll_vec(p[m], yyy)
                for baseline, pb in [("B1_MARKET_CLOSE", p_b1c[m]),
                                     ("B1_LIVE_MARKET", p_b1l[m])]:
                    br_b = (pb - yyy) ** 2
                    ll_b = ll_vec(pb, yyy)
                    for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                               ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                        for cl_name, clv in [("gid", tef.loc[m, "gid"].astype(str)),
                                             ("date", tef.loc[m, "date"].astype(str))]:
                            bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                            add_test(
                                id=f"NBASUPP|{spec}|{fname}|{cell}|{metric}|{baseline}|{cl_name}",
                                part="nba_supp", family=f"nba_supp_{metric}", kind="score",
                                fold=f"{fname}_within_2025_26", group=spec, sport="NBA",
                                market="total_live", cell=cell, metric=metric,
                                cluster=cl_name, baseline=baseline, n=int(m.sum()),
                                n_games=int(tef.loc[m, "gid"].nunique()),
                                n_dates=int(tef.loc[m, "date"].nunique()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p_value=bd["p_two"], status="ok",
                            )
                            supp_rows.append(dict(
                                fold=fname, spec=spec, cell=cell, metric=metric,
                                baseline=baseline, cluster=cl_name, n=int(m.sum()),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p=fmt(bd["p_two"], 5),
                            ))
        log(f"H1 supp {fname}: train={len(trf)} test={len(tef)} "
            f"thr12_n={int((tef['h1_shock']>=12).sum())}")
    supp_meta = dict(
        n_train=int(len(tr)), dates_total=len(dates),
        folds=[dict(fold=f, n_train=int(tr["date"].isin(a).sum()),
                    n_test=int(tr["date"].isin(b).sum()),
                    test_dates=[b[0], b[-1]] if b else []) for f, a, b in folds],
        note=("NBA 2023-24/2024-25 1H PBP data are unavailable locally; N1/N2 chronological "
              "within-2025-26 is supplementary, not the F1/F2 gate. The F3 model is trained "
              "on the full 2025-26 1H PBP panel (as in FBQ-627)."),
    )
    return dict(specs={k: len(v) for k, v in H1_SPECS.items()},
                model_names=model_names, supp_meta=supp_meta, supp_rows=supp_rows), H1_SPECS


# ---------------------------------------------------------------------------
# F3 live Q3 panel + scoring/ROI/combo
# ---------------------------------------------------------------------------
def build_f3_652(fits_our, H1_SPECS, hr, qdf, priors):
    log("=== building 2026-27 F3 features (qlog pregame mapping + 1H PBP) ===")
    sq = hr.copy()
    sq["pair1"] = sq["home"] + sq["away"]
    sq["pair2"] = sq["away"] + sq["home"]
    byet = {k: v for k, v in sq.groupby("et")}
    gmap = {}
    for g in set(qdf["gid"].astype(str)):
        rest = str(g).split("|", 1)[1]
        tok = rest[:7]
        teams = rest[7:]
        cand = byet.get(tok)
        hit = []
        if cand is not None:
            hit = cand[(cand["pair1"] == teams) | (cand["pair2"] == teams)]["gid"].tolist()
        if hit:
            gmap[hit[0]] = g
    mt = qdf[qdf["series"] == "KXNBATOTAL"].copy()
    mt["dist"] = (mt["mid_yes"] - 0.5).abs()
    mt["rank"] = np.where(mt["mlr"] == 1, 0, 1)
    main_t = (mt.sort_values(["gid", "rank", "dist", "mtt"]).groupby("gid").first()
              .reset_index()[["gid", "line", "mid_yes", "mtt"]]
              .rename(columns={"line": "T_main", "mid_yes": "T_mid"}))
    ms_ = qdf[qdf["series"] == "KXNBASPREAD"].copy()
    ms_["dist"] = (ms_["mid_yes"] - 0.5).abs()
    ms_["rank"] = np.where(ms_["mlr"] == 1, 0, 1)
    main_s = (ms_.sort_values(["gid", "rank", "dist", "mtt"]).groupby("gid").first()
              .reset_index()[["gid", "line"]].rename(columns={"line": "S_main"}))
    g2s = {v: k for k, v in gmap.items()}
    qlog_t = main_t.copy()
    qlog_t["sgid"] = qlog_t["gid"].map(g2s)
    qlog_t = qlog_t.merge(main_s, on="gid", how="left")
    f3 = m461.build_f3_nba_raw()
    f3["gid"] = f3["gid"].astype(str)
    f3 = f3.merge(qlog_t[["sgid", "T_main", "S_main", "T_mid"]].rename(columns={"sgid": "gid"}),
                  on="gid", how="inner")
    f3["total_line"] = f3["T_main"]
    f3["spread_line"] = f3["S_main"]
    f3["neutral"] = 0.0
    f3 = m461.finalize_nba(f3)
    f3 = f3.merge(hr.drop(columns=["home_score", "away_score", "date", "home", "away"], errors="ignore"),
                  on="gid", how="inner")
    f3 = m470.add_nba_h1_feats(f3)
    f3 = m507.add_nba_decomp(f3, priors)
    f3 = add_f652_1h_feats(f3, priors)
    f3["sgid"] = f3["gid"].astype(str)
    for spec in fits_our:
        mu, sig, dfd = pred_generic_ls(fits_our[spec], f3)
        f3[f"mu_{spec}"] = mu
        f3[f"sig_{spec}"] = sig
        f3[f"df_{spec}"] = dfd
    log(f"F3 NBA feature rows={len(f3)} games={f3['gid'].nunique()} dates={f3['date'].nunique()} "
        f"mapped_qlog={len(qlog_t)}")
    return f3, gmap, qlog_t


def load_live_nba_p3_652(f3, qdf, extra_cols):
    log("=== loading live NBA forward real-ask TOTAL panel (earliest 3Q snapshot per event) ===")
    files = [
        REPO / "research/live_game/forward/2026-12-08/v1_forward_rows.jsonl.gz",
        REPO / "research/live_game/forward/2026-12-09/v1_forward_rows.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-10/ladder_rows_A_batch_aligned.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
        REPO / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz",
    ]
    frames = []
    src_counts = {}
    for f in files:
        if not Path(f).exists():
            continue
        d = pd.read_json(f, lines=True, compression="gzip")
        d = d[d["market"].astype(str).str.upper() == "TOTAL"].copy()
        if "side" not in d.columns:
            d["side"] = np.where(d["selection"].astype(str).str.lower() == "over", "YES", "NO")
            d["y"] = d["result"]
            d["ts"] = d["timestamp"]
        d["side"] = d["side"].astype(str).str.upper().str.strip()
        d["event_id"] = d["event_id"].astype(str)
        d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        d["y"] = pd.to_numeric(d["y"], errors="coerce")
        d["ts"] = pd.to_datetime(d["ts"], utc=True, errors="coerce")
        d["src"] = Path(f).parent.name if Path(f).parent.name not in ("ladder_2026-12-10", "ladder_2026-12-15") else Path(f).name
        key = (Path(f).parent.name + "__" + Path(f).name.replace(".jsonl.gz", "").replace(".jsonl", ""))
        src_counts[key] = int(d["event_id"].nunique())
        frames.append(d[["event_id", "line", "period", "sec_rem", "ts", "side", "ask", "y", "src"]])
    allr = pd.concat(frames, ignore_index=True)
    p3 = allr[allr["period"] == 3].copy()
    first = p3.groupby("event_id")["ts"].transform("min")
    snap = p3[p3["ts"] == first].copy()
    snap = snap[snap["ask"].notna() & (snap["ask"] > 0) & (snap["ask"] < 1) & snap["line"].notna()]
    snap = snap.drop_duplicates(["event_id", "line", "side", "ts"])
    piv = snap.pivot_table(index=["event_id", "line", "ts"], columns="side",
                           values=["ask", "y"], aggfunc="first").reset_index()
    piv.columns = ["_".join(c).strip("_") for c in piv.columns]
    piv = piv[piv["ask_YES"].notna() & piv["ask_NO"].notna()
              & piv["y_YES"].notna() & piv["y_NO"].notna()].copy()
    piv["spread"] = piv["ask_YES"] + piv["ask_NO"] - 1.0
    piv["mid_yes"] = (piv["ask_YES"] + (1.0 - piv["ask_NO"])) / 2.0
    n_before = len(piv)
    piv = piv[(piv["spread"] >= -1e-9) & (piv["spread"] <= SPREAD_MAX + 1e-9)].copy()
    piv["event_id"] = piv["event_id"].astype(str)
    piv["dmid"] = (piv["mid_yes"] - 0.5).abs()
    main_live = (piv.sort_values(["event_id", "dmid"]).groupby("event_id").first()
                 .reset_index()[["event_id", "line"]].rename(columns={"line": "live_main"}))
    piv = piv.merge(main_live, on="event_id", how="left")
    piv["alt_live"] = (piv["line"] - piv["live_main"]).abs() >= 2.0
    feat_cols = (["T_main", "S_main", "h1_shock", "h1_total", "h1_efg", "h1_fouls_poss",
                  "final_total", "d_struct_shock", "d_luck_shock", "d_luck_3p",
                  "d_struct_share", "micro_q2_pace_decel", "micro_ft_ge2_1h"]
                 + list(extra_cols)
                 + [c for c in f3.columns if c.startswith(("mu_", "sig_", "df_"))])
    feat_cols = list(dict.fromkeys([c for c in feat_cols if c in f3.columns]))
    evf = (f3[["gid", "date"] + feat_cols].drop_duplicates("gid")
           .rename(columns={"gid": "event_id", "date": "slate_date"}))
    piv = piv.merge(evf, on="event_id", how="inner")
    piv["delta_pregame"] = piv["line"] - piv["T_main"]
    piv["slate_date"] = piv["slate_date"].astype(str)
    legs = []
    for side in ("YES", "NO"):
        z = piv[["event_id", "slate_date", "line", "ask_YES", "ask_NO", "y_YES", "y_NO",
                 "mid_yes", "spread", "live_main", "alt_live", "delta_pregame"]
                + feat_cols].copy()
        z["side"] = side
        z["ask"] = z["ask_YES"] if side == "YES" else z["ask_NO"]
        z["y"] = z["y_YES"] if side == "YES" else z["y_NO"]
        legs.append(z)
    legs = pd.concat(legs, ignore_index=True)
    legs["gid"] = legs["event_id"]
    legs["date"] = legs["slate_date"]
    log(f"live P3: rows={len(snap):,} both-side={n_before} spread<=0.05 "
        f"events={piv['event_id'].nunique()} dates={piv['slate_date'].nunique()} "
        f"lines={len(piv)} legs={len(legs)}")
    return legs, dict(
        n_events=int(piv["event_id"].nunique()), n_dates=int(piv["slate_date"].nunique()),
        dates=sorted(piv["slate_date"].astype(str).unique().tolist()),
        n_lines=int(len(piv)), n_legs=int(len(legs)), source_event_counts=src_counts,
        rule="earliest period==3 timestamp per event; YES/NO pivot; spread<=0.05; "
             "real Kalshi asks; y notna/DNP excluded; ET slate_date",
    )


def run_f3(f3, legs, tr, priors, H1_SPECS, qdf):
    log("=== F3 NBA live Q3 scoring / taker ROI / combo ===")
    extra_cols = sorted(set(
        ["f652_poss_resid", "f652_foul_resid", "f652_ftr_shock", "f652_fta_fga_shock",
         "f652_3p_pct", "f652_3p_luck_pct", "f652_cascade_struct", "bonus_early_any",
         "bonus_time_min", "bonus_q2_time_min", "bonus_count_h1", "fouls_per_min_h1",
         "ft_after_bonus_share", "f652_shock_x_bonus", "f652_shock_x_foulres",
         "f652_shock_x_ftrshock", "f652_shock_x_luck3", "f652_pluck3_share",
         "f652_luck3_share", "f652_struct_share", "f652_ext12", "f652_ext15"])
    )
    extra_cols = [c for c in extra_cols if c in f3.columns]
    legs, live_meta = load_live_nba_p3_652(f3, qdf, extra_cols)
    legs = legs[legs["y"].notna() & legs["ask"].notna()].copy()
    legs = legs[legs["spread"].to_numpy(float) <= SPREAD_MAX + 1e-9].copy()
    legs["gid"] = legs["event_id"].astype(str)
    legs["date"] = legs["slate_date"].astype(str)
    model_names = list(H1_SPECS.keys())

    b1l_full = fit_b1_live_generic(tr)
    b1c_full = m470.fit_static_t(tr["y_tot"].to_numpy(float))
    main = legs[(legs["line"] == legs["live_main"]) & (legs["side"].astype(str) == "YES")].copy()
    main = main.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
    main["fee"] = kalshi_fee(main["ask"].to_numpy(float), TAKER)
    main["y"] = main["y"].astype(float)
    mid_p = main["mid_yes"].to_numpy(float)
    y = main["y"].to_numpy(float)
    line = main["line"].to_numpy(float)
    tmain = main["T_main"].to_numpy(float)
    hs = main["h1_shock"].to_numpy(float)
    p_b1l = tdist.sf((line - tmain - (b1l_full["a"] + b1l_full["b"] * hs))
                     / b1l_full["sigma"], b1l_full["df"])
    for spec in model_names:
        mu = main[f"mu_{spec}"].to_numpy(float)
        sig = main[f"sig_{spec}"].to_numpy(float)
        dfd = main[f"df_{spec}"].to_numpy(float)
        main[f"p_{spec}"] = tdist.sf((line - tmain - mu) / sig, dfd)

    f3_score_rows = []
    for cell, thr in [("ALL", 0), ("thr8", 8), ("thr10", 10), ("thr12", 12),
                      ("thr15", 15), ("thr18", 18)]:
        m = np.ones(len(main), bool) if thr == 0 else (hs >= thr)
        if int(m.sum()) < 5:
            continue
        yy = y[m]
        for spec in model_names:
            p = main.loc[m, f"p_{spec}"].to_numpy(float)
            br_m = (p - yy) ** 2
            ll_m = ll_vec(p, yy)
            rec = dict(cell=cell, thr=thr, spec=spec, n=int(m.sum()),
                       n_games=int(main.loc[m, "event_id"].nunique()),
                       n_dates=int(main.loc[m, "slate_date"].nunique()),
                       mean_mid_over=fmt(float(mid_p[m].mean()), 4),
                       actual_over_rate=fmt(float(yy.mean()), 4),
                       model_p_over=fmt(float(p.mean()), 4),
                       brier_mid=fmt(float(((mid_p[m] - yy) ** 2).mean()), 6),
                       ll_mid=fmt(float(ll_vec(mid_p[m], yy).mean()), 6),
                       brier_model=fmt(float(br_m.mean()), 6),
                       ll_model=fmt(float(ll_m.mean()), 6),
                       brier_b1live=fmt(float(((p_b1l[m] - yy) ** 2).mean()), 6))
            f3_score_rows.append(rec)
            if cell not in ("ALL", "thr12", "thr15"):
                continue
            for baseline, pb in [("KALSHI_MID", mid_p[m]), ("B1_LIVE_MARKET", p_b1l[m])]:
                br_b = (pb - yy) ** 2
                ll_b = ll_vec(pb, yy)
                for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                           ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                    for cl_name, clv in [("gid", main.loc[m, "event_id"].astype(str)),
                                         ("date", main.loc[m, "slate_date"].astype(str))]:
                        bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                        add_test(
                            id=f"F3NBA_SCORE|{spec}|{cell}|{metric}|{baseline}|{cl_name}",
                            part="f3", family=f"f3_score_{metric}", kind="score",
                            fold="F3", group=spec, sport="NBA", market="total_live",
                            cell=cell, metric=metric, cluster=cl_name,
                            baseline=baseline, n=int(m.sum()),
                            n_games=int(main.loc[m, "event_id"].nunique()),
                            n_dates=int(main.loc[m, "slate_date"].nunique()),
                            base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                            delta=fmt(bd["point"], 6),
                            ci=[fmt(x, 6) for x in bd["ci"]],
                            p_value=bd["p_two"], status="ok",
                        )

    alt = legs[(legs["alt_live"].astype(bool)) & (legs["side"].astype(str) == "YES")
               & (legs["ask"].astype(float).between(0.80, 0.92))].copy()
    for spec in model_names:
        alt[f"p_{spec}"] = tdist.sf(
            (alt["line"].to_numpy(float) - alt["T_main"].to_numpy(float)
             - alt[f"mu_{spec}"].to_numpy(float)) / alt[f"sig_{spec}"].to_numpy(float),
            alt[f"df_{spec}"].to_numpy(float))
    alt["y"] = alt["y"].astype(float)
    alt["fee"] = kalshi_fee(alt["ask"].to_numpy(float), TAKER)
    f3_alt_score_rows = []
    for cell, thr in [("ALL", 0), ("thr8", 8), ("thr12", 12)]:
        m = np.ones(len(alt), bool) if thr == 0 else (alt["h1_shock"].to_numpy(float) >= thr)
        if int(m.sum()) < MIN_CELL_N:
            continue
        yy_alt = alt.loc[m, "y"].to_numpy(float)
        mid_alt = alt.loc[m, "mid_yes"].to_numpy(float)
        for spec in model_names:
            p = alt.loc[m, f"p_{spec}"].to_numpy(float)
            br_m = (p - yy_alt) ** 2
            ll_m = ll_vec(p, yy_alt)
            pb = mid_alt
            br_b = (pb - yy_alt) ** 2
            ll_b = ll_vec(pb, yy_alt)
            f3_alt_score_rows.append(dict(
                cell=cell, spec=spec, n=int(m.sum()),
                n_games=int(alt.loc[m, "event_id"].nunique()),
                n_dates=int(alt.loc[m, "slate_date"].nunique()),
                avg_ask=fmt(float(alt.loc[m, "ask"].mean()), 4),
                actual_hit=fmt(float(yy_alt.mean()), 4),
                mean_mid=fmt(float(mid_alt.mean()), 4),
                model_p=fmt(float(p.mean()), 4),
                brier_mid=fmt(float(br_b.mean()), 6),
                brier_model=fmt(float(br_m.mean()), 6),
                ll_mid=fmt(float(ll_b.mean()), 6),
                ll_model=fmt(float(ll_m.mean()), 6),
            ))
            if cell not in ("ALL", "thr12"):
                continue
            for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                       ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                for cl_name, clv in [("gid", alt.loc[m, "event_id"].astype(str)),
                                     ("date", alt.loc[m, "slate_date"].astype(str))]:
                    bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                    add_test(
                        id=f"F3ALT_SCORE|{spec}|{cell}|{metric}|KALSHI_MID|{cl_name}",
                        part="f3", family=f"f3_alt_score_{metric}", kind="score",
                        fold="F3", group=spec, sport="NBA", market="total_live_alt_over",
                        cell=f"alt80_92_{cell}", metric=metric, cluster=cl_name,
                        baseline="KALSHI_MID", n=int(m.sum()),
                        n_games=int(alt.loc[m, "event_id"].nunique()),
                        n_dates=int(alt.loc[m, "slate_date"].nunique()),
                        base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                        delta=fmt(bd["point"], 6),
                        ci=[fmt(x, 6) for x in bd["ci"]],
                        p_value=bd["p_two"], status="ok",
                    )

    # ---- F3 taker ROI arms ----
    arms = []
    med_struct = float(np.nanmedian(tr["f652_struct_share"].to_numpy(float)))
    med_luck3 = float(np.nanmedian(tr["d_luck_3p"].to_numpy(float)))
    med_foulres = float(np.nanmedian(tr["f652_foul_resid"].to_numpy(float)))
    med_ftrshock = float(np.nanmedian(tr["f652_ftr_shock"].to_numpy(float)))
    med_paceres = float(np.nanmedian(tr["f652_poss_resid"].to_numpy(float)))

    def _add_roi_arm(zz, arm_type, model_tag, band, thr, tau, formal=True, force_id="", extra=None):
        if len(zz) < 5:
            return None
        zz = zz.copy()
        zz["profit"] = zz["y"].astype(float) - zz["ask"].astype(float) - zz["fee"].astype(float)
        zz["cost"] = zz["ask"].astype(float) + zz["fee"].astype(float)
        roi = float(zz["profit"].sum() / zz["cost"].sum())
        bg = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                      zz["event_id"].astype(str), B=B_BOOT, seed=next_seed())
        bd = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                      zz["slate_date"].astype(str), B=B_BOOT, seed=next_seed())
        rec = dict(arm_type=arm_type, model=model_tag, band=band, side="OVER",
                   thr=int(thr), tau=tau, n=int(len(zz)),
                   n_games=int(zz["event_id"].nunique()),
                   n_dates=int(zz["slate_date"].nunique()),
                   avg_ask=fmt(float(zz["ask"].mean()), 4),
                   hit_rate=fmt(float(zz["y"].astype(float).mean()), 4),
                   edge_mean=fmt(float(zz.get("edge", pd.Series(0.0, index=zz.index)).mean()), 4),
                   roi=fmt(roi, 5),
                   ci_gid=[fmt(x, 5) for x in bg["ci"]], p_gid=bg["p_two"],
                   p_gid_pos=bg["p_pos"],
                   ci_date=[fmt(x, 5) for x in bd["ci"]], p_date=bd["p_two"],
                   p_date_pos=bd["p_pos"],
                   fee_rule="ceil(0.07*p*(1-p)*100)/100")
        if extra:
            rec.update(extra)
        arms.append(rec)
        if formal and len(zz) >= MIN_CELL_N:
            arm_id = force_id or f"{arm_type}_{model_tag}_{band}_thr{thr}_tau{tau}"
            for cl_name, b, ncl, clv in [("gid", bg, int(zz["event_id"].nunique()), zz["event_id"]),
                                         ("date", bd, int(zz["slate_date"].nunique()), zz["slate_date"])]:
                add_test(
                    id=f"F3NBA_ROI|{arm_id}|{cl_name}",
                    part="f3", family="f3_taker_roi", kind="roi", fold="F3",
                    group=model_tag, sport="NBA", market="total_live",
                    cell=band, side="OVER", liquidity="taker",
                    metric="roi_taker", cluster=cl_name, arm=arm_id,
                    n=int(len(zz)), n_games=int(zz["event_id"].nunique()),
                    n_dates=int(zz["slate_date"].nunique()),
                    avg_price=fmt(float(zz["ask"].mean()), 5),
                    hit_rate=fmt(float(zz["y"].astype(float).mean()), 5),
                    roi=fmt(roi, 5), ci=[fmt(x, 5) for x in b["ci"]],
                    p_value=b["p_pos"], status="ok",
                )
        return rec

    main_band = main[main["ask"].astype(float).between(0.50, 0.65)].copy()
    for thr in [0, 8, 12]:
        zz = main_band if thr == 0 else main_band[main_band["h1_shock"].to_numpy(float) >= thr]
        _add_roi_arm(zz, "threshold", "none", "main_over_50_65", thr, 0.0,
                     formal=True, force_id=f"MAIN_THR{thr}")
    alt_band = alt[alt["ask"].astype(float).between(0.80, 0.92)].copy()
    for thr in [0, 8, 12]:
        zz = alt_band if thr == 0 else alt_band[alt_band["h1_shock"].to_numpy(float) >= thr]
        _add_roi_arm(zz, "threshold", "none", "alt_over_80_92", thr, 0.0,
                     formal=True, force_id=f"ALT_THR{thr}")
    for spec in ["F652_CASCADE", "F652_CRE"]:
        for band_name, base_df in [("main_over_50_65", main_band), ("alt_over_80_92", alt_band)]:
            if len(base_df) == 0:
                continue
            zz_base = base_df.copy()
            zz_base["fee"] = kalshi_fee(zz_base["ask"].to_numpy(float), TAKER)
            zz_base["edge"] = zz_base[f"p_{spec}"].to_numpy(float) - zz_base["ask"].to_numpy(float) - zz_base["fee"].to_numpy(float)
            for thr in [0, 8, 12]:
                zz = zz_base[(zz_base["edge"] >= 0.03)
                             & (zz_base["ask"] >= 0.05) & (zz_base["ask"] <= 0.95)
                             & (zz_base["mid_yes"] >= 0.05) & (zz_base["mid_yes"] <= 0.95)]
                if thr > 0:
                    zz = zz[zz["h1_shock"].to_numpy(float) >= thr]
                _add_roi_arm(zz, "model_edge", spec, band_name, thr, 0.03,
                             formal=True, force_id=f"EDGE_{spec}_{band_name}_thr{thr}")
    # decomposition / foul-cascade regime arms (causal train medians)
    for band_name, base_df in [("main_over_50_65", main_band), ("alt_over_80_92", alt_band)]:
        if len(base_df) == 0:
            continue
        masks = {
            "struct_hi": base_df["f652_struct_share"].to_numpy(float) >= med_struct,
            "struct_lo": base_df["f652_struct_share"].to_numpy(float) < med_struct,
            "luck3_lo": base_df["d_luck_3p"].to_numpy(float) < med_luck3,
            "luck3_hi": base_df["d_luck_3p"].to_numpy(float) >= med_luck3,
            "foulres_hi": base_df["f652_foul_resid"].to_numpy(float) >= med_foulres,
            "foulres_lo": base_df["f652_foul_resid"].to_numpy(float) < med_foulres,
            "ftrshock_hi": base_df["f652_ftr_shock"].to_numpy(float) >= med_ftrshock,
            "paceres_hi": base_df["f652_poss_resid"].to_numpy(float) >= med_paceres,
            "bonus_early": base_df["bonus_early_any"].to_numpy(float) >= 0.5,
            "bonus_no": base_df["bonus_early_any"].to_numpy(float) < 0.5,
        }
        for rname, mask in masks.items():
            for thr in [0, 8]:
                zz = base_df[mask]
                if thr > 0:
                    zz = zz[zz["h1_shock"].to_numpy(float) >= thr]
                _add_roi_arm(zz, "regime", rname, band_name, thr, 0.0,
                             formal=True, force_id=f"REG_{rname}_{band_name}_thr{thr}")
    # combined cascade arm: structural/foul continuation + low 3PT luck
    for band_name, base_df in [("main_over_50_65", main_band), ("alt_over_80_92", alt_band)]:
        if len(base_df) == 0:
            continue
        for rname, mask in [
            ("cascade_luck3lo", (base_df["f652_struct_share"].to_numpy(float) >= med_struct)
             & (base_df["d_luck_3p"].to_numpy(float) < med_luck3)),
            ("cascade_bonus", (base_df["bonus_early_any"].to_numpy(float) >= 0.5)
             & (base_df["f652_foul_resid"].to_numpy(float) >= med_foulres)),
            ("cascade_ftrhi", (base_df["f652_ftr_shock"].to_numpy(float) >= med_ftrshock)
             & (base_df["d_luck_3p"].to_numpy(float) < med_luck3)),
        ]:
            for thr in [0, 8]:
                zz = base_df[mask]
                if thr > 0:
                    zz = zz[zz["h1_shock"].to_numpy(float) >= thr]
                _add_roi_arm(zz, "regime", rname, band_name, thr, 0.0,
                             formal=True, force_id=f"REG_{rname}_{band_name}_thr{thr}")

    # ---- Combo study: independent product & Gaussian copula (F3 alt-OVER pairs) ----
    combo = dict(rows=[], rho_train=None, n_pairs=0, n_dates=0)
    try:
        r_tr = tr["y_tot"].to_numpy(float) - (b1l_full["a"] + b1l_full["b"] * tr["h1_shock"].to_numpy(float))
        tr_tmp = tr[["date", "gid"]].copy()
        tr_tmp["r"] = r_tr
        pairs_r = []
        for dt, g in tr_tmp.groupby("date", sort=True):
            vals = g["r"].to_numpy(float)
            if len(vals) >= 2:
                for i in range(min(len(vals), 12)):
                    pairs_r.append((vals[i], vals[(i + 1) % len(vals)]))
        if len(pairs_r) >= 10:
            pa = np.array([p[0] for p in pairs_r], float)
            pb_ = np.array([p[1] for p in pairs_r], float)
            rho_train = float(np.corrcoef(pa, pb_)[0, 1])
            if not np.isfinite(rho_train):
                rho_train = 0.0
            rho_train = max(-0.5, min(0.5, rho_train))
        else:
            rho_train = 0.0
        combo["rho_train"] = fmt(rho_train, 5)
        spec_c = "F652_CASCADE"
        ev_best = alt_band.sort_values(["event_id", "ask"]).copy()
        ev_best["ed"] = ev_best[f"p_{spec_c}"] - ev_best["ask"]
        ev_best = ev_best.sort_values(["ed"], ascending=False).drop_duplicates("event_id")
        ev_best = ev_best.sort_values(["slate_date", "event_id"])
        combo_pairs = []
        for dt, g in ev_best.groupby("slate_date", sort=True):
            ids = g["event_id"].tolist()
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    combo_pairs.append((dt, g.iloc[i], g.iloc[j]))
        if combo_pairs:
            yy_j = np.array([float(r1["y"]) * float(r2["y"]) for _, r1, r2 in combo_pairs], float)
            p1 = np.array([float(r1[f"p_{spec_c}"]) for _, r1, r2 in combo_pairs], float)
            p2 = np.array([float(r2[f"p_{spec_c}"]) for _, r1, r2 in combo_pairs], float)
            m1 = np.array([float(r1["mid_yes"]) for _, r1, r2 in combo_pairs], float)
            m2 = np.array([float(r2["mid_yes"]) for _, r1, r2 in combo_pairs], float)
            p_ind = np.clip(p1 * p2, 1e-6, 1 - 1e-6)
            p_mid = np.clip(m1 * m2, 1e-6, 1 - 1e-6)
            p_cop = _gauss_copula_joint(p1, p2, rho_train)
            p_cut = np.clip(p_ind / H29_RFQ_CUT, 1e-6, 1 - 1e-6)
            dates_j = np.array([dt for dt, _, _ in combo_pairs])
            gid_j = np.array([f"{r1['event_id']}|{r2['event_id']}" for _, r1, r2 in combo_pairs])
            combo["n_pairs"] = int(len(yy_j))
            combo["n_dates"] = int(len(set(dates_j)))
            combo["hit_rate"] = fmt(float(yy_j.mean()), 4)
            combo["rows"] = [
                ["independent_product", fmt(float(((p_ind - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_ind, yy_j).mean()), 6)],
                ["gaussian_copula", fmt(float(((p_cop - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_cop, yy_j).mean()), 6)],
                ["kalshi_mid_product", fmt(float(((p_mid - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_mid, yy_j).mean()), 6)],
                ["independent_product_h29cut", fmt(float(((p_cut - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_cut, yy_j).mean()), 6)],
            ]
            for metric, dv, bv, mv in [
                ("brier", (p_cop - yy_j) ** 2 - (p_mid - yy_j) ** 2,
                 ((p_mid - yy_j) ** 2).mean(), ((p_cop - yy_j) ** 2).mean()),
                ("logloss", ll_vec(p_cop, yy_j) - ll_vec(p_mid, yy_j),
                 ll_vec(p_mid, yy_j).mean(), ll_vec(p_cop, yy_j).mean()),
            ]:
                for cl_name, clv in [("gid", gid_j), ("date", dates_j)]:
                    bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                    add_test(
                        id=f"F3COMBO_SCORE|{spec_c}|ALL|{metric}|KALSHI_MID_PROD|{cl_name}",
                        part="f3", family=f"f3_combo_{metric}", kind="score",
                        fold="F3", group=f"{spec_c}_COMBO", sport="NBA",
                        market="total_live_alt_over_combo", cell="alt80_92_ALL",
                        metric=metric, cluster=cl_name, baseline="KALSHI_MID_PROD",
                        n=int(len(yy_j)), n_games=int(len(yy_j)), n_dates=int(len(set(dates_j))),
                        base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                        delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                        p_value=bd["p_two"], status="ok",
                    )
    except Exception as e:
        combo = dict(error=str(e), rows=[], n_pairs=0, n_dates=0)

    log(f"NBA F3 live panel: events={live_meta.get('n_events')} dates={live_meta.get('n_dates')} "
        f"main_rows={len(main)} alt_band={len(alt_band)} arms={len(arms)} combo_pairs={combo.get('n_pairs')} "
        f"tests={len(TESTS)}")
    legs_primary = main_band[[
        "event_id", "slate_date", "line", "side", "h1_shock", "T_main", "y", "ask",
        "mu_F652_CASCADE", "sig_F652_CASCADE", "df_F652_CASCADE"
    ]].copy() if len(main_band) >= 10 else main[[
        "event_id", "slate_date", "line", "side", "h1_shock", "T_main", "y", "ask",
        "mu_F652_CASCADE", "sig_F652_CASCADE", "df_F652_CASCADE"
    ]].copy()
    return dict(
        f3="dummy", f3_live=live_meta, f3_score_rows=f3_score_rows,
        f3_alt_score_rows=f3_alt_score_rows, arms=arms,
        main_n=int(len(main)), main_band_n=int(len(main_band)),
        alt_band_n=int(len(alt_band)), combo=combo,
        b1_live_full={k: fmt(v, 5) for k, v in b1l_full.items()},
        b1_close_full={"sigma": fmt(float(b1c_full["sigma"]), 5),
                       "df": fmt(float(b1c_full["df"]), 4)},
        decomp_medians=dict(struct_share=fmt(med_struct, 4),
                            luck3=fmt(med_luck3, 4),
                            foulres=fmt(med_foulres, 4),
                            ftrshock=fmt(med_ftrshock, 4),
                            paceres=fmt(med_paceres, 4)),
        model_names=model_names,
        _legs_primary=legs_primary,
    )


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (guardrail 3, diagnostic only)
# ---------------------------------------------------------------------------
def run_maker(sh):
    log("=== maker fill-conditional simulation (shadow_sim.parquet) ===")
    cells = [
        ("ALL", sh),
        ("NBA_ALL", sh[sh["sport"].astype(str) == "NBA"]),
        ("NBA_TOTAL", sh[(sh["sport"].astype(str) == "NBA") &
                         (sh["series"].astype(str) == "KXNBATOTAL")]),
        ("NBA_TOTAL_YES_50_65", sh[(sh["sport"].astype(str) == "NBA") &
                                   (sh["series"].astype(str) == "KXNBATOTAL") &
                                   (sh["side"].astype(str).str.lower() == "yes") &
                                   (pd.to_numeric(sh["ask"], errors="coerce").between(0.50, 0.65))]),
        ("NBA_TOTAL_YES_80_92", sh[(sh["sport"].astype(str) == "NBA") &
                                   (sh["series"].astype(str) == "KXNBATOTAL") &
                                   (sh["side"].astype(str).str.lower() == "yes") &
                                   (pd.to_numeric(sh["ask"], errors="coerce").between(0.80, 0.92))]),
    ]
    out_cells = []
    for name, df in cells:
        if len(df) < 10:
            out_cells.append(dict(cell=name, n=int(len(df)), status="empty_or_too_small"))
            continue
        for policy, lcol, fcol in [("bid", "L_bid", "fill_bid"),
                                   ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(df, lcol, fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            bg = st["ci_gid"]
            bdt = st["ci_date"]
            rec = dict(
                cell=name, policy=policy, n=int(pt.get("n", len(df))),
                n_fill=int(pt.get("n_fill", 0)),
                n_games=int(pt.get("n_games", 0) or 0),
                n_dates=int(pt.get("n_dates", 0) or 0),
                fill_rate=fmt(pt.get("fill_rate"), 5),
                y_all=fmt(pt.get("y_all"), 5),
                y_fill=fmt(pt.get("y_fill"), 5),
                adverse_vs_all=fmt(pt.get("adverse_vs_all"), 5),
                adverse_vs_unfilled=fmt(pt.get("adverse_vs_unfilled"), 5),
                roi_fill_ceil=fmt(pt.get("roi_fill_ceil"), 5),
                roi_uncond_ceil=fmt(pt.get("roi_uncond_ceil"), 5),
                ci_fill_gid=[fmt(x, 5) for x in (bg.get("y_fill") or [None, None])],
                ci_fill_date=[fmt(x, 5) for x in (bdt.get("y_fill") or [None, None])],
                p_roi_fill_pos=bg.get("p_roi_fill_pos"),
                edge_cents_fill=fmt(pt.get("edge_cents_fill"), 5),
            )
            out_cells.append(rec)
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    res = dict(
        shadow_rows_total=int(len(sh)), n_dates=int(len(dates)), dates=dates,
        gate_eligible_dates=bool(len(dates) >= 15),
        has_kxnbatotal=bool((sh["series"].astype(str) == "KXNBATOTAL").sum() > 0),
        cells=out_cells,
        note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
              "fbq404_work/shadow_sim.parquet; strict min ask <= L crossing; B=2000 "
              "gid/date bootstrap; maker fee 0.0175 ceil; E[y|ask_crosses_bid_pretip] "
              "fill-conditional adverse selection reported. Cache has 10 ET dates (<15) "
              "and no KXNBATOTAL rows -> diagnostic only; no maker ROI/EDGE claim."),
    )
    log(f"maker sim cells={len(out_cells)} shadow_dates={len(dates)} "
        f"has_kxnbatotal={res['has_kxnbatotal']}")
    return res


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 main-line Over arm)
# ---------------------------------------------------------------------------
def run_frozen(legs):
    log("=== frozen_evaluator + blind_recompute on primary F3 live Over arm ===")
    out = dict(status="not_run", variant="F3_LIVE_MAIN_OVER_0.50_0.65_NBA652_CASCADE")
    tmp_csv = WORK / "fbq652_tmp_preds.csv"
    tmp_claim = WORK / "fbq652_tmp_claim.json"
    tmp_eval = WORK / "fbq652_tmp_eval.json"
    try:
        zz = legs.copy()
        zz = zz.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
        p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                          - zz["mu_F652_CASCADE"].to_numpy(float))
                         / zz["sig_F652_CASCADE"].to_numpy(float),
                         zz["df_F652_CASCADE"].to_numpy(float))
        zz["p_model"] = p_yes
        pred = pd.DataFrame({
            "outcome": zz["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": zz["ask"].astype(float).to_numpy(),
            "p_model": np.clip(zz["p_model"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            "date": zz["slate_date"].astype(str).to_numpy(),
            "gid": zz["event_id"].astype(str).to_numpy(),
            "split": "F3_TEST",
            "line": zz["line"].astype(str).to_numpy(),
            "side": zz["side"].astype(str).to_numpy(),
            "ticker": zz["event_id"].astype(str).to_numpy(),
            "series": "KXNBATOTAL",
        })
        out["preds_rows"] = int(len(pred))
        if len(pred) < 10:
            out["status"] = "insufficient_rows"
            return out
        pred.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", out["variant"],
               "--family", "fbq652_live_q3_over_continuation",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", str(tmp_eval)]
        cp = subprocess.run(cmd, capture_output=True, text=True)
        out["frozen_exit"] = int(cp.returncode)
        if cp.returncode != 0 or not tmp_eval.exists():
            out["status"] = "frozen_failed"
            out["stderr"] = (cp.stderr or cp.stdout)[-1000:]
            return out
        raw = json.loads(tmp_eval.read_text())
        met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
        keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                "roi_one_contract_post_fee", "p_value_roi_post_fee_le0"]
        out["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        claimed = {k: out["metrics"].get(k) for k in
                   ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                   if out["metrics"].get(k) is not None}
        tmp_claim.write_text(json.dumps(sanitize(claimed), indent=2))
        bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "10",
                "--liquidity", "taker", "--fee-series", "standard",
                "--stake", "contract", "--json"]
        bp = subprocess.run(bcmd, capture_output=True, text=True)
        out["blind_exit"] = int(bp.returncode)
        try:
            bj = json.loads(bp.stdout) if bp.stdout.strip().startswith("{") else None
        except Exception:
            bj = None
        if bj is None:
            out["blind"] = {"result": "UNPARSED", "stdout_tail": bp.stdout[-600:],
                            "stderr_tail": bp.stderr[-300:]}
        else:
            out["blind"] = {k: bj.get(k) for k in
                            ["result", "tol", "n_recomputed", "split", "comparisons",
                             "notes", "promotion_edge", "brier_skill_vs_market"]
                            if k in bj}
        out["status"] = "ok" if out["frozen_exit"] == 0 else "frozen_failed"
        log(f"frozen status={out['status']} metrics_n={out['metrics'].get('n')} "
            f"blind={(out.get('blind') or {}).get('result')}")
    except Exception as e:
        out["status"] = "error"
        out["error"] = str(e)
        log(f"frozen error: {e}")
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                if Path(pth).exists():
                    Path(pth).unlink()
            except Exception:
                pass
        for pth in WORK.glob("fbq652_*preds*.csv"):
            try:
                Path(pth).unlink()
            except Exception:
                pass
    return out


# ---------------------------------------------------------------------------
# Multiplicity + gates
# ---------------------------------------------------------------------------
def score_cell_passes(tests, fold, spec, cell, include_part="hist"):
    ts = [t for t in tests if t.get("part") == include_part and t.get("fold") == fold
          and t.get("group") == spec and t.get("cell") == cell
          and t.get("kind") == "score" and t.get("status") == "ok"]
    if not ts:
        return False, 0, 0
    pass_n = 0
    for t in ts:
        d = t.get("delta")
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        if d is not None and ci[1] is not None and q is not None:
            if d < 0 and ci[1] < 0 and q <= 0.05:
                pass_n += 1
    return pass_n == len(ts), pass_n, len(ts)


def apply_mult_and_gates(res_q1, res_h1, res_nba, maker, frozen, coverage):
    log("=== multiplicity (BH/Holm) + gates ===")
    pvals = [t.get("p_value") for t in TESTS]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = fmt(qb, 6) if np.isfinite(qb) else None
        t["q_holm"] = fmt(qh, 6) if np.isfinite(qh) else None
    n_tests = len(TESTS)
    n_bh = int(np.nansum(np.asarray(qbh) <= 0.05))
    n_holm = int(np.nansum(np.asarray(qholm) <= 0.05))

    # primary historical Q1 gate: Q1_FOUL at thr8 (both folds), all tests pass
    hist_f1, hf1_n, hf1_tot = score_cell_passes(TESTS, "F1", "Q1_FOUL", "thr8")
    hist_f2, hf2_n, hf2_tot = score_cell_passes(TESTS, "F2", "Q1_FOUL", "thr8")
    hist_any = []
    for f in ["F1", "F2"]:
        for spec in res_q1["model_names"]:
            for cell in ["ALL", "thr8", "thr12", "thr15", "foul_hi", "foul_lo",
                         "foulshock_hi", "bonus_hi", "reb_hi"]:
                ok, npass, ntot = score_cell_passes(TESTS, f, spec, cell)
                if npass > 0:
                    hist_any.append(dict(fold=f, spec=spec, cell=cell,
                                         pass_all=ok, n_pass=npass, n_total=ntot))
    hist_full = []
    for f in ["F1", "F2"]:
        for spec in ["Q1_BASIC", "Q1_FOUL", "Q1_PRE", "Q1_CRE"]:
            ok, npass, ntot = score_cell_passes(TESTS, f, spec, "ALL")
            hist_full.append(dict(fold=f, spec=spec, pass_all=ok,
                                  n_pass=npass, n_total=ntot))
    # supplementary H1 pass summary (diagnostic, not F1/F2 gate)
    supp_any = []
    for f in ["N1_within_2025_26", "N2_within_2025_26"]:
        for spec in res_h1["model_names"]:
            for cell in ["ALL", "thr8", "thr12", "thr15"]:
                ok, npass, ntot = score_cell_passes(TESTS, f, spec, cell, include_part="nba_supp")
                if npass > 0:
                    supp_any.append(dict(fold=f, spec=spec, cell=cell,
                                         pass_all=ok, n_pass=npass, n_total=ntot))

    # F3 score pass vs BOTH KALSHI_MID and B1_LIVE_MARKET
    f3_score_cells = []
    for spec in res_nba["model_names"]:
        for cell in ["ALL", "thr12", "thr15"]:
            ts = [t for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score"
                  and t.get("group") == spec and t.get("cell") == cell and t.get("fold") == "F3"]
            if not ts:
                continue
            bases = {t.get("baseline") for t in ts}
            npass = 0
            for t in ts:
                ci2 = t.get("ci") or [None, None]
                if (t.get("delta") is not None and ci2[1] is not None
                        and t.get("q_bh") is not None
                        and t["delta"] < 0 and ci2[1] < 0 and t["q_bh"] <= 0.05):
                    npass += 1
            beats_both = bool("KALSHI_MID" in bases and "B1_LIVE_MARKET" in bases
                              and npass == len(ts))
            f3_score_cells.append(dict(spec=spec, cell=cell, pass_all=bool(npass == len(ts)),
                                       beats_both=beats_both, n_pass=int(npass),
                                       n_total=int(len(ts))))
    f3_score_pass = any(r["beats_both"] for r in f3_score_cells)
    f3_mid_any = any((t.get("baseline") == "KALSHI_MID" and t.get("delta") is not None
                      and (t.get("ci") or [0, 0])[1] is not None
                      and t["delta"] < 0 and t["ci"][1] < 0
                      and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                     for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score")

    # F3 taker ROI pass: any arm both cluster tests positive CI>0 q<=0.05
    roi_by_arm = {}
    for t in TESTS:
        if t.get("part") == "f3" and t.get("kind") == "roi":
            roi_by_arm.setdefault(t.get("arm"), []).append(t)
    roi_pass_arms = []
    for arm, ts in roi_by_arm.items():
        ok = True
        for t in ts:
            ci2 = t.get("ci") or [None, None]
            if not (t.get("roi") is not None and t["roi"] > 0 and ci2[0] is not None
                    and ci2[0] > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05):
                ok = False
        if ok and len(ts) >= 2:
            roi_pass_arms.append(dict(arm=arm, n=ts[0].get("n"),
                                      n_dates=ts[0].get("n_dates"),
                                      roi=ts[0].get("roi"),
                                      q_bh=ts[0].get("q_bh"), ci=ts[0].get("ci")))
    f3_taker_pass = bool(len(roi_pass_arms) > 0)

    maker_pass = False
    if maker.get("gate_eligible_dates") and maker.get("has_kxnbatotal"):
        maker_pass = False  # no KXNBATOTAL rows -> cannot certify
    as_reduction_pass = False
    hist_pass = bool(hist_f1 and hist_f2)
    f3_dates = int(res_nba["f3_live"].get("n_dates") or 0)
    f3_coverage_ok = bool(f3_dates >= 15 and coverage.get("full_f3_coverage_gate"))
    EDGE = bool(hist_pass and f3_coverage_ok and (f3_taker_pass or maker_pass))
    DEPLOYABLE_FIX = bool(hist_pass and f3_coverage_ok and (f3_score_pass or as_reduction_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(
        hist_primary_spec="Q1_FOUL", hist_primary_cell="thr8",
        hist_F1_pass=bool(hist_f1), hist_F1_tests_passed=f"{hf1_n}/{hf1_tot}",
        hist_F2_pass=bool(hist_f2), hist_F2_tests_passed=f"{hf2_n}/{hf2_tot}",
        hist_both_folds_pass=hist_pass,
        hist_any_conditional_passing=hist_any,
        hist_full_universe=hist_full,
        nba_supp_any_passing=supp_any,
        f3_score_pass=bool(f3_score_pass), f3_score_cells=f3_score_cells,
        f3_kalshi_mid_any_pass=bool(f3_mid_any),
        f3_taker_roi_pass=bool(f3_taker_pass), f3_roi_passing_arms=roi_pass_arms,
        f3_coverage_full_gate=bool(coverage.get("full_f3_coverage_gate")),
        f3_live_panel_dates=f3_dates,
        maker_pass=bool(maker_pass),
        maker_gate_eligible_dates=bool(maker.get("gate_eligible_dates")),
        maker_has_kxnbatotal=bool(maker.get("has_kxnbatotal")),
        as_reduction_pass=bool(as_reduction_pass),
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        gate_note=("EDGE requires F1+F2 beat BOTH B1 baseline and live-market baseline AND "
                   "positive F3 taker/maker ROI on 15+ ET dates (clustered CI>0, BH q<=0.05); "
                   "DEPLOYABLE FIX requires F1+F2 beat both AND F3 Brier/log-loss or AS "
                   "reduction (BH q<=0.05). F3 score is vs Kalshi mid AND B1_LIVE_MARKET. "
                   "Maker sim is diagnostic only (shadow 10 ET dates <15; no KXNBATOTAL). "
                   "Historical F1/F2 use the Q1 early-continuation proxy because 2023-25 1H "
                   "PBP is unavailable; Kalshi historical NBA totals do not exist locally."),
    )
    mult = dict(
        n_formal_tests=n_tests, n_bh_q_le_05=n_bh, n_holm_q_le_05=n_holm,
        method=("two-sided cluster bootstrap p for score; one-sided p (P(ROI<=0)) "
                "for ROI; BH and Holm applied across all formal cells."),
    )
    log(f"multiplicity tests={n_tests} bh<=0.05={n_bh} holm<=0.05={n_holm} "
        f"histF1={hist_f1} histF2={hist_f2} f3score={f3_score_pass} "
        f"f3taker={f3_taker_pass} verdict={verdict}")
    return gates, mult


# ---------------------------------------------------------------------------
# Report / MASTER append / cleanup
# ---------------------------------------------------------------------------
def write_outputs(result):
    r = sanitize(result)
    OUT_JSON.write_text(json.dumps(r, indent=2, allow_nan=False), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")
    g = r["gates"]
    cov = r["coverage"]
    q1 = r["q1_hist"]
    h1 = r["h1_supp"]
    nb = r["nba_f3"]
    mk = r["maker_sim"]
    fe = r["frozen_evaluator"]
    bl = r.get("blind_recompute")
    L = []
    A = L.append
    A("# FBQ-652 (FBQ-627 Child #1): NBA-Native Historical PBP (2023-26) + F3 Live Q3 "
      "Over-Continuation & Early-Bonus Foul-Cascade Decomposition")
    A("")
    A(f"**Verdict: {g['verdict']}**")
    A("")
    A("## 0. Bottom line")
    A("")
    A(f"- The NBA-only hypothesis was tested on a full 3-season NBA-native Q1 "
      f"early-continuation panel ({q1['q1_cov']['n_model_rows']:,} games, 2023-24..2025-26) "
      f"and the Dec-2026 live Q3 real-ask F3 panel ({nb['f3_live'].get('n_events')} events, "
      f"{nb['f3_live'].get('n_dates')} ET slate dates).")
    A(f"- Historical data constraint: full 1H PBP for 2023-24 and 2024-25 is unavailable "
      f"locally (offloaded). F1/F2 therefore use the NBA-native Q1 scoring + team-foul + "
      f"bonus-attainment proxy; direct 1H PBP decomposition (including early-bonus timing "
      f"and 3PT-luck residual) is tested chronologically within 2025-26 (N1/N2, supplementary) "
      f"and trained on full 2025-26 for F3, as in FBQ-627.")
    A(f"- Primary historical model `{g['hist_primary_spec']}` at `{g['hist_primary_cell']}`: "
      f"F1 pass={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}), "
      f"F2 pass={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}) vs BOTH B1_MARKET_CLOSE "
      f"and B1_LIVE_MARKET. `hist_both_folds_pass={g['hist_both_folds_pass']}`.")
    A(f"- F3 live real-ask panel: score pass vs BOTH Kalshi mid and B1_LIVE_MARKET="
      f"{g['f3_score_pass']}; taker ROI (main-line OVER 0.50-0.65 and alt-OVER 0.80-0.92 "
      f"plus foul-cascade regime arms) pass={g['f3_taker_roi_pass']}; "
      f"passing arms={len(g['f3_roi_passing_arms'])}.")
    A(f"- Maker simulation ran via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
      f"and is diagnostic only (10 ET dates <15, no KXNBATOTAL); no maker ROI claim is made.")
    A("")
    A("## 1. Coverage and CoS-064 guardrails")
    A("")
    A(f"- quote_time_log: rows={cov['quote_time_log']['rows']:,}, unique_legs="
      f"{cov['quote_time_log']['unique_legs']:,}, unique_games={cov['quote_time_log']['unique_games']:,}, "
      f"ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}.."
      f"{cov['quote_time_log']['date_max']}). results.jsonl rows={cov['results_jsonl']['n_rows']:,}, "
      f"settled dates={cov['results_jsonl']['unique_settled_dates']}. Full F3 coverage gate="
      f"{cov['full_f3_coverage_gate']}.")
    A(f"- `{BAN_SOURCE}` rows total={r['guardrails']['translated_main_fair_rows_total']}; "
      f"rows used=0. Real-vig `consensus_main` / `book_contract` and real Kalshi asks only; "
      f"spread<=0.05; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; DNP excluded.")
    A(f"- ET slate_date joins everywhere (UTC -> America/New_York); Nov 28-29 excluded; "
      f"zero gid overlap between train/test folds asserted.")
    A(f"- Shadow cache audit: rows={r['shadow_audit']['rows']}, dates={r['shadow_audit']['n_dates']}, "
      f"has KXNBATOTAL={r['shadow_audit']['has_kxnbatotal']}.")
    A("")
    A("## 2. NBA historical Q1 early-continuation panel (2023-26)")
    A("")
    A(f"- Panel: rows={q1['q1_cov']['n_model_rows']:,} "
      f"({q1['q1_cov']['model_season_counts']}); Q1 points+fouls coverage="
      f"{q1['q1_cov']['n_q1_both']}/{q1['q1_cov']['n_games']} games.")
    for fn, fi in q1["folds"].items():
        A(f"- {fn}: train={fi['n_train']} ({fi['train_seasons']}) -> test={fi['n_test']} "
          f"({fi['test_season']}); B1_LIVE a={fi['b1_live']['a']}, b={fi['b1_live']['b']}, "
          f"sigma={fi['b1_live']['sigma']}; B1_CLOSE sigma={fi['b1_close']['sigma']}.")
    A("")
    A("Primary model `Q1_FOUL` conditional cells (delta<0 = better; CI clustered; BH q across all formal cells):")
    A("")
    rows = []
    for t in r["tests"]:
        if (t.get("part") == "hist" and t.get("group") == "Q1_FOUL"
                and t.get("cell") in ("ALL", "thr8", "thr12", "thr15", "bonus_hi", "foul_hi")
                and t.get("metric") == "brier" and t.get("cluster") == "gid"):
            rows.append([t.get("fold"), t.get("cell"), t.get("baseline"), t.get("n"),
                         t.get("base_loss"), t.get("model_loss"), t.get("delta"),
                         t.get("ci"), t.get("q_bh")])
    A(md_table(["fold", "cell", "baseline", "n", "base_brier", "model_brier", "delta",
                "CI_gid", "q_BH"], rows))
    A("")
    A("All-model F1/F2 conditional pass summary (beats BOTH baselines on brier/logloss both clusters, delta<0 & CI upper<0 & BH q<=0.05):")
    A("")
    A(md_table(["fold", "spec", "cell", "pass_all", "n_pass", "n_total"],
               [[x["fold"], x["spec"], x["cell"], x["pass_all"], x["n_pass"], x["n_total"]]
                for x in g["hist_any_conditional_passing"]] if g["hist_any_conditional_passing"] else [["none", "", "", "", "", ""]]))
    A("")
    A("Mechanism (Q1 shock -> live over rate):")
    A("")
    A(md_table(["fold", "thr", "n", "over_rate", "CI_gid", "mean_y_minus_live",
                "bonus_rate", "fouls_rel_hi"],
               [[m["fold"], m["thr"], m["n"], m["actual_over_rate"], m["over_rate_ci_gid"],
                 m["mean_y_minus_live"], m["mean_bonus_rate"], m["mean_fouls_rel_hi"]]
                for m in q1["mechanism"]]))
    A("")
    A("## 3. Direct 1H PBP decomposition (2025-26 supplementary + F3 training)")
    A("")
    A(f"- 2025-26 1H PBP train rows={h1['supp_meta']['n_train']:,}; chronological within-season "
      f"folds N1/N2 are supplementary (not the F1/F2 gate). Specs (feature counts)={h1['specs']}.")
    A("")
    A("Supplementary N1/N2 passing cells (beats BOTH baselines on brier/logloss both clusters, BH q<=0.05):")
    A("")
    A(md_table(["fold", "spec", "cell", "pass_all", "n_pass", "n_total"],
               [[x["fold"], x["spec"], x["cell"], x["pass_all"], x["n_pass"], x["n_total"]]
                for x in g["nba_supp_any_passing"]] if g["nba_supp_any_passing"] else [["none", "", "", "", "", ""]]))
    A("")
    A("## 4. F3 Dec-2026 live Q3 real-ask panel")
    A("")
    A(f"- Panel: events={nb['f3_live'].get('n_events')}, ET dates={nb['f3_live'].get('n_dates')}, "
      f"main rows={nb['main_n']}, main band rows={nb['main_band_n']}, alt band rows={nb['alt_band_n']}; "
      f"dates={nb['f3_live'].get('dates')}.")
    A(f"- B1_LIVE_MARKET (fit on 2025-26 1H train): a={nb['b1_live_full']['a']}, "
      f"b={nb['b1_live_full']['b']}, sigma={nb['b1_live_full']['sigma']}.")
    A("")
    A("Main-line YES scoring (delta<0 = model better):")
    A("")
    rows = []
    for x in nb["f3_score_rows"]:
        if x["cell"] in ("ALL", "thr12", "thr15") and x["spec"] in ("F652_BASIC", "F652_CASCADE", "F652_CRE"):
            rows.append([x["cell"], x["spec"], x["n"], x["n_dates"], x["brier_mid"],
                         x["ll_mid"], x["brier_model"], x["ll_model"], x["brier_b1live"]])
    A(md_table(["cell", "spec", "n", "dates", "mid_brier", "mid_ll", "model_brier",
                "model_ll", "b1live_brier"], rows))
    A("")
    A("Alt-OVER 0.80-0.92 scoring:")
    A("")
    rows = []
    for x in nb["f3_alt_score_rows"]:
        if x["spec"] in ("F652_BASIC", "F652_CASCADE", "F652_CRE"):
            rows.append([x["cell"], x["spec"], x["n"], x["n_dates"], x["avg_ask"],
                         x["actual_hit"], x["mean_mid"], x["model_p"], x["brier_mid"],
                         x["brier_model"]])
    A(md_table(["cell", "spec", "n", "dates", "avg_ask", "actual_hit", "mean_mid",
                "model_p", "mid_brier", "model_brier"], rows))
    A("")
    A("Net-of-fee real-ask taker ROI arms (all formal arms):")
    A("")
    rows = []
    for a in nb["arms"]:
        if a is None:
            continue
        if a["n"] >= 5:
            rows.append([a["arm_type"], a["model"], a["band"], a["thr"], a["n"],
                         a["n_dates"], a["avg_ask"], a["hit_rate"], a["roi"],
                         a["ci_gid"], a["ci_date"]])
    A(md_table(["arm_type", "model", "band", "thr", "n", "dates", "avg_ask", "hit",
                "roi", "ci_gid", "ci_date"], rows))
    A("")
    A(f"Net-of-fee real-ask taker ROI pass (both gid/date clustered CI>0, BH q<=0.05): "
      f"{g['f3_taker_roi_pass']}; passing arms={json.dumps(g['f3_roi_passing_arms'])}.")
    A("")
    A(f"Combo study (F3 alt-OVER same-date event pairs; independent product vs Gaussian "
      f"copula rho_train={nb['combo'].get('rho_train')}, H29 RFQ cut={fmt(H29_RFQ_CUT, 6)}):")
    A("")
    A(md_table(["joint_model", "Brier", "LogLoss"], nb["combo"].get("rows", [])))
    A("")
    A(f"Combo pairs n={nb['combo'].get('n_pairs')} on {nb['combo'].get('n_dates')} ET dates, "
      f"joint hit rate={nb['combo'].get('hit_rate')}. No combo ROI/EDGE claim is made.")
    A("")
    A("## 5. Maker fill-conditional simulation (diagnostic only)")
    A("")
    A(md_table(["cell", "policy", "n", "n_fill", "dates", "fill_rate", "y_all", "y_fill",
                "adverse_vs_all"],
               [[c.get("cell"), c.get("policy"), c.get("n"), c.get("n_fill"), c.get("n_dates"),
                 c.get("fill_rate"), c.get("y_all"), c.get("y_fill"), c.get("adverse_vs_all")]
                for c in mk["cells"]]))
    A("")
    A(f"Shadow cache: {mk['shadow_rows_total']} rows, {mk['n_dates']} ET dates, "
      f"KXNBATOTAL present={mk['has_kxnbatotal']}; gate-eligible 15+ dates="
      f"{mk['gate_eligible_dates']}. No maker ROI/EDGE claim is made.")
    A("")
    A("## 6. Gates and verdict")
    A("")
    A(f"- F1 pass={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}); "
      f"F2 pass={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}).")
    A(f"- F3 score pass={g['f3_score_pass']}; F3 taker ROI pass={g['f3_taker_roi_pass']}; "
      f"maker pass={g['maker_pass']}; AS reduction pass={g['as_reduction_pass']}.")
    A(f"- **EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; VERDICT={g['verdict']}.**")
    A(f"- Gate note: {g['gate_note']}")
    A("")
    A("## 7. Verification and artifacts")
    A("")
    A(f"- Formal cells: {r['multiplicity']['n_formal_tests']}; "
      f"BH q<=0.05: {r['multiplicity']['n_bh_q_le_05']}; "
      f"Holm q<=0.05: {r['multiplicity']['n_holm_q_le_05']}.")
    A(f"- frozen_evaluator: status={fe.get('status')}, variant={fe.get('variant')}, "
      f"preds_rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}.")
    A(f"- blind_recompute: result={(bl or {}).get('result') if isinstance(bl, dict) else bl}, "
      f"exit={fe.get('blind_exit')}, promotion_edge={(bl or {}).get('promotion_edge') if isinstance(bl, dict) else None}.")
    A("- Temp prediction dumps deleted after eval; no raw prediction CSV/parquet remains.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; shared inputs untouched.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")


def append_master(result, verify_ok):
    if not verify_ok:
        log("verify_study_evidence did not pass; skipping MASTER_FINDINGS append")
        return False
    if not MASTER.exists():
        log("MASTER_FINDINGS.md missing; skipping append")
        return False
    txt = MASTER.read_text(encoding="utf-8", errors="ignore")
    marker = "- **FBQ-652 (FBQ-627 #1)"
    if marker in txt:
        log("MASTER_FINDINGS already contains FBQ-652 summary; no duplicate append")
        return False
    g = result["gates"]
    fe = result.get("frozen_evaluator", {})
    bl = result.get("blind_recompute")
    q1 = result.get("q1_hist", {})
    nb = result.get("nba_f3", {})
    arms = nb.get("arms", [])
    main_arm = next((a for a in arms if a and a.get("band") == "main_over_50_65"
                     and a.get("arm_type") == "threshold" and a.get("thr") == 0), None)
    alt_arm = next((a for a in arms if a and a.get("band") == "alt_over_80_92"
                    and a.get("arm_type") == "threshold" and a.get("thr") == 0), None)
    lines = [
        f"- **FBQ-652 (FBQ-627 #1) - {g['verdict']}:** NBA-only historical PBP (2023-26) + Dec-2026 F3 live Q3 over-continuation & early-bonus foul-cascade decomposition; 2023-25 full 1H PBP unavailable locally, so F1/F2 use full 3-season NBA-native Q1 early-continuation panel ({q1.get('q1_cov', {}).get('n_model_rows')} games) plus 2025-26 1H PBP supplementary N1/N2; primary `Q1_FOUL` thr8 F1={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}), F2={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}) vs BOTH baselines.",
        f"- **FBQ-652 F3 score/ROI:** F3 live panel {nb.get('f3_live', {}).get('n_dates')} ET dates / {nb.get('f3_live', {}).get('n_events')} events; score pass vs Kalshi mid + B1_LIVE_MARKET={g['f3_score_pass']}; main-line OVER 0.50-0.65 thr0 ROI={fmt((main_arm or {}).get('roi'), 4)} (CI_gid={(main_arm or {}).get('ci_gid')}); alt-OVER 0.80-0.92 ROI={fmt((alt_arm or {}).get('roi'), 4)} (CI_gid={(alt_arm or {}).get('ci_gid')}); taker ROI pass={g['f3_taker_roi_pass']}; passing arms={len(g['f3_roi_passing_arms'])}.",
        f"- **FBQ-652 maker/guardrails:** maker sim on `fbq404_work/shadow_sim.parquet` diagnostic only (10 ET dates <15, no KXNBATOTAL); translated_main_fair rows used=0; ET slate_date joins; Nov 28-29 excluded; real Kalshi asks spread<=0.05, exact ceil taker fees, DNP excluded; combo study applies H29 cut={fmt(H29_RFQ_CUT, 6)}.",
        f"- **FBQ-652 formal cells:** {result['multiplicity']['n_formal_tests']} tests, BH q<=0.05={result['multiplicity']['n_bh_q_le_05']}, Holm q<=0.05={result['multiplicity']['n_holm_q_le_05']}; EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 score pass={g['f3_score_pass']}, taker ROI pass={g['f3_taker_roi_pass']}, maker pass={g['maker_pass']}.",
        f"- **FBQ-652 verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator n={fe.get('preds_rows')} metrics={json.dumps(sanitize(fe.get('metrics', {})))}; blind_recompute={(bl or {}).get('result') if isinstance(bl, dict) else None}; temp prediction dumps deleted; zero SQLite, zero live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line FBQ-652 summary to MASTER_FINDINGS.md")
    return True


def run_verify():
    if not OUT_MD.exists():
        return False, {"error": "report_missing"}
    cp = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    try:
        j = json.loads(cp.stdout) if cp.stdout.strip().startswith("{") else {
            "stdout_tail": cp.stdout[-1000:], "stderr_tail": cp.stderr[-500:]}
    except Exception:
        j = {"stdout_tail": cp.stdout[-1000:], "stderr_tail": cp.stderr[-500:]}
    ok = bool(cp.returncode == 0)
    j["exit"] = int(cp.returncode)
    j["ok"] = ok
    return ok, j


def cleanup_work():
    try:
        if WORK.exists():
            for p in WORK.glob("*"):
                if p.is_file():
                    p.unlink()
            WORK.rmdir()
    except Exception as e:
        log(f"cleanup warning: {e}")
    for pat in ["fbq652_*preds*.csv", "fbq652_*predictions*.parquet",
                "fbq652_*predictions*.csv", "fbq652_*oos_predictions*.parquet"]:
        for p in HERE.glob(pat):
            try:
                p.unlink()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)
    # NO-OVERWRITE GUARD: never overwrite git-tracked reports
    for pth in [OUT_JSON, OUT_MD]:
        rel = pth.relative_to(REPO)
        cp = subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(rel)],
                            capture_output=True, text=True)
        if cp.returncode == 0:
            log(f"ABORT: {rel} is git-tracked; NO-OVERWRITE guard")
            sys.exit(2)
    coverage, res_map, realvig, banner, shadow_audit, sh = run_audits()

    # ---- Historical Q1 F1/F2 ----
    gm_q1, q1_cov = build_q1_panel()
    q1_hist = run_q1_hist(gm_q1)
    q1_hist["q1_cov"] = q1_cov

    # ---- 2025-26 1H PBP train + supplementary ----
    log("=== building 2025-26 1H PBP train panel ===")
    hs = parse_nba_slim_ext_652()
    hist = m461.build_nba_hist_raw()
    h25 = m461.finalize_nba(hist[hist["season_label"] == "2025-26"].copy())
    h25["gid"] = h25["gid"].astype(str)
    tr = h25.merge(hs.drop(columns=["home_score", "away_score", "date"], errors="ignore"),
                   on="gid", how="inner")
    tr["date"] = tr["date"].astype(str)
    tr = m470.add_nba_h1_feats(tr)
    priors = m507.fit_nba_decomp_priors(tr)
    tr = m507.add_nba_decomp(tr, priors)
    tr = add_f652_1h_feats(tr, priors)
    log(f"NBA 1H train rows={len(tr)} priors={ {k: round(v,4) for k,v in priors.items()} }")
    h1_supp, H1_SPECS = run_h1_supp(tr, hs, priors)

    # ---- F3 ----
    hr = parse_nba_raw_ext_652()
    qdf = m470.query_nba_qdf()
    fits_our = {}
    for spec in H1_SPECS:
        fo = fit_generic_ls(tr, H1_SPECS[spec], list(m507.NBA_SIG),
                            l2=1.0 if spec == "F652_BASIC" else 2.0)
        fits_our[spec] = fo
    f3n, gmap, qlog_t = build_f3_652(fits_our, H1_SPECS, hr, qdf, priors)
    nba_f3 = run_f3(f3n, None, tr, priors, H1_SPECS, qdf)
    nba_f3.pop("f3", None)
    legs_primary = nba_f3.pop("_legs_primary", None)
    nba_f3["model_names"] = list(H1_SPECS.keys())
    nba_f3["specs"] = {k: len(v) for k, v in H1_SPECS.items()}

    maker = run_maker(sh)
    frozen = run_frozen(legs_primary)

    result = dict(
        study=STUDY, created_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        coverage=coverage, realvig=realvig, guardrails=banner,
        shadow_audit=shadow_audit,
        q1_hist=q1_hist, h1_supp=h1_supp, nba_f3=nba_f3, maker_sim=maker,
    )
    result["frozen_evaluator"] = frozen
    result["blind_recompute"] = frozen.get("blind") if isinstance(frozen, dict) else None
    gates, mult = apply_mult_and_gates(q1_hist, h1_supp, nba_f3, maker, frozen, coverage)
    result["gates"] = gates
    result["multiplicity"] = mult
    result["tests"] = TESTS
    write_outputs(result)
    ok, vj = run_verify()
    result["verify_study_evidence"] = vj
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False), encoding="utf-8")
    appended = append_master(result, ok)
    cleanup_work()
    log(f"{STUDY} done: verdict={gates['verdict']} verify_ok={ok} master_appended={appended}")


if __name__ == "__main__":
    main()
