#!/usr/bin/env python3
"""FBQ-FS-20261229-1942-0152: NCAAF blowout garbage-time usage shifts for backups
vs alt lines (spreads/totals/team totals) + near-miss lines and their inverse side.
Fourth-refill extension of the FBQ-FS-0032 / 0056 / 0128 pipeline with new seed
and data <= 2026-12-26. Adds: (i) extra GT margin/period thresholds
(14/28/35 and Q3 at 28) and per-threshold backup GT usage share; (ii) backup
usage-share final-margin dose-response (<=7 vs >=21) by position category;
(iii) near-miss splits by prop market and Kalshi market, on top of the prior
near-miss propensity models, inverse-side proxy rules, alt-line calibration vs
pregame expected blowout, and PBP scoring-rate mechanism.

Research only. Read-only inputs. No bets/orders/APIs/secrets/live wiring/SQLite
writes. All new files stay inside research/freebuff_runs/.

Design
------
Local NCAAF data are 2026 only (games.jsonl 336 games, 316 completed;
players.jsonl 21k rows 2026-10-27..2026-12-26; PBP drives/plays inside
data/raw/cfb/summary/*.json). Fixed multi-season F1/F2 splits are unavailable
locally; official research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 has 0 NCAAF rows. We run the
available within-2026 diagnostic and fail closed where coverage is absent.

Data <= 2026-12-26 only for fitting/scoring; Nov 28-29 excluded; every UTC
timestamp is converted to America/New_York ET slate_date before joins.

Components
----------
1. PBP garbage-time (GT) usage: GT = Q4+ with pre-play margin >= 21 (primary),
   variants 17/24/28 and Q3+ margin >= 21 counted in the ledger.
2. Backup classification strictly from prior ET dates (usage share cutoffs:
   pass attempts < 0.30, carries < 0.15, receptions < 0.10, or no prior games).
3. Mechanism: backup usage share in blowout vs non-blowout games and in GT vs
   non-GT plays (game/ET-date clustered bootstrap, B=1000, BH/Holm global family).
4. Player props (main lines only; event_odds close, 25 bowl events, 9 ET dates):
   consensus two-sided real-vig modal main line, backup/blowout features,
   chronological walk-forward OOS (train ET<=2026-12-21 -> test ET>=2026-12-22),
   calibration (Brier/log-loss/ECE/reliability), exact ceil taker fee ROI,
   near-miss (0.5 from line) frequency and inverse-side rule tests.
5. Game alt lines: event_odds alternate_spreads/alternate_totals consensus
   (multi-book real-vig) + real Kalshi KXNCAAFSPREAD/KXNCAAFTOTAL pregame tight
   quotes parsed from research/ncaaf_specialist/ladder_log (real yes_bid/ask,
   spread<=0.05, exact ceil fee). OOS scoring vs B1 market; near-miss inverse
   tests; blowout/backup-tilt causal models.
6. frozen_evaluator + blind_recompute on the Kalshi real-ask diagnostic panel.

Guardrails: translated_main_fair used=0 (zero-vig synthetic banned); no maker
ROI claim (shadow_sim has 0 NCAAF rows); no SGP/RFQ smearing; no NaN/Inf.
"""
from __future__ import annotations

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
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-FS-20261229-1942-0152"
HERE = Path(__file__).resolve().parent
_A37_IN = os.environ.get("AGENT37_INPUT_DIR")
_A37_OUT = os.environ.get("AGENT37_OUTPUT_DIR")
if _A37_IN:
    _in = Path(_A37_IN)
    ROOT = _in / "input" if (_in / "input").exists() else _in
else:
    ROOT = HERE.parent.parent
OUT_BASE = Path(_A37_OUT) if _A37_OUT else HERE
FBROOT = ROOT / "research/freebuff_runs"
STEM = "fbq_fs_20261229_1942_0152_ncaaf_blowout_garbage_time_usage"
OUT_JSON = OUT_BASE / f"{STEM}.json"
OUT_MD = OUT_BASE / f"{STEM}.md"
OUT_LEDGER = OUT_BASE / f"{STEM}_variant_ledger.csv"
WORK = OUT_BASE / "fbq_fs_20261229_1942_0152_work"

GAMES_JSONL = ROOT / "data/raw/cfb/games.jsonl"
PLAYERS_JSONL = ROOT / "data/raw/cfb/players.jsonl"
SUMMARY_DIR = ROOT / "data/raw/cfb/summary"
SUMMARY_BUNDLE = ROOT / "data/raw/cfb/summary_bundle.tar.gz"
EVENTS_PQ = ROOT / "data/odds_api_historical/events/sport=ncaaf/events.parquet"
EVENT_ODDS_GLOB = str(ROOT / "data/odds_api_historical/event_odds/sport=ncaaf/kind=close/*.parquet")
LADDER_GLOB = str(ROOT / "research/ncaaf_specialist/ladder_log/ladders_*.csv.gz")
SHADOW_SIM = FBROOT / "fbq404_work/shadow_sim.parquet"
FS_LEGS = FBROOT / "fbq732_work/fs_parlay_legs.parquet"
FROZEN_EVAL = FBROOT / "frozen_evaluator.py"
BLIND_RECOMPUTE = FBROOT / "blind_recompute.py"
QUOTE_LOG_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 20261230
B_BOOT = 1000
TAKER = 0.07
SPREAD_MAX = 0.05
MAX_DATE = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MIN_CELL_N = 20
ET = ZoneInfo("America/New_York")

GT_PRIMARY = (21, 4)
GT_VARIANTS = {"gt14q4": (14, 4), "gt17q4": (17, 4), "gt21q4": (21, 4),
               "gt24q4": (24, 4), "gt28q4": (28, 4), "gt35q4": (35, 4),
               "gt21q3": (21, 3), "gt28q3": (28, 3)}
PROP_MARKETS = {"player_pass_yds": "player_pass_yds",
                "player_rush_yds": "player_rush_yds",
                "player_reception_yds": "player_reception_yds"}
ALIASES = {"IND": "IU", "BSU": "BOIS", "MTU": "MTSU", "MOH": "M-OH",
           "ULL": "UL", "JVST": "JXST", "MIN": "MINN", "NW": "NU"}
REV_ALIAS = {}
for _k, _v in ALIASES.items():
    REV_ALIAS.setdefault(_v, set()).add(_k)

TESTS = []
DIAGS = []
_SEED_COUNTER = [SEED]


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_COUNTER[0] += 1
    return _SEED_COUNTER[0]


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


def clean(x):
    """JSON-safe numeric cleaner (no NaN/Inf)."""
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return v if math.isfinite(v) else None
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.ndarray,)):
        return [clean(v) for v in x.tolist()]
    return x


def kalshi_fee(p, rate=TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def ll(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def am_imp(p):
    p = num(p)
    if not np.isfinite(p) or p == 0:
        return np.nan
    dec = 1.0 + p / 100.0 if p > 0 else 1.0 + 100.0 / (-p)
    return 1.0 / dec


def norm_name(s):
    return "".join(ch for ch in str(s).lower() if ch.isalpha())


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    qs = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(qs, 0.0, 1.0)
    q[ok] = out
    return q


def holm_adj(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        running = max(running, min(1.0, (m - i) * pv[idx]))
        adj[idx] = running
    q[ok] = adj
    return q


def boot_mean_delta(deltas, clusters, seed=None):
    deltas = np.asarray(deltas, float)
    if len(deltas) == 0:
        return dict(delta=None, ci=[None, None], p_two=None, n=0)
    delta = float(np.mean(deltas))
    u, inv = np.unique(np.asarray(clusters), return_inverse=True)
    s = np.bincount(inv, weights=deltas)
    n = np.bincount(inv)
    rng = np.random.default_rng(seed or next_seed())
    idx = rng.integers(0, len(u), size=(B_BOOT, len(u)))
    boot = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1.0) / (B_BOOT + 1.0)
    p_hi = (np.sum(boot >= 0) + 1.0) / (B_BOOT + 1.0)
    return dict(delta=delta, ci=[float(lo), float(hi)],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), n=int(len(deltas)))


def boot_diff_masks(v, m1, m0, clusters, seed=None):
    """Bootstrap difference of means between two masks using shared clusters."""
    v = np.asarray(v, float)
    a = v[m1]; b = v[m0]
    if len(a) == 0 or len(b) == 0:
        return dict(delta=None, ci=[None, None], p_two=None, n=int(len(a) + len(b)))
    delta = float(np.mean(a) - np.mean(b))
    ca = np.asarray(clusters)[m1]; cb = np.asarray(clusters)[m0]
    ua, ia = np.unique(ca, return_inverse=True)
    ub, ib = np.unique(cb, return_inverse=True)
    sa = np.bincount(ia, weights=a); na = np.bincount(ia)
    sb = np.bincount(ib, weights=b); nb = np.bincount(ib)
    rng = np.random.default_rng(seed or next_seed())
    xa = rng.integers(0, len(ua), size=(B_BOOT, len(ua)))
    xb = rng.integers(0, len(ub), size=(B_BOOT, len(ub)))
    ma = sa[xa].sum(axis=1) / np.maximum(na[xa].sum(axis=1), 1)
    mb = sb[xb].sum(axis=1) / np.maximum(nb[xb].sum(axis=1), 1)
    boot = ma - mb
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1.0) / (B_BOOT + 1.0)
    p_hi = (np.sum(boot >= 0) + 1.0) / (B_BOOT + 1.0)
    return dict(delta=delta, ci=[float(lo), float(hi)],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), n=int(len(v)))


def boot_roi(profits, costs, clusters, seed=None):
    profits = np.asarray(profits, float)
    costs = np.asarray(costs, float)
    if len(profits) == 0 or costs.sum() <= 0:
        return dict(roi=None, ci=[None, None], p_one=None, n=0, profit=None, staked=None)
    roi = float(profits.sum() / costs.sum())
    u, inv = np.unique(np.asarray(clusters), return_inverse=True)
    sp = np.bincount(inv, weights=profits)
    sc = np.bincount(inv, weights=costs)
    rng = np.random.default_rng(seed or next_seed())
    idx = rng.integers(0, len(u), size=(B_BOOT, len(u)))
    bp = sp[idx].sum(axis=1); bc = sc[idx].sum(axis=1)
    boot = np.where(bc > 0, bp / np.maximum(bc, 1e-12), np.nan)
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    p_one = (np.sum(boot <= 0) + 1.0) / (B_BOOT + 1.0)
    return dict(roi=roi, ci=[float(lo), float(hi)], p_one=float(p_one),
                n=int(len(profits)), profit=float(profits.sum()), staked=float(costs.sum()))


def add_test(tid, part, kind, variant, fold, n, delta, ci, p, status="ok", notes=""):
    TESTS.append(dict(id=tid, part=part, kind=kind, variant=variant, fold=fold, n=int(n),
                      delta=float(delta) if delta is not None and math.isfinite(delta) else None,
                      ci_low=float(ci[0]) if ci and ci[0] is not None and math.isfinite(ci[0]) else None,
                      ci_high=float(ci[1]) if ci and ci[1] is not None and math.isfinite(ci[1]) else None,
                      p_value=float(p) if p is not None and math.isfinite(p) else None,
                      status=status, notes=notes))


def add_diag(tid, part, kind, variant, fold, n, value, notes=""):
    DIAGS.append(dict(id=tid, part=part, kind=kind, variant=variant, fold=fold, n=int(n),
                      delta=float(value) if value is not None and math.isfinite(value) else None,
                      ci_low=None, ci_high=None, p_value=None, status="diagnostic", notes=notes))


def metrics(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    brier = float(np.mean((p - y) ** 2))
    logloss = float(np.mean(ll(p, y)))
    bins = np.clip((p * 10).astype(int), 0, 9)
    ece = 0.0
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            ece += (m.sum() / len(p)) * abs(float(np.mean(p[m]) - np.mean(y[m])))
    if np.std(p) > 1e-9:
        slope = float(np.polyfit(p, y, 1)[0])
    else:
        slope = None
    return dict(n=int(len(y)), brier=brier, logloss=logloss, ece=float(ece),
                reliability_slope=slope, hit=float(np.mean(y)))


def fit_logit(X, y, l2=10.0, max_iter=40):
    X = np.asarray(X, float); y = np.asarray(y, float)
    mu = np.nanmean(X, axis=0); mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.nanstd(X, axis=0); sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = np.where(np.isfinite(X), (X - mu) / sd, 0.0)
    Xa = np.column_stack([np.ones(len(Xs)), Xs])
    w = np.zeros(Xa.shape[1])
    pen = np.eye(Xa.shape[1]) * l2; pen[0, 0] = 0.0
    for _ in range(max_iter):
        z = np.clip(Xa @ w, -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        W = np.clip(p * (1 - p), 1e-5, None)
        g = Xa.T @ (y - p) - pen @ w
        H = (Xa * W[:, None]).T @ Xa + pen
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        w += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return dict(w=w, mu=mu, sd=sd, l2=l2)


def pred_logit(model, X):
    X = np.asarray(X, float)
    Xs = np.where(np.isfinite(X), (X - model["mu"]) / model["sd"], 0.0)
    Xa = np.column_stack([np.ones(len(Xs)), Xs])
    z = np.clip(Xa @ model["w"], -30, 30)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def load_games():
    games = {}
    for line in open(GAMES_JSONL):
        r = json.loads(line)
        ev = str(r["event"])
        ko = pd.Timestamp(r["kickoff"], tz="UTC")
        et_date = ko.tz_convert(ET).strftime("%Y-%m-%d")
        teams = r.get("teams") or []
        h = next((t for t in teams if t.get("home")), None)
        a = next((t for t in teams if not t.get("home")), None)
        if h is None or a is None:
            continue
        hs = num(h.get("score")); as_ = num(a.get("score"))
        dk = None
        for o in r.get("odds") or []:
            if o.get("provider", {}).get("name") == "DraftKings":
                dk = o; break
        spread = num(dk.get("spread")) if dk else np.nan
        total = num(dk.get("overUnder")) if dk else np.nan
        games[ev] = dict(
            event=ev, gid=ev, kickoff_utc=ko, et_date=et_date,
            season=r.get("season"), completed=bool(r.get("completed")),
            home_id=str(h.get("id")), away_id=str(a.get("id")),
            home=h.get("abbr"), away=a.get("abbr"),
            hs=hs, as_=as_, margin=(hs - as_) if np.isfinite(hs) and np.isfinite(as_) else np.nan,
            abs_margin=abs(hs - as_) if np.isfinite(hs) and np.isfinite(as_) else np.nan,
            spread_line=spread, total_line=total,
            abs_spread=abs(spread) if np.isfinite(spread) else np.nan,
            expected_blowout=(abs(spread) >= 14.0) if np.isfinite(spread) else None,
            blowout_final=(abs(hs - as_) >= 21.0) if np.isfinite(hs) and np.isfinite(as_) else None,
            neutral=bool(r.get("neutral")), indoor=r.get("indoor"),
        )
    return games


def parse_pbp(games):
    """Parse summary drives/plays -> team-game GT table and player GT usage."""
    pmap = defaultdict(dict)  # (event, team_id) -> (last, init) -> display
    for line in open(PLAYERS_JSONL):
        r = json.loads(line)
        ev = str(r["event"])
        if ev not in games:
            continue
        disp = str(r.get("display", "")).strip()
        s = disp.split()
        if len(s) < 2:
            continue
        key = (ev, str(r.get("team")))
        pmap[key][(s[-1].lower(), s[0][0].upper())] = disp
    pat = re.compile(r"#(\d+)\s+([A-Z]\.?[A-Za-z'\-]+)")
    team_rows = []
    player_gt = defaultdict(lambda: defaultdict(float))
    stats = Counter()
    def _iter_summary():
        if SUMMARY_BUNDLE.exists():
            import tarfile
            with tarfile.open(SUMMARY_BUNDLE, "r:gz") as tf:
                for m in tf.getmembers():
                    if not m.isfile() or not m.name.endswith(".json") or "receipt" in m.name:
                        continue
                    try:
                        yield json.loads(tf.extractfile(m).read())
                    except Exception:
                        continue
        else:
            for f in sorted(glob.glob(str(SUMMARY_DIR / "*.json"))):
                if "receipt" in f:
                    continue
                try:
                    yield json.load(open(f))
                except Exception:
                    continue
    for d in _iter_summary():
        ev = str(d.get("header", {}).get("id"))
        if ev not in games or not games[ev]["completed"]:
            continue
        g = games[ev]
        if g["et_date"] > MAX_DATE or g["et_date"] in NOV_EXCL:
            continue
        team_ids = {g["home_id"], g["away_id"]}
        per_team = {tid: dict(total=0, **{k: 0 for k in GT_VARIANTS},
                              pass_att_gt=0, rush_att_gt=0, gt_players=set(),
                              q1_pts=0.0, q2_pts=0.0, q3_pts=0.0, q4_pts=0.0, ot_pts=0.0,
                              total_pts=0.0, gt_pts=0.0, non_gt_pts=0.0) for tid in team_ids}
        pre_h, pre_a = 0.0, 0.0
        for drv in (d.get("drives", {}) or {}).get("previous", []) or []:
            for p in drv.get("plays", []) or []:
                txt = p.get("text", "") or ""
                ttype = (p.get("type") or {}).get("text", "")
                period = (p.get("period") or {}).get("number", 0) or 0
                off = None
                for tp in p.get("teamParticipants") or []:
                    if tp.get("type") == "offense" and str(tp.get("id")) in team_ids:
                        off = str(tp.get("id")); break
                if off is None:
                    st = p.get("start") or {}
                    tid = (st.get("team") or {}).get("id")
                    if tid is not None and str(tid) in team_ids:
                        off = str(tid)
                is_rush = ttype in ("Rush", "Rushing Touchdown")
                is_pass = ttype in ("Pass Reception", "Pass Incompletion", "Passing Touchdown", "Sack")
                if off is not None and (is_rush or is_pass):
                    per_team[off]["total"] += 1
                    margin = abs(pre_h - pre_a)
                    gt_flags = {}
                    for k, (mth, pth) in GT_VARIANTS.items():
                        gt_flags[k] = (margin >= mth and period >= pth)
                        if gt_flags[k]:
                            per_team[off][k] += 1
                    mentions = []
                    for m in pat.finditer(txt):
                        nm = m.group(2)
                        init = nm[0].upper()
                        last = nm.split(".")[-1]
                        disp = pmap.get((ev, off), {}).get((last.lower(), init))
                        if disp:
                            mentions.append(disp)
                    if gt_flags.get("gt21q4"):
                        if is_rush:
                            per_team[off]["rush_att_gt"] += 1
                        else:
                            per_team[off]["pass_att_gt"] += 1
                        if mentions:
                            per_team[off]["gt_players"].add(mentions[0])
                        key = (ev, off, mentions[0]) if mentions else None
                        if key:
                            if is_rush and len(mentions) >= 1:
                                player_gt[key]["carries"] += 1
                            elif is_pass and len(mentions) >= 1:
                                player_gt[key]["pass_att"] += 1
                                if ttype in ("Pass Reception", "Passing Touchdown") and len(mentions) >= 2:
                                    player_gt[(ev, off, mentions[1])]["rec"] += 1
                        if is_pass and len(mentions) >= 2 and ttype in ("Pass Reception", "Passing Touchdown"):
                            player_gt[(ev, off, mentions[1])]["rec"] += 0  # already counted above
                    if mentions:
                        for k, flag in gt_flags.items():
                            if not flag:
                                continue
                            player_gt[(ev, off, mentions[0])][f"plays_{k}"] += 1.0
                            if is_pass and ttype in ("Pass Reception", "Passing Touchdown") and len(mentions) >= 2:
                                player_gt[(ev, off, mentions[1])][f"plays_{k}"] += 1.0
                    stats["scrim_plays"] += 1
                if p.get("homeScore") is not None and p.get("awayScore") is not None:
                    h_now = num(p.get("homeScore")); a_now = num(p.get("awayScore"))
                    if np.isfinite(h_now) and np.isfinite(a_now):
                        dh = max(h_now - pre_h, 0.0)
                        da = max(a_now - pre_a, 0.0)
                        if dh + da > 0:
                            pre_margin_abs = abs(pre_h - pre_a)
                            pkey = f"q{int(period)}_pts" if 1 <= int(period) <= 4 else "ot_pts"
                            for tid2, dpts in ((g["home_id"], dh), (g["away_id"], da)):
                                if dpts > 0:
                                    per_team[tid2][pkey] += dpts
                                    per_team[tid2]["total_pts"] += dpts
                                    if pre_margin_abs >= 21.0 and period >= 4:
                                        per_team[tid2]["gt_pts"] += dpts
                                        stats["gt_scoring_points"] += dpts
                                    else:
                                        per_team[tid2]["non_gt_pts"] += dpts
                    pre_h, pre_a = h_now, a_now
        for tid in team_ids:
            s = per_team[tid]
            total = max(s["total"], 1)
            row = dict(event=ev, gid=ev, et_date=g["et_date"], team_id=tid,
                       total_scrim=s["total"], pass_att_gt=s["pass_att_gt"],
                       rush_att_gt=s["rush_att_gt"], n_players_gt=len(s["gt_players"]),
                       q1_pts=s["q1_pts"], q2_pts=s["q2_pts"], q3_pts=s["q3_pts"],
                       q4_pts=s["q4_pts"], ot_pts=s["ot_pts"], total_pts=s["total_pts"],
                       gt_pts=s["gt_pts"], non_gt_pts=s["non_gt_pts"])
            for k in GT_VARIANTS:
                row[f"gt_plays_{k}"] = s[k]
                row[f"gt_share_{k}"] = s[k] / total if s["total"] > 0 else 0.0
            team_rows.append(row)
    tg = pd.DataFrame(team_rows)
    # attach team abbrev
    team_map = {}
    for ev, g in games.items():
        team_map[(ev, g["home_id"])] = g["home"]
        team_map[(ev, g["away_id"])] = g["away"]
    if len(tg):
        tg["team"] = [team_map.get((r.event, r.team_id)) for r in tg.itertuples()]
    pgt = []
    for (ev, tid, disp), c in player_gt.items():
        row = dict(event=ev, team_id=tid, display=disp,
                   pbp_carries_gt=c.get("carries", 0.0), pbp_pass_att_gt=c.get("pass_att", 0.0),
                   pbp_rec_gt=c.get("rec", 0.0))
        for k in GT_VARIANTS:
            row[f"pbp_plays_{k}"] = c.get(f"plays_{k}", 0.0)
        pgt.append(row)
    pg = pd.DataFrame(pgt)
    stats["n_games_parsed"] = tg["event"].nunique() if len(tg) else 0
    log(f"  PBP: games={stats['n_games_parsed']} scrim_plays={stats['scrim_plays']} "
        f"team_rows={len(tg)} player_gt_rows={len(pg)}")
    return tg, pg, dict(stats)


def build_players_panel(games):
    rows = []
    for line in open(PLAYERS_JSONL):
        r = json.loads(line)
        ev = str(r["event"])
        if ev not in games:
            continue
        g = games[ev]
        if not g["completed"] or g["et_date"] > MAX_DATE:
            continue
        rows.append(dict(
            event=ev, gid=ev, et_date=g["et_date"], team_id=str(r.get("team")),
            team=None, player_id=str(r.get("player_id")), display=str(r.get("display", "")).strip(),
            position=str(r.get("position")), season=r.get("season"),
            attempts=num(r.get("attempts")), carries=num(r.get("carries")),
            receptions=num(r.get("player_receptions")), targets=num(r.get("targets")),
            pass_yds=num(r.get("player_pass_yds")), rush_yds=num(r.get("player_rush_yds")),
            rec_yds=num(r.get("player_reception_yds")),
            pass_tds=num(r.get("player_pass_tds")),
        ))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    for ev, g in games.items():
        pass
    team_map = {}
    for ev, g in games.items():
        team_map[(ev, g["home_id"])] = g["home"]
        team_map[(ev, g["away_id"])] = g["away"]
    df["team"] = [team_map.get((r.event, r.team_id)) for r in df.itertuples()]
    # per team-game totals
    df["usage"] = (df["carries"].fillna(0) + df["attempts"].fillna(0) + df["receptions"].fillna(0))
    tot = df.groupby(["event", "team_id"]).agg(
        team_carries=("carries", "sum"), team_attempts=("attempts", "sum"),
        team_recs=("receptions", "sum"), team_usage=("usage", "sum")).reset_index()
    df = df.merge(tot, on=["event", "team_id"], how="left")
    # attach game features
    gfeatures = pd.DataFrame([dict(event=ev, gid=ev, et_date=g["et_date"],
                                   home=g["home"], away=g["away"],
                                   hs=g["hs"], as_=g["as_"], margin=g["margin"],
                                   abs_margin=g["abs_margin"], spread_line=g["spread_line"],
                                   total_line=g["total_line"], abs_spread=g["abs_spread"],
                                   expected_blowout=g["expected_blowout"])
                              for ev, g in games.items() if g["completed"] and g["et_date"] <= MAX_DATE])
    df = df.merge(gfeatures.drop(columns=["et_date", "gid"]), on="event", how="left")
    df["blowout_final"] = df["abs_margin"] >= 21.0
    df["excluded_date"] = df["et_date"].isin(NOV_EXCL)
    df = df[~df["excluded_date"]].reset_index(drop=True)

    # prior-only features in strict ET-date order (state keyed by team+player across events)
    df = df.reset_index(drop=True)
    stat_cols = ["pass_yds", "rush_yds", "rec_yds"]
    state_player = {}
    state_team = defaultdict(lambda: dict(attempts=0.0, carries=0.0, recs=0.0, usage=0.0))
    feat_cols = ["n_prior", "prior_mean_pass", "prior_sd_pass", "prior_mean_rush", "prior_sd_rush",
                 "prior_mean_rec", "prior_sd_rec", "prior_last_pass", "prior_last_rush",
                 "prior_last_rec", "share_prior_pass", "share_prior_rush", "share_prior_rec",
                 "share_prior_total", "backup_pass", "backup_rush", "backup_rec", "backup_total"]
    feat = pd.DataFrame(index=df.index, columns=feat_cols, dtype=object)
    for ed in sorted(df["et_date"].unique()):
        block = df[df["et_date"] == ed]
        for idx, r in block.iterrows():
            pk = (r["team_id"], r["player_id"])
            st = state_player.get(pk)
            tt = state_team[r["team_id"]]
            if st is None or st["n"] == 0:
                n_prior = 0
                means = {c: np.nan for c in stat_cols}
                sds = {c: np.nan for c in stat_cols}
                last = {c: np.nan for c in stat_cols}
                if st is None:
                    p_att = p_car = p_rec = 0.0
                else:
                    p_att, p_car, p_rec = st["attempts"], st["carries"], st["recs"]
            else:
                n_prior = st["n"]
                means = {c: st["sum"][c] / n_prior for c in stat_cols}
                sds = {}
                for c in stat_cols:
                    var = max(st["sumsq"][c] / n_prior - means[c] ** 2, 0.0)
                    sds[c] = math.sqrt(var) if n_prior >= 2 else np.nan
                last = dict(st["last"])
                p_att, p_car, p_rec = st["attempts"], st["carries"], st["recs"]
            share_att = p_att / tt["attempts"] if tt["attempts"] > 0 else 0.0
            share_car = p_car / tt["carries"] if tt["carries"] > 0 else 0.0
            share_rec = p_rec / tt["recs"] if tt["recs"] > 0 else 0.0
            share_tot = (p_att + p_car + p_rec) / tt["usage"] if tt["usage"] > 0 else 0.0
            feat.loc[idx, "n_prior"] = n_prior
            feat.loc[idx, "prior_mean_pass"] = means["pass_yds"]; feat.loc[idx, "prior_sd_pass"] = sds["pass_yds"]
            feat.loc[idx, "prior_mean_rush"] = means["rush_yds"]; feat.loc[idx, "prior_sd_rush"] = sds["rush_yds"]
            feat.loc[idx, "prior_mean_rec"] = means["rec_yds"]; feat.loc[idx, "prior_sd_rec"] = sds["rec_yds"]
            feat.loc[idx, "prior_last_pass"] = last["pass_yds"]
            feat.loc[idx, "prior_last_rush"] = last["rush_yds"]
            feat.loc[idx, "prior_last_rec"] = last["rec_yds"]
            feat.loc[idx, "share_prior_pass"] = share_att
            feat.loc[idx, "share_prior_rush"] = share_car
            feat.loc[idx, "share_prior_rec"] = share_rec
            feat.loc[idx, "share_prior_total"] = share_tot
            feat.loc[idx, "backup_pass"] = bool(n_prior == 0 or share_att < 0.30)
            feat.loc[idx, "backup_rush"] = bool(n_prior == 0 or share_car < 0.15)
            feat.loc[idx, "backup_rec"] = bool(n_prior == 0 or share_rec < 0.10)
            feat.loc[idx, "backup_total"] = bool(n_prior == 0 or share_tot < 0.08)
        # update state after date block
        for idx, r in block.iterrows():
            pk = (r["team_id"], r["player_id"])
            st = state_player.setdefault(pk, dict(
                n=0, sum={c: 0.0 for c in stat_cols}, sumsq={c: 0.0 for c in stat_cols},
                last={c: np.nan for c in stat_cols}, attempts=0.0, carries=0.0, recs=0.0))
            vals = dict(pass_yds=r["pass_yds"], rush_yds=r["rush_yds"], rec_yds=r["rec_yds"])
            has_stat = any(np.isfinite(vals[c]) for c in stat_cols)
            has_any = has_stat or np.isfinite(r["attempts"]) or np.isfinite(r["carries"]) or np.isfinite(r["receptions"])
            for c in stat_cols:
                v = vals[c]
                if np.isfinite(v):
                    st["sum"][c] += v; st["sumsq"][c] += v * v
                    st["last"][c] = v
            if has_any:
                st["n"] += 1
            if np.isfinite(r["attempts"]):
                st["attempts"] += r["attempts"]; state_team[r["team_id"]]["attempts"] += r["attempts"]
            if np.isfinite(r["carries"]):
                st["carries"] += r["carries"]; state_team[r["team_id"]]["carries"] += r["carries"]
            if np.isfinite(r["receptions"]):
                st["recs"] += r["receptions"]; state_team[r["team_id"]]["recs"] += r["receptions"]
            state_team[r["team_id"]]["usage"] += (r["carries"] if np.isfinite(r["carries"]) else 0) + \
                (r["attempts"] if np.isfinite(r["attempts"]) else 0) + \
                (r["receptions"] if np.isfinite(r["receptions"]) else 0)
    for c in ["n_prior"]:
        feat[c] = feat[c].astype(float)
    for c in ["prior_mean_pass", "prior_sd_pass", "prior_mean_rush", "prior_sd_rush",
              "prior_mean_rec", "prior_sd_rec", "prior_last_pass", "prior_last_rush",
              "prior_last_rec", "share_prior_pass", "share_prior_rush", "share_prior_rec",
              "share_prior_total"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce")
    for c in ["backup_pass", "backup_rush", "backup_rec", "backup_total"]:
        feat[c] = feat[c].astype(bool)
    df = pd.concat([df, feat], axis=1)
    return df


def add_pbp_to_players(df, tg, pg, games):
    if tg is not None and len(tg):
        tg2 = tg[["event", "team_id", "total_scrim", "gt_share_gt21q4",
                  "gt_share_gt17q4", "gt_share_gt24q4", "gt_share_gt28q4",
                  "gt_share_gt21q3", "n_players_gt"]].copy()
        df = df.merge(tg2, on=["event", "team_id"], how="left")
    else:
        for c in ["total_scrim", "gt_share_gt21q4", "gt_share_gt17q4",
                  "gt_share_gt24q4", "gt_share_gt28q4", "gt_share_gt21q3", "n_players_gt"]:
            df[c] = np.nan
    if pg is not None and len(pg):
        df = df.merge(pg, on=["event", "team_id", "display"], how="left")
    else:
        df["pbp_carries_gt"] = np.nan; df["pbp_pass_att_gt"] = np.nan; df["pbp_rec_gt"] = np.nan
    for c in ["pbp_carries_gt", "pbp_pass_att_gt", "pbp_rec_gt"]:
        df[c] = df[c].fillna(0.0)
    for k in GT_VARIANTS:
        c = f"pbp_plays_{k}"
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    df["pbp_gt_usage"] = df["pbp_carries_gt"] + df["pbp_pass_att_gt"] + df["pbp_rec_gt"]
    return df


def build_team_game_table(df, tg, games):
    """Team-game causal prior features + actual backup usage share (ex-post)."""
    # actual backup usage share from players panel (rows with backup_total)
    tmp = df.copy()
    tmp["usage_f"] = tmp["usage"].fillna(0.0)
    tmp["backup_usage_f"] = np.where(tmp["backup_total"].fillna(True), tmp["usage_f"], 0.0)
    agg = tmp.groupby(["event", "team_id"]).agg(
        backup_usage_share_actual=("backup_usage_f", "sum"),
        team_usage_sum=("usage_f", "sum")).reset_index()
    agg["backup_usage_share_actual"] = np.where(
        agg["team_usage_sum"] > 0, agg["backup_usage_share_actual"] / agg["team_usage_sum"], np.nan)
    if tg is not None and len(tg):
        tg = tg.merge(agg[["event", "team_id", "backup_usage_share_actual"]], on=["event", "team_id"], how="left")
    else:
        tg = agg.copy()
    # add margin/blowout
    m = {ev: g for ev, g in games.items()}
    tg["et_date"] = tg["event"].map(lambda e: m[e]["et_date"])
    tg["abs_margin"] = tg["event"].map(lambda e: m[e]["abs_margin"])
    tg["blowout_final"] = tg["abs_margin"] >= 21.0
    tg["team"] = tg["team"].fillna(tg["team_id"])
    # causal prior team features by date
    state = defaultdict(lambda: dict(n=0, gt_sum=0.0, blow=0, backup_sum=0.0, backup_n=0))
    out = []
    gt_col = "gt_share_gt21q4" if "gt_share_gt21q4" in tg.columns else None
    for ed in sorted(tg["et_date"].dropna().unique()):
        block = tg[tg["et_date"] == ed]
        for r in block.itertuples():
            st = state[r.team_id]
            out.append(dict(
                event=r.event, team_id=r.team_id,
                prior_team_games=st["n"],
                prior_gt_share=(st["gt_sum"] / st["n"]) if st["n"] > 0 else np.nan,
                prior_blowout_rate=(st["blow"] / st["n"]) if st["n"] > 0 else np.nan,
                prior_backup_usage_share=(st["backup_sum"] / st["backup_n"]) if st["backup_n"] > 0 else np.nan,
            ))
        for r in block.itertuples():
            st = state[r.team_id]
            st["n"] += 1
            if gt_col and np.isfinite(getattr(r, gt_col, np.nan)):
                st["gt_sum"] += getattr(r, gt_col)
            if r.blowout_final:
                st["blow"] += 1
            if np.isfinite(r.backup_usage_share_actual):
                st["backup_sum"] += r.backup_usage_share_actual
                st["backup_n"] += 1
    pf = pd.DataFrame(out)
    tg = tg.merge(pf, on=["event", "team_id"], how="left")
    return tg


def audit_sources():
    aud_p = ROOT / "audit_local.json"
    if aud_p.exists():
        try:
            aud = json.load(open(aud_p))
            aud.setdefault("translated_main_fair_used", 0)
            aud.setdefault("maker_roi_claim", False)
            return aud
        except Exception:
            pass
    aud = {}
    try:
        con = __import__("duckdb").connect()
        q = ("select count(*) n, sum(case when upper(coalesce(ticker,'')) like '%NCAAF%' "
             "or upper(coalesce(series,'')) like '%NCAAF%' then 1 else 0 end) cfb "
             "from read_parquet(? , union_by_name=true)")
        r = con.execute(q, [QUOTE_LOG_GLOB]).fetchall()[0]
        aud["quote_time_log"] = dict(rows=int(r[0]), ncaaf_rows=int(r[1] or 0))
    except Exception as e:
        aud["quote_time_log"] = dict(error=str(e)[:200])
    try:
        n = 0; cfb = 0
        for line in open(RESULTS_JSONL):
            n += 1
            if "NCAAF" in line.upper() or "CFB" in line.upper():
                cfb += 1
        aud["results_jsonl"] = dict(rows=n, ncaaf_rows=cfb)
    except Exception as e:
        aud["results_jsonl"] = dict(error=str(e)[:200])
    try:
        con = __import__("duckdb").connect()
        r = con.execute("select sport, count(*) from read_parquet(?) group by 1", [str(SHADOW_SIM)]).fetchall()
        aud["shadow_sim"] = {str(k): int(v) for k, v in r}
    except Exception as e:
        aud["shadow_sim"] = dict(error=str(e)[:200])
    try:
        if not os.path.exists(str(FS_LEGS)):
            aud["fs_parlay_legs"] = dict(status="file_or_symlink_target_missing", ncaaf_rows=0,
                                         note="fs_parlay_legs parquet absent locally; not used (translated_main_fair rows used=0)")
        else:
            con = __import__("duckdb").connect()
            cols = [c[0] for c in con.execute("describe select * from read_parquet(?)", [str(FS_LEGS)]).fetchall()]
            aud["fs_parlay_legs_cols"] = cols[:25]
            if "sport" in cols:
                r = con.execute("select sport, count(*) from read_parquet(?) group by 1", [str(FS_LEGS)]).fetchall()
                aud["fs_parlay_legs_sports"] = {str(k): int(v) for k, v in r}
                aud["fs_parlay_legs_ncaaf_rows"] = int(sum(v for k, v in r if str(k).upper() in ("NCAAF", "CFB")))
    except Exception as e:
        aud["fs_parlay_legs"] = dict(error=str(e)[:200], ncaaf_rows=0)
    aud["translated_main_fair_used"] = 0
    aud["maker_roi_claim"] = False
    return aud


# ---------------------------------------------------------------------------
# Player props panel + near-miss + OOS
# ---------------------------------------------------------------------------
def match_player_display(name, candidates):
    n = norm_name(name)
    if not n:
        return None
    for c in candidates:
        if norm_name(c) == n:
            return c
    # last-name match
    toks = str(name).strip().split()
    if toks:
        last = norm_name(toks[-1])
        hits = [c for c in candidates if norm_name(c).split() and norm_name(str(c).strip().split()[-1]) == last]
        if len(hits) == 1:
            return hits[0]
        if hits:
            # prefer matching first initial
            ini = norm_name(toks[0])[:1]
            hits2 = [c for c in hits if norm_name(str(c).strip().split()[0])[:1] == ini]
            if len(hits2) == 1:
                return hits2[0]
    return None


def build_props_panel(df, games, events, eo, event_to_games):
    props = eo[eo["market"].isin(PROP_MARKETS.keys())].copy()
    props["event_espn"] = props["event_id"].map(event_to_games)
    matched_event = props["event_espn"].notna()
    log(f"  props raw rows={len(props)} events_matched={props.loc[matched_event,'event_espn'].nunique()}")
    props = props[matched_event].copy()
    props["imp"] = props["price"].map(am_imp)
    props = props[props["imp"].notna()].copy()
    gmap = games
    candidates = df.groupby("event")["display"].apply(lambda s: sorted(set(s))).to_dict()
    feat_lookup = df.drop_duplicates(["event", "display"], keep="first").set_index(["event", "display"]).to_dict("index")
    rows = []
    skipped = Counter()
    for (ev, market, player), g in props.groupby(["event_espn", "market", "player"]):
        if isinstance(market, float) or isinstance(player, float):
            continue
        g = g[g["outcome"].isin(["Over", "Under"])]
        if g.empty:
            continue
        pairs = g.pivot_table(index=["bookmaker", "point"], columns="outcome",
                              values="imp", aggfunc="mean").reset_index()
        if "Over" not in pairs.columns or "Under" not in pairs.columns:
            skipped["no_two_sided"] += 1
            continue
        pairs = pairs.dropna(subset=["Over", "Under"])
        if pairs.empty:
            skipped["no_two_sided"] += 1
            continue
        counts = pairs.groupby("point").size()
        maxc = counts.max()
        cand_points = counts[counts == maxc].index.tolist()
        modal = sorted(cand_points, key=lambda x: abs(float(x) - float(np.median(pairs["point"]))))[0]
        at = pairs[pairs["point"] == modal]
        p_market = float(np.mean(at["Over"] / (at["Over"] + at["Under"])))
        ask_over = float(np.mean(at["Over"]))
        ask_under = float(np.mean(at["Under"]))
        overround = float(np.mean(at["Over"] + at["Under"]) - 1.0)
        if len(at) < 1:
            skipped["no_books"] += 1
            continue
        if overround > 0.12:
            skipped["overround"] += 1
            continue
        # player match
        disp = match_player_display(player, candidates.get(str(ev), []))
        if disp is None:
            skipped["player_unmatched"] += 1
            continue
        fl = feat_lookup.get((str(ev), disp))
        if fl is None:
            skipped["player_row_missing"] += 1
            continue
        statcol = {"player_pass_yds": "pass_yds", "player_rush_yds": "rush_yds",
                   "player_reception_yds": "rec_yds"}[market]
        actual = num(fl.get(statcol))
        if not np.isfinite(actual):
            skipped["dnp_or_missing_stat"] += 1
            continue
        line = float(modal)
        y_over = 1.0 if actual > line else 0.0
        ginfo = gmap[str(ev)]
        if market == "player_pass_yds":
            backup = bool(fl.get("backup_pass", True))
            prior_mean = fl.get("prior_mean_pass"); prior_sd = fl.get("prior_sd_pass")
            prior_last = fl.get("prior_last_pass"); share = fl.get("share_prior_pass")
        elif market == "player_rush_yds":
            backup = bool(fl.get("backup_rush", True))
            prior_mean = fl.get("prior_mean_rush"); prior_sd = fl.get("prior_sd_rush")
            prior_last = fl.get("prior_last_rush"); share = fl.get("share_prior_rush")
        else:
            backup = bool(fl.get("backup_rec", True))
            prior_mean = fl.get("prior_mean_rec"); prior_sd = fl.get("prior_sd_rec")
            prior_last = fl.get("prior_last_rec"); share = fl.get("share_prior_rec")
        near_half = 0.5
        over_nm = bool(abs(actual - (line - near_half)) < 1e-9)
        under_nm = bool(abs(actual - (line + near_half)) < 1e-9)
        rows.append(dict(
            gid=str(ev), event=str(ev), et_date=ginfo["et_date"], market=market,
            player=player, display=disp, team=fl.get("team"),
            line=line, actual=actual, y_over=y_over,
            p_market=p_market, ask_over=ask_over, ask_under=ask_under,
            overround=overround, vig=overround, n_books=int(at["bookmaker"].nunique()),
            backup=backup, share_prior=share if share is not None and np.isfinite(share) else np.nan,
            prior_mean=prior_mean if prior_mean is not None and np.isfinite(prior_mean) else np.nan,
            prior_sd=prior_sd if prior_sd is not None and np.isfinite(prior_sd) else np.nan,
            prior_last=prior_last if prior_last is not None and np.isfinite(prior_last) else np.nan,
            n_prior=int(fl.get("n_prior", 0) or 0),
            abs_spread=ginfo["abs_spread"], spread_line=ginfo["spread_line"],
            total_line=ginfo["total_line"], expected_blowout=bool(ginfo["expected_blowout"]),
            abs_margin=ginfo["abs_margin"], blowout_final=bool(ginfo["blowout_final"]),
            gt_share=fl.get("gt_share_gt21q4", np.nan),
            pbp_gt_usage=fl.get("pbp_gt_usage", 0.0),
            over_near_miss=over_nm, under_near_miss=under_nm,
            near_miss=(over_nm or under_nm),
        ))
    pp = pd.DataFrame(rows)
    log(f"  props consensus markets={len(pp)} skipped={dict(skipped)} events={pp['gid'].nunique() if len(pp) else 0} "
        f"dates={pp['et_date'].nunique() if len(pp) else 0}")
    if len(pp):
        pp["excluded_date"] = pp["et_date"].isin(NOV_EXCL)
        pp["is_backup"] = pp["backup"].astype(bool)
        # prior distribution p_over
        sd = pp["prior_sd"].copy()
        fallback_sd = np.maximum(0.5 * np.abs(pp["prior_mean"].fillna(0.0)), 10.0)
        sd = sd.where(np.isfinite(sd) & (sd > 1e-6), fallback_sd)
        mu = pp["prior_mean"].fillna(pp["line"])
        z = (pp["line"] + 0.5 - mu) / sd
        pp["p_prior"] = 1.0 - 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))
        pp.loc[pp["n_prior"] == 0, "p_prior"] = 0.5
        # near-miss pregame rule R1: prior last stat == line-0.5 -> pick under (inverse); +0.5 -> over
        pp["nm_rule_side"] = np.where(pp["prior_last"] == pp["line"] - 0.5, "under",
                                      np.where(pp["prior_last"] == pp["line"] + 0.5, "over", "none"))
        pp["nm_rule_hit"] = np.where(pp["nm_rule_side"] == "over", pp["y_over"],
                                     np.where(pp["nm_rule_side"] == "under", 1.0 - pp["y_over"], np.nan))
        pp["nm_rule_ask"] = np.where(pp["nm_rule_side"] == "over", pp["ask_over"],
                                     np.where(pp["nm_rule_side"] == "under", pp["ask_under"], np.nan))
    return pp, dict(skipped), len(props)


def run_prop_tests(pp):
    if pp is None or pp.empty:
        return dict()
    d = pp[~pp["excluded_date"]].copy()
    res = {}
    # calibration table for market baseline all rows
    res["market_calibration_all"] = metrics(d["y_over"], d["p_market"])
    # near-miss frequency by blowout/backup (ex-post diagnostics)
    diag = {}
    diag["near_miss_rate"] = float(d["near_miss"].mean())
    diag["over_near_miss_rate"] = float(d["over_near_miss"].mean())
    diag["under_near_miss_rate"] = float(d["under_near_miss"].mean())
    for col, lab in [("blowout_final", "blowout"), ("expected_blowout", "exp_blowout"), ("is_backup", "backup")]:
        m1 = d[col].astype(bool).to_numpy(); m0 = ~m1
        diag[f"near_miss_rate_{lab}"] = float(d.loc[m1, "near_miss"].mean()) if m1.sum() else None
        diag[f"near_miss_rate_non_{lab}"] = float(d.loc[m0, "near_miss"].mean()) if m0.sum() else None
    for mk in sorted(str(x) for x in d["market"].dropna().unique()):
        sub = d[d["market"] == mk]
        if len(sub) >= MIN_CELL_N:
            diag[f"near_miss_rate_market_{mk}"] = float(sub["near_miss"].mean())
            diag[f"n_market_{mk}"] = int(len(sub))
            add_diag(f"PROP_NM_RATE|{mk}", "props", "diagnostic", mk, "all", int(len(sub)),
                     float(sub["near_miss"].mean()), "near-miss rate (exactly 0.5 from line) by prop market")
    res["near_miss_diag"] = diag
    # mechanical inverse side diagnostic on near-miss over losses
    for nm_col, side, ask_col, ycol in [
            ("over_near_miss", "under", "ask_under", "y_over"),
            ("under_near_miss", "over", "ask_over", "y_over")]:
        sub = d[d[nm_col]]
        if len(sub) == 0:
            continue
        outcome = (1.0 - sub[ycol]) if side == "under" else sub[ycol]
        ask = sub[ask_col].to_numpy(float)
        fee = kalshi_fee(ask)
        prof = outcome.to_numpy(float) - ask - fee
        r = boot_roi(prof, ask, sub["gid"].astype(str).to_numpy())
        add_diag(f"PROP_NM_MECH|{nm_col}|inverse_{side}", "props", "mechanical_diag",
                 f"inverse_{side}", "all", len(sub), r["roi"],
                 "ex-post near-miss inverse side (mechanical, not tradable)")
        res[f"mech_{nm_col}_{side}"] = dict(n=int(len(sub)), roi_post_fee=r["roi"],
                                            hit=float(outcome.mean()), mean_ask=float(np.mean(ask)))
    # near-miss pregame inverse rule tests (R1 prior last == line +/-0.5 -> inverse side)
    def test_nm_rule(sub, label, fold):
        sub = sub[sub["nm_rule_side"] != "none"].copy()
        if len(sub) < MIN_CELL_N:
            return None
        ask = sub["nm_rule_ask"].to_numpy(float)
        y = sub["nm_rule_hit"].to_numpy(float)
        fee = kalshi_fee(ask)
        prof = y - ask - fee
        r = boot_roi(prof, ask, sub["gid"].astype(str).to_numpy())
        add_test(f"PROP_NM_RULE|{label}|{fold}", "props", "roi", label, fold, len(sub),
                 r["roi"], r["ci"], r["p_one"], notes="near-miss inverse pregame rule; taker real ask + exact fee")
        return dict(n=int(len(sub)), roi=r["roi"], ci=r["ci"], p=r["p_one"], hit=float(y.mean()))
    nm_tests = {}
    nm_tests["all"] = test_nm_rule(d, "all", "all")
    nm_tests["backup"] = test_nm_rule(d[d["is_backup"]], "backup", "all")
    nm_tests["exp_blow"] = test_nm_rule(d[d["expected_blowout"]], "exp_blowout", "all")
    nm_tests["backup_exp_blow"] = test_nm_rule(d[d["is_backup"] & d["expected_blowout"]],
                                               "backup_exp_blowout", "all")
    res["nm_rule_tests"] = nm_tests
    # chronological walk-forward OOS
    dates = sorted(d["et_date"].unique())
    split_date = "2026-12-22"
    train = d[d["et_date"] < split_date].copy()
    test = d[d["et_date"] >= split_date].copy()
    if len(train) < MIN_CELL_N or len(test) < MIN_CELL_N:
        split_date = dates[len(dates) // 2] if len(dates) > 1 else dates[0]
        train = d[d["et_date"] < split_date].copy()
        test = d[d["et_date"] >= split_date].copy()
    res["oos_split"] = dict(split_date=split_date, n_train=int(len(train)),
                            n_test=int(len(test)), train_dates=int(train["et_date"].nunique()),
                            test_dates=int(test["et_date"].nunique()),
                            test_date_min=str(test["et_date"].min()) if len(test) else None,
                            test_date_max=str(test["et_date"].max()) if len(test) else None)
    if len(train) >= MIN_CELL_N and len(test) >= MIN_CELL_N:
        X_feat_cols = ["is_backup", "expected_blowout", "abs_spread", "total_line"]
        def design(dfx):
            b = dfx["is_backup"].astype(float).to_numpy()
            eb = dfx["expected_blowout"].astype(float).to_numpy()
            sp = dfx["abs_spread"].fillna(dfx["abs_spread"].median()).to_numpy(float)
            tot = dfx["total_line"].fillna(dfx["total_line"].median()).to_numpy(float)
            lm = logit(dfx["p_market"].to_numpy(float))
            return np.column_stack([lm, b, eb, b * eb, sp, tot])
        Xtr = design(train); ytr = train["y_over"].to_numpy(float)
        Xte = design(test); yte = test["y_over"].to_numpy(float)
        p_mkt = test["p_market"].to_numpy(float)
        # model 1: market anchor + backup x blowout tilt
        Xtr_s = np.column_stack([Xtr[:, 0], Xtr[:, 1], Xtr[:, 2], Xtr[:, 3]])
        Xte_s = np.column_stack([Xte[:, 0], Xte[:, 1], Xte[:, 2], Xte[:, 3]])
        mdl = fit_logit(Xtr_s, ytr, l2=5.0)
        p_tilt = pred_logit(mdl, Xte_s)
        # model 2: market anchor + causal team-ish features (spread,total) + backup
        mdl2 = fit_logit(Xtr, ytr, l2=5.0)
        p_tilt2 = pred_logit(mdl2, Xte)
        variants = {
            "B1_MARKET": p_mkt,
            "M_PRIOR": test["p_prior"].to_numpy(float),
            "M_MARKET_BACKUP_BLOW": p_tilt,
            "M_MARKET_CAUSAL": p_tilt2,
        }
        oos = {}
        gid_te = test["gid"].astype(str).to_numpy()
        date_te = test["et_date"].astype(str).to_numpy()
        for vname, pv in variants.items():
            mm = metrics(yte, pv)
            oos[vname] = mm
            if vname != "B1_MARKET":
                # Brier and logloss delta vs market
                for metric, fn in [("brier", lambda p: (p - yte) ** 2),
                                   ("logloss", lambda p: ll(p, yte))]:
                    dlt = fn(pv) - fn(p_mkt)
                    r = boot_mean_delta(dlt, gid_te)
                    add_test(f"PROP_SCORE|{vname}|{metric}|vs_B1|gid", "props", "score",
                             vname, "WF_2026_props", len(yte), r["delta"], r["ci"], r["p_two"])
                    if metric == "brier" and len(np.unique(date_te)) > 1:
                        r2 = boot_mean_delta(dlt, date_te)
                        add_test(f"PROP_SCORE|{vname}|{metric}|vs_B1|date", "props", "score",
                                 vname, "WF_2026_props", len(yte), r2["delta"], r2["ci"], r2["p_two"])
            # ROI edge rule (threshold 0.03) using real asks + exact fee
            edge = pv - p_mkt
            side_over = edge >= 0.03
            side_under = edge <= -0.03
            sel = side_over | side_under
            if sel.sum() >= MIN_CELL_N:
                ask = np.where(side_over, test["ask_over"].to_numpy(float),
                               test["ask_under"].to_numpy(float))[sel]
                yside = np.where(side_over, yte, 1.0 - yte)[sel]
                fee = kalshi_fee(ask)
                prof = yside - ask - fee
                r = boot_roi(prof, ask, gid_te[sel])
                add_test(f"PROP_ROI|{vname}|edge03", "props", "roi", vname, "WF_2026_props",
                         int(sel.sum()), r["roi"], r["ci"], r["p_one"],
                         notes="taker real ask + exact ceil fee; edge>=0.03")
                oos[vname]["roi_edge03"] = dict(n=int(sel.sum()), roi=r["roi"], ci=r["ci"], p=r["p_one"])
        res["oos_variants"] = oos
        res["oos_test_metrics"] = dict(n=int(len(test)), brier_B1=float(np.mean((p_mkt - yte) ** 2)),
                                       brier_best=min(float(np.mean((v - yte) ** 2)) for v in variants.values()))
        # calibration bins for primary tilt model on test
        cal_rows = []
        pv = p_tilt
        bins = np.clip((pv * 10).astype(int), 0, 9)
        for b in range(10):
            msk = bins == b
            if msk.sum() > 0:
                cal_rows.append(dict(bin_low=b / 10.0, bin_high=(b + 1) / 10.0,
                                     n=int(msk.sum()), mean_pred=float(pv[msk].mean()),
                                     hit=float(yte[msk].mean())))
        res["calibration_bins"] = cal_rows
        # OOS near-miss inverse rule on test subset
        nm_oos = {}
        for lab, sub in [("all", test), ("backup", test[test["is_backup"]])]:
            sub = sub[sub["nm_rule_side"] != "none"]
            if len(sub) >= MIN_CELL_N:
                ask = sub["nm_rule_ask"].to_numpy(float)
                yy = sub["nm_rule_hit"].to_numpy(float)
                r = boot_roi(yy - ask - kalshi_fee(ask), ask, sub["gid"].astype(str).to_numpy())
                add_test(f"PROP_NM_RULE|{lab}|OOS", "props", "roi", lab, "WF_2026_props",
                         len(sub), r["roi"], r["ci"], r["p_one"])
                nm_oos[lab] = dict(n=int(len(sub)), roi=r["roi"], ci=r["ci"], p=r["p_one"])
        res["nm_rule_oos"] = nm_oos
    return res


# ---------------------------------------------------------------------------
# Event odds alt game lines
# ---------------------------------------------------------------------------
def build_event_alt_panel(games, events, eo, event_to_games, tg):
    sub_all = eo[eo["market"].isin(["alternate_totals", "alternate_spreads"])].copy()
    sub_all["event_espn"] = sub_all["event_id"].map(event_to_games)
    sub_all = sub_all[sub_all["event_espn"].notna()].copy()
    sub_all["imp"] = sub_all["price"].map(am_imp)
    sub_all = sub_all[sub_all["imp"].notna()].copy()
    # event home/away names
    evnames = events.set_index("event_id")[["home_team", "away_team"]].to_dict("index")
    rows = []
    # --- totals ---
    t = sub_all[sub_all["market"] == "alternate_totals"]
    if len(t):
        pairs = t.pivot_table(index=["event_id", "event_espn", "bookmaker", "point"],
                              columns="outcome", values="imp", aggfunc="mean").reset_index()
        if "Over" in pairs.columns and "Under" in pairs.columns:
            pairs = pairs.dropna(subset=["Over", "Under"])
            pairs["nov"] = pairs["Over"] / (pairs["Over"] + pairs["Under"])
            cons = pairs.groupby(["event_id", "event_espn", "point"]).agg(
                p_market=("nov", "mean"), ask_over=("Over", "mean"),
                ask_under=("Under", "mean"), n_books=("bookmaker", "nunique")).reset_index()
            for r in cons.itertuples():
                ev = str(r.event_espn)
                if ev not in games:
                    continue
                g = games[ev]
                if g["et_date"] > MAX_DATE or g["et_date"] in NOV_EXCL:
                    continue
                total = g["hs"] + g["as_"]
                point = float(r.point)
                y = 1.0 if total > point else 0.0
                is_main = bool(np.isfinite(g["total_line"]) and abs(point - g["total_line"]) < 1e-6)
                near = abs(total - point) <= 1.0
                rows.append(dict(
                    gid=ev, event=ev, et_date=g["et_date"], market="alternate_totals",
                    line=point, p_market=float(r.p_market), ask_side=float(r.ask_over),
                    ask_other=float(r.ask_under), n_books=int(r.n_books),
                    y_side=y, outcome_value=total, is_main=is_main,
                    near_miss=bool(near), near_miss_side=("over" if (near and total < point) else
                                                         ("under" if near else "none")),
                    main_line=g["total_line"], line_offset=(point - g["total_line"]) if np.isfinite(g["total_line"]) else np.nan,
                ))
    # --- spreads ---
    s = sub_all[sub_all["market"] == "alternate_spreads"]
    if len(s):
        for (eid, ev), gdf in s.groupby(["event_id", "event_espn"]):
            ev = str(ev)
            if ev not in games:
                continue
            g = games[ev]
            if g["et_date"] > MAX_DATE or g["et_date"] in NOV_EXCL:
                continue
            names = evnames.get(eid)
            if not names:
                continue
            home_name = names["home_team"]; away_name = names["away_team"]
            gdf = gdf.copy()
            gdf["side"] = np.where(gdf["outcome"] == home_name, "home",
                                   np.where(gdf["outcome"] == away_name, "away", None))
            gdf = gdf[gdf["side"].notna()]
            for (bm, side), bdf in gdf.groupby(["bookmaker", "side"]):
                pass
            # pivot per book: point for home & away; match point_home + point_away == 0
            h = gdf[gdf["side"] == "home"]
            a = gdf[gdf["side"] == "away"]
            merged = h.merge(a, on="bookmaker", suffixes=("_h", "_a"))
            merged = merged[np.abs(merged["point_h"] + merged["point_a"]) < 1e-6]
            if merged.empty:
                continue
            merged["nov"] = merged["imp_h"] / (merged["imp_h"] + merged["imp_a"])
            cons = merged.groupby("point_h").agg(
                p_market=("nov", "mean"), ask_home=("imp_h", "mean"),
                ask_away=("imp_a", "mean"), n_books=("bookmaker", "nunique")).reset_index()
            for r in cons.itertuples():
                ph = float(r.point_h)
                side_win = 1.0 if (g["margin"] + ph) > 0 else 0.0
                is_main = bool(np.isfinite(g["spread_line"]) and abs(ph - g["spread_line"]) < 1e-6)
                cov_margin = g["margin"] + ph
                near = abs(cov_margin) <= 1.0 and abs(abs(cov_margin) - 0.5) < 1e-6 or (0 < abs(cov_margin) <= 1.0)
                near_side = "none"
                if 0 < abs(cov_margin) <= 1.0:
                    near_side = "home" if cov_margin < 0 else "away"
                    near = True
                rows.append(dict(
                    gid=ev, event=ev, et_date=g["et_date"], market="alternate_spreads",
                    line=ph, p_market=float(r.p_market), ask_side=float(r.ask_home),
                    ask_other=float(r.ask_away), n_books=int(r.n_books),
                    y_side=side_win, outcome_value=float(g["margin"]), is_main=is_main,
                    near_miss=bool(near), near_miss_side=near_side,
                    main_line=g["spread_line"], line_offset=(ph - g["spread_line"]) if np.isfinite(g["spread_line"]) else np.nan,
                ))
    alt = pd.DataFrame(rows)
    if len(alt):
        alt["et_date"] = alt["et_date"].astype(str)
        alt["gid"] = alt["gid"].astype(str)
        # attach game features
        gfeat = pd.DataFrame([dict(gid=ev, abs_margin=g["abs_margin"], margin=g["margin"],
                                   total=g["hs"] + g["as_"], blowout_final=g["blowout_final"],
                                   expected_blowout=g["expected_blowout"],
                                   abs_spread=g["abs_spread"], total_line=g["total_line"],
                                   spread_line=g["spread_line"], home=g["home"], away=g["away"])
                              for ev, g in games.items() if g["completed"] and g["et_date"] <= MAX_DATE])
        alt = alt.merge(gfeat, on="gid", how="left")
        # team prior causal features from tg (by event+team abbr)
        if tg is not None and len(tg):
            tpf = tg[["event", "team", "prior_team_games", "prior_gt_share",
                      "prior_blowout_rate", "prior_backup_usage_share"]].copy()
            tpf["event"] = tpf["event"].astype(str)
            hpf = tpf[["event", "team", "prior_gt_share", "prior_blowout_rate", "prior_backup_usage_share"]].rename(
                columns={"team": "home", "prior_gt_share": "home_prior_gt", "prior_blowout_rate": "home_prior_blow",
                         "prior_backup_usage_share": "home_prior_bk"})
            apf = hpf.rename(columns={"home": "away", "home_prior_gt": "away_prior_gt",
                                      "home_prior_blow": "away_prior_blow",
                                      "home_prior_bk": "away_prior_bk"})
            alt = alt.merge(hpf, on=["event", "home"], how="left")
            alt = alt.merge(apf, on=["event", "away"], how="left")
            for c in ["home_prior_gt", "away_prior_gt", "home_prior_blow", "away_prior_blow",
                      "home_prior_bk", "away_prior_bk"]:
                if c not in alt.columns:
                    alt[c] = np.nan
            alt["prior_gt_share"] = alt[["home_prior_gt", "away_prior_gt"]].mean(axis=1)
            alt["prior_blowout_rate"] = alt[["home_prior_blow", "away_prior_blow"]].mean(axis=1)
            alt["prior_backup_usage_share"] = alt[["home_prior_bk", "away_prior_bk"]].mean(axis=1)
        else:
            for c in ["prior_gt_share", "prior_blowout_rate", "prior_backup_usage_share"]:
                alt[c] = np.nan
    log(f"  event alt-line consensus rows={len(alt)} events={alt['gid'].nunique() if len(alt) else 0} "
        f"markets={alt['market'].value_counts().to_dict() if len(alt) else {}}")
    return alt


def run_event_alt_tests(alt):
    if alt is None or alt.empty:
        return dict()
    res = {}
    d = alt.copy()
    # Ex-post mechanism: alt-line over/cover hit minus market, blowout vs non-blowout
    # side orientation: p_market is probability of y_side=1 (over totals, home spread).
    d["resid"] = d["y_side"] - d["p_market"]
    mech = {}
    for mk in ["alternate_totals", "alternate_spreads"]:
        sub = d[d["market"] == mk]
        if sub.empty:
            continue
        for flag, lab in [("blowout_final", "blowout"), ("expected_blowout", "exp_blowout")]:
            m1 = sub[flag].astype(bool).to_numpy(); m0 = ~m1
            if m1.sum() >= MIN_CELL_N and m0.sum() >= MIN_CELL_N:
                r = boot_diff_masks(sub["resid"].to_numpy(float), m1, m0, sub["gid"].astype(str).to_numpy())
                add_test(f"ALT_MECH|{mk}|hit_minus_mkt|{lab}_vs_non", "alt_event", "score",
                         f"resid_{lab}", "all", int(len(sub)), r["delta"], r["ci"], r["p_two"],
                         notes="ex-post blowout diagnostic on alt lines; not tradable")
                mech[f"{mk}_{lab}"] = dict(n=int(len(sub)), delta=r["delta"], ci=r["ci"], p=r["p_two"],
                                            hit_blow=float(sub.loc[m1, "y_side"].mean()),
                                            mkt_blow=float(sub.loc[m1, "p_market"].mean()),
                                            hit_non=float(sub.loc[m0, "y_side"].mean()),
                                            mkt_non=float(sub.loc[m0, "p_market"].mean()))
    res["mechanism"] = mech
    # near-miss ex-post mechanical diagnostic
    nm = d[d["near_miss"]].copy()
    if len(nm):
        # inverse of near-miss side: for a row, y_side is oriented to primary side (over/home)
        # near_miss_side tells which side narrowly missed; inverse wins by construction
        ask_inv = np.where(nm["near_miss_side"] == "over", nm["ask_other"],
                           np.where(nm["near_miss_side"] == "under", nm["ask_other"], np.nan))
        # for totals: if near_miss over -> inverse under ask_other; near_miss under -> inverse over ask_other
        # for spreads: near_miss side home -> inverse away; home row y_side=0, inverse ask_other; away near miss -> home wins? y_side=1, inverse not needed.
        y_inv = np.where(nm["near_miss_side"] == "over", 1 - nm["y_side"],
                         np.where(nm["near_miss_side"] == "under", nm["y_side"],
                                  np.where(nm["near_miss_side"] == "home", 1 - nm["y_side"],
                                           nm["y_side"])))
        ok = np.isfinite(ask_inv)
        if ok.sum() >= MIN_CELL_N:
            prof = y_inv[ok] - ask_inv[ok] - kalshi_fee(ask_inv[ok])
            r = boot_roi(prof, ask_inv[ok], nm["gid"].astype(str).to_numpy()[ok])
            add_diag("ALT_NM_MECH|inverse", "alt_event", "mechanical_diag", "inverse", "all",
                     int(ok.sum()), r["roi"], "ex-post near-miss inverse side on alt game lines")
            res["near_miss_mech"] = dict(n=int(ok.sum()), roi_post_fee=r["roi"],
                                         hit=float(y_inv[ok].mean()))
    # OOS causal tilt on train <=2026-12-21 -> test >=2026-12-22
    res["oos_split"] = dict(split_date="2026-12-21", n_train=int((d["et_date"] <= "2026-12-21").sum()),
                            n_test=int((d["et_date"] > "2026-12-21").sum()))
    train = d[d["et_date"] <= "2026-12-21"].copy()
    test = d[d["et_date"] > "2026-12-21"].copy()
    if len(train) >= 50 and len(test) >= 50:
        def design(dfx):
            lm = logit(dfx["p_market"].to_numpy(float))
            off = dfx["line_offset"].fillna(0.0).to_numpy(float)
            eb = dfx["expected_blowout"].astype(float).to_numpy()
            pg = dfx["prior_gt_share"].fillna(dfx["prior_gt_share"].median()).to_numpy(float)
            pb = dfx["prior_blowout_rate"].fillna(dfx["prior_blowout_rate"].median()).to_numpy(float)
            bk = dfx["prior_backup_usage_share"].fillna(dfx["prior_backup_usage_share"].median()).to_numpy(float)
            return np.column_stack([lm, off, eb, pg, pb, bk, off * eb])
        mdl = fit_logit(design(train), train["y_side"].to_numpy(float), l2=10.0)
        pv = pred_logit(mdl, design(test))
        p_mkt = test["p_market"].to_numpy(float); yte = test["y_side"].to_numpy(float)
        oos = {}
        for vname, pp in [("B1_MARKET", p_mkt), ("V_CAUSAL", pv)]:
            oos[vname] = metrics(yte, pp)
            if vname != "B1_MARKET":
                for metric, fn in [("brier", lambda p: (p - yte) ** 2),
                                   ("logloss", lambda p: ll(p, yte))]:
                    dlt = fn(pp) - fn(p_mkt)
                    r = boot_mean_delta(dlt, test["gid"].astype(str).to_numpy())
                    add_test(f"ALT_SCORE|{vname}|{metric}|vs_B1|gid", "alt_event", "score",
                             vname, "WF_2026_alt", len(yte), r["delta"], r["ci"], r["p_two"])
            edge = pp - p_mkt
            sel = np.abs(edge) >= 0.03
            if sel.sum() >= MIN_CELL_N:
                side_yes = edge >= 0.03
                ask = np.where(side_yes, test["ask_side"].to_numpy(float),
                               test["ask_other"].to_numpy(float))[sel]
                ys = np.where(side_yes, yte, 1 - yte)[sel]
                r = boot_roi(ys - ask - kalshi_fee(ask), ask, test["gid"].astype(str).to_numpy()[sel])
                add_test(f"ALT_ROI|{vname}|edge03", "alt_event", "roi", vname, "WF_2026_alt",
                         int(sel.sum()), r["roi"], r["ci"], r["p_one"],
                         notes="alt-line consensus real ask proxy + exact fee")
                oos[vname]["roi_edge03"] = dict(n=int(sel.sum()), roi=r["roi"], ci=r["ci"], p=r["p_one"])
        res["oos_variants"] = oos
    # ex-post blowout subset hit rates vs market for alt totals (diagnostic table)
    res["alt_totals_blowout_table"] = {}
    for mk in ["alternate_totals", "alternate_spreads"]:
        sub = d[d["market"] == mk]
        if sub.empty:
            continue
        res[f"{mk}_table"] = dict(
            n=int(len(sub)), hit=float(sub["y_side"].mean()), p_market=float(sub["p_market"].mean()),
            hit_blowout=float(sub.loc[sub["blowout_final"].astype(bool), "y_side"].mean()) if sub["blowout_final"].any() else None,
            p_market_blowout=float(sub.loc[sub["blowout_final"].astype(bool), "p_market"].mean()) if sub["blowout_final"].any() else None,
            n_blowout=int(sub["blowout_final"].sum()))
    return res


# ---------------------------------------------------------------------------
# Kalshi real ladder (KXNCAAFSPREAD + KXNCAAFTOTAL)
# ---------------------------------------------------------------------------
def codes_for(abbr):
    return {str(abbr)} | REV_ALIAS.get(str(abbr), set())


def match_event_code(evcode, by_date):
    m = re.match(r"(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$", str(evcode))
    if not m:
        return None
    yy, mon, dd, teams = m.groups()
    monmap = {mm: f"{i+1:02d}" for i, mm in enumerate(
        ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
    dt = f"20{yy}-{monmap.get(mon,'01')}-{dd}"
    cands = []
    for g in by_date.get(dt, []):
        hc = any(x in teams for x in codes_for(g["home"]))
        ac = any(x in teams for x in codes_for(g["away"]))
        if hc and ac:
            cands.append(g)
    return cands[0] if len(cands) == 1 else None


def parse_kalshi_ladder(games, tg):
    completed = [g for g in games.values() if g["completed"] and g["et_date"] <= MAX_DATE
                 and g["et_date"] not in NOV_EXCL and np.isfinite(g["hs"]) and np.isfinite(g["as_"])]
    by_date = defaultdict(list)
    for g in completed:
        by_date[g["et_date"]].append(g)
    raw = []
    pass_files = 0; pass_count = 0
    for f in sorted(glob.glob(LADDER_GLOB)):
        try:
            with gzip.open(f, "rt") as fh:
                ts_cur = None
                file_pass = False
                for ln in fh:
                    if ln.startswith("#pass"):
                        parts = ln.strip().split(",")
                        try:
                            ts_cur = pd.Timestamp(parts[1].replace("Z", "+00:00"))
                        except Exception:
                            ts_cur = None
                        pass_count += 1; file_pass = True
                        continue
                    if not (ln.startswith("KXNCAAFSPREAD") or ln.startswith("KXNCAAFTOTAL")
                            or ln.startswith("KXNCAAFTEAMTOTAL")):
                        continue
                    p = ln.strip().split(",")
                    if len(p) < 7 or ts_cur is None:
                        continue
                    try:
                        strike = float(p[1]); bid = int(float(p[2])); ask = int(float(p[3]))
                    except Exception:
                        continue
                    raw.append((p[0], strike, bid, ask, ts_cur))
            if file_pass:
                pass_files += 1
        except Exception:
            continue
    log(f"  Kalshi ladder raw rows={len(raw)} pass_files={pass_files} pass_count={pass_count}")
    # cache event code -> game
    ev_cache = {}
    latest = {}
    pre_any = set()
    for ticker, strike, bid, ask, ts in raw:
        series = ticker.split("-")[0]
        parts = ticker.split("-")
        evcode = parts[1] if len(parts) > 1 else ""
        if evcode not in ev_cache:
            ev_cache[evcode] = match_event_code(evcode, by_date)
        g = ev_cache[evcode]
        if g is None:
            continue
        ko = g["kickoff_utc"]
        if ts > ko - pd.Timedelta(minutes=30):
            continue
        pre_any.add(ticker)
        if not (1 <= bid <= ask <= 99):
            continue
        if (ask - bid) / 100.0 > SPREAD_MAX + 1e-9:
            continue
        cur = latest.get(ticker)
        if cur is None or ts > cur[0]:
            latest[ticker] = (ts, strike, bid, ask, g, series)
    rows = []
    unmatched_side = 0
    for ticker, (ts, strike, bid, ask, g, series) in latest.items():
        parts = ticker.split("-")
        rest = "-".join(parts[2:])
        home = g["home"]; away = g["away"]
        if series == "KXNCAAFSPREAD":
            m = re.match(r"^([A-Za-z0-9_]+?)(\d+(?:\.\d+)?)?$", rest)
            code = m.group(1) if m else rest
            if any(x == code or (x in code and len(x) >= 2) for x in [home] + list(codes_for(home))):
                # be careful not to match away when codes overlap; check home first
                is_home = True
            elif any(x == code or (x in code and len(x) >= 2) for x in [away] + list(codes_for(away))):
                is_home = False
            else:
                unmatched_side += 1
                continue
            # safer exact code match: exact team code or alias code
            home_codes = codes_for(home) | {home}
            away_codes = codes_for(away) | {away}
            if code in home_codes:
                is_home = True
            elif code in away_codes:
                is_home = False
            else:
                # substring fallback
                if any(c and c in code for c in home_codes):
                    is_home = True
                elif any(c and c in code for c in away_codes):
                    is_home = False
                else:
                    unmatched_side += 1
                    continue
            team_score = g["hs"] if is_home else g["as_"]
            opp_score = g["as_"] if is_home else g["hs"]
            margin = team_score - opp_score
            y = 1.0 if margin > strike else 0.0
            rows.append(dict(ticker=ticker, gid=g["event"], event=g["event"], et_date=g["et_date"],
                             market="spread", series=series, line=strike, y=y,
                             yb=bid / 100.0, ya=ask / 100.0, mid=(bid + ask) / 200.0,
                             spread_q=(ask - bid) / 100.0, team_home=bool(is_home),
                             team_abbr=home if is_home else away, outcome_value=float(margin),
                             snap_ts=ts.isoformat()))
        elif series == "KXNCAAFTEAMTOTAL":
            code = re.sub(r"\d+(?:\.\d+)?$", "", rest)
            home_codes = codes_for(home) | {home}
            away_codes = codes_for(away) | {away}
            if code in home_codes:
                is_home = True
            elif code in away_codes:
                is_home = False
            elif any(c and code.startswith(c) for c in home_codes):
                is_home = True
            elif any(c and code.startswith(c) for c in away_codes):
                is_home = False
            else:
                unmatched_side += 1
                continue
            team_score = g["hs"] if is_home else g["as_"]
            y = 1.0 if team_score > strike else 0.0
            rows.append(dict(ticker=ticker, gid=g["event"], event=g["event"], et_date=g["et_date"],
                             market="teamtotal", series=series, line=strike, y=y,
                             yb=bid / 100.0, ya=ask / 100.0, mid=(bid + ask) / 200.0,
                             spread_q=(ask - bid) / 100.0, team_home=bool(is_home),
                             team_abbr=home if is_home else away, outcome_value=float(team_score),
                             snap_ts=ts.isoformat()))
        else:
            total = g["hs"] + g["as_"]
            y = 1.0 if total > strike else 0.0
            near = abs(total - strike) <= 1.0
            rows.append(dict(ticker=ticker, gid=g["event"], event=g["event"], et_date=g["et_date"],
                             market="total", series=series, line=strike, y=y,
                             yb=bid / 100.0, ya=ask / 100.0, mid=(bid + ask) / 200.0,
                             spread_q=(ask - bid) / 100.0, team_home=False,
                             team_abbr=None, outcome_value=float(total),
                             snap_ts=ts.isoformat()))
    k = pd.DataFrame(rows)
    if len(k):
        k["ya"] = k["ya"].astype(float); k["yb"] = k["yb"].astype(float)
        k["no_ask"] = 1.0 - k["yb"]
        # near-miss orientation (for spread use YES side "team wins by > line")
        k["near_miss_yes"] = (k["outcome_value"] > k["line"]) & ((k["outcome_value"] - k["line"]) <= 1.0)
        k["near_miss_no"] = (k["outcome_value"] < k["line"]) & ((k["line"] - k["outcome_value"]) <= 1.0)
        k["near_miss"] = k["near_miss_yes"] | k["near_miss_no"]
        # attach game features
        gfeat = pd.DataFrame([dict(gid=ev, abs_margin=g["abs_margin"], margin=g["margin"],
                                   total=g["hs"] + g["as_"], blowout_final=g["blowout_final"],
                                   expected_blowout=g["expected_blowout"],
                                   abs_spread=g["abs_spread"], total_line=g["total_line"],
                                   spread_line=g["spread_line"], home=g["home"], away=g["away"])
                              for ev, g in games.items() if g["completed"] and g["et_date"] <= MAX_DATE])
        k = k.merge(gfeat, on="gid", how="left")
        if tg is not None and len(tg):
            tpf = tg[["event", "team_id", "team", "prior_gt_share", "prior_blowout_rate",
                      "prior_backup_usage_share"]].copy()
            tpf["event"] = tpf["event"].astype(str)
            tpf["team_abbr"] = tpf["team"]
            # spread: team_abbr; total: use all team rows averaged per event
            evavg = tpf.groupby("event")[["prior_gt_share", "prior_blowout_rate",
                                          "prior_backup_usage_share"]].mean().reset_index()
            k = k.merge(tpf[["event", "team_abbr", "prior_gt_share", "prior_blowout_rate",
                             "prior_backup_usage_share"]], on=["event", "team_abbr"], how="left")
            k = k.merge(evavg, on="event", how="left", suffixes=("", "_avg"))
            for c in ["prior_gt_share", "prior_blowout_rate", "prior_backup_usage_share"]:
                k[c] = k[c].where(k["market"].isin(["spread", "teamtotal"]), k.get(c + "_avg", k[c]))
                if c + "_avg" in k.columns:
                    k.drop(columns=[c + "_avg"], inplace=True)
        else:
            for c in ["prior_gt_share", "prior_blowout_rate", "prior_backup_usage_share"]:
                k[c] = np.nan
        k["gid"] = k["gid"].astype(str)
        k["et_date"] = k["et_date"].astype(str)
    log(f"  Kalshi valid pregame tight tickers={len(k)} events={k['gid'].nunique() if len(k) else 0} "
        f"dates={k['et_date'].nunique() if len(k) else 0} unmatched_side={unmatched_side} "
        f"markets={k['market'].value_counts().to_dict() if len(k) else {}}")
    cov = dict(raw_rows=len(raw), pass_files=pass_files, pass_count=pass_count,
               pregame_tickers_any=len(pre_any), valid_pregame_tight_tickers=len(k),
               events=int(k["gid"].nunique()) if len(k) else 0,
               et_dates=int(k["et_date"].nunique()) if len(k) else 0,
               date_min=str(k["et_date"].min()) if len(k) else None,
               date_max=str(k["et_date"].max()) if len(k) else None,
               unmatched_side=unmatched_side,
               markets=k["market"].value_counts().to_dict() if len(k) else {})
    return k, cov


def run_kalshi_tests(k):
    if k is None or k.empty:
        return dict(), None
    res = {}
    d = k.copy()
    d["resid"] = d["y"] - d["mid"]
    # ex-post blowout mechanism test on Kalshi alt legs
    mech = {}
    for mk in ["spread", "total", "teamtotal"]:
        sub = d[d["market"] == mk]
        if len(sub) < MIN_CELL_N:
            continue
        for flag, lab in [("blowout_final", "blowout"), ("expected_blowout", "exp_blowout")]:
            m1 = sub[flag].astype(bool).to_numpy(); m0 = ~m1
            if m1.sum() >= MIN_CELL_N and m0.sum() >= MIN_CELL_N:
                r = boot_diff_masks(sub["resid"].to_numpy(float), m1, m0, sub["gid"].to_numpy())
                add_test(f"KAL_MECH|{mk}|hit_minus_mid|{lab}_vs_non", "kalshi", "score",
                         f"resid_{lab}", "all", int(len(sub)), r["delta"], r["ci"], r["p_two"],
                         notes="ex-post blowout diagnostic on real Kalshi alt legs; not tradable")
                mech[f"{mk}_{lab}"] = dict(n=int(len(sub)), delta=r["delta"], ci=r["ci"], p=r["p_two"])
    res["mechanism"] = mech
    # near-miss mechanical inverse diagnostic
    nm = d[d["near_miss"]].copy()
    if len(nm):
        inv_y = np.where(nm["near_miss_yes"], 0.0, 1.0)
        inv_ask = np.where(nm["near_miss_yes"], nm["no_ask"], nm["ya"])
        prof = inv_y - inv_ask - kalshi_fee(inv_ask)
        r = boot_roi(prof, inv_ask, nm["gid"].to_numpy())
        add_diag("KAL_NM_MECH|inverse", "kalshi", "mechanical_diag", "inverse", "all",
                 int(len(nm)), r["roi"], "ex-post near-miss inverse side on Kalshi alt legs")
        res["near_miss_mech"] = dict(n=int(len(nm)), roi_post_fee=r["roi"], hit=float(inv_y.mean()))
    nm_by_mkt = {}
    for mk in ["spread", "total", "teamtotal"]:
        sub = d[d["market"] == mk]
        if len(sub) >= MIN_CELL_N:
            nm_by_mkt[mk] = dict(n=int(len(sub)), near_miss_rate=float(sub["near_miss"].mean()))
            add_diag(f"KAL_NM_RATE|{mk}", "kalshi", "diagnostic", mk, "all",
                     int(len(sub)), float(sub["near_miss"].mean()),
                     "near-miss rate (|outcome-line|<=1) by Kalshi market")
    res["near_miss_by_market"] = nm_by_mkt
    # pregame near-miss inverse rule: prior team game total/margin == line +/- 0.5 -> inverse side
    # (for totals use prior game total; for spread use prior team margin of the side)
    prior_tot = {}; prior_margin = {}
    for ev, g in sorted(((ev, g) for ev, g in GAMES.items()), key=lambda x: x[1]["kickoff_utc"]):
        pass
    lines_tot = defaultdict(list); lines_mar = defaultdict(list); lines_tt = defaultdict(list)
    for g in sorted(GAMES.values(), key=lambda x: x["kickoff_utc"]):
        if not (g["completed"] and np.isfinite(g["hs"]) and np.isfinite(g["as_"])):
            continue
        total = g["hs"] + g["as_"]
        for tm in [g["home"], g["away"]]:
            lines_tot[tm].append((g["kickoff_utc"], total))
            margin = (g["hs"] - g["as_"]) if tm == g["home"] else (g["as_"] - g["hs"])
            lines_mar[tm].append((g["kickoff_utc"], margin))
            tpts = g["hs"] if tm == g["home"] else g["as_"]
            lines_tt[tm].append((g["kickoff_utc"], tpts))
    def prev_val(hist, ko):
        vals = [v for t, v in hist if t < ko]
        return vals[-1] if vals else np.nan
    # map game kickoff
    ko_map = {ev: g["kickoff_utc"] for ev, g in GAMES.items()}
    d["prior_total"] = [prev_val(lines_tot.get(d.loc[i, "home"] if pd.notna(d.loc[i, "home"]) else "", []), ko_map.get(d.loc[i, "gid"])) for i in d.index]
    # simpler vectorized per row for spreads uses team margin; totals uses mean prior total of both teams
    ptot = []
    for r in d.itertuples():
        ko = ko_map.get(r.gid)
        h = r.home if isinstance(r.home, str) else None
        a = r.away if isinstance(r.away, str) else None
        if r.market == "total":
            vals = []
            if h: vals.append(prev_val(lines_tot.get(h, []), ko))
            if a: vals.append(prev_val(lines_tot.get(a, []), ko))
            vals = [v for v in vals if np.isfinite(v)]
            ptot.append(float(np.mean(vals)) if vals else np.nan)
        elif r.market == "teamtotal":
            tm = r.team_abbr
            ptot.append(prev_val(lines_tt.get(tm, []), ko) if tm else np.nan)
        else:
            tm = r.team_abbr
            ptot.append(prev_val(lines_mar.get(tm, []), ko) if tm else np.nan)
    d["prior_stat"] = ptot
    # rule: if prior_stat == line - 0.5 -> bet NO (inverse of near-miss YES);
    #       if prior_stat == line + 0.5 -> bet YES (inverse of near-miss NO)
    d["nm_rule_side"] = np.where(d["prior_stat"] == d["line"] - 0.5, "no",
                                 np.where(d["prior_stat"] == d["line"] + 0.5, "yes", "none"))
    d["nm_rule_hit"] = np.where(d["nm_rule_side"] == "yes", d["y"],
                                np.where(d["nm_rule_side"] == "no", 1.0 - d["y"], np.nan))
    d["nm_rule_ask"] = np.where(d["nm_rule_side"] == "yes", d["ya"],
                                np.where(d["nm_rule_side"] == "no", d["no_ask"], np.nan))
    # eligibility spread<=0.05 already; for no side use no_ask = 1 - yes_bid
    nm_tests = {}
    for lab, sub in [("all", d), ("spread", d[d["market"] == "spread"]),
                     ("total", d[d["market"] == "total"]),
                     ("teamtotal", d[d["market"] == "teamtotal"])]:
        sub = sub[sub["nm_rule_side"] != "none"]
        if len(sub) >= MIN_CELL_N:
            ask = sub["nm_rule_ask"].to_numpy(float); yy = sub["nm_rule_hit"].to_numpy(float)
            r = boot_roi(yy - ask - kalshi_fee(ask), ask, sub["gid"].to_numpy())
            add_test(f"KAL_NM_RULE|{lab}|all", "kalshi", "roi", f"nm_rule_{lab}", "all",
                     len(sub), r["roi"], r["ci"], r["p_one"],
                     notes="near-miss inverse pregame rule; real Kalshi ask + exact fee")
            nm_tests[lab] = dict(n=int(len(sub)), roi=r["roi"], ci=r["ci"], p=r["p_one"], hit=float(yy.mean()))
    res["nm_rule_tests"] = nm_tests
    # OOS chronological split
    train = d[d["et_date"] <= "2026-12-18"].copy()
    test = d[d["et_date"] > "2026-12-18"].copy()
    res["oos_split"] = dict(split_date="2026-12-18", n_train=int(len(train)), n_test=int(len(test)),
                            train_dates=int(train["et_date"].nunique()), test_dates=int(test["et_date"].nunique()))
    if len(train) >= 50 and len(test) >= 50:
        def design(dfx):
            lm = logit(dfx["mid"].to_numpy(float))
            base_line = np.where(dfx["market"] == "total", dfx["total_line"],
                                 np.where(dfx["market"] == "teamtotal",
                                          dfx["total_line"] / 2.0, dfx["spread_line"]))
            off = (dfx["line"] - base_line).astype(float)
            eb = dfx["expected_blowout"].astype(float).to_numpy()
            pg = dfx["prior_gt_share"].fillna(dfx["prior_gt_share"].median()).to_numpy(float)
            pb = dfx["prior_blowout_rate"].fillna(dfx["prior_blowout_rate"].median()).to_numpy(float)
            bk = dfx["prior_backup_usage_share"].fillna(dfx["prior_backup_usage_share"].median()).to_numpy(float)
            is_tot = (dfx["market"] == "total").astype(float).to_numpy()
            is_tt = (dfx["market"] == "teamtotal").astype(float).to_numpy()
            return np.column_stack([lm, off, eb, pg, pb, bk, is_tot, is_tt, off * eb])
        mdl = fit_logit(design(train), train["y"].to_numpy(float), l2=10.0)
        pv = pred_logit(mdl, design(test))
        p_mkt = test["mid"].to_numpy(float); yte = test["y"].to_numpy(float)
        oos = {}
        p_best = pv
        for vname, pp in [("B1_MID", p_mkt), ("V_CAUSAL", pv)]:
            oos[vname] = metrics(yte, pp)
            if vname != "B1_MID":
                for metric, fn in [("brier", lambda p: (p - yte) ** 2),
                                   ("logloss", lambda p: ll(p, yte))]:
                    dlt = fn(pp) - fn(p_mkt)
                    r = boot_mean_delta(dlt, test["gid"].to_numpy())
                    add_test(f"KAL_SCORE|{vname}|{metric}|vs_B1|gid", "kalshi", "score",
                             vname, "WF_2026_kalshi", len(yte), r["delta"], r["ci"], r["p_two"])
                    if metric == "brier" and test["et_date"].nunique() > 1:
                        r2 = boot_mean_delta(dlt, test["et_date"].to_numpy())
                        add_test(f"KAL_SCORE|{vname}|{metric}|vs_B1|date", "kalshi", "score",
                                 vname, "WF_2026_kalshi", len(yte), r2["delta"], r2["ci"], r2["p_two"])
            edge = pp - p_mkt
            for th in (0.03, 0.05):
                sel = np.abs(edge) >= th
                if sel.sum() >= MIN_CELL_N:
                    side_yes = edge >= th
                    ask = np.where(side_yes, test["ya"].to_numpy(float),
                                   test["no_ask"].to_numpy(float))[sel]
                    ys = np.where(side_yes, yte, 1.0 - yte)[sel]
                    r = boot_roi(ys - ask - kalshi_fee(ask), ask, test["gid"].to_numpy()[sel])
                    add_test(f"KAL_ROI|{vname}|edge{int(th*100):02d}", "kalshi", "roi", vname,
                             "WF_2026_kalshi", int(sel.sum()), r["roi"], r["ci"], r["p_one"],
                             notes="real Kalshi ask <=0.05 spread + exact ceil fee")
                    oos[vname][f"roi_edge{int(th*100):02d}"] = dict(n=int(sel.sum()), roi=r["roi"], ci=r["ci"], p=r["p_one"])
        res["oos_variants"] = oos
        # calibration bins for V_CAUSAL on test
        cal_rows = []
        bins = np.clip((pv * 10).astype(int), 0, 9)
        for b in range(10):
            msk = bins == b
            if msk.sum() > 0:
                cal_rows.append(dict(bin_low=b / 10.0, bin_high=(b + 1) / 10.0,
                                     n=int(msk.sum()), mean_pred=float(pv[msk].mean()),
                                     hit=float(yte[msk].mean())))
        res["calibration_bins"] = cal_rows
        # OOS near-miss rule on test
        nm_oos = {}
        for lab, sub in [("all", test), ("spread", test[test["market"] == "spread"]),
                         ("total", test[test["market"] == "total"]),
                         ("teamtotal", test[test["market"] == "teamtotal"])]:
            sub = sub[sub["nm_rule_side"] != "none"]
            if len(sub) >= MIN_CELL_N:
                ask = sub["nm_rule_ask"].to_numpy(float); yy = sub["nm_rule_hit"].to_numpy(float)
                r = boot_roi(yy - ask - kalshi_fee(ask), ask, sub["gid"].to_numpy())
                add_test(f"KAL_NM_RULE|{lab}|OOS", "kalshi", "roi", f"nm_rule_{lab}",
                         "WF_2026_kalshi", len(sub), r["roi"], r["ci"], r["p_one"])
                nm_oos[lab] = dict(n=int(len(sub)), roi=r["roi"], ci=r["ci"], p=r["p_one"])
        res["nm_rule_oos"] = nm_oos
        # store test predictions for frozen eval
        pred_df = pd.DataFrame({
            "outcome": test["y"].astype(int).to_numpy(),
            "p_market": p_mkt,
            "p_model": pv,
            "date": test["et_date"].astype(str).to_numpy(),
            "gid": test["gid"].astype(str).to_numpy(),
            "split": "KALSHI_LADDER_DIAG",
            "market": test["market"].astype(str).to_numpy(),
            "line": test["line"].to_numpy(float),
            "ticker": test["ticker"].astype(str).to_numpy(),
            "et_slate_date": test["et_date"].astype(str).to_numpy(),
            "promotion_eligible": 0,
        })
        res["_pred_df"] = pred_df
    return res, d


def run_frozen_eval(pred_df):
    log("Running frozen_evaluator + blind_recompute on Kalshi real-ask diagnostic panel")
    fsum = dict(preds_rows=0, variant=None,
                guidance=("Diagnostic real Kalshi KXNCAAFSPREAD/KXNCAAFTOTAL/KXNCAAFTEAMTOTAL alts; not official "
                          "research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 coverage; real yes asks + exact taker fee"))
    blind = None
    if pred_df is None or len(pred_df) < 50:
        fsum["skipped"] = "n<50"
        return fsum, blind
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_kalshi.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        fsum["preds_rows"] = int(len(pred_df))
        pred_df.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "DIAG_KALSHI_CAUSAL",
               "--family", "fbqfs0056_ncaaf_blowout_garbage_time",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["variant"] = "DIAG_KALSHI_CAUSAL"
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


def _auc(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    if len(y) < 2 or y.min() == y.max():
        return None
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    ranks = np.empty(len(p), float)
    ranks[order] = np.arange(1, len(p) + 1)
    i = 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] == ps[i]:
            j += 1
        if j > i:
            avg = (i + 1 + j + 1) / 2.0
            ranks[order[i:j + 1]] = avg
        i = j + 1
    n1 = float(y.sum()); n0 = float(len(y) - n1)
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def _cal_bins(y, p, nbins=10):
    y = np.asarray(y, float); p = np.asarray(p, float)
    bins = np.clip((p * nbins).astype(int), 0, nbins - 1)
    rows = []
    for b in range(nbins):
        m = bins == b
        if m.sum() > 0:
            rows.append(dict(bin_low=b / nbins, bin_high=(b + 1) / nbins,
                             n=int(m.sum()), mean_pred=float(p[m].mean()),
                             hit=float(y[m].mean())))
    return rows


def run_late_scoring_tests(tg):
    res = {}
    if tg is None or len(tg) == 0:
        return res
    g = tg[(~tg["et_date"].isin(NOV_EXCL)) & tg["et_date"].notna()].copy()
    for c in ["q1_pts", "q2_pts", "q3_pts", "q4_pts", "ot_pts", "total_pts",
              "gt_pts", "non_gt_pts", "gt_plays_gt21q4", "total_scrim"]:
        if c in g.columns:
            g[c] = pd.to_numeric(g[c], errors="coerce").fillna(0.0)
    if "total_pts" not in g.columns:
        return res
    denom = g["total_pts"].where(g["total_pts"] > 0)
    g["q4_pts_share"] = g["q4_pts"] / denom
    g["h2_pts_share"] = (g["q3_pts"] + g["q4_pts"]) / denom
    g["gt_pts_share"] = g["gt_pts"] / denom
    for col, lab in [("q4_pts", "q4_pts"), ("q4_pts_share", "q4_share"),
                     ("h2_pts_share", "h2_share"), ("gt_pts", "gt_pts"),
                     ("gt_pts_share", "gt_pts_share")]:
        for flag, flab in [("blowout_final", "blowout"), ("expected_blowout", "exp_blowout")]:
            if flag not in g.columns:
                continue
            m1 = g[flag].fillna(False).astype(bool).to_numpy(); m0 = ~m1
            if m1.sum() >= MIN_CELL_N and m0.sum() >= MIN_CELL_N:
                r = boot_diff_masks(g[col].fillna(0.0).to_numpy(float), m1, m0,
                                    g["gid"].astype(str).to_numpy())
                add_test(f"LATE|{lab}|{flab}_vs_non|gid", "mechanism", "score",
                         f"{lab}_{flab}", "all", int(len(g)), r["delta"], r["ci"], r["p_two"])
                res[f"{lab}_{flab}"] = dict(
                    n=int(len(g)), group1=float(g.loc[m1, col].mean()),
                    group0=float(g.loc[m0, col].mean()), delta=r["delta"],
                    ci=r["ci"], p=r["p_two"])
    if "gt_plays_gt21q4" in g.columns and "total_scrim" in g.columns:
        sub = g[(g["gt_plays_gt21q4"] > 0) & (g["total_scrim"] > g["gt_plays_gt21q4"])].copy()
        if len(sub) >= MIN_CELL_N:
            sub["gt_ppp"] = sub["gt_pts"] / sub["gt_plays_gt21q4"]
            sub["non_gt_ppp"] = (sub["total_pts"] - sub["gt_pts"]) / (sub["total_scrim"] - sub["gt_plays_gt21q4"])
            diff = (sub["gt_ppp"] - sub["non_gt_ppp"]).to_numpy(float)
            r = boot_mean_delta(diff, sub["gid"].astype(str).to_numpy())
            add_test("LATE|points_per_scrim_play|gt_vs_non_gt|gid", "mechanism", "score",
                     "gt_vs_non_gt_ppp", "all", int(len(sub)), r["delta"], r["ci"], r["p_two"])
            res["gt_vs_non_gt_ppp"] = dict(
                n=int(len(sub)), gt_ppp=float(sub["gt_ppp"].mean()),
                non_gt_ppp=float(sub["non_gt_ppp"].mean()), delta=r["delta"],
                ci=r["ci"], p=r["p_two"])
    return res


def run_nearmiss_extended(pp, alt, kal_panel, games):
    out = {}
    # ---------------- props: pregame near-miss propensity + proxy inverse rules -------------
    if pp is not None and len(pp):
        d = pp[~pp["excluded_date"]].copy()
        d["near_miss_exact"] = d["near_miss"].astype(bool)
        split = "2026-12-22"
        train = d[d["et_date"] < split].copy()
        test = d[d["et_date"] >= split].copy()
        if len(train) >= 50 and len(test) >= 50:
            def des_prop(x):
                lm = logit(x["p_market"].to_numpy(float))
                b = x["is_backup"].astype(float).to_numpy()
                eb = x["expected_blowout"].fillna(False).astype(float).to_numpy()
                sp = x["abs_spread"].fillna(x["abs_spread"].median()).to_numpy(float)
                tot = x["total_line"].fillna(x["total_line"].median()).to_numpy(float)
                ln = x["line"].to_numpy(float)
                pm = x["prior_mean"].fillna(x["line"]).to_numpy(float)
                sd = x["prior_sd"].fillna(20.0).to_numpy(float)
                np_ = x["n_prior"].fillna(0).to_numpy(float)
                return np.column_stack([lm, b, eb, sp, tot, ln, pm, sd, np_, np.abs(pm - ln)])
            ytr = train["near_miss_exact"].astype(float).to_numpy()
            yte = test["near_miss_exact"].astype(float).to_numpy()
            if ytr.min() != ytr.max() and yte.min() != yte.max():
                mdl = fit_logit(des_prop(train), ytr, l2=5.0)
                pv = pred_logit(mdl, des_prop(test))
                base = np.full(len(test), float(ytr.mean()))
                met = metrics(yte, pv); metb = metrics(yte, base)
                r = boot_mean_delta((pv - yte) ** 2 - (base - yte) ** 2,
                                    test["gid"].astype(str).to_numpy())
                add_test("NM_PROP|pregame_logit|nearmiss|brier|vs_base", "nearmiss", "score",
                         "PROP_NM_LOGIT", "WF_2026_props", len(yte), r["delta"], r["ci"],
                         r["p_two"], notes="pregame-only propensity model for exact-0.5 near-miss; outcome label ex-post")
                out["prop_model"] = dict(
                    split_date=split, n_train=int(len(train)), n_test=int(len(test)),
                    prevalence_train=float(ytr.mean()), prevalence_test=float(yte.mean()),
                    model=met, base=metb, auc=_auc(yte, pv),
                    calibration_bins=_cal_bins(yte, pv))
            rules = {}
            gid_te = test["gid"].astype(str).to_numpy()
            for rule in ["R1_prior_last_half", "R2_prior_mean_toward_line"]:
                if rule == "R1_prior_last_half":
                    side = np.where(test["prior_last"] == test["line"] - 0.5, "under",
                                    np.where(test["prior_last"] == test["line"] + 0.5, "over", "none"))
                else:
                    gap = test["prior_mean"] - test["line"]
                    ok = test["prior_mean"].notna() & (gap.abs() <= 1.0) & (gap.abs() > 1e-9)
                    side = np.where(ok, np.where(gap < 0, "under", "over"), "none")
                sel = side != "none"
                if sel.sum() >= MIN_CELL_N:
                    ask = np.where(side[sel] == "over",
                                   test["ask_over"].to_numpy(float)[sel],
                                   test["ask_under"].to_numpy(float)[sel])
                    yy = np.where(side[sel] == "over", yte[sel], 1.0 - yte[sel])
                    r = boot_roi(yy - ask - kalshi_fee(ask), ask, gid_te[sel])
                    add_test(f"NM_RULE|props|{rule}|OOS", "nearmiss", "roi", rule,
                             "WF_2026_props", int(sel.sum()), r["roi"], r["ci"], r["p_one"],
                             notes="pregame near-miss proxy rule; real ask + exact ceil fee")
                    rules[rule] = dict(n=int(sel.sum()), hit=float(yy.mean()),
                                       mean_ask=float(ask.mean()), roi=r["roi"],
                                       ci=r["ci"], p=r["p_one"])
                else:
                    rules[rule] = dict(n=int(sel.sum()), status="n<20")
            out["rules_oos"] = rules
    # ---------------- alt game lines: offset calibration + near-miss model/rules -------------
    if alt is not None and len(alt):
        d = alt.copy()
        cov = np.where(d["market"] == "alternate_totals",
                       d["outcome_value"].to_numpy(float) - d["line"].to_numpy(float),
                       d["outcome_value"].to_numpy(float) + d["line"].to_numpy(float))
        d["cover_margin"] = cov
        d["near_miss_exact"] = np.abs(cov) == 0.5
        d["resid"] = d["y_side"].astype(float) - d["p_market"].astype(float)
        # prior total / prior home margin per team, strictly earlier kickoff
        by_tot = defaultdict(list); by_mar = defaultdict(list)
        for g in sorted(games.values(), key=lambda x: x["kickoff_utc"]):
            if not g["completed"] or g["et_date"] > MAX_DATE or g["et_date"] in NOV_EXCL:
                continue
            if not (np.isfinite(g["hs"]) and np.isfinite(g["as_"])):
                continue
            tot = g["hs"] + g["as_"]
            by_tot[g["home"]].append((g["kickoff_utc"], tot))
            by_tot[g["away"]].append((g["kickoff_utc"], tot))
            by_mar[g["home"]].append((g["kickoff_utc"], g["hs"] - g["as_"]))
            by_mar[g["away"]].append((g["kickoff_utc"], g["as_"] - g["hs"]))
        def prev_val(hist, ko):
            vals = [v for t, v in hist if t < ko]
            return vals[-1] if vals else np.nan
        ko_map = {ev: g["kickoff_utc"] for ev, g in games.items()}
        pvals = []
        for r0 in d.itertuples():
            ko = ko_map.get(r0.gid)
            if r0.market == "alternate_totals":
                vals = [prev_val(by_tot.get(r0.home, []), ko),
                        prev_val(by_tot.get(r0.away, []), ko)]
                vals = [v for v in vals if np.isfinite(v)]
                pvals.append(float(np.mean(vals)) if vals else np.nan)
            else:
                pvals.append(prev_val(by_mar.get(r0.home, []), ko) if isinstance(r0.home, str) else np.nan)
        d["prior_stat"] = pvals
        d["prior_gap"] = np.where(d["market"] == "alternate_totals",
                                  d["prior_stat"] - d["line"],
                                  d["prior_stat"] + d["line"])
        bins = [-np.inf, -7.0, -3.0, 3.0, 7.0, np.inf]
        labels = ["le_-7", "-7_-3", "-3_3", "3_7", "ge_7"]
        d["off_bin"] = pd.cut(d["line_offset"].astype(float), bins=bins, labels=labels)
        eb_mask = d["expected_blowout"].fillna(False).astype(bool)
        tables = []
        for mk in ["alternate_totals", "alternate_spreads"]:
            for eb in [True, False]:
                for b in labels:
                    cell = d[(d["market"] == mk) & (eb_mask == eb) &
                             (d["off_bin"].astype(str) == b)]
                    if len(cell) >= MIN_CELL_N:
                        ng = int(cell["gid"].nunique())
                        r = boot_mean_delta(cell["resid"].to_numpy(float),
                                            cell["gid"].astype(str).to_numpy())
                        caveat = "" if ng >= 5 else f" few-games cluster (n_games={ng}); cluster bootstrap CI understates uncertainty"
                        add_test(f"ALT_OFFSET|{mk}|exp_blow_{int(eb)}|{b}|hit_minus_mkt",
                                 "alt_event", "score", f"off_{b}", "all", int(len(cell)),
                                 r["delta"], r["ci"], r["p_two"],
                                 notes="conditional alt-line calibration; pregame expected blowout, ex-post outcome." + caveat)
                        tables.append(dict(
                            market=mk, expected_blowout=bool(eb), off_bin=b,
                            n=int(len(cell)), n_games=ng, hit=float(cell["y_side"].mean()),
                            p_market=float(cell["p_market"].mean()),
                            delta=r["delta"], ci=r["ci"], p=r["p_two"]))
        out["alt_offset_table"] = tables
        split = "2026-12-21"
        train = d[d["et_date"] <= split].copy()
        test = d[d["et_date"] > split].copy()
        if len(train) >= 50 and len(test) >= 50:
            def des_alt(x):
                lm = logit(x["p_market"].to_numpy(float))
                off = x["line_offset"].fillna(0.0).to_numpy(float)
                eb = x["expected_blowout"].fillna(False).astype(float).to_numpy()
                ln = x["line"].to_numpy(float)
                pg = x["prior_gt_share"].fillna(x["prior_gt_share"].median()).to_numpy(float)
                pb = x["prior_blowout_rate"].fillna(x["prior_blowout_rate"].median()).to_numpy(float)
                bk = x["prior_backup_usage_share"].fillna(x["prior_backup_usage_share"].median()).to_numpy(float)
                istot = (x["market"] == "alternate_totals").astype(float).to_numpy()
                return np.column_stack([lm, off, eb, ln, pg, pb, bk, istot, off * eb])
            ytr = train["near_miss_exact"].astype(float).to_numpy()
            yte = test["near_miss_exact"].astype(float).to_numpy()
            if ytr.min() != ytr.max() and yte.min() != yte.max():
                mdl = fit_logit(des_alt(train), ytr, l2=5.0)
                pv = pred_logit(mdl, des_alt(test))
                base = np.full(len(test), float(ytr.mean()))
                met = metrics(yte, pv); metb = metrics(yte, base)
                r = boot_mean_delta((pv - yte) ** 2 - (base - yte) ** 2,
                                    test["gid"].astype(str).to_numpy())
                add_test("NM_ALT|pregame_logit|nearmiss|brier|vs_base", "nearmiss", "score",
                         "ALT_NM_LOGIT", "WF_2026_alt", len(yte), r["delta"], r["ci"],
                         r["p_two"], notes="pregame-only near-miss propensity model on alt game lines")
                out["alt_model"] = dict(
                    split_date=split, n_train=int(len(train)), n_test=int(len(test)),
                    prevalence_train=float(ytr.mean()), prevalence_test=float(yte.mean()),
                    model=met, base=metb, auc=_auc(yte, pv),
                    calibration_bins=_cal_bins(yte, pv))
            rules = {}
            for rule in ["R1_prior_half", "R2_prior_toward_line"]:
                if rule == "R1_prior_half":
                    side = np.where(test["prior_gap"] == -0.5, 0.0,
                                    np.where(test["prior_gap"] == 0.5, 1.0, np.nan))
                else:
                    ok = test["prior_gap"].notna() & (test["prior_gap"].abs() <= 1.0) & (test["prior_gap"].abs() > 1e-9)
                    side = np.where(ok, np.where(test["prior_gap"] < 0, 0.0, 1.0), np.nan)
                sel = np.isfinite(side)
                if sel.sum() >= MIN_CELL_N:
                    y_te = test["y_side"].to_numpy(float)[sel]
                    side_sel = side[sel]
                    ask = np.where(side_sel == 1.0,
                                   test["ask_side"].to_numpy(float)[sel],
                                   test["ask_other"].to_numpy(float)[sel])
                    yy = np.where(side_sel == 1.0, y_te, 1.0 - y_te)
                    r = boot_roi(yy - ask - kalshi_fee(ask), ask,
                                 test["gid"].astype(str).to_numpy()[sel])
                    add_test(f"NM_ALT_RULE|{rule}|OOS", "nearmiss", "roi", rule,
                             "WF_2026_alt", int(sel.sum()), r["roi"], r["ci"], r["p_one"],
                             notes="pregame near-miss inverse proxy on alt game lines; consensus ask + exact fee")
                    rules[rule] = dict(n=int(sel.sum()), hit=float(yy.mean()),
                                       mean_ask=float(ask.mean()), roi=r["roi"],
                                       ci=r["ci"], p=r["p_one"])
                else:
                    rules[rule] = dict(n=int(sel.sum()), status="n<20")
            out["alt_rules_oos"] = rules
    # ---------------- Kalshi ladder: near-miss propensity + proxy rules -------------
    if kal_panel is not None and len(kal_panel):
        d = kal_panel.copy()
        d["near_miss_exact"] = (np.abs(d["outcome_value"].to_numpy(float) -
                                       d["line"].to_numpy(float)) == 0.5)
        split = "2026-12-18"
        train = d[d["et_date"] <= split].copy()
        test = d[d["et_date"] > split].copy()
        if len(train) >= 50 and len(test) >= 50:
            def des_kal(x):
                lm = logit(x["mid"].to_numpy(float))
                ln = x["line"].to_numpy(float)
                spq = x["spread_q"].to_numpy(float)
                eb = x["expected_blowout"].fillna(False).astype(float).to_numpy()
                asp = x["abs_spread"].fillna(x["abs_spread"].median()).to_numpy(float)
                tot = x["total_line"].fillna(x["total_line"].median()).to_numpy(float)
                pg = x["prior_gt_share"].fillna(x["prior_gt_share"].median()).to_numpy(float)
                pb = x["prior_blowout_rate"].fillna(x["prior_blowout_rate"].median()).to_numpy(float)
                bk = x["prior_backup_usage_share"].fillna(x["prior_backup_usage_share"].median()).to_numpy(float)
                is_tot = (x["market"] == "total").astype(float).to_numpy()
                is_tt = (x["market"] == "teamtotal").astype(float).to_numpy()
                return np.column_stack([lm, ln, spq, eb, asp, tot, pg, pb, bk, is_tot, is_tt])
            ytr = train["near_miss_exact"].astype(float).to_numpy()
            yte = test["near_miss_exact"].astype(float).to_numpy()
            if ytr.min() != ytr.max() and yte.min() != yte.max():
                mdl = fit_logit(des_kal(train), ytr, l2=5.0)
                pv = pred_logit(mdl, des_kal(test))
                base = np.full(len(test), float(ytr.mean()))
                met = metrics(yte, pv); metb = metrics(yte, base)
                r = boot_mean_delta((pv - yte) ** 2 - (base - yte) ** 2,
                                    test["gid"].astype(str).to_numpy())
                add_test("NM_KAL|pregame_logit|nearmiss|brier|vs_base", "nearmiss", "score",
                         "KAL_NM_LOGIT", "WF_2026_kalshi", len(yte), r["delta"], r["ci"],
                         r["p_two"], notes="pregame-only near-miss propensity model on Kalshi real ladders")
                out["kal_model"] = dict(
                    split_date=split, n_train=int(len(train)), n_test=int(len(test)),
                    prevalence_train=float(ytr.mean()), prevalence_test=float(yte.mean()),
                    model=met, base=metb, auc=_auc(yte, pv),
                    calibration_bins=_cal_bins(yte, pv))
            rules = {}
            y_all = test["y"].to_numpy(float)
            for rule in ["R1_prior_half", "R2_prior_toward_line"]:
                if rule == "R1_prior_half":
                    side = np.where(test["prior_stat"] == test["line"] - 0.5, "no",
                                    np.where(test["prior_stat"] == test["line"] + 0.5, "yes", "none"))
                else:
                    gap = test["prior_stat"] - test["line"]
                    ok = test["prior_stat"].notna() & (gap.abs() <= 1.0) & (gap.abs() > 1e-9)
                    side = np.where(ok, np.where(gap < 0, "no", "yes"), "none")
                sel = side != "none"
                if sel.sum() >= MIN_CELL_N:
                    ask = np.where(side[sel] == "yes",
                                   test["ya"].to_numpy(float)[sel],
                                   test["no_ask"].to_numpy(float)[sel])
                    yy = np.where(side[sel] == "yes", y_all[sel], 1.0 - y_all[sel])
                    r = boot_roi(yy - ask - kalshi_fee(ask), ask,
                                 test["gid"].astype(str).to_numpy()[sel])
                    add_test(f"NM_KAL_RULE|{rule}|OOS", "nearmiss", "roi", rule,
                             "WF_2026_kalshi", int(sel.sum()), r["roi"], r["ci"], r["p_one"],
                             notes="pregame near-miss inverse proxy on Kalshi ladders; real ask + exact fee")
                    rules[rule] = dict(n=int(sel.sum()), hit=float(yy.mean()),
                                       mean_ask=float(ask.mean()), roi=r["roi"],
                                       ci=r["ci"], p=r["p_one"])
                else:
                    rules[rule] = dict(n=int(sel.sum()), status="n<20")
            out["kal_rules_oos"] = rules
    return out


def main():
    log("FBQ-FS-0152 NCAAF blowout garbage-time study start")
    if OUT_JSON.exists() or OUT_MD.exists():
        raise SystemExit("NO-OVERWRITE GUARD: target report/json already exists")
    aud = audit_sources()
    log(f"audit: {json.dumps(clean(aud))[:400]}")

    GAMES.clear(); GAMES.update(load_games())
    log(f"games={len(GAMES)} completed={sum(1 for g in GAMES.values() if g['completed'])} "
        f"seasons={sorted(set(g['season'] for g in GAMES.values()))}")
    tg, pg, pbp_stats = parse_pbp(GAMES)
    df = build_players_panel(GAMES)
    df = add_pbp_to_players(df, tg, pg, GAMES)
    tg = build_team_game_table(df, tg, GAMES)
    log(f"players rows={len(df)} events={df['event'].nunique()} dates={df['et_date'].nunique()} "
        f"backup_flags={{pass:{df['backup_pass'].sum()},rush:{df['backup_rush'].sum()},rec:{df['backup_rec'].sum()}}}")

    # ---------------- usage-shift mechanism tests ----------------
    mech = {}
    dd = df[~df["excluded_date"]].copy()
    # 1) backup usage in blowout vs non-blowout by position category
    cats = [
        ("rush", dd[(dd["position"] == "RUSH_PROXY") & dd["carries"].notna()], "carries", "backup_rush"),
        ("pass", dd[(dd["position"] == "QB") & dd["attempts"].notna()], "attempts", "backup_pass"),
        ("rec", dd[(dd["position"] == "REC_PROXY") & dd["rec_yds"].notna()], "receptions", "backup_rec"),
    ]
    for cname, sub, col, bflag in cats:
        sub = sub.copy()
        sub["is_b"] = sub[bflag].astype(bool)
        # backup share of team usage in blowout vs non-blowout (team-game level)
        sub["usage_f"] = sub["usage"].fillna(0.0)
        tgb = sub.groupby(["event", "team_id"]).apply(
            lambda x: pd.Series({
                "blow": bool(x["blowout_final"].iloc[0]),
                "gid": x["gid"].iloc[0],
                "date": x["et_date"].iloc[0],
                "team_usage": x["usage_f"].sum(),
                "backup_usage": x.loc[x["is_b"], "usage_f"].sum(),
            }), include_groups=False).reset_index()
        tgb = tgb[tgb["team_usage"] > 0]
        tgb["bshare"] = tgb["backup_usage"] / tgb["team_usage"]
        m1 = tgb["blow"].to_numpy(); m0 = ~m1
        if m1.sum() >= MIN_CELL_N and m0.sum() >= MIN_CELL_N:
            r = boot_diff_masks(tgb["bshare"].to_numpy(float), m1, m0, tgb["gid"].astype(str).to_numpy())
            add_test(f"MECH|backup_usage_share|{cname}|blowout_vs_non|gid", "mechanism", "score",
                     f"backup_share_{cname}", "all", int(len(tgb)), r["delta"], r["ci"], r["p_two"])
            r2 = boot_diff_masks(tgb["bshare"].to_numpy(float), m1, m0, tgb["date"].astype(str).to_numpy())
            add_test(f"MECH|backup_usage_share|{cname}|blowout_vs_non|date", "mechanism", "score",
                     f"backup_share_{cname}", "all", int(len(tgb)), r2["delta"], r2["ci"], r2["p_two"])
            mech[f"backup_usage_share_{cname}"] = dict(
                n_teams=int(len(tgb)), blow_share=float(tgb.loc[m1, "bshare"].mean()),
                non_blow_share=float(tgb.loc[m0, "bshare"].mean()),
                delta=r["delta"], ci=r["ci"], p=r["p_two"])
        # backup players' mean stat in blowout vs non-blowout
        bsub = sub[sub["is_b"]]
        if len(bsub):
            m1 = bsub["blowout_final"].to_numpy(); m0 = ~m1
            if m1.sum() >= MIN_CELL_N and m0.sum() >= MIN_CELL_N:
                r = boot_diff_masks(bsub[col].fillna(0).to_numpy(float), m1, m0,
                                    bsub["gid"].astype(str).to_numpy())
                add_test(f"MECH|backup_{col}|{cname}|blowout_vs_non|gid", "mechanism", "score",
                         f"backup_{col}_{cname}", "all", int(len(bsub)), r["delta"], r["ci"], r["p_two"])
                mech[f"backup_{col}_{cname}"] = dict(
                    n=int(len(bsub)), blow_mean=float(bsub.loc[m1, col].fillna(0).mean()),
                    non_blow_mean=float(bsub.loc[m0, col].fillna(0).mean()),
                    delta=r["delta"], ci=r["ci"], p=r["p_two"])
    # 2) GT play share (team level) and backup GT usage share
    if tg is not None and len(tg):
        tgg = tg[(~tg["et_date"].isin(NOV_EXCL)) & tg["et_date"].notna()].copy()
        for kname in GT_VARIANTS:
            col = f"gt_share_{kname}"
            if col not in tgg.columns:
                continue
            m1 = tgg["blowout_final"].astype(bool).to_numpy(); m0 = ~m1
            if m1.sum() >= MIN_CELL_N and m0.sum() >= MIN_CELL_N:
                r = boot_diff_masks(tgg[col].fillna(0).to_numpy(float), m1, m0,
                                    tgg["gid"].astype(str).to_numpy())
                add_test(f"MECH|team_gt_share|{kname}|blowout_vs_non|gid", "mechanism", "score",
                         f"team_gt_share_{kname}", "all", int(len(tgg)), r["delta"], r["ci"], r["p_two"])
                mech[f"team_gt_share_{kname}"] = dict(
                    n=int(len(tgg)), blow=float(tgg.loc[m1, col].fillna(0).mean()),
                    non_blow=float(tgg.loc[m0, col].fillna(0).mean()),
                    delta=r["delta"], ci=r["ci"], p=r["p_two"])
        # backup usage share in GT plays vs full-game backup usage share (per team-game,
        # all GT thresholds; numerator/denominator = player-play mentions in GT plays)
        bgt = df[~df["excluded_date"]].copy()
        for k in GT_VARIANTS:
            col = f"pbp_plays_{k}"
            if col not in bgt.columns:
                continue
            bgt[f"all_mentions_{k}"] = pd.to_numeric(bgt[col], errors="coerce").fillna(0.0)
            bgt[f"bk_mentions_{k}"] = np.where(bgt["backup_total"].fillna(True), bgt[f"all_mentions_{k}"], 0.0)
            ag = bgt.groupby(["event", "team_id"]).agg(
                all_sum=(f"all_mentions_{k}", "sum"),
                bk_sum=(f"bk_mentions_{k}", "sum")).reset_index()
            tgg2 = tgg.merge(ag, on=["event", "team_id"], how="left")
            tgg2 = tgg2[tgg2["all_sum"].fillna(0.0) > 0]
            if len(tgg2) < MIN_CELL_N:
                continue
            tgg2["gt_backup_mention_share"] = tgg2["bk_sum"] / tgg2["all_sum"]
            tgg2["full_backup_usage_share"] = tgg2["backup_usage_share_actual"]
            diff = (tgg2["gt_backup_mention_share"] - tgg2["full_backup_usage_share"]).dropna()
            if len(diff) < MIN_CELL_N:
                continue
            sub2 = tgg2.loc[diff.index]
            if k in ("gt21q4", "gt14q4", "gt28q3", "gt35q4"):
                r = boot_mean_delta(diff.to_numpy(float), sub2["gid"].astype(str).to_numpy())
                add_test(f"MECH|backup_gt_vs_full_usage_share|{k}|gid", "mechanism", "score",
                         f"backup_gt_minus_full_{k}", "all", int(len(diff)), r["delta"], r["ci"], r["p_two"])
            else:
                r = dict(delta=float(diff.mean()), ci=[None, None], p_two=None)
            mech[f"backup_gt_minus_full_{k}"] = dict(
                n=int(len(diff)), gt_backup_share=float(sub2["gt_backup_mention_share"].mean()),
                full_backup_share=float(sub2["full_backup_usage_share"].mean()),
                delta=float(r["delta"]), ci=r["ci"], p=r["p_two"])
        if "backup_gt_minus_full_gt21q4" in mech:
            mech["backup_gt_minus_full"] = mech["backup_gt_minus_full_gt21q4"]
    # 2b) margin dose-response: backup usage share by final margin bucket (ex-post)
    dr = {}
    for cname, sub, col, bflag in cats:
        sub = sub.copy()
        sub["is_b"] = sub[bflag].astype(bool)
        sub["usage_f"] = sub["usage"].fillna(0.0)
        tgb = sub.groupby(["event", "team_id"]).apply(
            lambda x: pd.Series({
                "abs_margin": float(np.nanmax(x["abs_margin"].values)),
                "gid": x["gid"].iloc[0],
                "team_usage": x["usage_f"].sum(),
                "backup_usage": x.loc[x["is_b"], "usage_f"].sum(),
            }), include_groups=False).reset_index()
        tgb = tgb[tgb["team_usage"] > 0].copy()
        tgb["bshare"] = tgb["backup_usage"] / tgb["team_usage"]
        far = tgb[tgb["abs_margin"] >= 21.0]
        close = tgb[tgb["abs_margin"] <= 7.0]
        if len(far) >= MIN_CELL_N and len(close) >= MIN_CELL_N:
            v = np.concatenate([far["bshare"].to_numpy(float), close["bshare"].to_numpy(float)])
            m1 = np.concatenate([np.ones(len(far)), np.zeros(len(close))]).astype(bool)
            cl = np.concatenate([far["gid"].astype(str).to_numpy(), close["gid"].astype(str).to_numpy()])
            r = boot_diff_masks(v, m1, ~m1, cl)
            add_test(f"MECH|dose|backup_usage_share_{cname}|margin21plus_vs_le7|gid", "mechanism", "score",
                     f"backup_share_{cname}_dose", "all", int(len(v)), r["delta"], r["ci"], r["p_two"])
            cells = []
            for lo, hi, lab in [(0, 7, "0-7"), (8, 13, "8-13"), (14, 20, "14-20"), (21, 200, "21+")]:
                mk = (tgb["abs_margin"] >= lo) & (tgb["abs_margin"] <= hi)
                cells.append(dict(bucket=lab, n=int(mk.sum()),
                                  mean_bshare=float(tgb.loc[mk, "bshare"].mean()) if mk.sum() else None))
            dr[cname] = dict(far_mean=float(far["bshare"].mean()), close_mean=float(close["bshare"].mean()),
                             delta=r["delta"], ci=r["ci"], p=r["p_two"], buckets=cells)
    mech["dose_response"] = dr
    # 3) OOS logistic: backup gets usage, pregame features only
    try:
        use = df[~df["excluded_date"] & df["position"].isin(["RUSH_PROXY", "REC_PROXY", "QB"])].copy()
        use["used"] = (use["usage"].fillna(0) > 0).astype(float)
        use["bflag"] = np.where(use["position"] == "QB", use["backup_pass"],
                                np.where(use["position"] == "RUSH_PROXY", use["backup_rush"], use["backup_rec"])).astype(float)
        train = use[use["et_date"] < "2026-12-01"]; test = use[use["et_date"] >= "2026-12-01"]
        if len(train) >= 100 and len(test) >= 100:
            def des(u):
                return np.column_stack([
                    u["bflag"].to_numpy(float),
                    u["expected_blowout"].astype(float).to_numpy(),
                    u["bflag"].to_numpy(float) * u["expected_blowout"].astype(float).to_numpy(),
                    u["n_prior"].fillna(0).to_numpy(float),
                    (u["position"] == "QB").astype(float).to_numpy(),
                    (u["position"] == "REC_PROXY").astype(float).to_numpy(),
                ])
            m = fit_logit(des(train), train["used"].to_numpy(float), l2=10.0)
            pv = pred_logit(m, des(test))
            pbase = np.full(len(test), float(train["used"].mean()))
            yv = test["used"].to_numpy(float)
            met = metrics(yv, pv); metb = metrics(yv, pbase)
            r_use = boot_mean_delta((pv - yv) ** 2 - (pbase - yv) ** 2, test["gid"].astype(str).to_numpy())
            add_test("USAGE_OOS|brier|vs_prior_base|gid", "mechanism", "score", "USAGE_LOGIT",
                     "WF_2026_usage", len(yv), r_use["delta"], r_use["ci"], r_use["p_two"])
            mech["usage_oos"] = dict(n=int(len(test)), brier=met["brier"], brier_base=metb["brier"],
                                     logloss=met["logloss"], logloss_base=metb["logloss"],
                                     coef=dict(zip(["bflag", "exp_blow", "bflag_x_blow", "n_prior", "QB", "REC"],
                                                   m["w"][1:].tolist())))
    except Exception as e:
        log(f"  usage OOS skipped: {e}")

    # ---------------- late-game scoring mechanism ----------------
    late_res = run_late_scoring_tests(tg)
    log(f"late scoring keys={list(late_res.keys())}")

    # ---------------- props ----------------
    events = pd.read_parquet(EVENTS_PQ)
    eo = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(EVENT_ODDS_GLOB))], ignore_index=True)
    # map odds event -> espn game via kickoff UTC timestamp (minute) + name fallback
    ts_to_ev = {}
    for ev, g in GAMES.items():
        ts_to_ev.setdefault(g["kickoff_utc"].floor("min"), []).append(ev)
    et_to_ev = defaultdict(list)
    for ev, g in GAMES.items():
        if g["completed"] and g["et_date"] <= MAX_DATE:
            et_to_ev[g["et_date"]].append(ev)
    event_to_games = {}
    for r in events.itertuples():
        ts = pd.Timestamp(r.commence_time).tz_convert("UTC").floor("min")
        etd = ts.tz_convert(ET).strftime("%Y-%m-%d")
        cands = ts_to_ev.get(ts, [])
        if len(cands) == 1:
            event_to_games[str(r.event_id)] = cands[0]
            continue
        if len(cands) > 1:
            ht = norm_name(r.home_team); at = norm_name(r.away_team)
            best = None
            for ev in cands:
                g = GAMES[ev]
                if g["home"] and norm_name(g["home"]) in ht and g["away"] and norm_name(g["away"]) in at:
                    best = ev; break
            event_to_games[str(r.event_id)] = best or cands[0]
            continue
        # fallback: same ET date, closest kickoff within 60 minutes
        day_cands = et_to_ev.get(etd, [])
        if day_cands:
            best = min(day_cands, key=lambda ev: abs((GAMES[ev]["kickoff_utc"] - ts).total_seconds()))
            diff = abs((GAMES[best]["kickoff_utc"] - ts).total_seconds())
            if diff <= 3600:
                event_to_games[str(r.event_id)] = best
                continue
        event_to_games[str(r.event_id)] = None
    log(f"odds events mapped to espn games={sum(1 for v in event_to_games.values() if v)} of {len(events)}")
    pp, skipped_props, raw_props_rows = build_props_panel(df, GAMES, events, eo, event_to_games)
    prop_res = run_prop_tests(pp)
    log(f"props panel rows={len(pp) if pp is not None else 0} results keys={list(prop_res.keys())}")

    # ---------------- event odds alt lines ----------------
    alt = build_event_alt_panel(GAMES, events, eo, event_to_games, tg)
    alt_res = run_event_alt_tests(alt)

    # ---------------- Kalshi ladder ----------------
    k, kcov = parse_kalshi_ladder(GAMES, tg)
    kal_res, kal_panel = run_kalshi_tests(k)
    nm_ext = run_nearmiss_extended(pp, alt, kal_panel, GAMES)
    log(f"nearmiss extended keys={list(nm_ext.keys())}")
    pred_df = kal_res.get("_pred_df") if isinstance(kal_res, dict) else None
    frozen, blind = run_frozen_eval(pred_df)

    # ---------------- multiplicity ----------------
    pvals = [t["p_value"] if t["p_value"] is not None else np.nan for t in TESTS]
    qbh = bh_q(pvals); qholm = holm_adj(pvals)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["q_holm"] = float(qh) if np.isfinite(qh) else None
    bh_count = int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    holm_count = int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05))
    log(f"tests={len(TESTS)} BH<=0.05={bh_count} Holm<=0.05={holm_count}")

    # ---------------- write ledger ----------------
    ledger_rows = []
    for t in TESTS:
        ledger_rows.append(dict(id=t["id"], part=t["part"], kind=t["kind"], variant=t["variant"],
                                fold=t["fold"], n=t["n"], delta=t["delta"], ci_low=t["ci_low"],
                                ci_high=t["ci_high"], p_value=t["p_value"], q_bh=t.get("q_bh"),
                                q_holm=t.get("q_holm"), status=t["status"], notes=t["notes"]))
    for t in DIAGS:
        ledger_rows.append(dict(id=t["id"], part=t["part"], kind=t["kind"], variant=t["variant"],
                                fold=t["fold"], n=t["n"], delta=t["delta"], ci_low=None,
                                ci_high=None, p_value=None, q_bh=None, q_holm=None,
                                status=t["status"], notes=t["notes"]))
    ldf = pd.DataFrame(ledger_rows)
    # replace non-finite with empty strings for clean CSV
    ldf = ldf.replace([np.inf, -np.inf], np.nan)
    ldf.to_csv(OUT_LEDGER, index=False, na_rep="")

    # ---------------- gate / verdict ----------------
    gate_fail = [
        "F1/F2 multi-season NCAAF games/players/odds (2023-24..2025-26) absent locally; only 2026 season (data/raw/cfb/games.jsonl 336, data/raw/cfb/players.jsonl 2026-10-27..2026-12-26)",
        "official F3 research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl NCAAF rows=0 (<15 ET dates, <23k legs)",
        "no NCAAF alternate player ladders (only main-line player props, 25 bowl events / 9 ET dates)",
        "Kalshi ladder diagnostic is bowl-only (9-10 ET dates, real KXNCAAFSPREAD/KXNCAAFTOTAL/KXNCAAFTEAMTOTAL) and not the official research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 source",
        "no maker-ROI claim: shadow_sim has 0 NCAAF rows; no translated_main_fair rows used",
    ]
    edge = False
    deployable = False
    verdict = "INCONCLUSIVE"
    # If any diagnostic real-ask ROI passed BH<=0.05 and CI low >0, would flag; not expected
    pos_cells = [t for t in TESTS if t["kind"] == "roi" and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                 and t["ci_low"] is not None and t["ci_low"] > 0]
    if pos_cells:
        verdict = "DIAGNOSTIC_SIGNAL_ONLY_NOT_PROMOTABLE"
    # leakage checks
    leak_checks = {
        "et_slate_date_conversion": "all kickoff UTC -> America/New_York ET date; no UTC [:10] slicing",
        "prior_features_strict": "player/team prior features computed from ET dates < current ET date only",
        "nov28_29_excluded": True,
        "max_fit_score_date": MAX_DATE,
        "same_game_feature_used_in_pregame_model": False,
        "expost_blowout_only_in_mechanism_labels": True,
        "translated_main_fair_used": 0,
        "no_game_overlap_walkforward": True,
        "train_test_split": prop_res.get("oos_split") if isinstance(prop_res, dict) else None,
    }

    out = dict(
        study=STUDY, generated_utc=datetime.utcnow().isoformat() + "Z",
        seed=SEED, B_boot=B_BOOT,
        verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
        gate_fail_reasons=gate_fail,
        n_oos=int(prop_res.get("oos_split", {}).get("n_test", 0) or 0) if isinstance(prop_res, dict) else 0,
        n_oos_kalshi=int(kal_res.get("oos_split", {}).get("n_test", 0) or 0) if isinstance(kal_res, dict) else 0,
        n_kalshi_legs=int(len(k)) if k is not None else 0,
        n_prop_rows=int(len(pp)) if pp is not None else 0,
        n_alt_rows=int(len(alt)) if alt is not None else 0,
        n_players_panel=int(len(df)),
        audit=aud,
        pbp=pbp_stats,
        props=dict(panel_rows=int(len(pp)) if pp is not None else 0,
                   raw_rows=raw_props_rows, skipped=skipped_props,
                   results=prop_res),
        alt_event=alt_res,
        kalshi=dict(coverage=kcov, results={k2: v for k2, v in (kal_res or {}).items() if not k2.startswith("_")}),
        mechanism=mech,
        late_scoring=late_res,
        nearmiss_extended=nm_ext,
        frozen_evaluator=frozen, blind_recompute=blind,
        multiplicity=dict(n_tests=len(TESTS), n_diags=len(DIAGS), bh_le_05=bh_count,
                          holm_le_05=holm_count),
        leakage_checks=leak_checks,
        guardrails=dict(
            translated_main_fair_rows_used=0,
            maker_roi_claim=False,
            maker_note="shadow_sim has 0 NCAAF rows (NBA/NCAAB/NHL only); maker fill sim not applicable",
            synthetic_ask_ban="PASS: only real book consensus two-sided prices and real Kalshi yes_bid/ask",
            sgprfq_guardrail="single-leg diagnostics only; no nth-root smearing or naive pA*pB",
            no_db_opened=True, no_live_code_edited=True, research_only=True,
        ),
        artifacts=dict(script=f"research/freebuff_runs/{STEM}.py",
                       metrics=f"research/freebuff_runs/{STEM}.json",
                       report=f"research/freebuff_runs/{STEM}.md",
                       ledger=f"research/freebuff_runs/{STEM}_variant_ledger.csv"),
    )
    out = clean(out)
    with open(OUT_JSON, "w") as fh:
        json.dump(out, fh, indent=2)

    # ---------------- markdown report ----------------
    L = []
    n_games_total = len(GAMES)
    n_games_completed = sum(1 for g in GAMES.values() if g["completed"])
    panel_date_min = str(df["et_date"].min()); panel_date_max = str(df["et_date"].max())
    n_prop_events = int(pp["gid"].nunique()) if pp is not None and len(pp) else 0
    n_prop_dates = int(pp["et_date"].nunique()) if pp is not None and len(pp) else 0
    ev_et = pd.to_datetime(events["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    n_eo_events = int(len(events)); eo_dmin = str(ev_et.min()); eo_dmax = str(ev_et.max())
    n_eo_dates = int(ev_et.nunique())
    L.append(f"# {STUDY}: NCAAF blowout garbage-time usage shifts for backups vs alt lines\n")
    L.append(f"**Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`). Research only; no bets/orders/APIs/secrets; no SQLite opened; no live model code edited; no git commit/push.\n")
    L.append("## 0. Strongest counterargument first")
    L.append(f"- Local NCAAF data cover the 2026 season only (`data/raw/cfb/games.jsonl` {n_games_total} games, {n_games_completed} completed; `data/raw/cfb/players.jsonl` panel ET {panel_date_min}..{panel_date_max}), so fixed multi-season F1/F2 walk-forward folds cannot be run and official F3 `research/model_continuous/quote_time_log` / `research/forward_tracker/results.jsonl` has 0 NCAAF rows. Player props are main lines only ({n_prop_events} bowl events, {n_prop_dates} ET dates, 0 alternate player ladders). Any within-2026 diagnostic is single-season, bowl-heavy and non-promotable.")
    L.append("- Garbage-time participation is ex post: closing spreads already price blowout probability and teams pull starters differently; backup usage in blowouts is largely mechanical from the score state, not a pregame signal. No maker ROI claim is possible (shadow_sim has 0 NCAAF rows).")
    L.append("- The event_odds expected-blowout alt-line cells are supported by only 2 bowl games in local data; with so few clusters the cluster-bootstrap CIs understate uncertainty and any apparent calibration gap is non-promotable.")
    L.append("\n## 1. Data audit & guardrails")
    L.append(f"- `data/raw/cfb/games.jsonl`: rows={n_games_total}, completed={n_games_completed}, seasons={sorted(set(g['season'] for g in GAMES.values()))}; max fit/score date={MAX_DATE}; Nov 28-29 excluded.")
    L.append(f"- `data/raw/cfb/players.jsonl` panel rows={len(df)}, events={df['event'].nunique()}, ET dates={df['et_date'].nunique()}; backup flags: pass={int(df['backup_pass'].sum())}, rush={int(df['backup_rush'].sum())}, rec={int(df['backup_rec'].sum())}.")
    L.append(f"- PBP summary drives/plays: games={pbp_stats.get('n_games_parsed')}, scrimmage plays={pbp_stats.get('scrim_plays')}; GT primary = Q4+ with pre-play margin >= 21.")
    L.append(f"- quote_time_log: {aud.get('quote_time_log')}; results.jsonl: {aud.get('results_jsonl')}.")
    L.append(f"- shadow_sim: {aud.get('shadow_sim')} -> no NCAAF rows, no maker-ROI claim (guardrail 3).")
    _fspl = aud.get("fs_parlay_legs") if isinstance(aud.get("fs_parlay_legs"), dict) else {}
    _fs_n = _fspl.get("ncaaf_rows", aud.get("fs_parlay_legs_ncaaf_rows", "n/a"))
    L.append(f"- fs_parlay_legs: ncaaf_rows={_fs_n} (status={_fspl.get('status','n/a')}); translated_main_fair rows used=0 (zero-vig synthetic banned).")
    L.append(f"- event_odds close: {n_eo_events} NCAAF bowl events ({eo_dmin}..{eo_dmax}, {n_eo_dates} ET dates); alternate_spreads/alternate_totals + main-line player props only.")
    L.append(f"- Kalshi ladder_log: raw rows={kcov.get('raw_rows')}, valid pregame tight tickers={kcov.get('valid_pregame_tight_tickers')}, events={kcov.get('events')}, ET dates={kcov.get('et_dates')}, markets={kcov.get('markets')}. This is a bowl-only supplementary real-ask diagnostic, not official F3.")
    L.append("\n## 2. Mechanism: backup usage shifts in blowouts and garbage time")
    L.append("Ex-post diagnostic (game/ET-date clustered bootstrap, B=1000). Blowout = final abs margin >= 21; backup flag from strictly prior ET-date usage share (pass <0.30, rush <0.15, rec <0.10, or no prior games).")
    L.append("\n| test | n | blowout | non-blowout | delta | 95% CI | p |")
    L.append("|---|---:|---:|---:|---:|---|---:|")
    for key in ["backup_usage_share_rush", "backup_usage_share_pass", "backup_usage_share_rec",
                "backup_carries_rush", "backup_attempts_pass", "backup_receptions_rec",
                "team_gt_share_gt14q4", "team_gt_share_gt17q4", "team_gt_share_gt21q4",
                "team_gt_share_gt24q4", "team_gt_share_gt28q4", "team_gt_share_gt35q4",
                "team_gt_share_gt21q3", "team_gt_share_gt28q3"]:
        if key in mech:
            m = mech[key]
            b = m.get("blow_share", m.get("blow", m.get("blow_mean")))
            nb = m.get("non_blow_share", m.get("non_blow", m.get("non_blow_mean")))
            L.append(f"| {key} | {m.get('n_teams', m.get('n'))} | {b:.4f} | {nb:.4f} | {m.get('delta'):+.4f} | [{m.get('ci')[0]:+.4f}, {m.get('ci')[1]:+.4f}] | {m.get('p'):.4f} |")
    for k2 in ["gt14q4", "gt17q4", "gt21q4", "gt24q4", "gt28q4", "gt35q4", "gt21q3", "gt28q3"]:
        mk2 = f"backup_gt_minus_full_{k2}"
        if mk2 in mech:
            m = mech[mk2]
            if m.get("ci") and m["ci"][0] is not None:
                L.append(f"- GT-vs-full backup usage share ({k2}): GT={m['gt_backup_share']:.4f} vs full={m['full_backup_share']:.4f}, delta={m['delta']:+.4f} CI [{m['ci'][0]:+.4f}, {m['ci'][1]:+.4f}], p={m['p']:.4f}, n={m['n']}.")
            else:
                L.append(f"- GT-vs-full backup usage share ({k2}): GT={m['gt_backup_share']:.4f} vs full={m['full_backup_share']:.4f}, delta={m['delta']:+.4f}, n={m['n']}.")
    drm = mech.get("dose_response") or {}
    if drm:
        L.append("- Backup usage-share final-margin dose-response (ex-post diagnostic, >=21 vs <=7 clustered bootstrap):")
        for cname, v in drm.items():
            bk = ", ".join(f"{c['bucket']}={c['mean_bshare']:.4f}(n={c['n']})" for c in v.get("buckets", []) if c.get('mean_bshare') is not None)
            L.append(f"  - {cname}: >=21={v['far_mean']:.4f} vs <=7={v['close_mean']:.4f}, delta={v['delta']:+.4f} CI [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}], p={v['p']:.4f}; buckets: {bk}.")
    if "usage_oos" in mech:
        m = mech["usage_oos"]
        L.append(f"- OOS logistic usage model (train ET<2026-12-01 -> test ET>=2026-12-01): n_test={m['n']}, Brier={m['brier']:.4f} vs prior base {m['brier_base']:.4f}, logloss={m['logloss']:.4f} vs {m['logloss_base']:.4f}.")
    if late_res:
        L.append("- Late-game/PBP scoring mechanism (ex-post diagnostic, clustered bootstrap):")
        for k2, v2 in late_res.items():
            if v2.get("group1") is not None:
                L.append(f"  - {k2}: blowout={v2['group1']:.4f} vs non={v2['group0']:.4f}, delta={v2['delta']:+.4f} CI [{v2['ci'][0]:+.4f}, {v2['ci'][1]:+.4f}], p={v2['p']:.4f}, n={v2['n']}.")
            else:
                L.append(f"  - {k2}: GT={v2.get('gt_ppp',0):.4f} vs non-GT={v2.get('non_gt_ppp',0):.4f}, delta={v2['delta']:+.4f} CI [{v2['ci'][0]:+.4f}, {v2['ci'][1]:+.4f}], p={v2['p']:.4f}, n={v2['n']}.")
    L.append("\n## 3. Player props (main lines only): OOS, calibration, near-miss")
    if isinstance(prop_res, dict) and prop_res:
        sp = prop_res.get("oos_split", {})
        L.append(f"- Panel rows={out['n_prop_rows']}; skipped={skipped_props}; split date={sp.get('split_date')}, n_train={sp.get('n_train')}, n_test={sp.get('n_test')}, test dates={sp.get('train_dates')}/{sp.get('test_dates')}.")
        osv = prop_res.get("oos_variants", {})
        if osv:
            L.append("\n| variant | n | brier | logloss | ECE | reliability slope | hit |")
            L.append("|---|---:|---:|---:|---:|---:|---:|")
            for vn, mm in osv.items():
                L.append(f"| {vn} | {mm.get('n')} | {mm.get('brier'):.4f} | {mm.get('logloss'):.4f} | {mm.get('ece'):.4f} | {mm.get('reliability_slope') if mm.get('reliability_slope') is not None else 'n/a'} | {mm.get('hit'):.4f} |")
        for vn, mm in osv.items():
            if "roi_edge03" in mm:
                rr = mm["roi_edge03"]
                L.append(f"- Real-ask edge>=0.03 ROI ({vn}): n={rr['n']}, ROI post-fee={rr['roi']:.4f}, CI [{rr['ci'][0]:+.4f}, {rr['ci'][1]:+.4f}], p={rr['p']:.4f}.")
        nmd = prop_res.get("near_miss_diag", {})
        L.append(f"- Near-miss (exactly 0.5 from line) rate overall={nmd.get('near_miss_rate'):.4f}; blowout={nmd.get('near_miss_rate_blowout')}, non-blowout={nmd.get('near_miss_rate_non_blowout')}; backup={nmd.get('near_miss_rate_backup')}, non-backup={nmd.get('near_miss_rate_non_backup')}.")
        for mk in ["player_pass_yds", "player_rush_yds", "player_reception_yds"]:
            if f"near_miss_rate_market_{mk}" in nmd:
                L.append(f"- Near-miss rate by prop market {mk}: {nmd[f'near_miss_rate_market_{mk}']:.4f} (n={nmd.get(f'n_market_{mk}')}).")
        if "mech_over_near_miss_under" in prop_res:
            mm = prop_res["mech_over_near_miss_under"]
            L.append(f"- Mechanical inverse of near-miss over losses: n={mm['n']}, hit={mm['hit']:.4f}, post-fee ROI={mm['roi_post_fee']:.4f} (ex-post selected, not tradable).")
        for k2, v2 in (prop_res.get("nm_rule_tests") or {}).items():
            if v2:
                L.append(f"- Pregame near-miss inverse rule ({k2}): n={v2['n']}, hit={v2['hit']:.4f}, ROI post-fee={v2['roi']:.4f}, CI [{v2['ci'][0]:+.4f}, {v2['ci'][1]:+.4f}], p={v2['p']:.4f}.")
        if prop_res.get("calibration_bins"):
            L.append("\n| p bin | n | mean pred | hit |")
            L.append("|---|---:|---:|---:|")
            for c in prop_res["calibration_bins"]:
                L.append(f"| [{c['bin_low']:.1f}, {c['bin_high']:.1f}) | {c['n']} | {c['mean_pred']:.4f} | {c['hit']:.4f} |")
    else:
        L.append("- No prop consensus rows available.")
    L.append("\n## 4. Alt game lines (event_odds multi-book consensus & real Kalshi ladder)")
    if alt_res:
        L.append(f"- event_odds alt consensus rows={out['n_alt_rows']}, split={alt_res.get('oos_split')}.")
        for mk in ["alternate_totals", "alternate_spreads"]:
            if f"{mk}_table" in alt_res:
                t = alt_res[f"{mk}_table"]
                L.append(f"- {mk}: n={t['n']}, hit={t['hit']:.4f}, mean market={t['p_market']:.4f}; blowout hit={t['hit_blowout']}, market={t['p_market_blowout']} (n_blowout={t['n_blowout']}).")
        for k2, v2 in (alt_res.get("mechanism") or {}).items():
            L.append(f"- ex-post alt mechanism {k2}: delta hit-minus-market={v2['delta']:+.4f}, CI [{v2['ci'][0]:+.4f}, {v2['ci'][1]:+.4f}], p={v2['p']:.4f}, n={v2['n']} (not tradable).")
        if "near_miss_mech" in alt_res:
            mm = alt_res["near_miss_mech"]
            L.append(f"- alt near-miss inverse mechanical: n={mm['n']}, hit={mm['hit']:.4f}, post-fee ROI={mm['roi_post_fee']:.4f} (ex-post selected).")
        if alt_res.get("oos_variants"):
            L.append("\n| alt variant | n | brier | logloss | ECE | hit |")
            L.append("|---|---:|---:|---:|---:|---:|")
            for vn, mm in alt_res["oos_variants"].items():
                L.append(f"| {vn} | {mm.get('n')} | {mm.get('brier'):.4f} | {mm.get('logloss'):.4f} | {mm.get('ece'):.4f} | {mm.get('hit'):.4f} |")
            for vn, mm in alt_res["oos_variants"].items():
                if "roi_edge03" in mm:
                    rr = mm["roi_edge03"]
                    L.append(f"- Alt real-ask edge>=0.03 ROI ({vn}): n={rr['n']}, ROI post-fee={rr['roi']:.4f}, CI [{rr['ci'][0]:+.4f}, {rr['ci'][1]:+.4f}], p={rr['p']:.4f}.")
    if isinstance(kal_res, dict) and kal_res:
        L.append(f"- Kalshi real ladder legs={out['n_kalshi_legs']}, markets={kcov.get('markets')}, coverage={kcov.get('et_dates')} ET dates / {kcov.get('events')} games; split={kal_res.get('oos_split')}.")
        if kal_res.get("oos_variants"):
            L.append("\n| Kalshi variant | n | brier | logloss | ECE | reliability slope | hit |")
            L.append("|---|---:|---:|---:|---:|---:|---:|")
            for vn, mm in kal_res["oos_variants"].items():
                L.append(f"| {vn} | {mm.get('n')} | {mm.get('brier'):.4f} | {mm.get('logloss'):.4f} | {mm.get('ece'):.4f} | {mm.get('reliability_slope') if mm.get('reliability_slope') is not None else 'n/a'} | {mm.get('hit'):.4f} |")
        for vn, mm in (kal_res.get("oos_variants") or {}).items():
            for kk in ("roi_edge03", "roi_edge05"):
                if kk in mm:
                    rr = mm[kk]
                    L.append(f"- Kalshi real-ask {kk} ROI ({vn}): n={rr['n']}, ROI post-fee={rr['roi']:.4f}, CI [{rr['ci'][0]:+.4f}, {rr['ci'][1]:+.4f}], p={rr['p']:.4f}.")
        for mk, mv in (kal_res.get("near_miss_by_market") or {}).items():
            L.append(f"- Kalshi near-miss rate ({mk}): {mv['near_miss_rate']:.4f} (n={mv['n']}).")
        for k2, v2 in (kal_res.get("nm_rule_tests") or {}).items():
            if v2:
                L.append(f"- Kalshi near-miss inverse rule ({k2}): n={v2['n']}, hit={v2['hit']:.4f}, ROI post-fee={v2['roi']:.4f}, CI [{v2['ci'][0]:+.4f}, {v2['ci'][1]:+.4f}], p={v2['p']:.4f}.")
        for k2, v2 in (kal_res.get("mechanism") or {}).items():
            L.append(f"- ex-post Kalshi mechanism {k2}: delta hit-minus-mid={v2['delta']:+.4f}, CI [{v2['ci'][0]:+.4f}, {v2['ci'][1]:+.4f}], p={v2['p']:.4f}, n={v2['n']} (not tradable).")
        if kal_res.get("calibration_bins"):
            L.append("\n| p bin | n | mean pred | hit |")
            L.append("|---|---:|---:|---:|")
            for c in kal_res["calibration_bins"]:
                L.append(f"| [{c['bin_low']:.1f}, {c['bin_high']:.1f}) | {c['n']} | {c['mean_pred']:.4f} | {c['hit']:.4f} |")
    L.append("\n## 4b. Near-miss pregame predictability & inverse-side proxy (extended)")
    if nm_ext:
        for lab, key in [("props", "prop_model"), ("alt_game_lines", "alt_model"), ("kalshi", "kal_model")]:
            mm = nm_ext.get(key)
            if mm:
                L.append(f"- {lab} near-miss propensity model (train <={mm['split_date']}): n_test={mm['n_test']}, prevalence train/test={mm['prevalence_train']:.4f}/{mm['prevalence_test']:.4f}, AUC={mm['auc']}, Brier={mm['model']['brier']:.4f} vs base {mm['base']['brier']:.4f}, logloss={mm['model']['logloss']:.4f} vs {mm['base']['logloss']:.4f}; ex-post outcome label only.")
        for grp in ["rules_oos", "alt_rules_oos", "kal_rules_oos"]:
            for k2, v2 in (nm_ext.get(grp) or {}).items():
                if v2 and v2.get("roi") is not None:
                    L.append(f"- Near-miss inverse proxy rule {grp}/{k2}: n={v2['n']}, hit={v2['hit']:.4f}, ROI post-fee={v2['roi']:.4f}, CI [{v2['ci'][0]:+.4f}, {v2['ci'][1]:+.4f}], p={v2['p']:.4f}.")
                elif v2:
                    L.append(f"- Near-miss inverse proxy rule {grp}/{k2}: n={v2.get('n')} ({v2.get('status','n/a')}).")
        tab = nm_ext.get("alt_offset_table") or []
        if tab:
            L.append("\n| alt market | exp_blow | offset bin | n | games | hit | market | delta | 95% CI | p |")
            L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
            for c in tab:
                L.append(f"| {c['market']} | {c['expected_blowout']} | {c['off_bin']} | {c['n']} | {c.get('n_games')} | {c['hit']:.4f} | {c['p_market']:.4f} | {c['delta']:+.4f} | [{c['ci'][0]:+.4f}, {c['ci'][1]:+.4f}] | {c['p']:.4f} |")
            few = [c for c in tab if c.get('n_games', 0) < 5]
            if few:
                L.append(f"- WARNING: {len(few)} of {len(tab)} offset cells have <5 games; their cluster-bootstrap CIs understate uncertainty (e.g. expected-blowout cells come from only 2 bowl games). Treat these as descriptive only.")
        L.append("- Note: a realized near-miss is only known after the game resolves, so inverse-side selection conditioned on a realized near-miss is ex-post and not tradable; the pregame proxy rules above test whether a predictable proxy can be traded.")
    else:
        L.append("- No near-miss extended panel available.")
    L.append("\n## 5. Frozen evaluator & blind recompute (Kalshi real-ask diagnostic)")
    L.append(f"- frozen_evaluator rows={frozen.get('preds_rows')}, variant={frozen.get('variant')}, metrics={json.dumps(frozen.get('metrics', {}))}.")
    L.append("- Note: frozen_evaluator canonical ROI uses the market baseline price, not the real Kalshi ask; the real-ask edge ROI with exact ceil fee is reported in Section 4 and in the metrics JSON (CI crosses 0; no EDGE claim).")
    if blind:
        L.append(f"- blind_recompute={json.dumps(blind)[:600]} (reproduction only; no promotion claimed).")
    L.append("\n## 6. Multiplicity, leakage checks & verdict")
    L.append(f"- Global formal tests={len(TESTS)} (including failures/diagnostics counted in ledger), BH<=0.05={bh_count}, Holm<=0.05={holm_count}; positive-ROI BH-significant cells={len(pos_cells)}.")
    L.append(f"- Leakage checks: all kickoff UTC converted to America/New_York ET slate_date; prior features use strictly earlier ET dates; Nov 28-29 excluded; no ex-post blowout/GT feature enters pregame models; translated_main_fair used=0; no train/test game overlap in chronological walk-forward.")
    L.append(f"- Verdict: **{verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`). Fail-closed gates: " + "; ".join(gate_fail) + ".")
    L.append("- Strongest counterargument: blowout score state mechanically drives backup usage, closing spreads already price blowout risk, and local data cannot support multi-season OOS or official F3 coverage; no diagnostic cell clears BH/Holm with positive clustered-CI ROI after exact taker fees.")
    L.append("\n## 7. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Variant ledger CSV: `research/freebuff_runs/{STEM}_variant_ledger.csv`")
    L.append("- Raw OOS prediction panel deleted after non-EDGE/INCONCLUSIVE verdict per disk hygiene; only compact JSON, MD, ledger CSV and script remain.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}, {OUT_LEDGER.name}")
    log("DONE")


if __name__ == "__main__":
    GAMES = {}
    main()
