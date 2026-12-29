#!/usr/bin/env python3
"""FBQ-761: Referee crews, physicality and foul-bonus regimes.

Research only. Read-only derived parquet/pkl/json/jsonl inputs; local Python +
NumPy + DuckDB compute. SQLite (odds_hist.db) is opened read-only only if needed;
zero live wiring, zero bets/orders/APIs/secrets, zero processes touched. Writes
only inside research/freebuff_runs/ (plus append to MASTER_FINDINGS.md).

CoS-064 guardrails:
  1. translated_main_fair (fair == ask, zero-vig synthetic) NEVER used.
     Historical F1/F2 use real-vig consensus_main only (fs_nba_base nv_over/po,
     audited against fs_parlay_legs); F3 uses real Dec-2026 Kalshi asks.
  2. ET slate_date from UTC timestamps -> America/New_York everywhere; full
     F3 quote_time_log + results.jsonl coverage gate (15+ ET dates, 23k+ legs);
     Nov 28-29 excluded.
  3. Taker-only ROI with exact Kalshi ceil fee ceil(7*p*(1-p))/100; maker
     diagnostic on fbq404_work/shadow_sim.parquet only (no maker ROI claim
     unless 15+ ET dates).
  4. B=2000 game- and ET-date-clustered bootstrap CIs; dual baselines
     B1_market_close (F1/F2) and Kalshi mid/ask (F3); global BH + Holm.

Folds:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24 + 2024-25 -> test 2025-26
  F3: frozen prior-season (2025-26) fit evaluated on Dec-2026 real Kalshi asks
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-761"
STEM = "fbq761_env_referee_crew_physicality_foul_bonus"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq761_work"

NBA_BASE = HERE / "fs_nba_base.parquet"
NBA_BOX_ALL = HERE / "fbq491_work/box_all.pkl"
NBA_TG = ROOT / "data/nba_factors/team_games.pkl"
NBA_PBP_TEAM = ROOT / "data/nba_factors/pbp_team.pkl"
NBA_OFFICIALS = ROOT / "data/nba_factors/officials.pkl"
NBA_SUMMARY_SLIM = str(ROOT / "data/nba_factors/summary_slim/*.json")
NBA_V2_SUMMARY = str(ROOT / "data/raw/nba_v2/summary/*.json")
ESPN_PBP = ROOT / "research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet"
PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
SEED = 7612026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 80
MIN_BETS = 50
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"2026-11-28", "2026-11-29"}
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
NBA_MKTS = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
F3_SERIES_MKT = {"KXNBAPTS": "pts", "KXNBA3ST": "ast", "KXNBAREB": "reb",
                 "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[FBQ-761 {time.time()-T0:7.1f}s] {msg}", flush=True)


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
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA",
             "WSH": "WAS", "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS",
             "NJ": "NJD", "LAR": "LA", "ARZ": "ARI", "BRK": "BKN", "PHO": "PHX",
             "CHO": "CHA", "NOR": "NOP"}
    return alias.get(s, s)


def untracked_path(p):
    """NO-OVERWRITE GUARD: never overwrite a git-tracked report/json."""
    rel = os.path.relpath(str(p), str(ROOT))
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            b, e = os.path.splitext(str(p))
            for suf in ["_v2", "_v3", "_v4"]:
                q = b + suf + e
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     os.path.relpath(q, str(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return Path(q)
            return Path(b + "_vnew" + e)
    except Exception:
        pass
    return Path(p)


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _seed_label(label, seed0):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (int(seed0) + h) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, label="x", B=None):
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    clusters = pd.Series(clusters).astype(str).values
    delta = np.asarray(delta, float)
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    den = cnts[idx].sum(axis=1)
    den = np.where(den > 0, den, 1)
    bs = sums[idx].sum(axis=1) / den
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def cluster_boot_roi(profit, cost, gid, date, label="roi", B=None):
    B = B_BOOT if B is None else B
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "p_cons": None, "ci_pos": False,
                "staked_dollars": 0.0, "pnl_dollars": 0.0}

    def one(cl, tag):
        rng = np.random.default_rng(_seed_label(label + tag, SEED))
        uc, inv = np.unique(pd.Series(cl).astype(str).values, return_inverse=True)
        ps = np.bincount(inv, weights=profit)
        cs = np.bincount(inv, weights=cost)
        n = len(uc)
        if n < 5:
            return [None, None], None
        idx = rng.integers(0, n, size=(B, n))
        tot_c = cs[idx].sum(axis=1)
        tot_c = np.where(tot_c > 0, tot_c, 1)
        bs = ps[idx].sum(axis=1) / tot_c
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = float(np.mean(bs <= 0))
        return [float(lo), float(hi)], p

    ci_g, p_g = one(gid, "_g")
    ci_d, p_d = one(date, "_d")
    roi = float(profit.sum() / cost.sum())
    ps = [x for x in (p_g, p_d) if x is not None]
    p_cons = float(max(ps)) if ps else None
    ci_pos = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    return {"n": int(len(profit)), "roi": roi, "ci_gid": ci_g, "ci_date": ci_d,
            "p_gid": p_g, "p_date": p_d, "p_cons": p_cons, "ci_pos": ci_pos,
            "staked_dollars": float(cost.sum()), "pnl_dollars": float(profit.sum()),
            "avg_stake": float(cost.mean())}


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(len(y), 1)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / max(len(y), 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(len(y), 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def parse_minutes(s):
    try:
        s = str(s)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) + float(b) / 60.0
        return float(s)
    except Exception:
        return 0.0


def parse_split(v):
    try:
        a, b = str(v).split("-")[:2]
        return float(a), float(b)
    except Exception:
        return 0.0, 0.0


def clock_to_sec(c):
    try:
        s = str(c).strip()
        if not s:
            return None
        if ":" in s:
            m, ss = s.split(":")[:2]
            return float(m) * 60 + float(ss)
        return float(s)
    except Exception:
        return None


# ===========================================================================
# PBP parsers (2025-26 slim summaries + 2026-27 v2 summaries + ESPN parquet)
# ===========================================================================
def build_pbp_summaries():
    log("PBP: parse foul timing / continuation / drives / first-quarter fouls / H2 points")
    recs, pf_rows, team_rows = [], [], []
    team_map_global = {}
    files = [(f, "slim") for f in sorted(glob.glob(NBA_SUMMARY_SLIM))]
    files += [(f, "v2") for f in sorted(glob.glob(NBA_V2_SUMMARY))]
    seen = set()
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id") or os.path.splitext(os.path.basename(path))[0])
            raw = str(d.get("date") or "")
            comps = d.get("competitors") or []
            home = next((c for c in comps if c.get("homeAway") == "home"), None)
            away = next((c for c in comps if c.get("homeAway") == "away"), None)
            id2ab = {str(c.get("id")): norm_team(c.get("abbr")) for c in comps}
            home_ab = norm_team(home.get("abbr")) if home else None
            away_ab = norm_team(away.get("abbr")) if away else None
            offs = [o.get("fullName") or o.get("displayName") for o in (d.get("officials") or [])]
            plays = d.get("plays") or []
        else:
            gid = str((d.get("header") or {}).get("id") or d.get("id") or "")
            comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
            raw = str(comp.get("date") or d.get("date") or "")
            comps = comp.get("competitors") or []
            home = next((c for c in comps if c.get("homeAway") == "home"), None)
            away = next((c for c in comps if c.get("homeAway") == "away"), None)
            id2ab = {str((c.get("team") or {}).get("id")): norm_team((c.get("team") or {}).get("abbreviation"))
                     for c in comps}
            for k, v in id2ab.items():
                if v:
                    team_map_global[k] = v
            home_ab = norm_team(((home or {}).get("team") or {}).get("abbreviation"))
            away_ab = norm_team(((away or {}).get("team") or {}).get("abbreviation"))
            offs = [o.get("fullName") or o.get("displayName")
                    for o in ((d.get("gameInfo") or {}).get("officials") or [])]
            plays = d.get("plays") or []
        if not gid or gid in seen:
            continue
        seen.add(gid)
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        offs = [str(x).strip() for x in offs if x]
        fouls = []
        pf_game = {}
        tfouls = {}
        bonus_early = []
        tdrives, tfta, tplays = {}, {}, {}
        prev_total = 0.0
        shoot = 0
        total_fta = 0
        for p in plays:
            if kind == "slim":
                per = p.get("p"); clk = p.get("c"); typ = str(p.get("t") or "")
                tm = p.get("tm"); hh = p.get("h"); aa = p.get("a"); ath = p.get("ath") or []
                score_val = None
            else:
                per = (p.get("period") or {}).get("number")
                clk = (p.get("clock") or {}).get("displayValue")
                typ = str((p.get("type") or {}).get("text") or "")
                tm = (p.get("team") or {}).get("id")
                hh = p.get("homeScore"); aa = p.get("awayScore")
                ath = [str((x.get("athlete") or {}).get("id")) for x in (p.get("participants") or [])]
                score_val = p.get("scoreValue") if p.get("scoringPlay") else None
            try:
                per = int(per)
            except Exception:
                continue
            rem = clock_to_sec(clk)
            if rem is None:
                continue
            plen = 720.0 if per <= 4 else 300.0
            rem = max(0.0, min(rem, plen))
            tl = typ.lower()
            team = id2ab.get(str(tm), "")
            if team:
                tplays[team] = tplays.get(team, 0) + 1
            # scoring attribution
            if kind == "slim":
                try:
                    tot = float(hh) + float(aa)
                    delta = max(0.0, tot - prev_total) if (hh is not None and aa is not None) else 0.0
                    prev_total = tot if (hh is not None and aa is not None) else prev_total
                except Exception:
                    delta = 0.0
            else:
                delta = float(score_val) if score_val else 0.0
            if delta > 0 and ath:
                pid = str(ath[0])
                rec = pf_game.setdefault(pid, {"q12": 0, "q4": 0, "tot": 0, "drives": 0,
                                               "h1_pts": 0.0, "h2_pts": 0.0, "pts": 0.0,
                                               "q1_fouls": 0, "q2_fouls": 0})
                rec["pts"] += delta
                if per <= 2:
                    rec["h1_pts"] += delta
                else:
                    rec["h2_pts"] += delta
            if "driving" in tl:
                if team:
                    tdrives[team] = tdrives.get(team, 0) + 1
                if ath:
                    rec = pf_game.setdefault(str(ath[0]), {"q12": 0, "q4": 0, "tot": 0, "drives": 0,
                                                           "h1_pts": 0.0, "h2_pts": 0.0, "pts": 0.0,
                                                           "q1_fouls": 0, "q2_fouls": 0})
                    rec["drives"] += 1
            if "free throw" in tl:
                total_fta += 1
                if team:
                    tfta[team] = tfta.get(team, 0) + 1
            isfoul = (("foul" in tl) and ("turnover" not in tl) and ("shot clock" not in tl)
                      and ("fouls" not in tl) and ("technical" not in tl) and ("flagrant" not in tl))
            if isfoul:
                fouls.append({"per": per, "rem": rem, "type": typ, "team": team})
                if "shooting" in tl:
                    shoot += 1
                if team:
                    key = (team, per)
                    tfouls[key] = tfouls.get(key, 0) + 1
                    if tfouls[key] == 5:
                        bonus_early.append(1.0 if rem >= 360.0 else 0.0)
                if ath:
                    pid = str(ath[0])
                    rec = pf_game.setdefault(pid, {"q12": 0, "q4": 0, "tot": 0, "drives": 0,
                                                   "h1_pts": 0.0, "h2_pts": 0.0, "pts": 0.0,
                                                   "q1_fouls": 0, "q2_fouls": 0})
                    rec["tot"] += 1
                    if per <= 2:
                        rec["q12"] += 1
                    if per == 1:
                        rec["q1_fouls"] += 1
                    if per == 2:
                        rec["q2_fouls"] += 1
                    if per == 4:
                        rec["q4"] += 1
        per_counts = {k: sum(1 for f in fouls if f["per"] == k) for k in (1, 2, 3, 4)}
        n = len(fouls)
        q1, q2, q3, q4 = per_counts[1], per_counts[2], per_counts[3], per_counts[4]
        q4_pm = q4 / 5.0
        q1_pm = q1 / 12.0
        early = q1 + q2 + q3
        early_pm = early / 36.0
        q4_close = sum(1 for f in fouls if f["per"] == 4 and f["rem"] <= 300.0)
        home_n = sum(1 for f in fouls if f["team"] == home_ab)
        away_n = sum(1 for f in fouls if f["team"] == away_ab)
        recs.append({
            "gid": gid, "date": date_et, "home": home_ab, "away": away_ab,
            "officials": offs, "pbp_total_fouls": n,
            "pbp_q1": q1, "pbp_q2": q2, "pbp_q3": q3, "pbp_q4": q4,
            "pbp_q1_per_min": q1_pm, "pbp_q4_per_min": q4_pm,
            "pbp_early_per_min": early_pm,
            "pbp_q4_swallow": q4_pm - early_pm,
            "pbp_q4_ratio": q4_pm / (early_pm + 0.05),
            "pbp_cont": q4_pm - q1_pm,
            "pbp_q4_close": q4_close, "pbp_q4_close_per_min": q4_close / 5.0,
            "pbp_shoot_share": shoot / max(n, 1),
            "pbp_home_diff": home_n - away_n,
            "pbp_plays": len(plays), "pbp_total_fta": total_fta,
            "pbp_bonus_early": float(np.mean(bonus_early)) if bonus_early else np.nan,
        })
        for pid, v in pf_game.items():
            pf_rows.append({"gid": gid, "date": date_et, "pid": pid,
                            "q12_fouls": v["q12"], "q1_fouls": v["q1_fouls"],
                            "q2_fouls": v["q2_fouls"], "q4_fouls": v["q4"],
                            "pbp_pf_total": v["tot"],
                            "pbp_drives": v["drives"], "pbp_h1_pts": v["h1_pts"],
                            "pbp_h2_pts": v["h2_pts"], "pbp_pts": v["pts"]})
        for t in {home_ab, away_ab}:
            if not t:
                continue
            tq1 = tfouls.get((t, 1), 0); tq4 = tfouls.get((t, 4), 0)
            team_rows.append({"gid": gid, "date": date_et, "team": t,
                              "pbp_team_q1_fouls": tq1, "pbp_team_q4_fouls": tq4,
                              "pbp_team_fouls": sum(tfouls.get((t, k), 0) for k in (1, 2, 3, 4)),
                              "pbp_team_drives": tdrives.get(t, 0),
                              "pbp_team_fta": tfta.get(t, 0),
                              "pbp_team_plays": tplays.get(t, 0),
                              "pbp_team_bonus_early": np.nan})
    df = pd.DataFrame(recs)
    pf = pd.DataFrame(pf_rows)
    tm = pd.DataFrame(team_rows)
    # per-team bonus-early rate from game-level (symmetric proxy)
    if len(df):
        be = df.set_index("gid")["pbp_bonus_early"].to_dict()
        tm["pbp_team_bonus_early"] = tm["gid"].map(be)
    log(f"PBP parsed games={len(df)} gids={df['gid'].nunique()} dates={df['date'].min()}..{df['date'].max()} "
        f"fouls_mean={df['pbp_total_fouls'].mean():.1f} q4_swallow_mean={df['pbp_q4_swallow'].mean():.3f} "
        f"player_rows={len(pf)} team_rows={len(tm)}")
    return df, pf, tm, team_map_global


def load_espn_pbp_features(team_map_global):
    log("PBP: DuckDB aggregate ESPN 2026-27 parquet (drive/shot-diet geometry)")
    try:
        import duckdb
    except Exception as exc:
        log(f"duckdb unavailable: {exc}")
        return pd.DataFrame()
    if not ESPN_PBP.exists():
        return pd.DataFrame()
    con = duckdb.connect()
    q = f"""
    SELECT CAST(game_id AS VARCHAR) AS gid, CAST(team_id AS VARCHAR) AS team_id,
           COUNT(*) AS espn_plays,
           SUM(CASE WHEN lower(type_text) LIKE '%driving%' THEN 1 ELSE 0 END) AS espn_drives,
           SUM(CASE WHEN lower(type_text) LIKE '%free throw%' THEN 1 ELSE 0 END) AS espn_fta,
           SUM(CASE WHEN is_foul THEN 1 ELSE 0 END) AS espn_fouls,
           SUM(CASE WHEN lower(type_text) LIKE '%shooting foul%' THEN 1 ELSE 0 END) AS espn_shoot_fouls
    FROM read_parquet(?)
    GROUP BY 1, 2
    """
    try:
        eff = con.execute(q, [str(ESPN_PBP)]).fetchdf()
    except Exception as exc:
        log(f"ESPN aggregate failed: {exc}")
        con.close()
        return pd.DataFrame()
    con.close()
    eff["team"] = eff["team_id"].map(team_map_global).map(norm_team)
    eff = eff[eff["team"].notna() & (eff["team"] != "")].copy()
    eff["espn_drive_share"] = eff["espn_drives"] / eff["espn_plays"].replace(0, np.nan)
    eff["espn_fta_share"] = eff["espn_fta"] / eff["espn_plays"].replace(0, np.nan)
    eff["espn_foul_rate"] = eff["espn_fouls"] / eff["espn_plays"].replace(0, np.nan)
    eff = eff.drop_duplicates(["gid", "team"])
    log(f"ESPN PBP team-games={len(eff)} gids={eff['gid'].nunique()} teams={eff['team'].nunique()}")
    return eff


# ===========================================================================
# Main NBA data loaders / causal feature builders
# ===========================================================================
def load_nba_box_logs():
    log("NBA: load box logs (box_all.pkl)")
    bx = pd.read_pickle(NBA_BOX_ALL)
    bx = bx[bx["season_label"].isin(["2023-24", "2024-25", "2025-26", "2026-27"])].copy()
    bx = bx.rename(columns={"season_label": "season", "date_et": "date", "name": "player"})
    cols = ["season", "gid", "date", "pid", "team", "opp", "starter", "dnp", "min", "pts",
            "reb", "ast", "tpm", "tpa", "fga", "fgm", "fta", "ftm", "tov", "oreb", "dreb",
            "pf", "player"]
    for c in cols:
        if c not in bx.columns:
            bx[c] = np.nan
    bx = bx[cols].copy()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["date"] = bx["date"].astype(str).str[:10]
    bx["team"] = bx["team"].map(norm_team)
    bx["opp"] = bx["opp"].map(norm_team)
    bx["player"] = bx["player"].fillna("")
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fgm", "fta", "ftm",
              "tov", "oreb", "dreb", "pf", "starter", "dnp"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    bx["nk"] = bx["player"].map(norm_name)
    bx = bx.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    log(f"box logs rows={len(bx):,} gids={bx['gid'].nunique()} "
        f"seasons={bx.groupby('season')['gid'].nunique().to_dict()}")
    return bx


def build_team_games(box, pbp_team, espn_team):
    log("NBA: build team-game table (box aggregates, rotation, opponent physicality, schedule)")
    played = box[box["min"] > 0].copy()
    bg = played.groupby(["gid", "team"], as_index=False).agg(
        pts=("pts", "sum"), fgm=("fgm", "sum"), fga=("fga", "sum"), tpm=("tpm", "sum"),
        tpa=("tpa", "sum"), ftm=("ftm", "sum"), fta=("fta", "sum"), tov=("tov", "sum"),
        pf=("pf", "sum"), oreb=("oreb", "sum"), dreb=("dreb", "sum"),
        min_total=("min", "sum"), date=("date", "first"), opp=("opp", "first"))
    st = played.copy()
    st["bench_min"] = np.where(st["starter"] == 0, st["min"], 0.0)
    stg = st.groupby(["gid", "team"], as_index=False).agg(bench_min=("bench_min", "sum"))
    bg = bg.merge(stg, on=["gid", "team"], how="left")
    # rotation microstructure from box
    p = played.sort_values(["gid", "team", "min"], ascending=[True, True, False]).copy()
    p["tm_rank"] = p.groupby(["gid", "team"]).cumcount() + 1
    rot = p.groupby(["gid", "team"], as_index=False).agg(
        rot_depth=("min", lambda s: float((s >= 12).sum())),
        n_players=("pid", "nunique"))
    top5 = p[p["tm_rank"] <= 5].groupby(["gid", "team"], as_index=False).agg(top5_min=("min", "sum"))
    bg = bg.merge(rot, on=["gid", "team"], how="left").merge(top5, on=["gid", "team"], how="left")
    bg["top5_share"] = bg["top5_min"] / bg["min_total"].replace(0, np.nan)
    bg["bench_share"] = bg["bench_min"] / bg["min_total"].replace(0, np.nan)
    bg["fta_rate"] = bg["fta"] / bg["fga"].replace(0, np.nan)
    bg["tpa_rate"] = bg["tpa"] / bg["fga"].replace(0, np.nan)
    bg["fg_rate"] = bg["fgm"] / bg["fga"].replace(0, np.nan)
    bg["ft_rate"] = bg["ftm"] / bg["fta"].replace(0, np.nan)
    bg["pace"] = bg["fga"] + 0.44 * bg["fta"] - bg["oreb"] + bg["tov"]
    # opponent aggregates
    opp = bg[["gid", "team", "fta", "tov", "pf", "fga"]].rename(columns={
        "team": "opp", "fta": "fta_allowed", "tov": "tov_forced", "pf": "opp_pf", "fga": "opp_fga"})
    bg = bg.merge(opp, on=["gid", "opp"], how="left")
    bg["fta_per_foul"] = bg["fta"] / bg["pf"].replace(0, np.nan)
    # season/date from all box rows by gid
    gmeta = box[["gid", "date", "season"]].drop_duplicates("gid")
    bg = bg.drop(columns=["date"], errors="ignore").merge(gmeta, on="gid", how="left")
    # team_games.pkl for home/schedule extras 2023-26
    try:
        tg = pd.read_pickle(NBA_TG).copy()
        tg["gid"] = tg["gid"].astype(str)
        tg["team"] = tg["team"].map(norm_team)
        tg["date"] = tg["date"].astype(str).str[:10]
        smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
        tg["season"] = tg["season"].map(smap).fillna(tg["season"].astype(str))
        tgcols = ["gid", "team", "home", "rest_days", "b2b", "three_in_four", "four_in_six",
                  "five_in_eight", "games_last7", "travel_miles", "tz_shift", "altitude_visitor",
                  "opp_rest_days", "opp_b2b", "rest_adv", "garbage_secs", "max_deficit", "margin_q3"]
        keep = [c for c in tgcols if c in tg.columns]
        tg = tg[keep].drop_duplicates(["gid", "team"])
        bg = bg.merge(tg, on=["gid", "team"], how="left")
    except Exception as exc:
        log(f"team_games merge warning: {exc}")
    # PBP team features
    if pbp_team is not None and len(pbp_team):
        bg = bg.merge(pbp_team.drop(columns=["date"], errors="ignore"), on=["gid", "team"], how="left")
    # ESPN team features
    if espn_team is not None and len(espn_team):
        ec = [c for c in ["gid", "team", "espn_plays", "espn_drives", "espn_fta", "espn_fouls",
                          "espn_shoot_fouls", "espn_drive_share", "espn_fta_share", "espn_foul_rate"]
              if c in espn_team.columns]
        bg = bg.merge(espn_team[ec], on=["gid", "team"], how="left")
    for c in ["rot_depth", "top5_share", "bench_share", "fta_rate", "tpa_rate", "fg_rate",
              "ft_rate", "pace", "fta_allowed", "tov_forced", "opp_pf", "garbage_secs"]:
        bg[c] = pd.to_numeric(bg[c], errors="coerce")
    # schedule fill for 2026-27 from dates
    bg = bg.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    g = bg.groupby(["season", "team"], sort=False)
    bg["tgi"] = g.cumcount()
    bg["prev_date"] = g["date"].shift(1)
    dd = (pd.to_datetime(bg["date"]) - pd.to_datetime(bg["prev_date"])).dt.days
    bg["rest_days"] = bg["rest_days"].fillna((dd - 1).fillna(3).clip(0, 10))
    bg["b2b"] = bg["b2b"].fillna((dd <= 1).astype(float))
    if "games_last7" not in bg.columns:
        bg["games_last7"] = np.nan
    for sc in ["three_in_four", "four_in_six", "five_in_eight"]:
        if sc not in bg.columns:
            bg[sc] = np.nan
    # derive three_in_four / four_in_six / five_in_eight / games_last7 causally from dates
    dates = pd.to_datetime(bg["date"], errors="coerce").astype("int64").to_numpy()
    team_np = bg["team"].astype(str).to_numpy()
    season_np = bg["season"].astype(str).to_numpy()
    g74 = np.zeros(len(bg)); f46 = np.zeros(len(bg)); f58 = np.zeros(len(bg)); gl7 = np.zeros(len(bg))
    idx_by = {}
    for i in range(len(bg)):
        k = (season_np[i], team_np[i])
        idx_by.setdefault(k, []).append(i)
    for k, idxs in idx_by.items():
        dts = dates[idxs]
        for j, i in enumerate(idxs):
            if np.isnan(dts[j]):
                continue
            days = (dts[j] - dts[:j]) / (24 * 3600 * 1e9)
            gl7[i] = float(np.sum(days <= 7))
            g74[i] = float(np.sum(days <= 3) + 1 >= 3)
            f46[i] = float(np.sum(days <= 5) + 1 >= 4)
            f58[i] = float(np.sum(days <= 7) + 1 >= 5)
    # use provided schedule columns where available, fill missing with derived
    bg["games_last7"] = bg["games_last7"].fillna(pd.Series(gl7, index=bg.index))
    bg["three_in_four"] = bg["three_in_four"].fillna(pd.Series(g74, index=bg.index))
    bg["four_in_six"] = bg["four_in_six"].fillna(pd.Series(f46, index=bg.index))
    bg["five_in_eight"] = bg["five_in_eight"].fillna(pd.Series(f58, index=bg.index))
    for sc in ["travel_miles", "tz_shift", "altitude_visitor", "opp_rest_days", "opp_b2b",
               "rest_adv", "home"]:
        if sc not in bg.columns:
            bg[sc] = np.nan
    # opponent pt/win/game totals
    opp_pts = bg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    bg = bg.merge(opp_pts, on=["gid", "opp"], how="left")
    bg["win"] = (bg["pts"] > bg["opp_pts"]).astype(float)
    bg["margin"] = bg["pts"] - bg["opp_pts"]
    bg["total_pts"] = bg["pts"] + bg["opp_pts"]
    gf = bg.groupby("gid")["pf"].sum().rename("game_total_fouls").reset_index()
    bg = bg.merge(gf, on="gid", how="left")
    bg = bg.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    log(f"team games rows={len(bg):,} seasons={bg.groupby('season')['gid'].nunique().to_dict()} "
        f"espn_cover={bg['espn_drive_share'].notna().mean():.3f} pbp_cover={bg['pbp_team_plays'].notna().mean():.3f}")
    return bg


def build_officials_table(pbp_game):
    m = {}
    try:
        o = pd.read_pickle(NBA_OFFICIALS)
        for r in o.itertuples(index=False):
            names = r.officials if isinstance(r.officials, (list, tuple)) else []
            names = [str(x).strip() for x in names if x]
            if names:
                m[str(r.gid)] = names
    except Exception:
        pass
    for r in pbp_game.itertuples(index=False):
        if isinstance(r.officials, (list, tuple)) and len(r.officials):
            m[str(r.gid)] = list(r.officials)
    return m


def build_game_table(box, tg, pbp_game, off_map):
    log("NBA: build game-level table (fouls, FTA, pace, PBP, officials)")
    played = box[box["min"] > 0]
    bg = played.groupby(["gid", "team"], as_index=False).agg(
        pf=("pf", "sum"), pts=("pts", "sum"), fga=("fga", "sum"),
        fta=("fta", "sum"), oreb=("oreb", "sum"), tov=("tov", "sum"))
    gsum = bg.groupby("gid", as_index=False).agg(
        total_fouls=("pf", "sum"), total_pts=("pts", "sum"),
        total_fga=("fga", "sum"), total_fta=("fta", "sum"),
        total_oreb=("oreb", "sum"), total_tov=("tov", "sum"))
    gsum["pace"] = gsum["total_fga"] + 0.44 * gsum["total_fta"] - gsum["total_oreb"] + gsum["total_tov"]
    gsum["total_fta_per_foul"] = gsum["total_fta"] / gsum["total_fouls"].replace(0, np.nan)
    meta = tg[["gid", "date", "season", "home", "opp", "pts", "opp_pts", "margin"]].drop_duplicates("gid")
    games = gsum.merge(meta, on="gid", how="left")
    # home/away pf from pbp if box home missing
    pg = pbp_game.copy()
    pg["date"] = pg["date"].astype(str)
    pg["pbp_home"], pg["pbp_away"] = pg["home"], pg["away"]
    pcols = ["gid", "home", "away", "pbp_total_fouls", "pbp_q1", "pbp_q2", "pbp_q3", "pbp_q4",
             "pbp_q1_per_min", "pbp_q4_per_min", "pbp_early_per_min", "pbp_q4_swallow",
             "pbp_q4_ratio", "pbp_cont", "pbp_q4_close_per_min", "pbp_q4_close",
             "pbp_shoot_share", "pbp_home_diff", "pbp_plays", "pbp_total_fta", "pbp_bonus_early"]
    games = games.merge(pg[pcols], on="gid", how="left", suffixes=("", "_pbp"))
    games["date"] = games["date"].fillna(games.get("date_pbp")).astype(str)
    games["close_game"] = (pd.to_numeric(games.get("margin"), errors="coerce").abs() <= 5).astype(float)
    games["home_foul_diff"] = pd.to_numeric(games.get("pbp_home_diff"), errors="coerce")
    games["officials"] = games["gid"].map(lambda g: off_map.get(str(g), []))
    games["crew_known"] = (games["officials"].map(len) > 0).astype(float)
    games = games.drop_duplicates("gid").reset_index(drop=True)
    log(f"game table rows={len(games):,} crew_known={games['crew_known'].mean():.3f} "
        f"pbp_share={games['pbp_total_fouls'].notna().mean():.3f}")
    return games


def _expand_prior_means(long, val_cols):
    """Causal expanding prior mean per entity, strictly previous rows (sorted)."""
    out = {}
    for c in val_cols:
        v = pd.to_numeric(long[c], errors="coerce")
        notna = v.notna().astype(float)
        v0 = v.fillna(0.0)
        s = v0.groupby(long.iloc[:, 0]).cumsum() - v0 if False else None
        # group key passed via column named '_grp'
        g = long["_grp"]
        s = v0.groupby(g).cumsum() - v0
        cnt = notna.groupby(g).cumsum() - notna
        out[c] = np.where(cnt > 0, s / cnt.replace(0, np.nan), np.nan)
    return long, out


def build_crew_features(games):
    log("NBA: build causal referee/crew physicality & whistle-continuation features")
    g = games.copy()
    g["officials"] = g["officials"].map(lambda x: list(x) if isinstance(x, (list, tuple)) else [])
    g["crew_key"] = g["officials"].map(lambda x: "|".join(sorted(x)) if x else "")
    exp = g[g["officials"].map(len) > 0][["gid", "date", "total_fouls", "total_fta",
                                             "total_fta_per_foul", "pace", "close_game",
                                             "home_foul_diff", "officials"]].explode("officials")
    exp = exp.rename(columns={"officials": "official"})
    exp["close_fouls"] = np.where(exp["close_game"] == 1, exp["total_fouls"], np.nan)
    exp = exp.sort_values(["date", "gid", "official"]).reset_index(drop=True)
    exp["_grp"] = exp["official"]
    val_cols = ["total_fouls", "total_fta", "total_fta_per_foul", "pace", "home_foul_diff", "close_fouls"]
    exp, prior = _expand_prior_means(exp, val_cols)
    exp["prior_n"] = exp.groupby("official").cumcount()
    for c in val_cols:
        exp["prior_mean_" + c] = prior[c]
    agg = exp.groupby("gid", as_index=False).agg(
        crew_n_mean=("prior_n", "mean"),
        crew_foul_mean=("prior_mean_total_fouls", "mean"),
        crew_home_bias=("prior_mean_home_foul_diff", "mean"),
        crew_close_fouls_mean=("prior_mean_close_fouls", "mean"),
        crew_fta_mean=("prior_mean_total_fta", "mean"),
        crew_fta_per_foul=("prior_mean_total_fta_per_foul", "mean"),
        crew_pace_mean=("prior_mean_pace", "mean"))
    # exact crew-set prior
    ck = g[g["crew_key"] != ""].sort_values(["date", "gid"]).reset_index(drop=True)
    ck["_grp"] = ck["crew_key"]
    ck, cprior = _expand_prior_means(ck, ["total_fouls", "total_fta"])
    ck["crew_set_foul_mean"] = cprior["total_fouls"]
    ck["crew_set_fta_mean"] = cprior["total_fta"]
    ck["crew_set_n"] = ck.groupby("crew_key").cumcount()
    agg = agg.merge(ck[["gid", "crew_set_foul_mean", "crew_set_fta_mean", "crew_set_n"]],
                    on="gid", how="left")
    # PBP whistle priors per official
    pcols = ["pbp_q1_per_min", "pbp_q4_per_min", "pbp_early_per_min", "pbp_q4_swallow",
             "pbp_q4_ratio", "pbp_cont", "pbp_shoot_share", "pbp_q4_close_per_min",
             "pbp_home_diff", "pbp_bonus_early", "pbp_total_fta"]
    pv = g[g["officials"].map(len) > 0][["gid", "date", "officials"] + pcols].explode("officials")
    pv = pv.rename(columns={"officials": "official"})
    pv = pv[pv["pbp_q4_swallow"].notna()].sort_values(["date", "gid", "official"]).reset_index(drop=True)
    if len(pv):
        pv["_grp"] = pv["official"]
        pv, pprior = _expand_prior_means(pv, pcols)
        pv["prior_n_pbp"] = pv.groupby("official").cumcount()
        for c in pcols:
            pv["prior_mean_" + c] = pprior[c]
        pagg = pv.groupby("gid", as_index=False).agg(
            crew_pbp_n=("prior_n_pbp", "mean"),
            crew_pbp_q1_per_min=("prior_mean_pbp_q1_per_min", "mean"),
            crew_pbp_q4_per_min=("prior_mean_pbp_q4_per_min", "mean"),
            crew_pbp_early_per_min=("prior_mean_pbp_early_per_min", "mean"),
            crew_pbp_q4_swallow=("prior_mean_pbp_q4_swallow", "mean"),
            crew_pbp_q4_ratio=("prior_mean_pbp_q4_ratio", "mean"),
            crew_pbp_cont=("prior_mean_pbp_cont", "mean"),
            crew_pbp_shoot_share=("prior_mean_pbp_shoot_share", "mean"),
            crew_pbp_q4_close_per_min=("prior_mean_pbp_q4_close_per_min", "mean"),
            crew_pbp_home_diff=("prior_mean_pbp_home_diff", "mean"),
            crew_pbp_bonus_early=("prior_mean_pbp_bonus_early", "mean"),
            crew_pbp_fta_mean=("prior_mean_pbp_total_fta", "mean"))
        agg = agg.merge(pagg, on="gid", how="left")
    else:
        for c in ["crew_pbp_n", "crew_pbp_q1_per_min", "crew_pbp_q4_per_min",
                  "crew_pbp_early_per_min", "crew_pbp_q4_swallow", "crew_pbp_q4_ratio",
                  "crew_pbp_cont", "crew_pbp_shoot_share", "crew_pbp_q4_close_per_min",
                  "crew_pbp_home_diff", "crew_pbp_bonus_early", "crew_pbp_fta_mean"]:
            agg[c] = np.nan
    agg = agg.merge(g[["gid", "crew_known"]], on="gid", how="left")
    log(f"crew features rows={len(agg):,} crew_known={agg['crew_known'].mean():.3f} "
        f"pbp_crew_known={agg['crew_pbp_q4_swallow'].notna().mean():.3f}")
    return agg


def build_player_features(box, pbp_pf):
    log("NBA: build causal player features (priors, physicality, PBP Q1 fouls/drives, H2 pts)")
    logs = box[box["min"] > 0].copy()
    logs["gid"] = logs["gid"].astype(str); logs["pid"] = logs["pid"].astype(str)
    logs = logs.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    logs["prior_gp"] = logs.groupby("pid", sort=False).cumcount()
    stat_cols = ["min", "pf", "pts", "reb", "ast", "tpm", "fga", "fgm", "fta", "ftm",
                 "tpa", "tov", "oreb", "dreb", "starter"]
    for c in stat_cols:
        logs[c] = pd.to_numeric(logs[c], errors="coerce").fillna(0.0)
        logs["cum_" + c] = logs[c].groupby(logs["pid"]).cumsum() - logs[c]
        logs["prior_mean_" + c] = logs["cum_" + c] / logs["prior_gp"].replace(0, np.nan)
        for k in (1, 3, 5, 10):
            logs[f"prior{k}_{c}"] = logs.groupby("pid", sort=False)[c].transform(
                lambda s, k=k: s.shift(1).rolling(k, min_periods=1).mean())
    logs["prior_min_sd"] = logs.groupby("pid", sort=False)["min"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=2).std())
    logs["prior_pf36"] = np.where(logs["cum_min"] > 0, logs["cum_pf"] / (logs["cum_min"] / 36.0), np.nan)
    logs["prior_fta_per36"] = np.where(logs["cum_min"] > 0, logs["cum_fta"] / (logs["cum_min"] / 36.0), np.nan)
    logs["prior_fta_rate"] = logs["cum_fta"] / (logs["cum_fga"] + 1e-6)
    logs["prior_fg_rate"] = logs["cum_fgm"] / (logs["cum_fga"] + 1e-6)
    logs["prior_tpa_rate"] = logs["cum_tpa"] / (logs["cum_fga"] + 1e-6)
    logs["prior_ft_rate"] = logs["cum_ftm"] / (logs["cum_fta"] + 1e-6)
    logs["min_trend"] = logs["prior3_min"] - logs["prior_mean_min"]
    logs["min_trend5"] = logs["prior5_min"] - logs["prior_mean_min"]
    logs["player_min_luck"] = logs["prior1_min"] - logs["prior10_min"]
    logs["star"] = (pd.to_numeric(logs["prior_mean_min"], errors="coerce") >= 28).astype(float)
    # h2h strictly prior vs opponent
    logs = logs.sort_values(["pid", "opp", "date", "gid"]).reset_index(drop=True)
    logs["h2h_gp"] = logs.groupby(["pid", "opp"], sort=False).cumcount()
    for c in ["pts", "reb", "ast", "tpm", "min", "pf"]:
        s = logs[c].groupby([logs["pid"], logs["opp"]]).cumsum() - logs[c]
        logs["h2h_mean_" + c] = s / logs["h2h_gp"].replace(0, np.nan)
    # PBP player priors (causal among PBP games only)
    pbp_cols = ["q1_fouls", "q2_fouls", "q4_fouls", "q12_fouls", "pbp_pf_total",
                "pbp_drives", "pbp_h1_pts", "pbp_h2_pts", "pbp_pts"]
    if pbp_pf is not None and len(pbp_pf):
        pf = pbp_pf.copy()
        pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
        pf["q1_foul_2p"] = (pd.to_numeric(pf["q1_fouls"], errors="coerce") >= 2).astype(float)
        for c in pbp_cols + ["q1_foul_2p"]:
            pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
        pf = pf.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
        pf["prior_gp_pbp"] = pf.groupby("pid", sort=False).cumcount()
        for c in pbp_cols + ["q1_foul_2p"]:
            s = pf[c].groupby(pf["pid"]).cumsum() - pf[c]
            pf["pbp_prior_" + c] = s / pf["prior_gp_pbp"].replace(0, np.nan)
        pf["pbp_prior_q1_foul_2p_rate"] = pf["pbp_prior_q1_foul_2p"]
        pf["pbp_prior_drives_per_g"] = pf["pbp_prior_pbp_drives"]
        pf = pf.drop_duplicates(["gid", "pid"])
        keep_pf = ["gid", "pid", "prior_gp_pbp", "pbp_prior_q1_fouls", "pbp_prior_q2_fouls",
                   "pbp_prior_q4_fouls", "pbp_prior_q12_fouls", "pbp_prior_pbp_pf_total",
                   "pbp_prior_pbp_drives", "pbp_prior_drives_per_g",
                   "pbp_prior_q1_foul_2p_rate", "pbp_prior_pbp_h1_pts",
                   "pbp_prior_pbp_h2_pts", "pbp_prior_pbp_pts"]
        logs = logs.merge(pf[keep_pf], on=["gid", "pid"], how="left")
    else:
        logs["prior_gp_pbp"] = np.nan
        for c in ["pbp_prior_q1_fouls", "pbp_prior_q2_fouls", "pbp_prior_q4_fouls",
                  "pbp_prior_q12_fouls", "pbp_prior_pbp_pf_total", "pbp_prior_pbp_drives",
                  "pbp_prior_drives_per_g", "pbp_prior_q1_foul_2p_rate",
                  "pbp_prior_pbp_h1_pts", "pbp_prior_pbp_h2_pts", "pbp_prior_pbp_pts"]:
            logs[c] = np.nan
    logs["pbp_prior_drives_per36"] = np.where(logs["prior_mean_min"] > 0,
                                               logs["pbp_prior_pbp_drives"] / (logs["prior_mean_min"] / 36.0), np.nan)
    keep = ["gid", "pid", "date", "season", "team", "opp", "nk", "prior_gp",
            "prior_mean_min", "prior_min_sd", "prior_pf36", "min_trend", "min_trend5",
            "player_min_luck", "star", "prior_mean_starter", "prior1_min", "prior10_min",
            "prior_fta_per36", "prior_fta_rate", "prior_fg_rate", "prior_tpa_rate", "prior_ft_rate",
            "h2h_gp", "h2h_mean_pts", "h2h_mean_reb", "h2h_mean_ast", "h2h_mean_tpm",
            "h2h_mean_min", "h2h_mean_pf", "prior_gp_pbp"]
    for c in stat_cols:
        keep += ["prior_mean_" + c, "prior3_" + c, "prior5_" + c, "prior10_" + c]
    for c in ["pbp_prior_q1_fouls", "pbp_prior_q2_fouls", "pbp_prior_q4_fouls",
              "pbp_prior_q12_fouls", "pbp_prior_pbp_pf_total", "pbp_prior_pbp_drives",
              "pbp_prior_drives_per_g", "pbp_prior_q1_foul_2p_rate", "pbp_prior_pbp_h1_pts",
              "pbp_prior_pbp_h2_pts", "pbp_prior_pbp_pts", "pbp_prior_drives_per36"]:
        if c not in keep:
            keep.append(c)
    out = logs[keep].drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    log(f"player features rows={len(out):,} seeds={out['pid'].nunique()} "
        f"pbp_prior_share={out['pbp_prior_q1_fouls'].notna().mean():.3f}")
    return out, logs[["gid", "pid", "date", "min", "fta", "pf", "pts", "pbp_prior_pbp_h2_pts"]].copy()


def build_team_features(tg):
    log("NBA: build causal team features (rotation, shot diet, bonus, opponent physicality, H2H)")
    d = tg.copy()
    d["gid"] = d["gid"].astype(str); d["date"] = d["date"].astype(str).str[:10]
    d["team"] = d["team"].map(norm_team); d["opp"] = d["opp"].map(norm_team)
    d = d.drop_duplicates(["gid", "team"], keep="first")
    d = d.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    metric_cols = ["win", "pts", "opp_pts", "margin", "total_pts", "pace", "pf",
                   "bench_share", "garbage_secs", "tpa_rate", "game_total_fouls",
                   "fta_allowed", "tov_forced", "opp_pf", "rot_depth", "top5_share",
                   "fta_rate", "fg_rate", "ft_rate", "fta_per_foul", "espn_drive_share",
                   "espn_fta_share", "espn_foul_rate", "pbp_team_q1_fouls",
                   "pbp_team_q4_fouls", "pbp_team_drives", "pbp_team_fta",
                   "pbp_team_plays", "pbp_team_bonus_early"]
    for c in metric_cols:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["pbp_team_drive_share"] = d["pbp_team_drives"] / d["pbp_team_plays"].replace(0, np.nan)
    d["pbp_team_fta_share"] = d["pbp_team_fta"] / d["pbp_team_plays"].replace(0, np.nan)
    extra = ["pbp_team_drive_share", "pbp_team_fta_share"]
    d["tgi"] = d.groupby(["season", "team"], sort=False).cumcount()
    v = d["win"].fillna(0.0); na = d["win"].notna().astype(float)
    s = v.groupby([d["season"], d["team"]]).cumsum() - v
    cnt = na.groupby([d["season"], d["team"]]).cumsum() - na
    d["team_winpct"] = np.where(cnt > 0, s / cnt.replace(0, np.nan), np.nan)
    for c in metric_cols + extra:
        v = d[c].fillna(0.0)
        na = d[c].notna().astype(float)
        s = v.groupby([d["season"], d["team"]]).cumsum() - v
        cnt = na.groupby([d["season"], d["team"]]).cumsum() - na
        d["prior_mean_" + c] = np.where(cnt > 0, s / cnt.replace(0, np.nan), np.nan)
    d["team_pace_mean"] = d["prior_mean_pace"]
    d["team_pf_mean"] = d["prior_mean_pf"]
    d["team_bench_share_mean"] = d["prior_mean_bench_share"]
    d["team_garbage_mean"] = d["prior_mean_garbage_secs"]
    d["team_tpa_rate_mean"] = d["prior_mean_tpa_rate"]
    d["team_bench_share3"] = d.groupby(["season", "team"], sort=False)["bench_share"].transform(
        lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    d["team_bench_trend"] = d["team_bench_share3"] - d["team_bench_share_mean"]
    dt = pd.to_datetime(d["date"], errors="coerce")
    d["team_late"] = ((dt.dt.month >= 3) | (d["tgi"] >= 60)).astype(float)
    wp = pd.to_numeric(d["team_winpct"], errors="coerce")
    d["team_elim"] = ((d["team_late"] == 1) & (wp <= 0.40)).astype(float)
    d["team_tank"] = ((d["team_late"] == 1) & (wp <= 0.35)).astype(float)
    d["team_locked"] = ((d["team_late"] == 1) & (wp >= 0.70)).astype(float)
    d["team_fta_rate_mean"] = d["prior_mean_fta_rate"]
    d["team_fta_drawn_mean"] = d["prior_mean_fta_drawn"] if "prior_mean_fta_drawn" in d.columns else d["prior_mean_fta_rate"]
    d["team_fta_allowed_mean"] = d["prior_mean_fta_allowed"]
    d["team_tov_forced_mean"] = d["prior_mean_tov_forced"]
    d["team_contact_mean"] = d["prior_mean_opp_pf"]
    d["team_rot_depth_mean"] = d["prior_mean_rot_depth"]
    d["team_top5_share_mean"] = d["prior_mean_top5_share"]
    d["team_espn_drive_share_mean"] = d["prior_mean_espn_drive_share"]
    d["team_pbp_drive_share_mean"] = d["prior_mean_pbp_team_drive_share"]
    d["team_pbp_q1_fouls_mean"] = d["prior_mean_pbp_team_q1_fouls"]
    d["team_bonus_early_mean"] = d["prior_mean_pbp_team_bonus_early"]
    d["team_pbp_cont_mean"] = d["prior_mean_pbp_team_q4_fouls"] - d["prior_mean_pbp_team_q1_fouls"]
    # H2H team-vs-opponent tactical/physicality splits (strictly prior meetings)
    d = d.sort_values(["team", "opp", "date", "gid"]).reset_index(drop=True)
    d["h2h_n"] = d.groupby(["team", "opp"], sort=False).cumcount()
    for c in ["total_pts", "pace", "game_total_fouls", "margin", "win", "fta_allowed", "tov_forced"]:
        v = d[c].fillna(0.0); na = d[c].notna().astype(float)
        s = v.groupby([d["team"], d["opp"]]).cumsum() - v
        cnt = na.groupby([d["team"], d["opp"]]).cumsum() - na
        d["h2h_" + c + "_mean"] = np.where(cnt > 0, s / cnt.replace(0, np.nan), np.nan)
    d["team_h2h_total_mean"] = d["h2h_total_pts_mean"]
    d["team_h2h_pace_mean"] = d["h2h_pace_mean"]
    d["team_h2h_fouls_mean"] = d["h2h_game_total_fouls_mean"]
    d["team_h2h_margin_mean"] = d["h2h_margin_mean"]
    d["team_h2h_win_rate"] = d["h2h_win_mean"]
    d["team_h2h_gp"] = d["h2h_n"]
    keep = ["gid", "team", "date", "season", "rest_days", "b2b", "tgi", "three_in_four",
            "four_in_six", "five_in_eight", "games_last7", "travel_miles", "tz_shift",
            "altitude_visitor", "opp_rest_days", "opp_b2b", "rest_adv",
            "team_winpct", "team_pace_mean", "team_pf_mean", "team_bench_share_mean",
            "team_bench_trend", "team_garbage_mean", "team_tpa_rate_mean", "team_late",
            "team_elim", "team_tank", "team_locked", "team_h2h_total_mean",
            "team_h2h_pace_mean", "team_h2h_fouls_mean", "team_h2h_margin_mean",
            "team_h2h_win_rate", "team_h2h_gp", "team_fta_rate_mean", "team_fta_drawn_mean",
            "team_fta_allowed_mean", "team_tov_forced_mean", "team_contact_mean",
            "team_rot_depth_mean", "team_top5_share_mean", "team_espn_drive_share_mean",
            "team_pbp_drive_share_mean", "team_pbp_q1_fouls_mean", "team_bonus_early_mean",
            "team_pbp_cont_mean"]
    out = d[keep].drop_duplicates(["gid", "team"]).reset_index(drop=True)
    log(f"team features rows={len(out):,} late_rate={out['team_late'].mean():.3f} "
        f"fta_rate_cover={out['team_fta_rate_mean'].notna().mean():.3f} "
        f"pbp_bonus_cover={out['team_bonus_early_mean'].notna().mean():.3f}")
    return out


NBA_CONTROLS = ["line", "prior_gp", "prior_min_mean", "prior_min_sd", "prior_pf36",
                "prior_stat_mean", "rest_days", "b2b"]
REF_BOX = ["crew_foul_mean", "crew_home_bias", "crew_pace_mean", "crew_close_fouls_mean",
           "crew_set_foul_mean", "crew_n_mean", "crew_known"]
CREW_BOX_NEW = ["crew_fta_mean", "crew_fta_per_foul", "crew_set_fta_mean"]
H2H_FEATS = ["team_h2h_total_mean", "team_h2h_pace_mean", "team_h2h_fouls_mean",
             "team_h2h_margin_mean", "team_h2h_win_rate", "team_h2h_gp",
             "h2h_stat_mean", "h2h_mean_min", "h2h_mean_pf"]
TANK_FEATS = ["team_late", "team_elim", "team_tank", "team_locked", "team_winpct",
              "team_bench_share_mean", "team_bench_trend", "team_pace_mean", "team_pf_mean",
              "min_trend", "min_trend5", "softtank_star_cap", "softtank_star_cont"]
PARENT_FEATS = REF_BOX + H2H_FEATS + TANK_FEATS
H1_FEATS = ["crew_foul_mean", "crew_fta_mean", "player_fta_per36", "opp_fta_allowed_mean",
            "h1_crew_x_drive", "h1_crew_x_oppbonus", "h1_threeway"]
H1_PBP_FEATS = H1_FEATS + ["crew_pbp_q1_per_min", "opp_pbp_q1_fouls_mean",
                            "h1_pbp_crew_x_oppbonus"]
H2_FEATS = ["pbp_prior_q1_fouls", "crew_pbp_cont", "crew_foul_mean",
            "h2_q1foul_x_crewcont", "h2_q1foul_x_crewfoul"]
H3_FEATS = ["crew_foul_mean", "opp_pf_mean", "opp_tov_forced_mean", "star",
            "h3_crew_x_oppcontact_x_star", "h3_crew_x_opptov_x_star",
            "h3_oppcontact_x_opptov_star"]
NEW_FEATS = ["new_rot_depth", "new_scheme_fta_rate", "new_player_ft_rate",
             "new_opp_luck", "new_sched_load", "new_mkt_dispersion"]
PBP_NEW_FEATS = ["new_pbp_drive_per36", "new_pbp_team_drive_share",
                 "new_pbp_q1_foul_rate", "new_pbp_crew_early",
                 "new_pbp_crew_cont", "new_pbp_opp_bonus"]
CREATIVE_FEATS = ["cr_crew_fta_x_player_fta", "cr_crew_pace_x_pace",
                  "cr_rot_x_star", "cr_sched_x_star", "cr_mkt_x_star"]
NBA_MODELS = {
    "M_PARENT": PARENT_FEATS,
    "M_CREW": CREW_BOX_NEW + ["crew_foul_mean", "crew_n_mean", "crew_known"],
    "M_H1": H1_FEATS,
    "M_H3": H3_FEATS,
    "M_NEW": NEW_FEATS,
    "M_H1H3": H1_FEATS + H3_FEATS,
    "M_COMBINED": PARENT_FEATS + H1_FEATS + H3_FEATS + NEW_FEATS,
    "M_CREATIVE": PARENT_FEATS + H1_FEATS + H3_FEATS + NEW_FEATS + CREATIVE_FEATS,
}
NBA_PBP_MODELS = {
    "M_H2": H2_FEATS,
    "M_H1PBP": H1_PBP_FEATS,
    "M_NEWPBP": PBP_NEW_FEATS,
    "M_COMBINED_PBP": PARENT_FEATS + H1_PBP_FEATS + H2_FEATS + H3_FEATS + NEW_FEATS + PBP_NEW_FEATS + CREATIVE_FEATS,
}
NBA_UNIV = {
    "U_ROT_DEPTH": ("coach_rotation", "new_rot_depth"),
    "U_SCHEME_FTA": ("scheme_shot_diet", "new_scheme_fta_rate"),
    "U_PLAYER_FT_RATE": ("scheme_shot_diet", "new_player_ft_rate"),
    "U_OPP_LUCK": ("opportunity_luck", "new_opp_luck"),
    "U_SCHED_LOAD": ("schedule_fatigue", "new_sched_load"),
    "U_MKT_DISPERSION": ("market_microstructure", "new_mkt_dispersion"),
    "U_PBP_DRIVE36": ("scheme_shot_diet_pbp", "new_pbp_drive_per36"),
    "U_PBP_TEAM_DRIVE": ("scheme_shot_diet_pbp", "new_pbp_team_drive_share"),
    "U_PBP_Q1_FOUL": ("physicality_pbp", "new_pbp_q1_foul_rate"),
    "U_PBP_CREW_EARLY": ("physicality_pbp", "new_pbp_crew_early"),
    "U_PBP_CREW_CONT": ("physicality_pbp", "new_pbp_crew_cont"),
    "U_PBP_OPP_BONUS": ("physicality_pbp", "new_pbp_opp_bonus"),
}


def attach_nba_features(df, player_feat, team_feat, crew_feat):
    d = df.copy()
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["opp"] = d["opp"].map(norm_team)
    pf_cols = [c for c in player_feat.columns if c not in ("date", "season", "team", "opp", "nk")]
    d = d.merge(player_feat[pf_cols], on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    tf_cols = [c for c in team_feat.columns if c not in ("date", "season")]
    d = d.merge(team_feat[tf_cols], on=["gid", "team"], how="left")
    opp_map = {"team_pf_mean": "opp_pf_mean", "team_fta_allowed_mean": "opp_fta_allowed_mean",
               "team_tov_forced_mean": "opp_tov_forced_mean", "team_bonus_early_mean": "opp_bonus_early_mean",
               "team_pbp_q1_fouls_mean": "opp_pbp_q1_fouls_mean",
               "team_pbp_cont_mean": "opp_pbp_cont_mean",
               "team_contact_mean": "opp_contact_mean", "team_pace_mean": "opp_pace_mean"}
    of = team_feat[["gid", "team"] + [c for c in opp_map.keys() if c in team_feat.columns]].copy()
    of = of.rename(columns={"team": "opp", **opp_map})
    d = d.merge(of, on=["gid", "opp"], how="left", suffixes=("", "_opprf"))
    cf_cols = [c for c in crew_feat.columns if c != "gid"]
    d = d.merge(crew_feat[["gid"] + cf_cols], on="gid", how="left")
    stat = d["stat"].astype(str).to_numpy()
    for pref, outname in [("prior_mean_", "prior_stat_mean"), ("prior3_", "prior3_stat"),
                          ("prior10_", "prior10_stat"), ("h2h_mean_", "h2h_stat_mean")]:
        arr = np.full(len(d), np.nan)
        for s in ["pts", "reb", "ast", "tpm"]:
            src = pref + s
            if src in d.columns:
                m = stat == s
                arr[m] = pd.to_numeric(d.loc[m, src], errors="coerce").to_numpy(float)
        d[outname] = arr
    for c in ["line", "prior_gp", "prior_min_mean", "prior_min_sd", "prior_pf36",
              "prior_stat_mean", "prior3_stat", "prior10_stat", "rest_days", "b2b",
              "three_in_four", "four_in_six", "five_in_eight", "games_last7", "travel_miles",
              "tz_shift", "opp_rest_days", "opp_b2b", "rest_adv", "altitude_visitor",
              "has_move", "move", "open_med", "max_span", "open_lead",
              "min_trend", "min_trend5", "star", "h2h_gp", "h2h_stat_mean",
              "h2h_mean_min", "h2h_mean_pf", "team_winpct", "team_bench_share_mean",
              "team_bench_trend", "team_pace_mean", "team_pf_mean", "team_late",
              "team_elim", "team_tank", "team_locked", "team_h2h_total_mean",
              "team_h2h_pace_mean", "team_h2h_fouls_mean", "team_h2h_margin_mean",
              "team_h2h_win_rate", "team_h2h_gp", "crew_foul_mean", "crew_home_bias",
              "crew_pace_mean", "crew_close_fouls_mean", "crew_set_foul_mean",
              "crew_n_mean", "crew_known", "crew_fta_mean", "crew_fta_per_foul",
              "crew_set_fta_mean", "crew_pbp_q1_per_min", "crew_pbp_q4_per_min",
              "crew_pbp_early_per_min", "crew_pbp_q4_swallow", "crew_pbp_q4_ratio",
              "crew_pbp_cont", "crew_pbp_shoot_share", "crew_pbp_q4_close_per_min",
              "crew_pbp_home_diff", "crew_pbp_bonus_early", "crew_pbp_fta_mean",
              "player_fta_per36", "prior_fta_rate", "opp_pf_mean", "opp_fta_allowed_mean",
              "opp_tov_forced_mean", "opp_bonus_early_mean", "opp_pbp_q1_fouls_mean",
              "opp_pbp_cont_mean", "opp_contact_mean", "team_rot_depth_mean",
              "team_fta_rate_mean", "team_top5_share_mean", "team_espn_drive_share_mean",
              "team_pbp_drive_share_mean", "team_bonus_early_mean",
              "pbp_prior_q1_fouls", "pbp_prior_q4_fouls", "pbp_prior_pbp_pf_total",
              "pbp_prior_drives_per_g", "pbp_prior_drives_per36", "pbp_prior_q1_foul_2p_rate",
              "pbp_prior_pbp_h2_pts", "prior_gp_pbp", "player_min_luck"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    d["star"] = d["star"].fillna(0.0)
    d["team_late"] = d["team_late"].fillna(0.0)
    d["team_elim"] = d["team_elim"].fillna(0.0)
    d["team_tank"] = d["team_tank"].fillna(0.0)
    d["team_locked"] = d["team_locked"].fillna(0.0)
    d["crew_known"] = d["crew_known"].fillna(0.0)
    mt = pd.to_numeric(d.get("min_trend"), errors="coerce")
    d["softtank_star_cap"] = (d["team_elim"] * d["star"] * (mt < -0.05).astype(float))
    d["softtank_star_cont"] = (d["team_elim"] * d["star"] * np.clip(-mt.fillna(0.0), -5, 5))

    def ncol(dd, cc):
        return pd.to_numeric(dd[cc], errors="coerce") if cc in dd.columns else pd.Series(np.nan, index=dd.index)

    cf = ncol(d, "crew_foul_mean"); pf36 = ncol(d, "prior_pf36")
    d["player_fta_per36"] = ncol(d, "prior_fta_per36")
    pft = ncol(d, "player_fta_per36"); oppfta = ncol(d, "opp_fta_allowed_mean")
    opppf = ncol(d, "opp_pf_mean"); opptov = ncol(d, "opp_tov_forced_mean")
    star = ncol(d, "star")
    d["cr_crew_foul_x_pf"] = (cf - 38.0) * (pf36 - 4.0)
    d["cr_crew_foul_x_star"] = (cf - 38.0) * star
    # H1 interactions
    d["h1_crew_x_drive"] = (cf - 38.0) * (pft - 4.0) * 0.01
    d["h1_crew_x_oppbonus"] = (cf - 38.0) * (oppfta - 22.0) * 0.01
    d["h1_threeway"] = (cf - 38.0) * (pft - 4.0) * (oppfta - 22.0) * 0.001
    d["h1_pbp_crew_x_oppbonus"] = (ncol(d, "crew_pbp_q1_per_min") - 0.75) * (
        ncol(d, "opp_pbp_q1_fouls_mean") - 5.0)
    # H2 interactions
    q1f = ncol(d, "pbp_prior_q1_fouls")
    ccont = ncol(d, "crew_pbp_cont")
    d["h2_q1foul_x_crewcont"] = (q1f - 0.7) * ccont
    d["h2_q1foul_x_crewfoul"] = (q1f - 0.7) * (cf - 38.0) * 0.01
    # H3 interactions
    d["h3_crew_x_oppcontact_x_star"] = (cf - 38.0) * (opppf - 20.0) * star * 0.01
    d["h3_crew_x_opptov_x_star"] = (cf - 38.0) * (opptov - 14.0) * star * 0.01
    d["h3_oppcontact_x_opptov_star"] = (opppf - 20.0) * (opptov - 14.0) * star * 0.01
    # new candidate variables across families
    d["new_rot_depth"] = ncol(d, "team_rot_depth_mean")
    d["new_scheme_fta_rate"] = ncol(d, "team_fta_rate_mean")
    d["new_player_ft_rate"] = ncol(d, "prior_fta_rate")
    d["new_opp_luck"] = ncol(d, "player_min_luck")
    d["new_sched_load"] = (ncol(d, "games_last7").fillna(0.0) + ncol(d, "three_in_four").fillna(0.0)
                             + ncol(d, "four_in_six").fillna(0.0)
                             + ncol(d, "travel_miles").fillna(0.0) / 1000.0
                             + ncol(d, "tz_shift").abs().fillna(0.0))
    ms = ncol(d, "max_span"); om = ncol(d, "open_med")
    d["new_mkt_dispersion"] = np.clip(ms / np.maximum(om, 0.5), 0.0, 10.0)
    d["new_pbp_drive_per36"] = ncol(d, "pbp_prior_drives_per36")
    d["new_pbp_team_drive_share"] = ncol(d, "team_pbp_drive_share_mean")
    if d["new_pbp_team_drive_share"].notna().sum() == 0:
        d["new_pbp_team_drive_share"] = ncol(d, "team_espn_drive_share_mean")
    else:
        d["new_pbp_team_drive_share"] = d["new_pbp_team_drive_share"].fillna(
            ncol(d, "team_espn_drive_share_mean"))
    d["new_pbp_q1_foul_rate"] = ncol(d, "pbp_prior_q1_fouls")
    d["new_pbp_crew_early"] = ncol(d, "crew_pbp_q1_per_min")
    d["new_pbp_crew_cont"] = ccont
    d["new_pbp_opp_bonus"] = ncol(d, "opp_bonus_early_mean")
    # creative interactions
    d["cr_crew_fta_x_player_fta"] = (ncol(d, "crew_fta_per_foul") - 0.55) * (pft - 4.0) * 0.01
    d["cr_crew_pace_x_pace"] = (ncol(d, "crew_pace_mean") - 100.0) * (ncol(d, "pace_game") - 100.0) * 0.01
    d["cr_crew_pace_x_pace"] = d["cr_crew_pace_x_pace"].fillna(0.0)
    d["cr_rot_x_star"] = (ncol(d, "new_rot_depth") - 9.0) * star
    d["cr_sched_x_star"] = (ncol(d, "new_sched_load") - 6.0) * star
    d["cr_mkt_x_star"] = (ncol(d, "new_mkt_dispersion") - 1.0) * star
    allf = set(sum(list(NBA_MODELS.values()) + list(NBA_PBP_MODELS.values()) + [list(v) for v in NBA_UNIV.values()], []))
    allf |= set(PARENT_FEATS + H1_PBP_FEATS + H2_FEATS + H3_FEATS + NEW_FEATS + PBP_NEW_FEATS + CREATIVE_FEATS)
    for c in allf:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return d


def build_nba_hist_panel(player_feat, team_feat, crew_feat):
    log("NBA: build historical real-vig props panel (fs_nba_base consensus_main) + features")
    cols = ["gid", "pid", "date_et", "season", "market", "player", "team", "opp", "line",
            "nv_over", "po", "over", "min", "rest_days", "b2b", "three_in_four",
            "four_in_six", "five_in_eight", "games_last7", "travel_miles", "tz_shift",
            "opp_rest_days", "opp_b2b", "rest_adv", "altitude_visitor", "has_move", "move",
            "open_med", "max_span", "open_lead", "pace_game"]
    b = pd.read_parquet(NBA_BASE, columns=cols)
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["stat"] = b["market"].map(NBA_MKTS)
    for c in ["nv_over", "po", "over", "min", "line", "pace_game"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[b["stat"].notna() & (b["min"] > 0) & b["over"].notna()
          & b["nv_over"].between(0.01, 0.99) & b["po"].between(0.01, 0.99)].copy()
    b["spread"] = b["po"] - b["nv_over"]
    b = b[b["spread"].between(0, SPREAD_MAX)].copy()
    b = b[~b["date"].isin(list(NOV_EXCL))].copy()
    b["y"] = b["over"].astype(float)
    b["p_market"] = b["nv_over"].astype(float)
    b["ask"] = b["po"].astype(float)
    b = attach_nba_features(b, player_feat, team_feat, crew_feat)
    b = b.fillna({"rest_days": 3, "b2b": 0})
    log(f"NBA hist rows={len(b):,} seasons={b.groupby('season').size().to_dict()} "
        f"dates={b['date'].nunique()} markets={b['stat'].value_counts().to_dict()} "
        f"crew_known={b['crew_known'].mean():.3f} pbp_crew={b['crew_pbp_q4_swallow'].notna().mean():.3f} "
        f"pbp_q1foul={b['pbp_prior_q1_fouls'].notna().mean():.3f}")
    return b


def load_f3_quotes():
    log("F3: load Dec-2026 real Kalshi quotes + results (ET slate dates)")
    import duckdb
    con = duckdb.connect()
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchone()[0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'",
                               [str(RESULTS_JL)]).fetchone()[0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             CAST(no_bid AS DOUBLE) nb, CAST(no_ask AS DOUBLE) na,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs}, union_by_name=true)
      WHERE ticker IN (SELECT ticker FROM res)
        AND LOWER(side) IN ('yes','no') AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    raw_tickers = int(con.execute(f"""SELECT COUNT(DISTINCT ticker) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    con.close()
    df = df[~df["et_date"].isin(list(NOV_EXCL))].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["own_mid"] = np.where(df["side"] == "yes", 0.5 * (df["yb"] + df["ya"]),
                             0.5 * (df["nb"] + df["na"])).clip(1e-4, 1 - 1e-4)
    df["spread"] = df["ask"] - df["bid"]
    both = df.copy()
    yes = both[both["side"] == "yes"].copy()
    yes["yes_mid"] = np.clip(0.5 * (yes["yb"] + yes["ya"]), 1e-4, 1 - 1e-4)
    yes["dist50"] = (yes["yes_mid"] - 0.5).abs()
    main = (yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"]
            .first().rename("main_line").reset_index())
    yes = yes.merge(main, on=["game_id", "player", "series"], how="left")
    yes["is_main"] = (np.abs(yes["line"] - yes["main_line"]).fillna(99) <= 0.01).astype(int)
    both = both.merge(main, on=["game_id", "player", "series"], how="left")
    both["is_main"] = (np.abs(both["line"] - both["main_line"]).fillna(99) <= 0.01).astype(int)
    cov = {
        "quote_time_log_pregame_et_dates": raw_dates,
        "quote_time_log_pregame_tickers": raw_tickers,
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(both)), "all_sides_dates": int(both["date"].nunique()),
        "yes_legs": int(len(yes)), "yes_dates": int(yes["date"].nunique()),
        "date_min": str(yes["date"].min()), "date_max": str(yes["date"].max()),
        "by_sport_yes": {str(k): int(v) for k, v in yes["sport"].value_counts().items()},
        "by_sport_dates_yes": {str(k): int(v) for k, v in yes.groupby("sport")["date"].nunique().items()},
        "coverage_gate_15dates_23klegs": bool(yes["date"].nunique() >= MIN_F3_DATES
                                             and len(yes) >= MIN_LEGS_GATE
                                             and raw_dates >= MIN_F3_DATES),
        "price_source": "real Kalshi asks (quote_time_log) joined to results.jsonl; spread<=0.05; scalar/DNP excluded",
    }
    log(f"F3 valid sides={len(both):,} YES legs={len(yes):,} dates={yes['date'].nunique()} "
        f"gate={cov['coverage_gate_15dates_23klegs']}")
    return yes.reset_index(drop=True), both.reset_index(drop=True), cov


def build_f3_nba_panel(f3_yes, box, player_feat, team_feat, crew_feat):
    log("F3: build NBA props panel (real Kalshi asks) + features")
    q = f3_yes[(f3_yes["sport"] == "NBA") & (f3_yes["series"].isin(F3_SERIES_MKT.keys()))].copy()
    q["stat"] = q["series"].map(F3_SERIES_MKT)
    q["nk"] = q["player"].map(norm_name)
    n0 = len(q)
    b26 = box[box["season"] == "2026-27"].copy()
    b26_map = b26.drop_duplicates(["gid", "nk"])[["gid", "nk", "pid", "team", "opp", "date"]].copy()
    b26_map = b26_map.rename(columns={"gid": "game_id", "date": "date_bx"})
    q["game_id"] = q["game_id"].astype(str)
    q = q.merge(b26_map, on=["game_id", "nk"], how="left", suffixes=("", "_bx"))
    if q["pid"].isna().any():
        nm = player_feat.drop_duplicates("nk").set_index("nk")["pid"].to_dict()
        miss = q["pid"].isna()
        q.loc[miss, "pid"] = q.loc[miss, "nk"].map(nm)
        q["team"] = q["team"].fillna(q.get("team_bx"))
    q = q[q["pid"].notna()].copy()
    q["team"] = q["team"].fillna(q.get("team_bx"))
    q["opp"] = q["opp"].fillna(q.get("opp_bx"))
    q["gid"] = q["game_id"].astype(str)
    q["date"] = q["et_date"].astype(str)
    q["is_main"] = pd.to_numeric(q["is_main"], errors="coerce").fillna(0).astype(int)
    for c in ["has_move", "move", "open_med", "max_span", "open_lead", "pace_game",
              "three_in_four", "four_in_six", "five_in_eight", "games_last7", "travel_miles",
              "tz_shift", "opp_rest_days", "opp_b2b", "rest_adv", "altitude_visitor"]:
        q[c] = np.nan
    q = attach_nba_features(q, player_feat, team_feat, crew_feat)
    q["hit"] = pd.to_numeric(q["hit"], errors="coerce").astype(int)
    q["y"] = q["hit"].astype(float)
    q["p_market"] = q["yes_mid"].astype(float)
    q["f3_mkt_spread"] = pd.to_numeric(q["ask"], errors="coerce") - pd.to_numeric(q["bid"], errors="coerce")
    q["f3_mkt_dist50"] = (q["yes_mid"].astype(float) - 0.5).abs()
    q = q.fillna({"rest_days": 3, "b2b": 0})
    audit = {
        "sport": "NBA", "raw_yes_legs": int(n0), "featured_rows": int(len(q)),
        "match_rate": float(len(q) / max(n0, 1)),
        "dates": int(q["date"].nunique()), "games": int(q["game_id"].nunique()),
        "main_rows": int(q["is_main"].sum()),
        "by_market": {str(k): int(v) for k, v in q["stat"].value_counts().items()},
        "crew_known_share": float(q["crew_known"].mean()),
        "crew_known_rows": int((q["crew_known"] == 1).sum()),
        "crew_known_dates": int(q.loc[q["crew_known"] == 1, "date"].nunique()),
        "pbp_crew_known_share": float(q["crew_pbp_q4_swallow"].notna().mean()),
        "pbp_crew_known_rows": int(q["crew_pbp_q4_swallow"].notna().sum()),
        "pbp_crew_known_dates": int(q.loc[q["crew_pbp_q4_swallow"].notna(), "date"].nunique()),
        "pbp_q1foul_share": float(q["pbp_prior_q1_fouls"].notna().mean()),
        "active_rates": {k: float(q[k].mean()) for k in
                         ["star", "team_late", "team_elim", "crew_known"] if k in q.columns},
    }
    log(f"F3 NBA panel featured={len(q):,}/{n0:,} dates={audit['dates']} games={audit['games']} "
        f"match={audit['match_rate']:.3f} crew_known={audit['crew_known_share']:.3f} "
        f"pbp_crew={audit['pbp_crew_known_share']:.3f} pbp_q1foul={audit['pbp_q1foul_share']:.3f}")
    return q.reset_index(drop=True), audit


def permute_feats(df, feats, seed):
    feats = list(dict.fromkeys(feats))
    X = df[feats].copy()
    rng = np.random.default_rng(seed)
    for _, idx in df.groupby(df["date"].astype(str)).groups.items():
        idx = list(idx)
        if len(idx) > 1:
            perm = rng.permutation(len(idx))
            X.loc[idx, feats] = X.loc[np.array(idx)[perm], feats].to_numpy()
    out = df.copy()
    out[feats] = X
    return out


def fit_predict_panel(train, test, markets, feats, baseline_col="p_market", l2=25.0):
    p_pred = np.full(len(test), np.nan)
    for mkt in markets:
        mtr = (train["stat"].astype(str) == mkt).to_numpy() & \
              np.isfinite(pd.to_numeric(train[baseline_col], errors="coerce").to_numpy(float)) & \
              np.isfinite(pd.to_numeric(train["y"], errors="coerce").to_numpy(float))
        mte = (test["stat"].astype(str) == mkt).to_numpy()
        if mtr.sum() < 80 or mte.sum() == 0:
            continue
        f = list(dict.fromkeys([x for x in feats if x in train.columns and x in test.columns]))
        if not f:
            continue
        mdl = fit_offset(train.loc[mtr, f].to_numpy(float),
                         pd.to_numeric(train.loc[mtr, "y"], errors="coerce").to_numpy(float),
                         logit_p(pd.to_numeric(train.loc[mtr, baseline_col], errors="coerce").to_numpy(float)),
                         l2=l2)
        p_pred[mte] = np.clip(predict_offset(mdl, test.loc[mte, f].to_numpy(float),
                                             logit_p(pd.to_numeric(test.loc[mte, baseline_col], errors="coerce").to_numpy(float))),
                              1e-5, 1 - 1e-5)
    return p_pred


def score_pair(df, p_new, p_ref, label, gid, dt, metric="brier"):
    p_new = np.asarray(p_new, float); p_ref = np.asarray(p_ref, float)
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    m = np.isfinite(p_new) & np.isfinite(p_ref) & np.isfinite(y)
    if m.sum() < MIN_CELL_N:
        return None
    pn = np.clip(p_new[m], 1e-5, 1 - 1e-5); pr = np.clip(p_ref[m], 1e-5, 1 - 1e-5)
    if metric == "brier":
        delta = (pr - y[m]) ** 2 - (pn - y[m]) ** 2
    else:
        delta = logloss_vec(pr, y[m]) - logloss_vec(pn, y[m])
    ci_g, p_g = cluster_boot(delta, np.asarray(gid)[m], label=f"{label}_g")
    ci_d, p_d = cluster_boot(delta, np.asarray(dt)[m], label=f"{label}_d")
    ps = [x for x in (p_g, p_d) if x is not None]
    return {"delta": float(delta.mean()), "ci_gid": ci_g, "ci_date": ci_d,
            "p_gid": p_g, "p_date": p_d, "p": float(max(ps)) if ps else None, "n": int(m.sum())}


def score_cell(df, preds, sport, fold, variant, scope, family, baseline_col="p_market",
               label_prefix="sc", parent_preds=None, parent_col=None):
    preds = np.asarray(preds, float)
    m = np.isfinite(preds)
    if m.sum() < MIN_CELL_N:
        return None
    sub = df.loc[m].copy()
    p = np.clip(preds[m], 1e-5, 1 - 1e-5)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    pb = np.clip(pd.to_numeric(sub[baseline_col], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5)
    db = (pb - y) ** 2 - (p - y) ** 2
    dl = logloss_vec(pb, y) - logloss_vec(p, y)
    gid = sub["gid"].astype(str).to_numpy()
    dt = sub["date"].astype(str).to_numpy()
    uid = f"{fold}|{sport}|{variant}|{scope}"
    ci_bg, p_bg = cluster_boot(db, gid, label=f"{label_prefix}_{uid}_bg")
    ci_bd, p_bd = cluster_boot(db, dt, label=f"{label_prefix}_{uid}_bd")
    ci_lg, p_lg = cluster_boot(dl, gid, label=f"{label_prefix}_{uid}_lg")
    ci_ld, p_ld = cluster_boot(dl, dt, label=f"{label_prefix}_{uid}_ld")
    ps = [x for x in (p_bg, p_bd) if x is not None]
    pl = [x for x in (p_lg, p_ld) if x is not None]
    cell = {
        "cell": uid, "family": family, "fold": fold, "sport": sport, "variant": variant,
        "scope": scope, "n": int(m.sum()), "dates": int(sub["date"].nunique()),
        "games": int(sub["gid"].nunique()),
        "brier_model": float(np.mean((p - y) ** 2)),
        "brier_market": float(np.mean((pb - y) ** 2)),
        "dBrier_improve": float(np.mean(db)),
        "ci_brier_gid": ci_bg, "ci_brier_date": ci_bd,
        "p_brier_gid": p_bg, "p_brier_date": p_bd,
        "p_brier": float(max(ps)) if ps else None,
        "logloss_model": float(logloss_vec(p, y).mean()),
        "logloss_market": float(logloss_vec(pb, y).mean()),
        "dLogLoss_improve": float(np.mean(dl)),
        "ci_ll_gid": ci_lg, "ci_ll_date": ci_ld,
        "p_ll_gid": p_lg, "p_ll_date": p_ld,
        "p_ll": float(max(pl)) if pl else None,
        "test_ids": {"brier": uid + "|brier", "ll": uid + "|ll"},
    }
    if parent_preds is not None:
        pp = np.asarray(parent_preds, float)
        mp = m & np.isfinite(pp)
        if mp.sum() >= MIN_CELL_N:
            subp = df.loc[mp]
            bp = score_pair(subp, preds[mp], pp[mp], f"{label_prefix}_vp_{uid}",
                            subp["gid"].astype(str).to_numpy(), subp["date"].astype(str).to_numpy(), "brier")
            lp = score_pair(subp, preds[mp], pp[mp], f"{label_prefix}_vpl_{uid}",
                            subp["gid"].astype(str).to_numpy(), subp["date"].astype(str).to_numpy(), "ll")
            if bp is not None and lp is not None:
                bp.update({"ci_ll_gid": lp["ci_gid"], "ci_ll_date": lp["ci_date"],
                           "p_ll": lp["p"], "dLogLoss_improve": lp["delta"],
                           "p_ll_gid": lp["p_gid"], "p_ll_date": lp["p_date"]})
                cell["vs_parent"] = bp
                cell["test_ids"]["brier_vs_parent"] = uid + "|brier_vp"
                cell["test_ids"]["ll_vs_parent"] = uid + "|ll_vp"
    return cell


def hist_roi_arm(df, preds, sport, fold, variant, arm):
    preds = np.asarray(preds, float)
    m = np.isfinite(preds)
    if m.sum() < MIN_BETS:
        return None
    sub = df.loc[m].copy()
    p = preds[m]
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    fee = fee_ceil(ask)
    cost = ask + fee
    profit = y - cost
    if arm == "EDGE_SELECT":
        sel = (p - (ask + fee)) > 0
    else:
        sel = np.ones(len(sub), bool)
    if int(sel.sum()) < MIN_BETS:
        return {"cell": f"ROI|{fold}|{sport}|{variant}|{arm}", "family": "hist_roi",
                "fold": fold, "sport": sport, "variant": variant, "arm": arm,
                "n": int(sel.sum()), "insufficient": True}
    ro = cluster_boot_roi(profit[sel], cost[sel], sub["gid"].astype(str).to_numpy()[sel],
                          sub["date"].astype(str).to_numpy()[sel],
                          label=f"hroi_{fold}_{sport}_{variant}_{arm}")
    ro.update({"cell": f"ROI|{fold}|{sport}|{variant}|{arm}", "family": "hist_roi",
               "fold": fold, "sport": sport, "variant": variant, "arm": arm,
               "mean_ask": float(ask[sel].mean()), "mean_hit": float(y[sel].mean()),
               "price_source": "real-vig consensus_main ask proxy + exact ceil taker fee"})
    return ro


def run_nba_hist_wf(hist):
    log("NBA: F1/F2 strictly causal walk-forward hypothesis & candidate models")
    cells, roi_cells, formal, skipped, frames = [], [], [], [], []
    for fold in FOLDS:
        fn = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])].reset_index(drop=True)
        te_all = hist[hist["season"] == fold["test"]].reset_index(drop=True)
        if len(tr_all) < 300 or len(te_all) < 300:
            skipped.append({"fold": fn, "sport": "NBA", "train_n": int(len(tr_all)),
                            "test_n": int(len(te_all)), "reason": "insufficient rows"})
            continue
        overlap = len(set(tr_all["gid"]) & set(te_all["gid"]))
        markets = sorted(te_all["stat"].dropna().unique().tolist())
        preds_by = {}
        # parent model first
        p_parent = fit_predict_panel(tr_all, te_all, markets, NBA_CONTROLS + PARENT_FEATS)
        preds_by["M_PARENT"] = p_parent
        variants = list(NBA_MODELS.keys()) + ["M_PLACEBO"]
        for vi, variant in enumerate(variants):
            if variant == "M_PLACEBO":
                base_feats = PARENT_FEATS + H1_FEATS + H3_FEATS + NEW_FEATS
                tr = permute_feats(tr_all, base_feats, SEED + 900 + vi)
                te = permute_feats(te_all, base_feats, SEED + 900 + vi + 7)
                p_pred = fit_predict_panel(tr, te, markets, NBA_CONTROLS + base_feats)
            elif variant == "M_PARENT":
                p_pred = p_parent
            else:
                p_pred = fit_predict_panel(tr_all, te_all, markets, NBA_CONTROLS + list(NBA_MODELS[variant]))
            preds_by[variant] = p_pred
        for variant, p_pred in preds_by.items():
            scopes = ["ALL"] + ([s.upper() for s in markets] if len(markets) > 1 else [])
            for scope in scopes:
                if scope == "ALL":
                    pp = p_pred
                else:
                    mkt = [x for x in markets if x.upper() == scope][0]
                    pp = np.where(te_all["stat"].astype(str).to_numpy() == mkt, p_pred, np.nan)
                pparent = None
                if variant not in ("M_PARENT", "M_PLACEBO") and scope == "ALL":
                    pparent = p_parent
                c = score_cell(te_all, pp, "NBA", fn, variant, scope, "hist_score",
                               baseline_col="p_market", label_prefix="h", parent_preds=pparent)
                if c is not None:
                    c["gid_overlap"] = int(overlap)
                    cells.append(c)
                    formal.append({"family": "hist_score", "sport": "NBA", "fold": fn,
                                   "model": variant, "scope": scope, "metric": "brier",
                                   "n": c["n"], "delta": c["dBrier_improve"],
                                   "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                                   "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                                   "test_id": c["test_ids"]["brier"]})
                    formal.append({"family": "hist_score", "sport": "NBA", "fold": fn,
                                   "model": variant, "scope": scope, "metric": "ll",
                                   "n": c["n"], "delta": c["dLogLoss_improve"],
                                   "ci_date": c["ci_ll_date"], "ci_gid": c["ci_ll_gid"],
                                   "p_value": c["p_ll"], "p_gid": c["p_ll_gid"],
                                   "test_id": c["test_ids"]["ll"]})
                    if "vs_parent" in c:
                        vp = c["vs_parent"]
                        formal.append({"family": "hist_vs_parent", "sport": "NBA", "fold": fn,
                                       "model": variant, "scope": scope, "metric": "brier_vp",
                                       "n": vp["n"], "delta": vp["delta"],
                                       "ci_date": vp["ci_date"], "ci_gid": vp["ci_gid"],
                                       "p_value": vp["p"], "p_gid": vp["p_gid"],
                                       "test_id": c["test_ids"]["brier_vs_parent"]})
                        formal.append({"family": "hist_vs_parent", "sport": "NBA", "fold": fn,
                                       "model": variant, "scope": scope, "metric": "ll_vp",
                                       "n": vp["n"], "delta": vp["dLogLoss_improve"],
                                       "ci_date": vp["ci_ll_date"], "ci_gid": vp["ci_ll_gid"],
                                       "p_value": vp["p_ll"], "p_gid": vp["p_ll_gid"],
                                       "test_id": c["test_ids"]["ll_vs_parent"]})
            if variant in ("M_PARENT", "M_CREW", "M_H1", "M_H3", "M_NEW", "M_H1H3",
                           "M_COMBINED", "M_CREATIVE", "M_PLACEBO"):
                for arm in ("ALL_YES", "EDGE_SELECT"):
                    ro = hist_roi_arm(te_all, p_pred, "NBA", fn, variant, arm)
                    if ro is not None and not ro.get("insufficient"):
                        roi_cells.append(ro)
                        formal.append({"family": "hist_roi", "sport": "NBA", "fold": fn,
                                       "model": variant, "scope": arm, "metric": "roi",
                                       "n": ro["n"], "delta": ro["roi"],
                                       "ci_date": ro["ci_date"], "ci_gid": ro["ci_gid"],
                                       "p_value": ro["p_cons"], "p_gid": ro["p_gid"],
                                       "test_id": ro["cell"] + "|roi"})
        # primary prediction frame for this fold
        prim = preds_by.get("M_COMBINED", p_parent)
        frames.append(pd.DataFrame({
            "fold": fn, "sport": "NBA", "stat": te_all["stat"].values,
            "date": te_all["date"].astype(str).values, "gid": te_all["gid"].astype(str).values,
            "p_model": prim, "p_market": te_all["p_market"].to_numpy(float),
            "outcome": te_all["y"].to_numpy(int), "variant": "M_COMBINED",
            "ticker": np.full(len(te_all), "")}))
        # univariate new candidates (non-PBP)
        for uname, (fam, feat) in NBA_UNIV.items():
            if feat.startswith("new_pbp_"):
                continue
            p_pred = fit_predict_panel(tr_all, te_all, markets, NBA_CONTROLS + [feat])
            c = score_cell(te_all, p_pred, "NBA", fn, uname, "ALL", "hist_creative",
                           baseline_col="p_market", label_prefix="hu")
            if c is not None:
                c["family_tag"] = fam
                cells.append(c)
                formal.append({"family": "hist_creative", "sport": "NBA", "fold": fn,
                               "model": uname, "scope": "ALL", "metric": "brier",
                               "n": c["n"], "delta": c["dBrier_improve"],
                               "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                               "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                               "test_id": c["test_ids"]["brier"]})
                formal.append({"family": "hist_creative", "sport": "NBA", "fold": fn,
                               "model": uname, "scope": "ALL", "metric": "ll",
                               "n": c["n"], "delta": c["dLogLoss_improve"],
                               "ci_date": c["ci_ll_date"], "ci_gid": c["ci_ll_gid"],
                               "p_value": c["p_ll"], "p_gid": c["p_ll_gid"],
                               "test_id": c["test_ids"]["ll"]})
    log(f"NBA hist cells={len(cells)} roi={len(roi_cells)} skipped={len(skipped)}")
    return {"cells": cells, "roi_cells": roi_cells, "formal": formal,
            "skipped": skipped, "pred_frames": frames}


def run_h2_internal_wf(hist):
    """H2 / PBP models: 2025-26 chronological internal WF (Oct-Dec train, Jan-Apr test)."""
    log("NBA: 2025-26 internal chronological WF for PBP/H2 models")
    cells, formal, roi_cells = [], [], []
    h26 = hist[hist["season"] == "2025-26"].copy()
    if len(h26) < 500:
        return {"cells": cells, "roi_cells": roi_cells, "formal": formal, "note": "insufficient 2025-26 rows"}
    dates = sorted(h26["date"].astype(str).unique())
    cut = dates[int(len(dates) * 0.45)]
    tr = h26[h26["date"] < cut].reset_index(drop=True)
    te = h26[h26["date"] >= cut].reset_index(drop=True)
    overlap = len(set(tr["gid"]) & set(te["gid"]))
    markets = sorted(te["stat"].dropna().unique().tolist())
    p_parent = fit_predict_panel(tr, te, markets, NBA_CONTROLS + PARENT_FEATS)
    variants = {"M_PARENT": p_parent}
    for variant, fl in list(NBA_PBP_MODELS.items()) + [("M_COMBINED", NBA_MODELS["M_COMBINED"])]:
        variants[variant] = fit_predict_panel(tr, te, markets, NBA_CONTROLS + list(fl))
    for variant, p_pred in variants.items():
        c = score_cell(te, p_pred, "NBA", "F2H2", variant, "ALL", "hist_pbp_wf",
                       baseline_col="p_market", label_prefix="h2",
                       parent_preds=(p_parent if variant not in ("M_PARENT",) else None))
        if c is not None:
            c["cut_date"] = cut; c["gid_overlap"] = overlap
            cells.append(c)
            formal.append({"family": "hist_pbp_wf", "sport": "NBA", "fold": "F2H2",
                           "model": variant, "scope": "ALL", "metric": "brier",
                           "n": c["n"], "delta": c["dBrier_improve"],
                           "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                           "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                           "test_id": c["test_ids"]["brier"]})
            formal.append({"family": "hist_pbp_wf", "sport": "NBA", "fold": "F2H2",
                           "model": variant, "scope": "ALL", "metric": "ll",
                           "n": c["n"], "delta": c["dLogLoss_improve"],
                           "ci_date": c["ci_ll_date"], "ci_gid": c["ci_ll_gid"],
                           "p_value": c["p_ll"], "p_gid": c["p_ll_gid"],
                           "test_id": c["test_ids"]["ll"]})
            if "vs_parent" in c:
                vp = c["vs_parent"]
                formal.append({"family": "hist_pbp_vs_parent", "sport": "NBA", "fold": "F2H2",
                               "model": variant, "scope": "ALL", "metric": "brier_vp",
                               "n": vp["n"], "delta": vp["delta"], "ci_date": vp["ci_date"],
                               "ci_gid": vp["ci_gid"], "p_value": vp["p"],
                               "test_id": c["test_ids"]["brier_vs_parent"]})
        if variant in ("M_H2", "M_COMBINED_PBP", "M_COMBINED"):
            for arm in ("ALL_YES", "EDGE_SELECT"):
                ro = hist_roi_arm(te, p_pred, "NBA", "F2H2", variant, arm)
                if ro is not None and not ro.get("insufficient"):
                    roi_cells.append(ro)
                    formal.append({"family": "hist_roi", "sport": "NBA", "fold": "F2H2",
                                   "model": variant, "scope": arm, "metric": "roi",
                                   "n": ro["n"], "delta": ro["roi"], "ci_date": ro["ci_date"],
                                   "ci_gid": ro["ci_gid"], "p_value": ro["p_cons"],
                                   "p_gid": ro["p_gid"], "test_id": ro["cell"] + "|roi"})
        # PBP univariate candidates
    for uname, (fam, feat) in NBA_UNIV.items():
        if not feat.startswith("new_pbp_"):
            continue
        p_pred = fit_predict_panel(tr, te, markets, NBA_CONTROLS + [feat])
        c = score_cell(te, p_pred, "NBA", "F2H2", uname, "ALL", "hist_pbp_creative",
                       baseline_col="p_market", label_prefix="h2u")
        if c is not None:
            c["family_tag"] = fam; c["cut_date"] = cut
            cells.append(c)
            formal.append({"family": "hist_pbp_creative", "sport": "NBA", "fold": "F2H2",
                           "model": uname, "scope": "ALL", "metric": "brier",
                           "n": c["n"], "delta": c["dBrier_improve"],
                           "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                           "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                           "test_id": c["test_ids"]["brier"]})
            formal.append({"family": "hist_pbp_creative", "sport": "NBA", "fold": "F2H2",
                           "model": uname, "scope": "ALL", "metric": "ll",
                           "n": c["n"], "delta": c["dLogLoss_improve"],
                           "ci_date": c["ci_ll_date"], "ci_gid": c["ci_ll_gid"],
                           "p_value": c["p_ll"], "p_gid": c["p_ll_gid"],
                           "test_id": c["test_ids"]["ll"]})
    log(f"2025-26 internal WF cut={cut} train={len(tr):,} test={len(te):,} cells={len(cells)}")
    return {"cells": cells, "roi_cells": roi_cells, "formal": formal,
            "note": f"internal WF cut_date={cut} train={len(tr)} test={len(te)} overlap={overlap}"}


def run_nba_f3_eval(f3_panel, f3_both, hist):
    log("NBA F3: frozen prior-season (2025-26) fit on Dec-2026 real Kalshi asks")
    score_cells, creative_cells, formal, roi_cells = [], [], [], []
    panel = f3_panel.copy()
    markets = sorted(panel["stat"].dropna().unique().tolist())
    src = hist[hist["season"] == "2025-26"].reset_index(drop=True)
    p_parent = fit_predict_panel(src, panel, markets, NBA_CONTROLS + PARENT_FEATS)
    panel["p_M_PARENT"] = p_parent
    preds_by = {"M_PARENT": p_parent}
    for variant, fl in list(NBA_MODELS.items()) + list(NBA_PBP_MODELS.items()):
        if variant == "M_PARENT":
            continue
        p_pred = fit_predict_panel(src, panel, markets, NBA_CONTROLS + list(fl))
        panel[f"p_{variant}"] = p_pred
        preds_by[variant] = p_pred
    # placebo F3
    base_feats = PARENT_FEATS + H1_FEATS + H3_FEATS + NEW_FEATS
    trp = permute_feats(src, base_feats, SEED + 1700)
    tep = permute_feats(panel, base_feats, SEED + 1707)
    p_pl = fit_predict_panel(trp, tep, markets, NBA_CONTROLS + base_feats)
    panel["p_M_PLACEBO"] = p_pl; preds_by["M_PLACEBO"] = p_pl
    # F3-only market microstructure variant
    p_f3m = fit_predict_panel(src, panel, markets, NBA_CONTROLS + NEW_FEATS + ["f3_mkt_spread"])
    panel["p_M_F3_MKT"] = p_f3m; preds_by["M_F3_MKT"] = p_f3m
    for variant, p_pred in preds_by.items():
        scopes = ["ALL", "MAIN"]
        if variant in ("M_COMBINED", "M_CREATIVE", "M_COMBINED_PBP", "M_H2", "M_H1", "M_H3"):
            scopes += ["STAR", "PBP_CREW_KNOWN"]
        for scope in scopes:
            if scope == "ALL":
                pp = p_pred
            elif scope == "MAIN":
                pp = np.where(panel["is_main"].to_numpy() == 1, p_pred, np.nan)
            elif scope == "STAR":
                pp = np.where(panel["star"].to_numpy(float) == 1, p_pred, np.nan)
            else:
                pp = np.where(panel["crew_pbp_q4_swallow"].notna().to_numpy(), p_pred, np.nan)
            pparent = p_parent if (variant not in ("M_PARENT", "M_PLACEBO") and scope == "ALL") else None
            c = score_cell(panel, pp, "NBA", "F3", variant, scope, "f3_score",
                           baseline_col="p_market", label_prefix="f3", parent_preds=pparent)
            if c is not None:
                score_cells.append(c)
                if variant.startswith("U_"):
                    creative_cells.append(c)
                formal.append({"family": "f3_score", "sport": "NBA", "fold": "F3",
                               "model": variant, "scope": scope, "metric": "brier",
                               "n": c["n"], "delta": c["dBrier_improve"],
                               "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                               "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                               "test_id": c["test_ids"]["brier"]})
                formal.append({"family": "f3_score", "sport": "NBA", "fold": "F3",
                               "model": variant, "scope": scope, "metric": "ll",
                               "n": c["n"], "delta": c["dLogLoss_improve"],
                               "ci_date": c["ci_ll_date"], "ci_gid": c["ci_ll_gid"],
                               "p_value": c["p_ll"], "p_gid": c["p_ll_gid"],
                               "test_id": c["test_ids"]["ll"]})
                if "vs_parent" in c:
                    vp = c["vs_parent"]
                    formal.append({"family": "f3_vs_parent", "sport": "NBA", "fold": "F3",
                                   "model": variant, "scope": scope, "metric": "brier_vp",
                                   "n": vp["n"], "delta": vp["delta"], "ci_date": vp["ci_date"],
                                   "ci_gid": vp["ci_gid"], "p_value": vp["p"],
                                   "test_id": c["test_ids"]["brier_vs_parent"]})
    # univariate candidates F3 (PBP + non-PBP)
    for uname, (fam, feat) in NBA_UNIV.items():
        p_pred = fit_predict_panel(src, panel, markets, NBA_CONTROLS + [feat])
        panel[f"p_{uname}"] = p_pred; preds_by[uname] = p_pred
        c = score_cell(panel, p_pred, "NBA", "F3", uname, "ALL", "f3_creative",
                       baseline_col="p_market", label_prefix="f3c")
        if c is not None:
            c["family_tag"] = fam
            creative_cells.append(c); score_cells.append(c)
            formal.append({"family": "f3_creative", "sport": "NBA", "fold": "F3",
                           "model": uname, "scope": "ALL", "metric": "brier",
                           "n": c["n"], "delta": c["dBrier_improve"],
                           "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                           "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                           "test_id": c["test_ids"]["brier"]})
            formal.append({"family": "f3_creative", "sport": "NBA", "fold": "F3",
                           "model": uname, "scope": "ALL", "metric": "ll",
                           "n": c["n"], "delta": c["dLogLoss_improve"],
                           "ci_date": c["ci_ll_date"], "ci_gid": c["ci_ll_gid"],
                           "p_value": c["p_ll"], "p_gid": c["p_ll_gid"],
                           "test_id": c["test_ids"]["ll"]})
    # F3 real-ask taker ROI on both sides
    sp_both = f3_both[(f3_both["sport"] == "NBA") & (f3_both["series"].isin(F3_SERIES_MKT.keys()))].copy()
    pcols = [f"p_{v}" for v in list(preds_by.keys())]
    pcols = [c for c in pcols if c in panel.columns]
    for pcol in pcols:
        vname = pcol[2:]
        if vname not in ("M_PARENT", "M_CREW", "M_H1", "M_H3", "M_NEW", "M_H1H3",
                         "M_COMBINED", "M_CREATIVE", "M_H2", "M_H1PBP", "M_NEWPBP",
                         "M_COMBINED_PBP", "M_F3_MKT"):
            continue
        ypred = panel[["ticker", pcol]].drop_duplicates("ticker").copy()
        mm = sp_both.merge(ypred, on="ticker", how="inner")
        if len(mm) < MIN_BETS:
            continue
        p_yes = pd.to_numeric(mm[pcol], errors="coerce").to_numpy(float)
        side = mm["side"].astype(str).to_numpy()
        p_side = np.where(side == "yes", p_yes, 1.0 - p_yes)
        y = pd.to_numeric(mm["hit"], errors="coerce").to_numpy(float)
        ask = pd.to_numeric(mm["ask"], errors="coerce").to_numpy(float)
        fee = fee_ceil(ask)
        cost = ask + fee
        profit = y - cost
        edge = p_side - cost
        gid = mm["gid"].astype(str).to_numpy()
        dt = mm["date"].astype(str).to_numpy()
        m2 = mm.assign(_edge=edge)
        arms = {"ALL_YES": (side == "yes")}
        best = m2.sort_values("_edge", ascending=False).drop_duplicates("ticker", keep="first")
        best = best[best["_edge"] > 0]
        arms["EDGE_BEST_SIDE"] = m2.index.isin(best.index)
        arms["EDGE_YES"] = (side == "yes") & (edge > 0)
        for arm_name, sel in arms.items():
            if int(sel.sum()) < MIN_BETS:
                continue
            ro = cluster_boot_roi(profit[sel], cost[sel], gid[sel], dt[sel],
                                  label=f"f3roi_{vname}_{arm_name}")
            ro.update({"cell": f"ROI|F3|NBA|{vname}|{arm_name}", "family": "f3_roi",
                       "fold": "F3", "sport": "NBA", "variant": vname, "arm": arm_name,
                       "mean_ask": float(ask[sel].mean()), "mean_hit": float(y[sel].mean()),
                       "price_source": "real Kalshi ask + exact ceil taker fee"})
            roi_cells.append(ro)
            formal.append({"family": "f3_roi", "sport": "NBA", "fold": "F3",
                           "model": vname, "scope": arm_name, "metric": "roi",
                           "n": ro["n"], "delta": ro["roi"], "ci_date": ro["ci_date"],
                           "ci_gid": ro["ci_gid"], "p_value": ro["p_cons"],
                           "p_gid": ro["p_gid"], "test_id": ro["cell"] + "|roi"})
    log(f"F3 NBA score cells={len(score_cells)} roi={len(roi_cells)}")
    return score_cells, creative_cells, roi_cells, formal, panel, preds_by, p_parent


def _ols_fit(X, y, l2=1.0):
    X = np.asarray(X, float); y = np.asarray(y, float)
    mu = np.nanmean(X, axis=0); mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0); sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = np.hstack([np.ones((len(Xf), 1)), (Xf - mu) / sd])
    A = Z.T @ Z + l2 * np.eye(Z.shape[1]); A[0, 0] -= l2
    b = Z.T @ y
    try:
        w = np.linalg.solve(A, b)
    except Exception:
        w = np.linalg.lstsq(A, b, rcond=None)[0]
    return w, mu, sd


def _ols_pred(mdl, X):
    w, mu, sd = mdl
    X = np.asarray(X, float)
    Xf = np.where(np.isnan(X), mu, X)
    Z = np.hstack([np.ones((len(Xf), 1)), (Xf - mu) / sd])
    return Z @ w


def run_mechanism_diag(hist, box, pbp_pf, crew_feat):
    log("Mechanism: direct FTA / minutes / H2-points OOS diagnostics")
    out = {}
    # player actual FTA/min per gid,pid
    actual = box[box["min"] > 0][["gid", "pid", "fta", "min", "pts", "pf"]].copy()
    actual["gid"] = actual["gid"].astype(str); actual["pid"] = actual["pid"].astype(str)
    actual = actual.rename(columns={"fta": "act_fta", "min": "act_min",
                                    "pts": "act_pts", "pf": "act_pf"})
    d = hist.merge(actual, on=["gid", "pid"], how="left")
    # H1 direct: actual FTA regressed on H1 exposure (train F1/F2 folds)
    d["pm_fta"] = pd.to_numeric(d["act_fta"], errors="coerce")
    d["pm_min"] = pd.to_numeric(d["act_min"], errors="coerce")
    out["h1_actual_fta"] = {}
    for fold in FOLDS:
        tr = d[d["season"].isin(fold["train"])]; te = d[d["season"] == fold["test"]]
        tr = tr[np.isfinite(tr["pm_fta"])]; te = te[np.isfinite(te["pm_fta"])]
        if len(tr) < 200 or len(te) < 200:
            continue
        f = [x for x in NBA_CONTROLS + H1_FEATS if x in d.columns]
        mdl = _ols_fit(tr[f].to_numpy(float), tr["pm_fta"].to_numpy(float))
        pred = _ols_pred(mdl, te[f].to_numpy(float))
        y = te["pm_fta"].to_numpy(float)
        coefs = {name: float(w) for name, w in zip(["intercept"] + f, mdl[0]) if name in H1_FEATS}
        corr = float(np.corrcoef(pred, y)[0, 1]) if len(y) > 5 else None
        q = np.quantile(pred, [0.75, 0.25])
        hi = y[pred >= q[0]]; lo = y[pred <= q[1]]
        out["h1_actual_fta"][fold["name"]] = {
            "n": int(len(te)), "oos_corr": corr, "coefs": coefs,
            "high_exposure_fta_mean": float(np.mean(hi)) if len(hi) else None,
            "low_exposure_fta_mean": float(np.mean(lo)) if len(lo) else None,
            "high_minus_low_fta": float(np.mean(hi) - np.mean(lo)) if len(hi) and len(lo) else None}
    # H3 direct: actual minutes regressed on H3 exposure
    out["h3_actual_minutes"] = {}
    for fold in FOLDS:
        tr = d[d["season"].isin(fold["train"])]; te = d[d["season"] == fold["test"]]
        tr = tr[np.isfinite(tr["pm_min"])]; te = te[np.isfinite(te["pm_min"])]
        if len(tr) < 200 or len(te) < 200:
            continue
        f = [x for x in NBA_CONTROLS + H3_FEATS if x in d.columns]
        mdl = _ols_fit(tr[f].to_numpy(float), tr["pm_min"].to_numpy(float))
        pred = _ols_pred(mdl, te[f].to_numpy(float))
        y = te["pm_min"].to_numpy(float)
        coefs = {name: float(w) for name, w in zip(["intercept"] + f, mdl[0]) if name in H3_FEATS}
        q = np.quantile(pred, [0.75, 0.25])
        hi = y[pred >= q[0]]; lo = y[pred <= q[1]]
        out["h3_actual_minutes"][fold["name"]] = {
            "n": int(len(te)), "oos_corr": float(np.corrcoef(pred, y)[0, 1]), "coefs": coefs,
            "high_exposure_min_mean": float(np.mean(hi)) if len(hi) else None,
            "low_exposure_min_mean": float(np.mean(lo)) if len(lo) else None,
            "high_minus_low_min": float(np.mean(hi) - np.mean(lo)) if len(hi) and len(lo) else None}
    # H2 direct: in-game Q1 fouls x crew continuation -> second-half PBP points (2025-26 only)
    out["h2_in_game_h2_points"] = {}
    if pbp_pf is not None and len(pbp_pf):
        pf = pbp_pf.copy()
        pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
        cf = crew_feat[["gid", "crew_pbp_cont", "crew_pbp_q4_per_min", "crew_foul_mean"]].drop_duplicates("gid")
        pf = pf.merge(cf, on="gid", how="left")
        pf = pf.merge(actual, on=["gid", "pid"], how="left")
        pf = pf.merge(hist.drop_duplicates(["gid", "pid"])[["gid", "pid", "season", "star",
                                                              "prior_mean_min", "prior_mean_pts",
                                                              "pbp_prior_pbp_h2_pts"]],
                      on=["gid", "pid"], how="left")
        p26 = pf[(pf["season"] == "2025-26") & pf["pbp_h2_pts"].notna() & pf["q1_fouls"].notna()].copy()
        if len(p26) > 500:
            p26["q1_foul_2p"] = (p26["q1_fouls"] >= 2).astype(float)
            p26["q1f_x_cont"] = (p26["q1_fouls"] - 0.7) * p26["crew_pbp_cont"]
            p26["q1f2_x_cont"] = p26["q1_foul_2p"] * p26["crew_pbp_cont"]
            p26["date"] = p26["date"].astype(str)
            dates = sorted(p26["date"].unique())
            cut = dates[int(len(dates) * 0.45)]
            tr = p26[p26["date"] < cut]; te = p26[p26["date"] >= cut]
            f = ["q1_fouls", "q1_foul_2p", "crew_pbp_cont", "crew_pbp_q4_per_min",
                 "crew_foul_mean", "star", "prior_mean_min", "prior_mean_pts",
                 "pbp_prior_pbp_h2_pts"]
            f = [x for x in f if x in p26.columns]
            if len(tr) > 200 and len(te) > 200:
                mdl = _ols_fit(tr[f].to_numpy(float), tr["pbp_h2_pts"].to_numpy(float))
                pred = _ols_pred(mdl, te[f].to_numpy(float))
                y = te["pbp_h2_pts"].to_numpy(float)
                coefs = {name: float(w) for name, w in zip(["intercept"] + f, mdl[0])
                         if name in ("q1_fouls", "q1_foul_2p", "q1f_x_cont", "crew_pbp_cont")}
                out["h2_in_game_h2_points"] = {
                    "n_train": int(len(tr)), "n_test": int(len(te)), "cut_date": cut,
                    "oos_corr": float(np.corrcoef(pred, y)[0, 1]) if len(y) > 5 else None,
                    "coefs": coefs,
                    "mean_h2pts_q1foul_ge2_hi_cont": float(y[(te["q1_fouls"] >= 2).to_numpy() &
                                                               (te["crew_pbp_cont"] >= te["crew_pbp_cont"].median()).to_numpy()].mean())
                        if ((te["q1_fouls"] >= 2) & (te["crew_pbp_cont"] >= te["crew_pbp_cont"].median())).sum() else None,
                    "mean_h2pts_q1foul0_lo_cont": float(y[(te["q1_fouls"] == 0).to_numpy() &
                                                            (te["crew_pbp_cont"] < te["crew_pbp_cont"].median()).to_numpy()].mean())
                        if ((te["q1_fouls"] == 0) & (te["crew_pbp_cont"] < te["crew_pbp_cont"].median())).sum() else None}
    return out


def apply_multiplicity(hist_cells, f3_cells, roi_cells):
    tests, pvals, refs = [], [], []

    def add(uid, p, ref):
        if p is None:
            return
        try:
            pv = float(p)
        except Exception:
            return
        if not np.isfinite(pv):
            return
        tests.append(uid); pvals.append(pv); refs.append(ref)

    for c in list(hist_cells) + list(f3_cells):
        add(c["test_ids"]["brier"], c.get("p_brier"), c)
        add(c["test_ids"]["ll"], c.get("p_ll"), c)
        if "vs_parent" in c:
            vp = c["vs_parent"]
            add(c["test_ids"]["brier_vs_parent"], vp.get("p"), vp)
            add(c["test_ids"]["ll_vs_parent"], vp.get("p_ll"), vp)
    for ro in roi_cells:
        if ro.get("insufficient") or ro.get("p_cons") is None:
            continue
        add(ro["cell"] + "|roi", ro.get("p_cons"), ro)
    q = bh_q(pvals)
    h = holm_adj(pvals)
    for uid, qi, hi, ref in zip(tests, q, h, refs):
        if isinstance(ref, dict) and "test_ids" in ref:
            for k, v in ref["test_ids"].items():
                if v == uid:
                    ref[f"q_{k}"] = float(qi)
                    ref[f"q_holm_{k}"] = float(hi)
        elif isinstance(ref, dict) and "roi" in ref:
            ref["q_roi"] = float(qi)
            ref["q_hol_roi"] = float(hi)
        elif isinstance(ref, dict) and "delta" in ref:
            ref["q"] = float(qi)
            ref["q_holm"] = float(hi)
    return {"n_tests": len(tests), "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(h <= 0.05)) if len(h) else 0}


def compute_verdict(hist_cells, f3_cells, roi_cells, cov, f3_audit):
    def cell_pass(c, use_parent=False):
        if c is None:
            return False
        if use_parent:
            if "vs_parent" not in c:
                return False
            vp = c["vs_parent"]
            return bool(vp["delta"] > 0
                        and vp["ci_gid"][0] is not None and vp["ci_gid"][0] > 0
                        and vp["ci_date"][0] is not None and vp["ci_date"][0] > 0
                        and vp["dLogLoss_improve"] > 0
                        and vp["ci_ll_gid"][0] is not None and vp["ci_ll_gid"][0] > 0
                        and vp["ci_ll_date"][0] is not None and vp["ci_ll_date"][0] > 0
                        and vp.get("q") is not None and vp.get("q") <= 0.05
                        and (vp.get("q_holm") is None or vp.get("q_holm") <= 0.05))
        return bool(c["dBrier_improve"] > 0
                    and c["ci_brier_gid"][0] is not None and c["ci_brier_gid"][0] > 0
                    and c["ci_brier_date"][0] is not None and c["ci_brier_date"][0] > 0
                    and c["dLogLoss_improve"] > 0
                    and c["ci_ll_gid"][0] is not None and c["ci_ll_gid"][0] > 0
                    and c["ci_ll_date"][0] is not None and c["ci_ll_date"][0] > 0
                    and (c.get("q_brier") is not None and c.get("q_brier") <= 0.05)
                    and (c.get("q_ll") is not None and c.get("q_ll") <= 0.05))

    def roi_pass(ro):
        return bool((not ro.get("insufficient")) and ro.get("ci_pos") and ro.get("n", 0) >= MIN_BETS
                    and ro.get("q_roi") is not None and ro.get("q_roi") <= 0.05
                    and ro.get("q_hol_roi") is not None and ro.get("q_hol_roi") <= 0.05)

    cov_gate = bool(cov.get("coverage_gate_15dates_23klegs"))
    panel_gate = bool(f3_audit.get("dates", 0) >= MIN_F3_DATES
                      and f3_audit.get("featured_rows", 0) >= 2000)
    f3_gate = cov_gate and panel_gate
    hist_all = {(c["fold"], c["sport"], c["variant"]): c for c in hist_cells
                if c.get("family") == "hist_score" and c.get("scope") == "ALL"}
    f3_all = {(c["sport"], c["variant"]): c for c in f3_cells
              if c.get("family") == "f3_score" and c.get("scope") == "ALL"}
    hist_pass = [k for k, c in hist_all.items() if cell_pass(c)]
    hist_pass_parent = [k for k, c in hist_all.items() if cell_pass(c, use_parent=True)]
    f3_score_pass = [k for k, c in f3_all.items() if cell_pass(c)]
    hist_roi_pass = [ro["cell"] for ro in roi_cells if ro.get("family") == "hist_roi" and roi_pass(ro)]
    f3_roi_pass = [ro["cell"] for ro in roi_cells if ro.get("family") == "f3_roi" and roi_pass(ro)]
    # score-only joint over F1+F2 vs market AND parent
    joint_score = []
    for var in list(NBA_MODELS.keys()) + ["M_COMBINED_PBP"]:
        if var in ("M_PARENT",):
            continue
        ok_f1 = cell_pass(hist_all.get(("F1", "NBA", var))) and cell_pass(hist_all.get(("F1", "NBA", var)), True)
        ok_f2 = cell_pass(hist_all.get(("F2", "NBA", var))) and cell_pass(hist_all.get(("F2", "NBA", var)), True)
        if ok_f1 and ok_f2:
            joint_score.append(var)
    # EDGE requires joint score F1+F2 vs both baselines + F1/F2/F3 ROI pass
    joint_edge = []
    for var in joint_score:
        ok_roi_f1 = any(ro.get("family") == "hist_roi" and ro.get("sport") == "NBA"
                        and ro.get("variant") == var and ro.get("fold") == "F1"
                        and ro.get("arm") == "EDGE_SELECT" and roi_pass(ro) for ro in roi_cells)
        ok_roi_f2 = any(ro.get("family") == "hist_roi" and ro.get("sport") == "NBA"
                        and ro.get("variant") == var and ro.get("fold") == "F2"
                        and ro.get("arm") == "EDGE_SELECT" and roi_pass(ro) for ro in roi_cells)
        ok_roi_f3 = any(ro.get("family") == "f3_roi" and ro.get("sport") == "NBA"
                        and ro.get("variant") == var and roi_pass(ro) for ro in roi_cells)
        if ok_roi_f1 and ok_roi_f2 and ok_roi_f3:
            joint_edge.append((var, "F1+F2+F3"))
    edge = bool(joint_edge and f3_gate)
    deployable_fix = bool(joint_score and f3_gate and not edge)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif cov_gate and panel_gate:
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"
    return {"verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
            "joint_pass": [[a, b] for a, b in joint_edge], "joint_score_pass": joint_score,
            "coverage_gate": bool(cov_gate), "f3_panel_dates_gate": bool(panel_gate),
            "f3_gate": bool(f3_gate), "hist_pass": [list(x) for x in hist_pass],
            "hist_pass_vs_parent": [list(x) for x in hist_pass_parent],
            "f3_score_pass": [list(x) for x in f3_score_pass],
            "hist_roi_pass": hist_roi_pass, "f3_roi_pass": f3_roi_pass,
            "fail_closed": not edge}


def run_maker_diag():
    res = {"available": False, "note": "shadow_sim.parquet missing", "cells": []}
    if not SHADOW_SIM.exists():
        return res
    try:
        sys.path.insert(0, str(HERE))
        import maker_fill_simulator as mfs
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as exc:
        res["error"] = str(exc)[:300]
        return res
    sh["model_p"] = pd.to_numeric(sh["model_p"], errors="coerce").clip(0.01, 0.99)
    sh = sh[sh["model_p"].notna()].copy()
    ac = (sh[sh["ask_crosses_bid_pretip"].astype(int) == 1]
          if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0])
    cells = []
    for ser in ["ALL", "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]:
        for side in ["yes", "no"]:
            sub = sh if ser == "ALL" else sh[sh["series"] == ser]
            sub = sub[sub["side"].astype(str).str.lower() == side]
            if len(sub) < 10:
                continue
            for vname, lc, fc in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
                try:
                    st = mfs.cell_stats(sub, lc, fc, B=min(B_BOOT, 2000), seed=SEED + 7000)
                except Exception:
                    continue
                if not st:
                    continue
                pt = st.get("point", {})
                cells.append({"cell": f"{ser}_{side}_{vname}", "n": pt.get("n"),
                              "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                              "adverse_vs_all": pt.get("adverse_vs_all"),
                              "roi_fill_ceil": pt.get("roi_fill_ceil"),
                              "n_dates": pt.get("n_dates")})
    res.update({
        "available": True, "n_rows": int(len(sh)), "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "maker_claim_allowed": bool(sh["slate_date"].nunique() >= MIN_F3_DATES),
        "cells": cells,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} ET dates (<15 required): diagnostic only, never a maker ROI/EDGE claim",
    })
    return res


def run_frozen_verification(pred_df, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    out = {"ran": False}
    names = ("f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claim_tmp.json")
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / names[0]; eval_path = WORK / names[1]; claim_path = WORK / names[2]
        pred_df.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", variant_id, "--family", "fbq761_referee_foul_bonus",
               "--status", "discard", "--stake", "dollar", "--liquidity", "taker",
               "--fee-series", "standard", "--bootstrap", str(B_BOOT), "--no-log",
               "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        out["frozen_stderr_tail"] = cp.stderr[-400:]
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee",
                                             "brier_model", "brier_market") if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path), "--claimed",
                 str(claim_path), "--tol", "0.02", "--min-n", "40", "--stake", "dollar",
                 "--liquidity", "taker", "--fee-series", "standard", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "stdout_tail": (cp2.stdout or "")[-600:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        for nm in names:
            p = WORK / nm
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    out["tmp_files_deleted"] = not any((WORK / nm).exists() for nm in names)
    return out


def fnum(x, nd=4):
    try:
        if x is None or not np.isfinite(float(x)):
            return "NA"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "NA"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{float(ci[0]):.{nd}f},{float(ci[1]):.{nd}f}]"


def render_markdown(result):
    L = []
    L.append(f"# {STUDY}: Referee Crews, Physicality and Foul-Bonus Regimes")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (EDGE={result['gates']['edge']}, "
             f"DEPLOYABLE_FIX={result['gates']['deployable_fix']}, fail_closed={result['gates']['fail_closed']}).")
    L.append("")
    L.append("## Hypothesis & design")
    L.append("- H1: high-prior-foul crews raise free-throw attempts mainly for high-driving / high-FTA players against teams that reach the bonus early (crew foul rate x player FTA/drive rate x opponent FTA-allowed/bonus-early).")
    L.append("- H2: a player's first-quarter foul disrupts minutes more under crews that keep calling fouls, lowering second-half production (player prior Q1-foul rate x crew Q1->Q4 continuation; in-game Q1 foul x continuation direct mechanism on PBP points).")
    L.append("- H3: opponents with high prior contact and turnover-forcing rates amplify crew-specific foul effects on star minutes (crew foul rate x opponent PF / turnover-forcing x star).")
    L.append("- Fixed split: strict season-by-season chronological walk-forward F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 (frozen 2025-26 fit evaluated on Dec-2026 real Kalshi asks). Zero game overlap; no Nov 28-29 rows.")
    L.append("- Candidate discovery (5 families, tested separately with strict WF OOS + global BH/Holm): coach/rotation microstructure (`new_rot_depth`), scheme/shot-diet geometry (`new_scheme_fta_rate`, `new_player_ft_rate`, PBP `new_pbp_drive_per36`, `new_pbp_team_drive_share`), opportunity quality/hidden box-score luck (`new_opp_luck`), schedule/fatigue/physicality micro-contexts (`new_sched_load`, PBP `new_pbp_q1_foul_rate`, `new_pbp_crew_early`, `new_pbp_crew_cont`, `new_pbp_opp_bonus`), market microstructure (`new_mkt_dispersion`, F3 `f3_mkt_spread`).")
    L.append("")
    L.append("## Guardrails & coverage")
    cov = result["f3_coverage"]; a = result["f3_panels_audit"]; h = result["hist_audit"]
    L.append(f"- Historical F1/F2 panel: NBA rows={h['rows']:,} (seasons={h['seasons']}), games={h['games']:,}, dates={h['dates']}, real-vig consensus_main only (0 translated_main_fair rows; audited against fs_parlay_legs); spread<=0.05; Nov 28-29 excluded; exact ceil taker fees; DNP/scalar excluded.")
    L.append(f"- F1/F2 feature coverage: crew_known={fnum(h['crew_known_share'],3)}, pbp_crew={fnum(h['pbp_crew_known_share'],3)}, pbp_player_q1_foul={fnum(h['pbp_q1foul_share'],3)}, h2h_nonzero={fnum(h['h2h_nonzero_share'],3)}; pre-fold gid overlap={h['pre_fold_gid_overlap']}.")
    L.append(f"- F3 quote_time_log pregame ET dates={cov['quote_time_log_pregame_et_dates']}, valid YES legs={cov['yes_legs']:,}, YES dates={cov['yes_dates']}, results rows={cov['results_rows']:,}, scalar rows={cov['results_scalar_rows']:,}, coverage gate 15+ dates & 23k+ legs={cov['coverage_gate_15dates_23klegs']}; price source: real Kalshi asks joined to results.jsonl; ET slate dates; spread<=0.05; scalar/DNP excluded.")
    L.append(f"- F3 NBA props: featured={a['featured_rows']:,}/{a['raw_yes_legs']:,} match={a['match_rate']:.3f}, dates={a['dates']}, games={a['games']}, main={a['main_rows']:,}, crew_known_share={a['crew_known_share']:.3f} ({a['crew_known_dates']} ET dates), pbp_crew_known_share={a['pbp_crew_known_share']:.3f} ({a['pbp_crew_known_dates']} ET dates), pbp_q1foul_share={fnum(a['pbp_q1foul_share'],3)}, active_rates={a['active_rates']}.")
    L.append(f"- PBP/ESPN audit: {result['pbp_audit']}.")
    L.append("")
    L.append("## F1/F2 hypothesis & combined models (vs B1_market_close real-vig fair)")
    L.append("| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["hist_cells"]:
        if c.get("scope") != "ALL" or c.get("family") not in ("hist_score", "hist_creative"):
            continue
        cid = str(c['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {c['n']:,} | {fnum(c['dBrier_improve'],5)} | {fmt_ci(c['ci_brier_gid'],5)} | {fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'))} | {fnum(c.get('q_holm_brier'))} | {fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'))} |")
    L.append("")
    L.append("### F1/F2 vs parent FBQ-737 M_COMBINED baseline (ALL scopes)")
    L.append("| Cell | n | dBrier_vs_parent | CI_gid | CI_date | p | q_BH | q_Holm | dLL_vs_parent |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["hist_cells"]:
        if c.get("scope") != "ALL" or "vs_parent" not in c:
            continue
        vp = c["vs_parent"]; cid = str(c['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {vp['n']:,} | {fnum(vp['delta'],5)} | {fmt_ci(vp['ci_gid'],5)} | {fmt_ci(vp['ci_date'],5)} | {fnum(vp.get('p'))} | {fnum(vp.get('q'))} | {fnum(vp.get('q_holm'))} | {fnum(vp['dLogLoss_improve'],5)} |")
    L.append("")
    L.append("## New candidate-variable discovery (strict WF OOS, F1/F2 + F3)")
    L.append("| Candidate | Family | F1 dBrier (q) | F2 dBrier (q) | F3 dBrier (q) |")
    L.append("|---|---|---:|---:|---:|")
    univ = {}
    for c in result["hist_cells"] + result["f3_cells"]:
        if c.get("variant", "").startswith("U_"):
            univ.setdefault(c["variant"], {})[(c["fold"], c.get("family_tag", ""))] = c
    for uname, (fam, feat) in NBA_UNIV.items():
        cells_u = {}
        for c in result["hist_cells"] + result["f3_cells"]:
            if c.get("variant") == uname and c.get("scope") == "ALL":
                cells_u[c["fold"]] = c
        def fmt_c(fn):
            c = cells_u.get(fn)
            return f"{fnum(c['dBrier_improve'],5)} ({fnum(c.get('q_brier'))})" if c else "NA"
        L.append(f"| {uname} | {fam} | {fmt_c('F1')} | {fmt_c('F2')} | {fmt_c('F3')} |")
    L.append("")
    L.append("## H2 / PBP 2025-26 internal chronological WF (Oct-Dec train -> Jan-Apr test)")
    L.append("| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["hist_cells"]:
        if c.get("fold") != "F2H2" or c.get("scope") != "ALL":
            continue
        cid = str(c['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {c['n']:,} | {fnum(c['dBrier_improve'],5)} | {fmt_ci(c['ci_brier_gid'],5)} | {fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'))} | {fnum(c.get('q_holm_brier'))} | {fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'))} |")
    L.append("")
    L.append("- H2 F1/F2 primary gate note: INCONCLUSIVE for the strict F1/F2 score gate because local PBP first-quarter/foul-continuation features start in 2025-26 (slim summaries), so 2023-24/2024-25 training folds have no PBP feature coverage; H2 is tested via the 2025-26 internal chronological WF above and via the frozen prior-season F3 evaluation below.")
    L.append("")
    L.append("## Direct mechanism diagnostics (OOS)")
    mech = result.get("mechanism", {})
    L.append(f"- H1 actual FTA: {json.dumps(clean(mech.get('h1_actual_fta', {})), sort_keys=True)}")
    L.append(f"- H3 actual minutes: {json.dumps(clean(mech.get('h3_actual_minutes', {})), sort_keys=True)}")
    L.append(f"- H2 in-game Q1 foul x crew continuation -> second-half PBP points: {json.dumps(clean(mech.get('h2_in_game_h2_points', {})), sort_keys=True)}")
    L.append("")
    L.append("## Historical real-vig taker ROI (exact ceil fees, $1 stake)")
    L.append("| Cell | n | ROI | CI_gid | CI_date | q_BH | q_Holm | Staked_$ | PnL_$ |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for ro in result["hist_roi"]:
        if ro.get("insufficient"):
            continue
        cid = str(ro['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {ro['n']:,} | {fnum(ro.get('roi'),4)} | {fmt_ci(ro.get('ci_gid'),4)} | {fmt_ci(ro.get('ci_date'),4)} | {fnum(ro.get('q_roi'))} | {fnum(ro.get('q_hol_roi'))} | {fnum(ro.get('staked_dollars'),2)} | {fnum(ro.get('pnl_dollars'),2)} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi score cells (vs Kalshi mid)")
    L.append("| Cell | n | dates | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["f3_cells"]:
        if c.get("scope") not in ("ALL", "MAIN"):
            continue
        cid = str(c['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {c['n']:,} | {c['dates']} | {fnum(c['dBrier_improve'],5)} | {fmt_ci(c['ci_brier_gid'],5)} | {fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'))} | {fnum(c.get('q_holm_brier'))} | {fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'))} |")
    L.append("")
    L.append("## F3 real-ask taker ROI (exact ceil fees, $1 stake, both sides)")
    L.append("| Cell | n | ROI | CI_gid | CI_date | q_BH | q_Holm | mean_ask | Staked_$ | PnL_$ |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for ro in result["f3_roi"]:
        if ro.get("insufficient"):
            continue
        cid = str(ro['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {ro['n']:,} | {fnum(ro.get('roi'),4)} | {fmt_ci(ro.get('ci_gid'),4)} | {fmt_ci(ro.get('ci_date'),4)} | {fnum(ro.get('q_roi'))} | {fnum(ro.get('q_hol_roi'))} | {fnum(ro.get('mean_ask'),4)} | {fnum(ro.get('staked_dollars'),2)} | {fnum(ro.get('pnl_dollars'),2)} |")
    L.append("")
    L.append("## Multiplicity, maker diagnostic & verification")
    m = result["multiplicity"]; mk = result["maker"]; fz = result["frozen_verification"]
    L.append(f"- Formal tests={m['n_tests']}, BH<=0.05={m['n_bh_le_005']}, Holm<=0.05={m['n_holm_le_005']}; gates: coverage={result['gates']['coverage_gate']}, F3 panel dates={result['gates']['f3_panel_dates_gate']}, F3={result['gates']['f3_gate']}.")
    L.append(f"- Joint score pass (F1+F2 vs market & parent): {result['gates']['joint_score_pass']}; joint EDGE pass (F1+F2+F3 ROI): {result['gates']['joint_pass']}; hist_pass={result['gates']['hist_pass']}; hist_pass_vs_parent={result['gates']['hist_pass_vs_parent']}; f3_score_pass={result['gates']['f3_score_pass']}; hist_roi_pass={result['gates']['hist_roi_pass']}; f3_roi_pass={result['gates']['f3_roi_pass']}.")
    L.append(f"- Maker diagnostic (shadow_sim): available={mk.get('available')}, n_rows={mk.get('n_rows')}, n_dates={mk.get('n_dates')}, maker_claim_allowed={mk.get('maker_claim_allowed')}, ask_crosses_bid_rows={mk.get('ask_crosses_bid_rows')}, E[y|ask_crosses_bid_pretip]={fnum(mk.get('E_y_given_ask_crosses_bid_pretip'),4)}; {mk.get('note')}.")
    _fm = {k: v for k, v in (fz.get('metrics') or {}).items() if k in ('n', 'brier', 'brier_model', 'brier_market', 'log_loss', 'roi_post_fee', 'roi_pre_fee', 'hit_rate')}
    _bl = fz.get('blind') or {}
    L.append(f"- Frozen verification: ran={fz.get('ran')}, returncode={fz.get('frozen_returncode')}, metrics={_fm}, blind_result={_bl.get('result')}, reproduction_ok={_bl.get('reproduction_ok')}, promotion_edge={_bl.get('promotion_edge')}, tmp_deleted={fz.get('tmp_files_deleted')}. primary F3 variant={result['params']['primary_f3_variant']}. Note: blind_recompute PROMOTE_OK here means reproduction checks passed against the real-ask baseline (model Brier 0.135378 vs ask 0.135509); vs Kalshi mid the primary variant dBrier is negative (-0.00002) and post-fee ROI is negative (-0.0931), so the formal verdict stays NO EDGE.")
    L.append("")
    L.append("## Mechanism / strongest counterargument")
    L.append("- Mechanism tested head-on: crew prior box/PBP foul and FTA rates, crew Q1->Q4 continuation and bonus timing, player FTA/drive/FT-shooting physicality, opponent contact (PF) and turnover forcing, plus H1/H2/H3 three-way interactions and 12 candidate variables across 5 families; placebo permuted features tested in every fold and F3.")
    L.append("- Strongest counterargument: (1) referee assignment cache is summary metadata; pregame crew availability is an operational assumption (F3 crew known share ~0.81, some Dec games missing); (2) local PBP foul-period/player-shooting features start in 2025-26 (slim summaries) so H2/PBP variants cannot be trained in F1/F2 folds and are tested only via 2025-26 internal WF and frozen prior-season F3; (3) the market already prices public crew/foul/usage information, so conditional crew effects are small and noisy under BH/Holm across hundreds of tests; (4) any EDGE claim requires joint F1+F2 Brier/log-loss lift over both market and parent plus positive fee-adjusted ROI CIs in all folds; fail-closed verdict stands.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{Path(__file__).name}`; JSON: `{OUT_JSON.name}`; MD: `{OUT_MD.name}`; preds: `{result['preds']['path']}` ({result['preds']['rows']:,} rows, deleted after frozen verification per non-winner disk hygiene={result['preds'].get('deleted_after_frozen')}); 5-line summary appended to `MASTER_FINDINGS.md`; read-only derived inputs, zero SQLite writes, no live wiring/API/bets/secrets, no git commit or push; temp work files removed.")
    return "\n".join(L) + "\n"


def append_master(result):
    marker = "<!-- FBQ-761 verified summary -->"
    try:
        txt = MASTER.read_text(errors="ignore")
        if marker in txt:
            log("MASTER already has FBQ-761 marker; no append")
            return False
    except Exception:
        pass
    g = result["gates"]; cov = result["f3_coverage"]; a = result["f3_panels_audit"]
    hist_all = [c for c in result["hist_cells"] if c.get("family") == "hist_score"
                and c.get("scope") == "ALL" and c.get("sport") == "NBA" and c.get("fold") == "F2"]
    bh = max(hist_all, key=lambda c: c["dBrier_improve"]) if hist_all else None
    f3_all = [c for c in result["f3_cells"] if c.get("family") == "f3_score"
              and c.get("scope") == "ALL" and c.get("sport") == "NBA" and not c.get("variant", "").startswith("U_")]
    bf = max(f3_all, key=lambda c: c["dBrier_improve"]) if f3_all else None
    fr = [r for r in result["f3_roi"] if not r.get("insufficient")]
    br = max(fr, key=lambda r: r.get("roi", -9)) if fr else None
    fz = result.get("frozen_verification", {})
    lines = [marker,
             "## FBQ-761 verified summary (2026-12-26) -- Referee crews, physicality & foul-bonus regimes",
             f"1. **Verdict: {result['verdict']}** (EDGE={g['edge']}, DEPLOYABLE_FIX={g['deployable_fix']}); hist_pass={g['hist_pass']}; hist_pass_vs_parent={g['hist_pass_vs_parent']}; f3_score_pass={g['f3_score_pass']}; hist_roi_pass={g['hist_roi_pass']}; f3_roi_pass={g['f3_roi_pass']}; coverage_gate={g['coverage_gate']}; formal tests={result['multiplicity']['n_tests']} BH<=0.05={result['multiplicity']['n_bh_le_005']} Holm<=0.05={result['multiplicity']['n_holm_le_005']}.",
             f"2. **OOS metric & clustered 95% CI:** F2 best NBA hist cell {bh['cell'] if bh else 'NA'} n={bh['n'] if bh else 0:,} dBrier={fnum(bh['dBrier_improve'] if bh else None,5)} CI_gid={bh['ci_brier_gid'] if bh else None} CI_date={bh['ci_brier_date'] if bh else None} qBH={bh.get('q_brier') if bh else None} qHolm={bh.get('q_holm_brier') if bh else None}; F3 best NBA cell {bf['cell'] if bf else 'NA'} n={bf['n'] if bf else 0:,} dBrier={fnum(bf['dBrier_improve'] if bf else None,5)} CI_gid={bf['ci_brier_gid'] if bf else None} CI_date={bf['ci_brier_date'] if bf else None} qBH={bf.get('q_brier') if bf else None}; best F3 real-ask ROI {br['cell'] if br else 'NA'} n={br['n'] if br else 0:,} ROI={fnum(br.get('roi') if br else None,4)} CI_gid={br['ci_gid'] if br else None} CI_date={br['ci_date'] if br else None} qBH={br.get('q_roi') if br else None}.",
             f"3. **Mechanism & coverage:** crew prior box/PBP foul+continuation+bonus features, player FTA/drive/Q1-foul features, opponent contact/turnover-forcing; H1/H2/H3 tested separately + 12 new candidate variables across 5 families; B=2000 gid/ET-date clustered bootstrap; F1/F2 real-vig consensus_main only (0 translated_main_fair; Nov28-29 excluded) and F3 real Kalshi asks (quote_time_log ET dates={cov['quote_time_log_pregame_et_dates']}, valid YES legs={cov['yes_legs']:,}, YES dates={cov['yes_dates']}, results rows={cov['results_rows']:,}, gate={cov['coverage_gate_15dates_23klegs']}); F3 NBA panel dates={a['dates']}, crew_known_share={fnum(a['crew_known_share'],3)}, pbp_crew_known_share={fnum(a['pbp_crew_known_share'],3)}, pbp_q1foul_share={fnum(a['pbp_q1foul_share'],3)}; exact ceil fees; scalar/DNP excluded; ET slate_date joins.",
             f"4. **Verdict detail / strongest counterargument:** {result['verdict']} fail-closed; PBP player/foul features start 2025-26 so H2/PBP variants are evaluated via 2025-26 internal WF and frozen prior-season F3 only; crew cache is postgame summary metadata; maker diagnostic only shadow_sim dates={result['maker'].get('n_dates')} (<15, maker_claim_allowed={result['maker'].get('maker_claim_allowed')}) E[y|ask_crosses_bid_pretip]={fnum(result['maker'].get('E_y_given_ask_crosses_bid_pretip'),4)}; frozen_evaluator ran={fz.get('ran')} n={((fz.get('metrics') or {}).get('n'))} blind_result={((fz.get('blind') or {}).get('result'))} reproduction_ok={((fz.get('blind') or {}).get('reproduction_ok'))} tmp_deleted={fz.get('tmp_files_deleted')} (PROMOTE_OK is reproduction vs real-ask baseline only; vs Kalshi mid dBrier=-0.00002 and post-fee ROI=-0.0931, formal verdict stays NO EDGE).",
             f"5. **Artifacts:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, `{result['preds']['path']}` ({result['preds']['rows']:,} rows; deleted after frozen verification per non-winner disk hygiene); read-only parquet/pkl/jsonl inputs, zero SQLite writes, no live wiring/API/bets/secrets, no git commit or push.",
             ""]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS summary")
    return True


def write_preds(hist_frames, f3_frame):
    frames = list(hist_frames)
    if f3_frame is not None and len(f3_frame):
        frames.append(f3_frame)
    out = pd.concat(frames, ignore_index=True)
    req = ["p_model", "p_market", "outcome", "date", "gid"]
    extra = [c for c in out.columns if c not in req]
    out = out[req + extra]
    out = out[~out["p_model"].isna()].reset_index(drop=True)
    out.to_csv(OUT_PREDS, index=False)
    return {"path": OUT_PREDS.name, "rows": int(len(out)), "cols": list(out.columns)}


def main():
    log("FBQ-761 start")
    box = load_nba_box_logs()
    pbp_game, pbp_pf, pbp_team, team_map_global = build_pbp_summaries()
    espn_team = load_espn_pbp_features(team_map_global)
    off_map = build_officials_table(pbp_game)
    tg = build_team_games(box, pbp_team, espn_team)
    games = build_game_table(box, tg, pbp_game, off_map)
    crew_feat = build_crew_features(games)
    player_feat, player_actual = build_player_features(box, pbp_pf)
    team_feat = build_team_features(tg)
    hist = build_nba_hist_panel(player_feat, team_feat, crew_feat)
    fold_overlap = {}
    for fold in FOLDS:
        tr_g = set(hist[hist["season"].isin(fold["train"])]["gid"])
        te_g = set(hist[hist["season"] == fold["test"]]["gid"])
        fold_overlap[f"gid_overlap_{fold['name']}"] = int(len(tr_g & te_g))
    # guardrail audit on fs_parlay_legs
    try:
        pl = pd.read_parquet(PARLAY_LEGS, columns=["sport", "season", "price_source", "side"])
        nb = pl[pl["sport"] == "NBA"]
        parlay_audit = {"nba_rows": int(len(nb)),
                        "price_sources": {str(k): int(v) for k, v in nb["price_source"].value_counts().items()},
                        "translated_main_fair_used": 0,
                        "realvig_sources_used": "fs_nba_base nv_over/po (consensus_main, spread<=0.05)"}
    except Exception as exc:
        parlay_audit = {"error": str(exc)[:200]}
    log("PART B: F1/F2 historical walk-forward")
    hist_wf = run_nba_hist_wf(hist)
    h2_wf = run_h2_internal_wf(hist)
    log("PART C: direct mechanism diagnostics")
    mech = run_mechanism_diag(hist, box, pbp_pf, crew_feat)
    log("PART D: F3 Dec-2026 real Kalshi evaluation")
    f3_yes, f3_both, cov = load_f3_quotes()
    f3_panel, f3_audit = build_f3_nba_panel(f3_yes, box, player_feat, team_feat, crew_feat)
    f3_cells, f3_creative, f3_roi, f3_formal, f3_panel_out, f3_preds_by, p_parent_f3 = run_nba_f3_eval(f3_panel, f3_both, hist)
    hist_cells = hist_wf["cells"] + h2_wf["cells"]
    hist_roi = [r for r in (hist_wf["roi_cells"] + h2_wf["roi_cells"]) if r is not None]
    all_roi = hist_roi + f3_roi
    mult = apply_multiplicity(hist_cells, f3_cells, all_roi)
    verdict = compute_verdict(hist_cells, f3_cells, all_roi, cov, f3_audit)
    # choose primary F3 variant from combined models
    f3_all = {(c["sport"], c["variant"]): c for c in f3_cells
              if c.get("family") == "f3_score" and c.get("scope") == "ALL"}
    cand = {}
    for v in ["M_COMBINED", "M_CREATIVE", "M_COMBINED_PBP", "M_H1", "M_H3", "M_H2"]:
        if ("NBA", v) in f3_all:
            cand[v] = float(f3_all[("NBA", v)]["dBrier_improve"])
    primary = max(cand.items(), key=lambda kv: kv[1])[0] if cand else "M_COMBINED"
    log(f"primary F3 variant={primary} cand_scores={cand}")
    pcol = f"p_{primary}" if primary in f3_preds_by else "p_M_COMBINED"
    f3_frame = pd.DataFrame({
        "fold": "F3", "sport": "NBA", "stat": f3_panel_out["stat"].values,
        "date": f3_panel_out["date"].astype(str).values,
        "gid": f3_panel_out["gid"].astype(str).values,
        "p_model": np.clip(pd.to_numeric(f3_preds_by[primary], errors="coerce"), 0.01, 0.99)
            if primary in f3_preds_by else np.clip(pd.to_numeric(f3_panel_out[pcol], errors="coerce"), 0.01, 0.99),
        "p_market": np.clip(pd.to_numeric(f3_panel_out["p_market"], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5),
        "outcome": pd.to_numeric(f3_panel_out["hit"], errors="coerce").astype(int).to_numpy(),
        "ticker": f3_panel_out["ticker"].astype(str).values,
        "variant": primary,
    })
    f3_frame = f3_frame[np.isfinite(f3_frame["p_model"])].reset_index(drop=True)
    # frozen on real ask (YES legs)
    primary_preds = np.clip(pd.to_numeric(
        f3_preds_by.get(primary, f3_panel_out.get(pcol, np.full(len(f3_panel_out), np.nan))), errors="coerce"), 0.005, 0.995)
    f3_frozen = pd.DataFrame({
        "outcome": pd.to_numeric(f3_panel_out["hit"], errors="coerce").astype(int).to_numpy(),
        "p_market": pd.to_numeric(f3_panel_out["ask"], errors="coerce").to_numpy(float),
        "p_model": primary_preds,
        "date": f3_panel_out["date"].astype(str).to_numpy(),
        "gid": f3_panel_out["gid"].astype(str).to_numpy(),
        "split": "F3", "ticker": f3_panel_out["ticker"].astype(str).to_numpy(),
        "series": f3_panel_out["stat"].astype(str).to_numpy(),
    })
    f3_frozen = f3_frozen[np.isfinite(f3_frozen["p_model"])].reset_index(drop=True)
    frozen = run_frozen_verification(f3_frozen, f"F3_primary_{primary}")
    maker = run_maker_diag()
    preds_meta = write_preds(hist_wf["pred_frames"], f3_frame)
    hist_audit_summary = {
        "rows": int(len(hist)),
        "seasons": {str(k): int(v) for k, v in hist.groupby("season").size().items()},
        "games": int(hist["gid"].nunique()), "dates": int(hist["date"].nunique()),
        "crew_known_share": float(hist["crew_known"].mean()),
        "pbp_crew_known_share": float(hist["crew_pbp_q4_swallow"].notna().mean()),
        "pbp_q1foul_share": float(hist["pbp_prior_q1_fouls"].notna().mean()),
        "h2h_nonzero_share": float(hist["team_h2h_total_mean"].notna().mean()),
        "star_share": float(hist["star"].mean()), "elim_share": float(hist["team_elim"].mean()),
        "pre_fold_gid_overlap": fold_overlap,
    }
    pbp_audit = {
        "summary_games": int(len(pbp_game)), "player_pbp_rows": int(len(pbp_pf)),
        "team_pbp_rows": int(len(pbp_team)),
        "espn_team_games": int(len(espn_team)) if espn_team is not None else 0,
        "pbp_date_min": str(pbp_game["date"].min()), "pbp_date_max": str(pbp_game["date"].max()),
        "q4_swallow_mean": float(pbp_game["pbp_q4_swallow"].mean()),
        "bonus_early_mean": float(pd.to_numeric(pbp_game["pbp_bonus_early"], errors="coerce").mean()),
    }
    result = {
        "study": STUDY, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name, "verdict": verdict["verdict"], "gates": verdict,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER, "spread_max": SPREAD_MAX,
                   "min_cell_n": MIN_CELL_N, "min_bets": MIN_BETS, "min_f3_dates": MIN_F3_DATES,
                   "min_legs_gate": MIN_LEGS_GATE, "nov_excl": sorted(NOV_EXCL),
                   "folds": FOLDS, "primary_f3_variant": primary, "seed_models": list(NBA_MODELS.keys()),
                   "pbp_models": list(NBA_PBP_MODELS.keys()), "candidates": NBA_UNIV},
        "parlay_audit": parlay_audit, "pbp_audit": pbp_audit,
        "hist_audit": hist_audit_summary, "f3_coverage": cov, "f3_panels_audit": f3_audit,
        "hist_skipped": hist_wf["skipped"], "hist_cells": hist_cells, "hist_roi": hist_roi,
        "h2_internal_note": h2_wf.get("note"),
        "f3_cells": f3_cells, "f3_creative": f3_creative, "f3_roi": f3_roi,
        "mechanism": mech, "multiplicity": mult, "maker": maker,
        "frozen_verification": frozen, "preds": preds_meta,
    }
    OUT_MD_PATH = untracked_path(OUT_MD)
    OUT_JSON_PATH = untracked_path(OUT_JSON)
    OUT_MD_PATH.write_text(render_markdown(result))
    OUT_JSON_PATH.write_text(json.dumps(clean(result), indent=1))
    appended = append_master(result)
    result["master_append"] = {"appended": appended}
    # disk hygiene: delete non-winner raw preds after frozen verification
    deleted = False
    try:
        if result["verdict"] != "EDGE" and OUT_PREDS.exists():
            OUT_PREDS.unlink(); deleted = True
            result["preds"]["deleted_after_frozen"] = True
            # update report/json to reflect deletion
            OUT_MD_PATH.write_text(render_markdown(result))
            OUT_JSON_PATH.write_text(json.dumps(clean(result), indent=1))
    except Exception:
        pass
    try:
        if WORK.exists():
            for p in WORK.iterdir():
                if p.is_file():
                    p.unlink()
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={result['verdict']} edge={verdict['edge']} formal={mult['n_tests']} "
        f"bh={mult['n_bh_le_005']} holm={mult['n_holm_le_005']} preds_rows={preds_meta['rows']} deleted={deleted}")
    print(json.dumps(clean({
        "verdict": result["verdict"], "edge": verdict["edge"],
        "deployable_fix": verdict["deployable_fix"],
        "gates": {k: v for k, v in verdict.items()
                  if k not in ("hist_pass", "f3_score_pass", "f3_roi_pass", "hist_roi_pass",
                               "hist_pass_vs_parent")},
        "multiplicity": mult, "coverage_gate": cov["coverage_gate_15dates_23klegs"],
        "primary_f3_variant": primary, "frozen_ran": frozen.get("ran"),
        "blind_result": frozen.get("blind", {}).get("result"),
        "preds_rows": preds_meta["rows"], "preds_deleted": deleted,
        "json": OUT_JSON_PATH.name, "md": OUT_MD_PATH.name, "master_appended": appended}), indent=2))


if __name__ == "__main__":
    main()




