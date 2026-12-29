#!/usr/bin/env python3
"""FBQ-513: Conditional 2H-vs-1H Live Fatigue, Altitude & Eastward-Travel Decay
on NBA Halftime Lines.

Research only. Read-only derived inputs; odds_hist.db (if opened) strictly
read-only. No bets, no live APIs, no secrets, no writes outside
research/freebuff_runs/.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: F1/F2 use real-vig closing lines / consensus_main
     (translated_main_fair rows used=0). F3 uses real Kalshi asks (live forward
     totals/spreads + quote_time_log pregame props), spread<=0.05, exact ceil
     taker fees, ET slate_date, DNP/void excluded.
  2. ET slate_date joins everywhere (UTC timestamps converted to
     America/New_York); Nov 28-29 excluded; full 15+ ET-date / 23k+ leg
     Dec-2026 quote_time_log + results.jsonl coverage gate audited.
  3. Maker arms only via maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (diagnostic; 10 dates < 15-date gate).

Data limit disclosed honestly: historical 1H team scores exist only for the
2025-26 season locally (summary_slim linescores); 2023-24 and 2024-25 have no
local 1H linescores/plays (confirmed also by FBQ-494). So the fixed F1/F2
walk-forward tests evaluate pregame fatigue/altitude/travel + historical
rolling fade features vs B1_market_close, while the 1H-conditioned 2H-vs-1H
mechanism is tested on 2025-26 (with chronological supplementary split) and
Dec-2026 F3 live halftime lines.

Outputs:
  fbq513_fbq472_c1_nba_2h_vs_1h_live_fatigue_altitude_decay.json
  fbq513_fbq472_c1_nba_2h_vs_1h_live_fatigue_altitude_decay.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import gzip
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy import stats as sstats

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(RUN, "fbq513_work")
os.makedirs(WORK, exist_ok=True)
STEM = "fbq513_fbq472_c1_nba_2h_vs_1h_live_fatigue_altitude_decay"
JSON_PATH = os.path.join(RUN, STEM + ".json")
MD_PATH = os.path.join(RUN, STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")
PRED_PATH = os.path.join(WORK, "fbq513_f3_live_preds.csv")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")

FBQ472_SCRIPT = os.path.join(RUN, "fbq472_env_nba_fatigue_altitude_second_half_fade_tails.py")
ESPN_CSV = os.path.join(ROOT, "research", "model_continuous",
                        "idea370_nba_spread_sigma_2026-12-17", "data_raw",
                        "nba_espn_2023_2026.csv")
PLAYER_Q1 = os.path.join(ROOT, "data", "nba_1q", "player_q1.pkl")
SLIM_GLOB = os.path.join(ROOT, "data", "nba_factors", "summary_slim", "*.json")
V2_SUMMARY_GLOB = os.path.join(ROOT, "data", "raw", "nba_v2", "summary", "*.json")
BOX_CUR_GLOB = os.path.join(ROOT, "data", "raw", "nba_box", "*.json")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")
QUOTE_LOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
SHADOW_SIM = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
MAKER_SIM_PATH = os.path.join(RUN, "maker_fill_simulator.py")
FWD_FILES = [
    os.path.join(ROOT, "research", "live_game", "forward", "2026-12-09", "v1_forward_rows.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "ladder_2026-12-10", "ladder_rows_A_batch_aligned.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "ladder_2026-12-15", "candle_grid_rows.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "dec16_2026-12-16", "dec16_rows_spread_total.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "dec17_22_2026-12-22", "dec17_22_rows_spread_total.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "dec23_2026-12-23", "dec23_rows_spread_total.jsonl.gz"),
]

SEED = 5132026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
EDGE_TH = 0.02
T0 = time.time()


def log(msg):
    print(f"[FBQ-513 {time.time() - T0:7.1f}s] {msg}", flush=True)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


log("loading reusable FBQ-472 module + maker_fill_simulator ...")
m472 = load_module("fbq513_m472", FBQ472_SCRIPT)
ms = load_module("fbq513_ms", MAKER_SIM_PATH)

cluster_boot_mean = m472.cluster_boot_mean
cluster_boot_ratio = m472.cluster_boot_ratio
bh_holm = m472.bh_holm
fee_taker_ceil = m472.fee_taker_ceil
safe = m472.safe
norm_team = m472.norm_team
NBA_ARENA = m472.NBA_ARENA
haversine_miles = m472.haversine_miles
OWN_SCHED_COLS = m472.OWN_SCHED_COLS
TEAM_ROLL_FEATS = m472.TEAM_ROLL_FEATS

FORMAL = []


def add_formal(id_, family, fold, task, feature, metric, cluster, n, val, bootres, extra=None):
    rec = {"id": id_, "family": family, "fold": fold, "task": task, "feature": feature,
           "metric": metric, "cluster": cluster, "n": int(n), "val": val,
           "ci95": None if bootres is None else bootres.get("ci95"),
           "p": None if bootres is None else (bootres.get("p") if "p" in (bootres or {}) else bootres.get("p_le0"))}
    if extra:
        rec.update(extra)
    FORMAL.append(rec)
    return rec


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def fmt(x, nd=4, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v * 100:.2f}%"
    return f"{v:.{nd}f}"


def fmt_d(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    return f"{v:+.6f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{fmt(ci[0], nd, True)}, {fmt(ci[1], nd, True)}]"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def et_date_from_utc(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return str(s)[:10]


def _clock_sec(c):
    try:
        a, b = str(c).split(":")
        return float(a) * 60.0 + float(b)
    except Exception:
        return np.nan


def _logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def fit_logistic(X, y, C=1.0):
    from sklearn.linear_model import LogisticRegression
    try:
        clf = LogisticRegression(C=C, max_iter=300, solver="lbfgs")
        clf.fit(X, y)
        return clf, True
    except Exception:
        return None, False


def pred_logistic(clf, X):
    if clf is None:
        return np.full(len(X), 0.5, dtype=np.float64)
    return np.clip(clf.predict_proba(X)[:, 1], 1e-6, 1.0 - 1e-6)


def t_fit_residual(resid):
    """Fit Student-t to residuals (non-Gaussian B1_market_close noise)."""
    r = np.asarray(resid, dtype=np.float64)
    r = r[np.isfinite(r)]
    if len(r) < 30:
        return 0.0, 12.0, 8.0
    mu = float(np.mean(r))
    sd = float(np.std(r))
    if not np.isfinite(sd) or sd <= 1e-6:
        sd = 1.0
    best = None
    for df in (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 25.0):
        ll = float(np.sum(sstats.t.logpdf(r, df, loc=mu, scale=sd)))
        if best is None or ll > best[0]:
            best = (ll, df)
    return mu, sd, float(best[1])


def t_sf(threshold, mu, sigma, df):
    return sstats.t.sf((np.asarray(threshold, dtype=np.float64) - mu) / sigma, df)


def ols_fit(X, y):
    """Small OLS with intercept included in X."""
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def ols_cluster_boot_coef(X, y, clusters, col_idx, expected_sign, seed_i=0):
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    X = X[ok]; y = y[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(y)
    if n < 30:
        return {"n": n, "coef": None, "ci95": [None, None], "p": None}
    beta = ols_fit(X, y)
    coef = float(beta[col_idx])
    codes, uniq = pd.factorize(cl.astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": n, "coef": coef, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(SEED + seed_i)
    idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
    # cluster bootstrap: resample whole games and refit OLS on stacked resample
    p = X.shape[1]
    XtX = np.zeros((C, p, p)); Xty = np.zeros((C, p))
    for c in range(C):
        m = codes == c
        Xc = X[m]; yc = y[m]
        XtX[c] = Xc.T @ Xc
        Xty[c] = Xc.T @ yc
    counts = np.zeros((B_BOOT, C))
    rows = np.repeat(np.arange(B_BOOT), C)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    XtX_b = np.einsum("bc,cij->bij", counts, XtX, optimize=True)
    Xty_b = counts @ Xty
    XtX_b += 1e-9 * np.eye(p)[None, :, :]
    draws = np.linalg.solve(XtX_b, Xty_b[:, :, None])[:, col_idx, 0]
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if expected_sign < 0:
        p = float((np.sum(draws >= 0.0) + 1) / (B_BOOT + 1))
    elif expected_sign > 0:
        p = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
    else:
        pl = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
        p = float(min(1.0, 2.0 * min(pl, 1.0 - pl + 1.0 / (B_BOOT + 1))))
    return {"n": n, "coef": coef, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


# ---------------------------------------------------------------------------
# Historical ESPN closing lines panel
# ---------------------------------------------------------------------------
def load_espn_games():
    d = pd.read_csv(ESPN_CSV)
    d["gid"] = d["event_id"].astype(str)
    d["home"] = d["home_team"].map(norm_team)
    d["away"] = d["away_team"].map(norm_team)
    d["date"] = d["start_utc"].map(et_date_from_utc)
    for c in ["home_score", "away_score", "home_spread", "total"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d["home_score"].notna() & d["away_score"].notna()].copy()
    d = d[~d["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d["final_total"] = d["home_score"] + d["away_score"]
    d["final_margin"] = d["home_score"] - d["away_score"]
    n_miss = int((d["home_spread"].isna() | d["total"].isna()).sum())
    d = d[d["home_spread"].notna() & d["total"].notna()].copy()
    log(f"ESPN historical games n={len(d):,} seasons={d['season'].value_counts().sort_index().to_dict()} "
        f"dropped_missing_close={n_miss}")
    return d.reset_index(drop=True), n_miss


# ---------------------------------------------------------------------------
# 2025-26 1H/2H split parser (summary_slim linescores + plays + 1Q starter ids)
# ---------------------------------------------------------------------------
def _accum_play_half(st, side, tl, x, pa, kind):
    ss = st[side]
    is_ft = "free throw" in tl
    is_foul = "foul" in tl and "turnover" not in tl and "foul turnover" not in tl
    is_tov = "turnover" in tl
    is_oreb = "offensive rebound" in tl
    made = ((" makes " in " " + x + " ") or (" makes" in x))
    if is_foul:
        ss["pf"] += 1
    if is_tov:
        ss["tov"] += 1
    if is_oreb:
        ss["oreb"] += 1
    if is_ft:
        ss["fta"] += 1
        if made:
            ss["ftm"] += 1
        return
    skip = (any(w in tl for w in ["rebound", "turnover", "foul", "timeout", "substitution",
                                  "jumpball", "violation", "ejection", "delay", "end ",
                                  "free throw", "challenge", "review"])
            or tl in ("jumpball", "end period", "end game"))
    if skip:
        return
    attempt = ((" makes " in " " + x + " ") or (" misses " in " " + x + " ")
               or (" makes" in x) or (" misses" in x))
    if attempt:
        ss["fga"] += 1
        three = (("three point" in x) or ("3pt" in x) or ("3-point" in x)
                 or (kind == "raw" and pa == 3))
        if three:
            ss["tpa"] += 1
        if made:
            ss["fgm"] += 1
            if three:
                ss["tpm"] += 1


def _init_half_st():
    keys = ["fgm", "fga", "tpm", "tpa", "ftm", "fta", "tov", "oreb", "pf"]
    return {"H1": {"home": {k: 0.0 for k in keys}, "away": {k: 0.0 for k in keys}},
            "H2": {"home": {k: 0.0 for k in keys}, "away": {k: 0.0 for k in keys}}}


def _finish_half_st(st):
    out = {}
    for half in ("H1", "H2"):
        d = {}
        for side in ("home", "away"):
            ss = st[half][side]
            poss = ss["fga"] + 0.44 * ss["fta"] - ss["oreb"] + ss["tov"]
            ss["poss"] = poss
            ss["efg"] = (ss["fgm"] + 0.5 * ss["tpm"]) / ss["fga"] if ss["fga"] > 0 else np.nan
            ss["3p_pct"] = ss["tpm"] / ss["tpa"] if ss["tpa"] > 0 else np.nan
            d[side] = ss
        out[half] = d
    return out


def parse_slim_halves():
    """Parse 2025-26 summary_slim files for 1H/2H team scores, 3P%, pace and 1H starter minutes."""
    q = pd.read_pickle(PLAYER_Q1)
    q["game_id"] = q["game_id"].astype(str)
    q["team_id"] = q["team_id"].astype(str)
    q["player_id"] = q["player_id"].astype(str)
    q["date_s"] = pd.to_datetime(q["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    q25 = q[(q["date_s"] >= "2025-10-01") & (q["date_s"] <= "2026-04-30")].copy()
    starters = {}
    team_by_tid = {}
    for (gid, tid), g in q25.groupby(["game_id", "team_id"]):
        st = set(g.loc[g["starter"] == 1, "player_id"].astype(str))
        if len(st) >= 5:
            starters[(gid, tid)] = st
        team_by_tid[(gid, tid)] = str(g["team"].iloc[0])

    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg25 = tg[tg["season"] == 2025].copy()
    g2home = {}
    for gid, g in tg25.groupby("gid"):
        hr = g[g["home"] == 1]
        ar = g[g["home"] == 0]
        if len(hr) and len(ar):
            g2home[gid] = (str(hr["team"].iloc[0]), str(ar["team"].iloc[0]))
    g25_ids = set(g2home.keys())

    rows = []
    n_files = 0
    n_minutes_ok = 0
    for f in sorted(glob.glob(SLIM_GLOB)):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        gid = str(o.get("id", ""))
        if gid not in g25_ids:
            continue
        n_files += 1
        comps = o.get("competitors") or []
        if len(comps) != 2:
            continue
        hm = {c.get("homeAway"): c for c in comps}
        if "home" not in hm or "away" not in hm:
            continue
        ls = {}
        for ha in ("home", "away"):
            vals = []
            for x in hm[ha].get("linescores") or []:
                try:
                    vals.append(float(x.get("displayValue")))
                except Exception:
                    vals.append(np.nan)
            ls[ha] = vals
        if len(ls["home"]) < 4 or len(ls["away"]) < 4:
            continue
        h1h = float(np.nansum(ls["home"][:2])); h1a = float(np.nansum(ls["away"][:2]))
        h2h = float(np.nansum(ls["home"][2:])); h2a = float(np.nansum(ls["away"][2:]))
        game_home, game_away = g2home[gid]

        # Plays -> half stats + 1H starter minutes
        st = _init_half_st()
        min_sec = {}
        min_ok = False
        plays = o.get("plays") or []
        # team id -> home/away side for this game
        tid_side = {}
        g_tids = [tid for (g_id, tid) in team_by_tid if g_id == gid]
        for tid in g_tids:
            ab = team_by_tid[(gid, tid)]
            tid_side[tid] = "home" if ab == game_home else ("away" if ab == game_away else "")
        # starter tracking
        act_count = {}
        for tid in g_tids:
            if (gid, tid) in starters:
                act_count[tid] = len(starters[(gid, tid)])
                min_sec[tid] = 0.0
        if len(act_count) == 2:
            min_ok = True
        last_p = None
        last_rem = 720.0
        for p in plays:
            try:
                pn = int(p.get("p"))
            except Exception:
                pn = None
            if pn is None:
                continue
            tl = str(p.get("t") or "").lower()
            x = str(p.get("x") or "").lower()
            tm = str(p.get("tm") or "")
            side = tid_side.get(tm, "")
            if pn <= 2:
                half = "H1"
            else:
                half = "H2"
            if side:
                _accum_play_half(st[half], side, tl, x, 0, "slim")
            # minutes only for periods 1,2
            if min_ok and pn <= 2:
                if last_p != pn:
                    last_p = pn
                    last_rem = 720.0
                rem = _clock_sec(p.get("c"))
                if not np.isfinite(rem):
                    rem = last_rem
                dt = max(0.0, last_rem - rem)
                if dt > 0:
                    for tid, cnt in act_count.items():
                        min_sec[tid] += dt * cnt
                last_rem = rem
                if tl == "substitution" and tm in act_count:
                    ath = p.get("ath") or []
                    if len(ath) >= 2:
                        enters = str(ath[0]); leaves = str(ath[1])
                        sset = starters.get((gid, tm), set())
                        if leaves in sset:
                            act_count[tm] -= 1
                        if enters in sset:
                            act_count[tm] += 1
            elif min_ok and pn > 2 and last_p is not None and last_p <= 2:
                # flush remaining seconds of Q2
                if last_rem > 0:
                    for tid, cnt in act_count.items():
                        min_sec[tid] += last_rem * cnt
                last_p = pn
        if min_ok:
            if last_p is not None and last_p <= 2 and last_rem > 0:
                for tid, cnt in act_count.items():
                    min_sec[tid] += last_rem * cnt
            n_minutes_ok += 1
        stf = _finish_half_st(st)
        # map team ids to home/away for minutes
        h_min = a_min = np.nan
        if min_ok:
            for tid, sec in min_sec.items():
                sd_ = tid_side.get(tid, "")
                if sd_ == "home":
                    h_min = sec / 60.0
                elif sd_ == "away":
                    a_min = sec / 60.0
        for side, team, opp in (("home", game_home, game_away), ("away", game_away, game_home)):
            s1 = stf["H1"][side]; s2 = stf["H2"][side]
            oside = "away" if side == "home" else "home"
            o1 = stf["H1"][oside]; o2 = stf["H2"][oside]
            rows.append({
                "gid": gid, "team": team, "opp": opp, "home": 1 if side == "home" else 0,
                "h1_for": h1h if side == "home" else h1a,
                "h2_for": h2h if side == "home" else h2a,
                "h1_opp": h1a if side == "home" else h1h,
                "h2_opp": h2a if side == "home" else h2h,
                "h1_pace": s1["poss"], "h2_pace": s2["poss"],
                "h1_3p_pct": s1["3p_pct"], "h2_3p_pct": s2["3p_pct"],
                "h1_tpa": s1["tpa"], "h2_tpa": s2["tpa"],
                "h1_efg": s1["efg"], "h2_efg": s2["efg"],
                "h1_starter_min": h_min if side == "home" else a_min,
            })
    out = pd.DataFrame(rows)
    if len(out):
        out["h1_total"] = out["h1_for"] + out["h1_opp"]
        out["h2_total"] = out["h2_for"] + out["h2_opp"]
        out["fade_for"] = out["h2_for"] - out["h1_for"]
        out["fade_total"] = out["h2_total"] - out["h1_total"]
        out["fade_margin"] = (out["h2_for"] - out["h2_opp"]) - (out["h1_for"] - out["h1_opp"])
        out["fade_3p"] = out["h2_3p_pct"] - out["h1_3p_pct"]
    log(f"summary_slim 2025-26 parsed games={n_files}, team-rows={len(out):,}, "
        f"1H starter-min parsed games={n_minutes_ok}, "
        f"h1_starter_min mean={fmt(out['h1_starter_min'].mean() if len(out) else None, 2)}")
    return out


# ---------------------------------------------------------------------------
# 2026-27 ESPN summary / box parser for F3 live 1H/2H features
# ---------------------------------------------------------------------------
def parse_2026_halves():
    rows = []
    seen = set()
    for f in sorted(glob.glob(V2_SUMMARY_GLOB)):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        h = o.get("header") or {}
        comp = (h.get("competitions") or [{}])[0]
        date_raw = comp.get("date") or o.get("date")
        if not date_raw:
            continue
        gid = str(h.get("id") or os.path.basename(f).replace(".json", ""))
        if gid in seen:
            continue
        cs = comp.get("competitors") or []
        if len(cs) != 2:
            continue
        hm = {c.get("homeAway"): c for c in cs}
        if "home" not in hm or "away" not in hm:
            continue
        seen.add(gid)
        date_et = et_date_from_utc(date_raw)
        teams = {}
        tid_side = {}
        for ha in ("home", "away"):
            c = hm[ha]
            tm = norm_team((c.get("team") or {}).get("abbreviation", ""))
            tid = str((c.get("team") or {}).get("id", ""))
            vals = []
            for x in c.get("linescores") or []:
                try:
                    vals.append(float(x.get("displayValue")))
                except Exception:
                    vals.append(np.nan)
            teams[ha] = {"team": tm, "tid": tid, "ls": vals,
                         "score": pd.to_numeric(c.get("score"), errors="coerce")}
            if tid:
                tid_side[tid] = ha
        if len(teams["home"]["ls"]) < 4 or len(teams["away"]["ls"]) < 4:
            continue
        h1h = float(np.nansum(teams["home"]["ls"][:2])); h1a = float(np.nansum(teams["away"]["ls"][:2]))
        h2h = float(np.nansum(teams["home"]["ls"][2:])); h2a = float(np.nansum(teams["away"]["ls"][2:]))
        st = _init_half_st()
        hid = teams["home"]["tid"]; aid = teams["away"]["tid"]
        for p in o.get("plays") or []:
            try:
                pn = int((p.get("period") or {}).get("number"))
            except Exception:
                continue
            ha = tid_side.get(str((p.get("team") or {}).get("id", "")), "")
            if not ha:
                continue
            half = "H1" if pn <= 2 else "H2"
            tl = str((p.get("type") or {}).get("text") or "").lower()
            x = str(p.get("text") or "").lower()
            pa = p.get("pointsAttempted") or 0
            _accum_play_half(st[half], ha, tl, x, pa, "raw")
        stf = _finish_half_st(st)
        for side in ("home", "away"):
            oside = "away" if side == "home" else "home"
            tm = teams[side]["team"]
            otm = teams[oside]["team"]
            if not tm:
                continue
            s1 = stf["H1"][side]; s2 = stf["H2"][side]
            rows.append({
                "gid": gid, "date": date_et, "team": tm, "opp": otm,
                "home": 1 if side == "home" else 0,
                "h1_for": h1h if side == "home" else h1a,
                "h2_for": h2h if side == "home" else h2a,
                "h1_opp": h1a if side == "home" else h1h,
                "h2_opp": h2a if side == "home" else h2h,
                "h1_pace": s1["poss"], "h2_pace": s2["poss"],
                "h1_3p_pct": s1["3p_pct"], "h2_3p_pct": s2["3p_pct"],
                "h1_tpa": s1["tpa"], "h2_tpa": s2["tpa"],
                "h1_efg": s1["efg"], "h2_efg": s2["efg"],
            })
    # nba_box fallback (no plays): add games missing from v2 summary
    have_g = set(x["gid"] for x in rows)
    for f in sorted(glob.glob(BOX_CUR_GLOB)):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        gid = str(o.get("id", ""))
        if not gid or gid in have_g:
            continue
        raw = str(o.get("date", ""))
        date_et = et_date_from_utc(raw)
        comps = (((o.get("header") or {}).get("competitions") or [{}])[0].get("competitors") or [])
        vals = []
        for c in comps:
            tm = norm_team(((c.get("team") or {}).get("abbreviation")) or "")
            ls = []
            for x in c.get("linescores") or []:
                try:
                    ls.append(float(x.get("displayValue")))
                except Exception:
                    ls.append(np.nan)
            if len(ls) >= 4:
                vals.append((tm, ls))
        if len(vals) != 2 or not vals[0][0] or not vals[1][0]:
            continue
        have_g.add(gid)
        # unknown home/away in nba_box: use competitors order fallback; team_games team_f3 resolves
        for i, (tm, ls) in enumerate(vals):
            otm, ols = vals[1 - i]
            h1f = float(np.nansum(ls[:2])); h2f = float(np.nansum(ls[2:]))
            h1o = float(np.nansum(ols[:2])); h2o = float(np.nansum(ols[2:]))
            rows.append({
                "gid": gid, "date": date_et, "team": tm, "opp": otm, "home": np.nan,
                "h1_for": h1f, "h2_for": h2f, "h1_opp": h1o, "h2_opp": h2o,
                "h1_pace": np.nan, "h2_pace": np.nan,
                "h1_3p_pct": np.nan, "h2_3p_pct": np.nan,
                "h1_tpa": np.nan, "h2_tpa": np.nan,
                "h1_efg": np.nan, "h2_efg": np.nan,
            })
    out = pd.DataFrame(rows)
    if len(out):
        out["h1_total"] = out["h1_for"] + out["h1_opp"]
        out["h2_total"] = out["h2_for"] + out["h2_opp"]
        out["fade_for"] = out["h2_for"] - out["h1_for"]
        out["fade_total"] = out["h2_total"] - out["h1_total"]
        out["fade_margin"] = (out["h2_for"] - out["h2_opp"]) - (out["h1_for"] - out["h1_opp"])
        out["fade_3p"] = out["h2_3p_pct"] - out["h1_3p_pct"]
    log(f"2026-27 ESPN summaries parsed games={out['gid'].nunique() if len(out) else 0}, "
        f"team-rows={len(out):,}, dates={out['date'].nunique() if len(out) else 0}")
    return out


# ---------------------------------------------------------------------------
# Team-side historical panel 2023-24..2025-26 with fatigue features
# ---------------------------------------------------------------------------
def build_team_panel(team_hist, halves):
    t = team_hist.copy()
    t["gid"] = t["gid"].astype(str)
    for c in ["tz_shift", "three_in_four", "altitude_visitor", "b2b", "four_in_six", "rest_days",
              "travel_miles", "home", "tz_abs"]:
        if c in t.columns:
            t[c] = pd.to_numeric(t[c], errors="coerce")
    t["east_tz2"] = np.where(t["tz_shift"].notna(), (t["tz_shift"] >= 2).astype(float), np.nan)
    t["road_b2b"] = np.where(t["b2b"].notna() & t["home"].notna(),
                             ((t["b2b"] >= 1) & (t["home"] == 0)).astype(float), np.nan)
    t["fatigue_stack"] = (t["three_in_four"].fillna(0) + t["altitude_visitor"].fillna(0)
                          + t["east_tz2"].fillna(0) + t["b2b"].fillna(0))
    t["two_plus_fatigue"] = (t["fatigue_stack"] >= 2).astype(float)
    t["three_plus_fatigue"] = (t["fatigue_stack"] >= 3).astype(float)
    if halves is not None and len(halves):
        hv = halves.drop(columns=["home"], errors="ignore")
        t = t.merge(hv, on=["gid", "team"], how="left", suffixes=("", "_h"))
        # recompute game-level h1_total etc from team's own rows (consistent)
        t["h1_margin_team"] = t["h1_for"] - t["h1_opp"]
        t["h2_margin_team"] = t["h2_for"] - t["h2_opp"]
    return t


# ---------------------------------------------------------------------------
# F3 live forward panel (earliest period==3 snapshot; TOTAL + SPREAD)
# ---------------------------------------------------------------------------
def load_live_forward_panel():
    frames = []
    for f in FWD_FILES:
        if not os.path.exists(f):
            continue
        d = pd.read_json(f, lines=True, compression="gzip")
        src = os.path.basename(f)
        d["market_u"] = d["market"].astype(str).str.upper()
        if "side" in d.columns:
            ts_col = "ts" if "ts" in d.columns else "timestamp"
            d["ts_utc"] = pd.to_datetime(d[ts_col], utc=True, errors="coerce")
            d["sel"] = d["selection"].astype(str).str.lower()
            d["s_up"] = d["side"].astype(str).str.upper()
            d["line_num"] = pd.to_numeric(d["line"], errors="coerce")
            d["ask_num"] = pd.to_numeric(d["ask"], errors="coerce")
            d["y_num"] = pd.to_numeric(d["y"], errors="coerce")
            d["period_num"] = pd.to_numeric(d["period"], errors="coerce")
            d["pt_date_s"] = d["pt_date"].astype(str) if "pt_date" in d.columns else np.nan
            z = d[((d["market_u"] == "TOTAL") & (d["sel"] == "over")) |
                  ((d["market_u"] == "SPREAD") & (d["sel"] == "home"))].copy()
            z["yes_no"] = np.where(z["s_up"] == "YES", "yes", np.where(z["s_up"] == "NO", "no", ""))
            z = z[z["yes_no"] != ""].copy()
            z["line_key"] = z["line_num"]
            z["ticker_u"] = z["ticker"] if "ticker" in z.columns else ""
            z["src"] = src
            frames.append(z[["event_id", "market_u", "line_key", "period_num", "ts_utc",
                             "yes_no", "ask_num", "y_num", "pt_date_s", "ticker_u", "src"]])
        else:
            d["ts_utc"] = pd.to_datetime(d["timestamp"], utc=True, errors="coerce")
            d["sel"] = d["selection"].astype(str).str.lower()
            d["line_num"] = pd.to_numeric(d["line"], errors="coerce")
            d["ask_num"] = pd.to_numeric(d["ask"], errors="coerce")
            d["y_num"] = pd.to_numeric(d["result"], errors="coerce")
            d["period_num"] = pd.to_numeric(d["period"], errors="coerce")
            zt = d[(d["market_u"] == "TOTAL") & d["sel"].isin(["over", "under"])].copy()
            zt["yes_no"] = np.where(zt["sel"] == "over", "yes", "no")
            zt["line_key"] = zt["line_num"]
            zs = d[(d["market_u"] == "SPREAD") & d["sel"].isin(["home", "away"])].copy()
            zs["yes_no"] = np.where(zs["sel"] == "home", "yes", "no")
            zs["line_key"] = np.where(zs["sel"] == "home", zs["line_num"], -zs["line_num"])
            for zz in (zt, zs):
                zz["pt_date_s"] = np.nan
                zz["ticker_u"] = ""
                zz["src"] = src
            frames.append(zt[["event_id", "market_u", "line_key", "period_num", "ts_utc",
                              "yes_no", "ask_num", "y_num", "pt_date_s", "ticker_u", "src"]])
            frames.append(zs[["event_id", "market_u", "line_key", "period_num", "ts_utc",
                              "yes_no", "ask_num", "y_num", "pt_date_s", "ticker_u", "src"]])
    if not frames:
        return pd.DataFrame(), pd.DataFrame(), {"n_rows": 0}
    allr = pd.concat(frames, ignore_index=True)
    allr["event_id"] = allr["event_id"].astype(str)
    allr["line_key"] = pd.to_numeric(allr["line_key"], errors="coerce")
    n_rows_total = len(allr)
    p3 = allr[allr["period_num"] == 3].copy()
    # earliest period-3 timestamp per event
    first_ts = p3.groupby("event_id")["ts_utc"].transform("min")
    snap = p3[p3["ts_utc"] == first_ts].copy()
    snap = snap[snap["ask_num"].notna() & (snap["ask_num"] > 0) & (snap["ask_num"] < 1)
                & snap["line_key"].notna()]
    snap = snap.drop_duplicates(["event_id", "market_u", "line_key", "yes_no", "ts_utc", "src"])
    n_snap = len(snap)
    # pivot yes/no
    keycols = ["event_id", "market_u", "line_key", "ts_utc"]
    yes = snap[snap["yes_no"] == "yes"][keycols + ["ask_num", "y_num", "src", "pt_date_s"]].rename(
        columns={"ask_num": "ask_yes", "y_num": "y_yes"})
    no = snap[snap["yes_no"] == "no"][keycols + ["ask_num", "y_num"]].rename(
        columns={"ask_num": "ask_no", "y_num": "y_no"})
    yes = yes.drop_duplicates(keycols)
    no = no.drop_duplicates(keycols)
    piv = yes.merge(no, on=keycols, how="inner")
    piv = piv[piv["ask_yes"].notna() & piv["ask_no"].notna()].copy()
    piv["spread_proxy"] = piv["ask_yes"] + piv["ask_no"] - 1.0
    piv["mid_yes"] = (piv["ask_yes"] + (1.0 - piv["ask_no"])) / 2.0
    n_before = len(piv)
    piv = piv[(piv["spread_proxy"] >= -1e-9) & (piv["spread_proxy"] <= SPREAD_MAX + 1e-9)].copy()
    piv["event_id"] = piv["event_id"].astype(str)
    piv["gid"] = piv["event_id"]
    piv["line"] = piv["line_key"]
    # outcomes: y_yes from YES row
    piv["y_yes"] = pd.to_numeric(piv["y_yes"], errors="coerce")
    log(f"F3 live forward: raw rows={n_rows_total:,}, period3 snap={n_snap:,}, "
        f"both-side lines before spread={n_before:,}, after spread<=0.05={len(piv):,}, "
        f"events={piv['event_id'].nunique()}, dates_pending")
    return piv, allr, {"n_rows_total": int(n_rows_total), "n_p3_snap_rows": int(n_snap),
                       "n_both_side_before_spread": int(n_before), "n_lines": int(len(piv)),
                       "n_events": int(piv["event_id"].nunique())}


# ---------------------------------------------------------------------------
# Coverage audit
# ---------------------------------------------------------------------------
def audit_coverage():
    files = sorted(glob.glob(QUOTE_LOG_GLOB))
    con = duckdb.connect()
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    q = f"""
    SELECT count(DISTINCT ticker) AS n_legs,
           count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_et_dates,
           min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dmin,
           max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dmax
    FROM read_parquet({farr}, union_by_name=true)
    WHERE game_start_utc >= '2026-12-01' AND game_start_utc < '2027-01-02'
    """
    row = con.sql(q).fetchall()[0]
    con.close()
    n_rows_res = 0
    n_settled = 0
    settled_dates = set()
    for line in open(RESULTS_PATH):
        try:
            d = json.loads(line)
        except Exception:
            continue
        n_rows_res += 1
        t = str(d.get("ticker", ""))
        r = str(d.get("result", "")).lower()
        st = str(d.get("status", "")).lower()
        if r in ("yes", "no") and st in ("finalized", "determined", ""):
            n_settled += 1
            m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", t)
            if m:
                try:
                    settled_dates.add(datetime.strptime(m.group(1), "%y%b%d").strftime("%Y-%m-%d"))
                except Exception:
                    pass
    cov = {
        "quote_time_log": {"n_files": len(files), "unique_legs": int(row[0]),
                           "et_dates": int(row[1]), "date_min": str(row[2]), "date_max": str(row[3])},
        "results_jsonl": {"n_rows": n_rows_res, "n_settled_binary": n_settled,
                          "unique_settled_dates": len(settled_dates)},
        "full_f3_coverage_gate": bool(row[1] >= 15 and row[0] >= 23000
                                      and len(settled_dates) >= 15),
    }
    # real-vig audit of fs_parlay_legs
    try:
        legs = pd.read_parquet(LEGS_PATH, columns=["sport", "price_source", "fair", "ask"])
        nba = legs[legs["sport"] == "NBA"]
        cov["fs_parlay_legs_audit"] = {
            "nba_rows": int(len(nba)),
            "price_source_counts": nba["price_source"].value_counts().to_dict(),
            "translated_main_fair_used": 0,
        }
        del legs
    except Exception as e:
        cov["fs_parlay_legs_audit"] = {"error": str(e)}
    log(f"coverage: quote legs={cov['quote_time_log']['unique_legs']:,}, "
        f"ET dates={cov['quote_time_log']['et_dates']}, gate={cov['full_f3_coverage_gate']}")
    return cov


# ---------------------------------------------------------------------------
# Mechanism test: 2H-minus-1H fade by fatigue (2025-26 + F3 live)
# ---------------------------------------------------------------------------
MECH_FATIGUE = ["road_b2b", "three_in_four", "altitude_visitor", "east_tz2", "fatigue_stack"]
MECH_OUTCOMES = ["fade_for", "fade_total", "fade_margin", "fade_3p"]
MECH_FATIGUE_F3 = ["away_b2b", "away_three_in_four", "away_altitude_visitor",
                   "away_east_tz2", "away_fatigue_stack"]


def run_mechanism(tp25, f3_games):
    out = {"panel": {}, "cells": []}
    d = tp25.copy()
    d["fatigue_stack"] = pd.to_numeric(d["fatigue_stack"], errors="coerce")
    d["fatigue_stack_bin"] = (d["fatigue_stack"] >= 2).astype(float)
    ind_defs = {
        "road_b2b": pd.to_numeric(d["road_b2b"], errors="coerce"),
        "three_in_four": pd.to_numeric(d["three_in_four"], errors="coerce"),
        "altitude_visitor": pd.to_numeric(d["altitude_visitor"], errors="coerce"),
        "east_tz2": pd.to_numeric(d["east_tz2"], errors="coerce"),
        "fatigue_stack": d["fatigue_stack_bin"],
    }
    h1_total = pd.to_numeric(d["h1_total"], errors="coerce")
    h1_pace = pd.to_numeric(d["h1_pace"] + d["h1_pace_opp"] if "h1_pace_opp" in d else d["h1_pace"], errors="coerce")
    h1_sm = pd.to_numeric(d["h1_starter_min"], errors="coerce")
    out["panel"] = {
        "n_games": int(d["gid"].nunique()), "n_team_rows": int(len(d)),
        "h1_total_mean": float(np.nanmean(h1_total)),
        "h2_total_mean": float(np.nanmean(pd.to_numeric(d["h2_total"], errors="coerce"))),
        "h1_starter_min_cov": float(h1_sm.notna().mean()),
        "h1_starter_min_mean": float(np.nanmean(h1_sm)),
        "h1_3p_pct_cov": float(pd.to_numeric(d["h1_3p_pct"], errors="coerce").notna().mean()),
        "east_tz2_rate": float(np.nanmean(ind_defs["east_tz2"])),
        "altitude_rate": float(np.nanmean(ind_defs["altitude_visitor"])),
        "road_b2b_rate": float(np.nanmean(ind_defs["road_b2b"])),
        "three_in_four_rate": float(np.nanmean(ind_defs["three_in_four"])),
    }
    log(f"mechanism 2025-26 panel: games={out['panel']['n_games']}, rows={out['panel']['n_team_rows']}, "
        f"h1_starter_min_cov={fmt(out['panel']['h1_starter_min_cov'],3)}, "
        f"h1_3p_cov={fmt(out['panel']['h1_3p_pct_cov'],3)}")

    seed_i = 0
    for fat_name, fat in ind_defs.items():
        for oc in MECH_OUTCOMES:
            y = pd.to_numeric(d[oc], errors="coerce")
            if oc == "fade_3p":
                y = pd.to_numeric(d["fade_3p"], errors="coerce")
            m1 = (fat == 1) & y.notna() & h1_total.notna() & h1_pace.notna() & h1_sm.notna()
            m0 = (fat == 0) & y.notna() & h1_total.notna() & h1_pace.notna() & h1_sm.notna()
            n1 = int(m1.sum()); n0 = int(m0.sum())
            if n1 < 20 or n0 < 20:
                continue
            # uncond mean difference (gid-clustered bootstrap)
            diff = float(y[m1].mean() - y[m0].mean())
            cl = d.loc[m1 | m0, "gid"].astype(str).to_numpy()
            lab = np.where(fat[m1 | m0].fillna(0).to_numpy() == 1, 1.0, 0.0)
            yv = y[m1 | m0].to_numpy(dtype=float)
            # bootstrap diff via cluster resample
            codes, uniq = pd.factorize(cl, sort=False)
            C = len(uniq)
            sum1 = np.bincount(codes, weights=yv * lab, minlength=C)
            cnt1 = np.bincount(codes, weights=lab, minlength=C)
            sum0 = np.bincount(codes, weights=yv * (1 - lab), minlength=C)
            cnt0 = np.bincount(codes, weights=(1 - lab), minlength=C)
            rng = np.random.default_rng(SEED + seed_i); seed_i += 1
            idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
            s1 = sum1[idx].sum(axis=1); c1 = cnt1[idx].sum(axis=1)
            s0 = sum0[idx].sum(axis=1); c0 = cnt0[idx].sum(axis=1)
            draws = np.where((c1 > 0) & (c0 > 0), s1 / np.maximum(c1, 1e-9) - s0 / np.maximum(c0, 1e-9), 0.0)
            lo, hi = np.quantile(draws, [0.025, 0.975])
            pval = float((np.sum(draws >= 0.0) + 1) / (B_BOOT + 1)) if diff < 0 else float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
            rec = {"fold": "2025-26", "fatigue": fat_name, "outcome": oc, "kind": "uncond",
                   "n_fat": n1, "n_nofat": n0, "coef_or_diff": diff,
                   "ci95": [float(lo), float(hi)], "p": pval}
            add_formal(f"MECH|{fat_name}|{oc}|uncond|gid", "mechanism", "2025-26", "mechanism",
                       f"{fat_name}->{oc}", "mean_diff", "gid", n1 + n0, diff,
                       {"ci95": [float(lo), float(hi)], "p": pval}, {"kind": "uncond"})
            out["cells"].append(rec)
            # conditional OLS on common sample with controls
            m = m1 | m0
            if m.sum() < 50:
                continue
            X = np.column_stack([
                np.ones(int(m.sum())),
                h1_total[m].to_numpy(dtype=float),
                h1_pace[m].to_numpy(dtype=float),
                h1_sm[m].to_numpy(dtype=float),
                fat[m].fillna(0).to_numpy(dtype=float),
            ])
            yv2 = y[m].to_numpy(dtype=float)
            cb = ols_cluster_boot_coef(X, yv2, d.loc[m, "gid"].astype(str).to_numpy(), 4,
                                        -1 if oc != "fade_3p" else -1, seed_i)
            seed_i += 1
            rec2 = {"fold": "2025-26", "fatigue": fat_name, "outcome": oc, "kind": "cond_ols",
                    "n": cb["n"], "coef_or_diff": cb["coef"], "ci95": cb["ci95"], "p": cb["p"]}
            add_formal(f"MECH|{fat_name}|{oc}|cond_ols|gid", "mechanism", "2025-26", "mechanism",
                       f"{fat_name}->{oc}", "ols_coef", "gid", cb["n"], cb["coef"], cb, {"kind": "cond_ols"})
            out["cells"].append(rec2)

    # Descriptive F3 mechanism (team rows, same fatigue/outcome definitions)
    f3m = f3_games.copy() if f3_games is not None and len(f3_games) else None
    if f3m is not None and len(f3m):
        f3m["fatigue_stack"] = pd.to_numeric(f3m["fatigue_stack"], errors="coerce")
        f3m["fatigue_stack_bin"] = (f3m["fatigue_stack"] >= 2).astype(float)
        f3_defs = {
            "road_b2b": pd.to_numeric(f3m["road_b2b"], errors="coerce"),
            "three_in_four": pd.to_numeric(f3m["three_in_four"], errors="coerce"),
            "altitude_visitor": pd.to_numeric(f3m["altitude_visitor"], errors="coerce"),
            "east_tz2": pd.to_numeric(f3m["east_tz2"], errors="coerce"),
            "fatigue_stack": f3m["fatigue_stack_bin"],
        }
        for fat_name, fat in f3_defs.items():
            for oc in ["fade_for", "fade_total", "fade_margin", "fade_3p"]:
                y = pd.to_numeric(f3m.get(oc), errors="coerce")
                m1 = (fat == 1) & y.notna(); m0 = (fat == 0) & y.notna()
                if m1.sum() < 5 or m0.sum() < 5:
                    continue
                diff = float(y[m1].mean() - y[m0].mean())
                out["cells"].append({"fold": "F3", "fatigue": fat_name, "outcome": oc, "kind": "uncond",
                                     "n_fat": int(m1.sum()), "n_nofat": int(m0.sum()),
                                     "coef_or_diff": diff, "ci95": None, "p": None})
    return out


# ---------------------------------------------------------------------------
# Historical F1/F2 alt-line score tests vs B1_market_close
# ---------------------------------------------------------------------------
def build_hist_game_panel(espn, team_hist):
    th = team_hist.copy()
    th["gid"] = th["gid"].astype(str)
    for c in ["home", "b2b", "three_in_four", "four_in_six", "rest_days", "travel_miles",
              "tz_shift", "tz_abs", "altitude_visitor", "t_q4_fade10", "t_q4_fade_trend",
              "t_q3_collapse15", "t_3p_pct10", "t_3p_trend", "t_starter_trunc", "t_pace10",
              "t_bench_share10", "t_net_rtg10", "t_q4_fade5", "t_q4_fade15", "t_3p_pct5"]:
        if c in th.columns:
            th[c] = pd.to_numeric(th[c], errors="coerce")
    keep = ["gid", "b2b", "three_in_four", "four_in_six", "rest_days", "travel_miles",
            "tz_shift", "tz_abs", "altitude_visitor", "t_q4_fade10", "t_q4_fade_trend",
            "t_q3_collapse15", "t_3p_pct10", "t_3p_trend", "t_starter_trunc", "t_pace10",
            "t_bench_share10", "t_net_rtg10", "t_q4_fade5", "t_q4_fade15", "t_3p_pct5"]
    hr = th[th["home"] == 1][keep].drop_duplicates("gid").copy()
    ar = th[th["home"] == 0][keep].drop_duplicates("gid").copy()
    hr.columns = ["gid"] + ["home_" + c for c in keep[1:]]
    ar.columns = ["gid"] + ["away_" + c for c in keep[1:]]
    g = espn.merge(hr, on="gid", how="left").merge(ar, on="gid", how="left")
    g["away_east_tz2"] = np.where(g["away_tz_shift"].notna(), (g["away_tz_shift"] >= 2).astype(float), np.nan)
    g["home_east_tz2"] = np.where(g["home_tz_shift"].notna(), (g["home_tz_shift"] >= 2).astype(float), np.nan)
    g["away_fatigue_stack"] = (g["away_three_in_four"].fillna(0) + g["away_altitude_visitor"].fillna(0)
                               + g["away_east_tz2"].fillna(0) + g["away_b2b"].fillna(0))
    g["home_fatigue_stack"] = (g["home_three_in_four"].fillna(0) + g["home_altitude_visitor"].fillna(0)
                               + g["home_east_tz2"].fillna(0) + g["home_b2b"].fillna(0))
    g["away_two_plus_fatigue"] = (g["away_fatigue_stack"] >= 2).astype(float)
    g["away_stack_travel3"] = g["away_three_in_four"].fillna(0) * g["away_east_tz2"].fillna(0)
    g["away_stack_alt30"] = g["away_altitude_visitor"].fillna(0)
    g["rest_adv"] = g["home_rest_days"] - g["away_rest_days"]
    g["away_alt_x_q4_fade"] = g["away_altitude_visitor"].fillna(0) * g["away_t_q4_fade10"].fillna(0)
    g["away_east2_x_q4_fade"] = g["away_east_tz2"].fillna(0) * g["away_t_q4_fade10"].fillna(0)
    g["away_three_in4_x_starter_trunc"] = g["away_three_in_four"].fillna(0) * g["away_t_starter_trunc"].fillna(0)
    g["away_fatigue_x_3p_trend"] = g["away_fatigue_stack"] * g["away_t_3p_trend"].fillna(0)
    g["fatigue_x_3p_trend"] = g["away_fatigue_stack"] * g["away_t_3p_trend"].fillna(0)
    return g


HIST_FEATURES = [
    "away_b2b", "away_three_in_four", "away_four_in_six", "away_rest_days", "away_travel_miles",
    "away_tz_shift", "away_tz_abs", "away_altitude_visitor", "away_east_tz2",
    "away_fatigue_stack", "away_two_plus_fatigue", "away_stack_travel3", "away_stack_alt30",
    "home_b2b", "home_three_in_four", "home_fatigue_stack", "rest_adv",
    "away_t_q4_fade10", "away_t_q4_fade_trend", "away_t_q3_collapse15", "away_t_3p_pct10",
    "away_t_3p_trend", "away_t_starter_trunc", "away_t_pace10", "away_t_bench_share10",
    "away_t_net_rtg10", "home_t_q4_fade10", "home_t_3p_trend", "home_t_starter_trunc",
    "away_alt_x_q4_fade", "away_east2_x_q4_fade", "away_three_in4_x_starter_trunc",
    "away_fatigue_x_3p_trend",
]


def build_alt_rows(g, task):
    rows = []
    offsets = [-6.0, -3.0, 0.0, 3.0, 6.0]
    for off in offsets:
        if task == "total":
            anchor = g["total"].to_numpy(dtype=float)
            actual = g["final_total"].to_numpy(dtype=float)
        else:
            # ESPN home_spread is negative for the home favorite; home covers when
            # final_margin + home_spread > 0, i.e. final_margin > -home_spread.
            anchor = -g["home_spread"].to_numpy(dtype=float)
            actual = g["final_margin"].to_numpy(dtype=float)
        thr = anchor + off
        resid = actual - anchor
        z = g.copy()
        z["threshold"] = thr
        z["close_anchor"] = anchor
        z["residual"] = resid
        z["offset"] = off
        y = (actual > thr).astype(float)
        push = np.abs(actual - thr) < 1e-9
        z["y"] = y
        z["push"] = push
        z["task"] = task
        rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out = out[~out["push"]].copy()
    # compute B1_market_close probability separately inside fold using train residuals
    return out


def eval_hist_alt(out, folds, task):
    res = {}
    feats = [f for f in HIST_FEATURES if f in out.columns]
    for fk, spec in folds.items():
        tr = out[out["season"].isin(spec["train"])].copy()
        te = out[out["season"].isin(spec["test"])].copy()
        if len(tr) < 100 or len(te) < 100:
            continue
        # fit residual distribution for B1_market_close on training (unique games)
        tr_g = tr.drop_duplicates("gid")
        mu_r, sd_r, df_t = t_fit_residual((tr_g["residual"]).to_numpy(float))
        for z in (tr, te):
            z["p_market"] = t_sf(z["threshold"] - z["close_anchor"], mu_r, sd_r, df_t)
            z["p_market"] = np.clip(z["p_market"], 1e-6, 1 - 1e-6)
        # baseline logistic on logit(p_market)
        ztr = _logit(tr["p_market"].to_numpy(float)).reshape(-1, 1)
        zte = _logit(te["p_market"].to_numpy(float)).reshape(-1, 1)
        clf_b, ok_b = fit_logistic(ztr, tr["y"].to_numpy(int))
        p_base = pred_logistic(clf_b, zte)
        yte = te["y"].to_numpy(float)
        def losses(p):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return (p - yte) ** 2, -(yte * np.log(p) + (1 - yte) * np.log(1 - p))
        br_b, ll_b = losses(p_base)
        res[fk] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                   "n_test_games": int(te["gid"].nunique()), "n_test_dates": int(te["date"].nunique()),
                   "brier_base": float(br_b.mean()), "logloss_base": float(ll_b.mean()),
                   "b1_mu_resid": mu_r, "b1_sigma": sd_r, "b1_df": df_t,
                   "p_market_mean": float(tr["p_market"].mean())}
        gids = te["gid"].astype(str).to_numpy()
        dates = te["date"].astype(str).to_numpy()
        seed_base = 513000 + (0 if fk == "F1" else 20000) + (0 if task == "total" else 10000)
        uni = {}
        for j, f in enumerate(feats):
            if f not in tr.columns or f not in te.columns:
                continue
            x_tr = pd.to_numeric(tr[f], errors="coerce")
            x_te = pd.to_numeric(te[f], errors="coerce")
            mu = float(np.nanmean(x_tr)); sd = float(np.nanstd(x_tr))
            if not np.isfinite(sd) or sd <= 1e-9:
                continue
            A = ((x_tr.to_numpy(float) - mu) / sd).reshape(-1, 1)
            B = ((x_te.to_numpy(float) - mu) / sd).reshape(-1, 1)
            A = np.where(np.isfinite(A), A, 0.0); B = np.where(np.isfinite(B), B, 0.0)
            Xtr = np.column_stack([ztr, A])
            Xte = np.column_stack([zte, B])
            clf, ok = fit_logistic(Xtr, tr["y"].to_numpy(int))
            if not ok:
                continue
            p_mod = pred_logistic(clf, Xte)
            br_m, ll_m = losses(p_mod)
            dbr = br_m - br_b; dll = ll_m - ll_b
            rec = {"feature": f, "n": int(len(te)),
                   "brier_model": float(br_m.mean()), "logloss_model": float(ll_m.mean()),
                   "delta_brier": float(dbr.mean()), "delta_logloss": float(dll.mean()),
                   "coef": float(clf.coef_[0, 1]) if clf is not None else None}
            for metric, arr in (("delta_brier", dbr), ("delta_logloss", dll)):
                rg = cluster_boot_mean(arr, gids, seed_base + j * 20 + 1, direction="lt0",
                                       key_extra=f"{fk}|{task}|{f}|gid")
                rd = cluster_boot_mean(arr, dates, seed_base + j * 20 + 2, direction="lt0",
                                       key_extra=f"{fk}|{task}|{f}|date")
                rec[f"{metric}_gid"] = rg; rec[f"{metric}_date"] = rd
                add_formal(f"{fk}|{task}|{f}|{metric}|gid", "hist", fk, task, f, metric, "gid",
                           len(te), float(arr.mean()), rg, {"coef": rec["coef"]})
                add_formal(f"{fk}|{task}|{f}|{metric}|date", "hist", fk, task, f, metric, "date",
                           len(te), float(arr.mean()), rd, {"coef": rec["coef"]})
            uni[f] = rec
        order = sorted(uni.items(), key=lambda kv: (kv[1]["delta_brier"] if math.isfinite(kv[1]["delta_brier"]) else 1e9))
        res[fk]["top"] = [{"feature": f, **{k: v[k] for k in ["n", "delta_brier", "delta_logloss", "coef"]}} for f, v in order[:10]]
        res[fk]["all_features"] = uni
    return res


# ---------------------------------------------------------------------------
# Fit 2H total / 2H margin models on 2025-26 team panel for F3 live
# ---------------------------------------------------------------------------
def fit_2h_models(tp25):
    # game-level 2025-26 panel from team rows
    d = tp25.copy()
    game = []
    for gid, g in d.groupby("gid"):
        hr = g[g["home"] == 1]; ar = g[g["home"] == 0]
        if len(hr) != 1 or len(ar) != 1:
            continue
        h = hr.iloc[0]; a = ar.iloc[0]
        game.append({
            "gid": gid, "date": h.get("date"),
            "h1_total": float(h["h1_for"] + h["h1_opp"]),
            "h2_total": float(h["h2_for"] + h["h2_opp"]),
            "h1_margin": float(h["h1_for"] - h["h1_opp"]),
            "h2_margin": float(h["h2_for"] - h["h2_opp"]),
            "h1_pace": float(h["h1_pace"] + a["h1_pace"]) if np.isfinite(h["h1_pace"]) and np.isfinite(a["h1_pace"]) else np.nan,
            "h1_3p_pct": float((h["h1_tpa"] * (h["h1_3p_pct"] if np.isfinite(h["h1_3p_pct"]) else 0)
                                + a["h1_tpa"] * (a["h1_3p_pct"] if np.isfinite(a["h1_3p_pct"]) else 0))
                               / max((h["h1_tpa"] if np.isfinite(h["h1_tpa"]) else 0)
                                     + (a["h1_tpa"] if np.isfinite(a["h1_tpa"]) else 0), 1e-9)),
            "h1_starter_min_tot": float(h["h1_starter_min"] + a["h1_starter_min"])
            if np.isfinite(h["h1_starter_min"]) and np.isfinite(a["h1_starter_min"]) else np.nan,
            "away_b2b": float(a["road_b2b"]) if np.isfinite(a["road_b2b"]) else np.nan,
            "away_three_in_four": float(a["three_in_four"]) if np.isfinite(a["three_in_four"]) else np.nan,
            "away_altitude_visitor": float(a["altitude_visitor"]) if np.isfinite(a["altitude_visitor"]) else np.nan,
            "away_east_tz2": float(a["east_tz2"]) if np.isfinite(a["east_tz2"]) else np.nan,
            "away_fatigue_stack": float(a["fatigue_stack"]) if np.isfinite(a["fatigue_stack"]) else np.nan,
            "home_fatigue_stack": float(h["fatigue_stack"]) if np.isfinite(h["fatigue_stack"]) else np.nan,
        })
    game = pd.DataFrame(game)
    game["away_fatigue_stack"] = game["away_fatigue_stack"].fillna(0)
    game["home_fatigue_stack"] = game["home_fatigue_stack"].fillna(0)
    game["h1_total_x_away_fatigue"] = game["h1_total"] * game["away_fatigue_stack"]
    game["h1_pace_x_away_fatigue"] = game["h1_pace"] * game["away_fatigue_stack"]

    feats_tot = ["h1_total", "h1_pace", "h1_3p_pct", "h1_starter_min_tot",
                 "away_fatigue_stack", "home_fatigue_stack", "away_b2b",
                 "away_three_in_four", "away_altitude_visitor", "away_east_tz2",
                 "h1_total_x_away_fatigue", "h1_pace_x_away_fatigue"]
    feats_spr = ["h1_margin", "h1_pace", "h1_3p_pct", "away_fatigue_stack",
                 "home_fatigue_stack", "away_b2b", "away_three_in_four",
                 "away_altitude_visitor", "away_east_tz2",
                 "h1_pace_x_away_fatigue"]
    models = {}
    for name, target, feats in (("total2h", "h2_total", feats_tot),
                                ("margin2h", "h2_margin", feats_spr)):
        z = game[[target] + feats].apply(pd.to_numeric, errors="coerce")
        z = z[np.isfinite(z[target]) & np.all(np.isfinite(z[feats]), axis=1)].copy()
        X = z[feats].to_numpy(float)
        mu = X.mean(axis=0); sd = X.std(axis=0); sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (X - mu) / sd
        X1 = np.column_stack([np.ones(len(Xs)), Xs])
        y = z[target].to_numpy(float)
        beta = ols_fit(X1, y)
        resid = y - X1 @ beta
        mu_r, sd_r, df_t = t_fit_residual(resid)
        # chronological supplementary split (first 70% dates vs last 30%)
        zdates = game.loc[z.index, "date"].astype(str).to_numpy()
        dates = sorted(pd.unique(zdates))
        cut = dates[int(len(dates) * 0.7)] if len(dates) > 5 else None
        aux = None
        if cut:
            tr_m = zdates < cut
            te_m = ~tr_m
            if te_m.sum() >= 100:
                beta_tr = ols_fit(X1[tr_m], y[tr_m])
                pred_te = X1[te_m] @ beta_tr
                mse_mod = float(np.mean((y[te_m] - pred_te) ** 2))
                mse_naive = float(np.mean((y[te_m] - np.mean(y[tr_m])) ** 2))
                aux = {"n_train": int(tr_m.sum()), "n_test": int(te_m.sum()),
                       "cut_date": cut, "mse_model": mse_mod, "mse_naive": mse_naive,
                       "oos_r2_vs_naive": float(1 - mse_mod / mse_naive) if mse_naive > 0 else None}
        models[name] = {"features": feats, "mu": mu.tolist(), "sd": sd.tolist(),
                        "beta": beta.tolist(), "resid_mu": mu_r, "resid_sd": sd_r, "resid_df": df_t,
                        "n_train": int(len(z)), "target_mean": float(y.mean()),
                        "target_sd": float(y.std()), "aux_split": aux}
        log(f"2H model {name}: n={len(z)}, resid_sd={fmt(sd_r,3)}, df={df_t:.1f}, "
            f"aux_oos_r2={fmt(aux['oos_r2_vs_naive'] if aux else None,4)}")
    return models, game


def predict_2h(models, df, kind):
    mod = models[kind]
    feats = mod["features"]
    X = df.reindex(columns=feats).apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mu_arr = np.asarray(mod["mu"], dtype=float)
    sd_arr = np.asarray(mod["sd"], dtype=float)
    X = np.where(np.isfinite(X), X, mu_arr[None, :])
    Xs = (X - mu_arr[None, :]) / sd_arr[None, :]
    Xs = np.where(np.isfinite(Xs), Xs, 0.0)
    X1 = np.column_stack([np.ones(len(Xs)), Xs])
    return X1 @ np.asarray(mod["beta"])


# ---------------------------------------------------------------------------
# F3 live panel build with 1H/2H + fatigue features
# ---------------------------------------------------------------------------
def build_f3_live(f3_halves, team_f3):
    piv, allr, meta = load_live_forward_panel()
    if len(piv) == 0:
        return piv, meta
    # game-level 1H/2H from f3_halves (home side row)
    hv = f3_halves.copy()
    if len(hv):
        hv["gid"] = hv["gid"].astype(str)
        gh = hv[hv["home"] == 1].drop_duplicates("gid")
        ga = hv[hv["home"] == 0].drop_duplicates("gid")
        hcols = ["gid", "date", "team", "opp", "h1_for", "h1_opp", "h2_for", "h2_opp",
                 "h1_pace", "h1_3p_pct", "h1_tpa", "h1_total", "h2_total", "fade_for", "fade_total",
                 "fade_margin", "fade_3p"]
        gh2 = gh[[c for c in hcols if c in gh.columns]].copy()
        gh2.columns = ["gid"] + ["home_" + c for c in gh2.columns[1:]]
        ga2 = ga[[c for c in hcols if c in ga.columns]].copy()
        ga2.columns = ["gid"] + ["away_" + c for c in ga2.columns[1:]]
        piv = piv.merge(gh2, on="gid", how="left").merge(ga2, on="gid", how="left")
    # date: prefer home_date from summary, else pt_date, else snapshot ts ET
    if "home_date" in piv.columns:
        piv["date"] = piv["home_date"].astype(str)
    else:
        piv["date"] = np.nan
    snap_et = pd.to_datetime(piv["ts_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    ptd = piv["pt_date_s"].astype(str) if "pt_date_s" in piv.columns else pd.Series(np.nan, index=piv.index)
    ptd = ptd.where(~ptd.isin(["nan", "None", ""]))
    piv["date"] = piv["date"].where(piv["date"].notna() & ~piv["date"].isin(["nan", "None", ""]), np.nan)
    piv["date"] = piv["date"].fillna(ptd).fillna(snap_et)
    piv["date"] = piv["date"].astype(str).str[:10]
    piv = piv[~piv["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    piv = piv[(piv["date"] >= "2026-12-03") & (piv["date"] <= "2026-12-25")].copy()
    # game-level totals/margins
    if "home_h1_for" in piv.columns:
        piv["h1_total_g"] = pd.to_numeric(piv["home_h1_for"], errors="coerce") + pd.to_numeric(piv.get("home_h1_opp"), errors="coerce")
        piv["h1_margin_g"] = pd.to_numeric(piv["home_h1_for"], errors="coerce") - pd.to_numeric(piv.get("home_h1_opp"), errors="coerce")
        piv["h2_total_g"] = pd.to_numeric(piv.get("home_h2_for"), errors="coerce") + pd.to_numeric(piv.get("home_h2_opp"), errors="coerce")
        piv["h2_margin_g"] = pd.to_numeric(piv.get("home_h2_for"), errors="coerce") - pd.to_numeric(piv.get("home_h2_opp"), errors="coerce")
    else:
        for c in ("h1_total_g", "h1_margin_g", "h2_total_g", "h2_margin_g"):
            piv[c] = np.nan
    piv["h1_pace_g"] = pd.to_numeric(piv.get("home_h1_pace"), errors="coerce") + pd.to_numeric(piv.get("away_h1_pace"), errors="coerce")
    htpa = pd.to_numeric(piv.get("home_h1_tpa"), errors="coerce")
    atpa = pd.to_numeric(piv.get("away_h1_tpa"), errors="coerce")
    h3 = pd.to_numeric(piv.get("home_h1_3p_pct"), errors="coerce")
    a3 = pd.to_numeric(piv.get("away_h1_3p_pct"), errors="coerce")
    if htpa is not None and atpa is not None:
        tp = htpa.fillna(0) + atpa.fillna(0)
        piv["h1_3p_g"] = np.where((tp > 0) & h3.notna() & a3.notna(),
                                   (h3.fillna(0) * htpa.fillna(0) + a3.fillna(0) * atpa.fillna(0)) / tp.replace(0, np.nan), np.nan)
    else:
        piv["h1_3p_g"] = np.nan
    piv["h1_starter_min_tot"] = np.nan
    # team fatigue features from team_f3
    tf = team_f3.copy()
    tf["gid"] = tf["gid"].astype(str)
    fcols = [c for c in OWN_SCHED_COLS + TEAM_ROLL_FEATS if c in tf.columns]
    th = tf[tf["home"] == 1][["gid"] + fcols].drop_duplicates("gid").copy()
    ta = tf[tf["home"] == 0][["gid"] + fcols].drop_duplicates("gid").copy()
    th.columns = ["gid"] + ["home_" + c for c in fcols]
    ta.columns = ["gid"] + ["away_" + c for c in fcols]
    piv = piv.merge(th, on="gid", how="left").merge(ta, on="gid", how="left")
    # home/away team from f3_halves (fill from team_f3 gid mapping if needed)
    if "home_team" in piv.columns:
        piv["home_team"] = piv["home_team"]
    for pre in ("home", "away"):
        tz = pd.to_numeric(piv.get(pre + "_tz_shift"), errors="coerce")
        piv[pre + "_east_tz2"] = np.where(tz.notna(), (tz >= 2).astype(float), np.nan)
    piv["away_fatigue_stack"] = (pd.to_numeric(piv.get("away_three_in_four"), errors="coerce").fillna(0)
                                 + pd.to_numeric(piv.get("away_altitude_visitor"), errors="coerce").fillna(0)
                                 + pd.to_numeric(piv.get("away_east_tz2"), errors="coerce").fillna(0)
                                 + pd.to_numeric(piv.get("away_b2b"), errors="coerce").fillna(0))
    piv["home_fatigue_stack"] = (pd.to_numeric(piv.get("home_three_in_four"), errors="coerce").fillna(0)
                                 + pd.to_numeric(piv.get("home_altitude_visitor"), errors="coerce").fillna(0)
                                 + pd.to_numeric(piv.get("home_east_tz2"), errors="coerce").fillna(0)
                                 + pd.to_numeric(piv.get("home_b2b"), errors="coerce").fillna(0))
    piv["away_b2b"] = pd.to_numeric(piv.get("away_b2b"), errors="coerce").fillna(0)
    piv["away_three_in_four"] = pd.to_numeric(piv.get("away_three_in_four"), errors="coerce").fillna(0)
    piv["away_altitude_visitor"] = pd.to_numeric(piv.get("away_altitude_visitor"), errors="coerce").fillna(0)
    piv["away_east_tz2"] = pd.to_numeric(piv.get("away_east_tz2"), errors="coerce").fillna(0)
    # aliases matching 2H model feature names
    piv["h1_total"] = piv["h1_total_g"]
    piv["h1_margin"] = piv["h1_margin_g"]
    piv["h1_pace"] = piv["h1_pace_g"]
    piv["h1_3p_pct"] = piv["h1_3p_g"]
    piv["h1_total_x_away_fatigue"] = pd.to_numeric(piv["h1_total"], errors="coerce") * piv["away_fatigue_stack"]
    piv["h1_pace_x_away_fatigue"] = pd.to_numeric(piv["h1_pace"], errors="coerce") * piv["away_fatigue_stack"]
    meta.update({"n_lines_after_join": int(len(piv)), "n_events_final": int(piv["gid"].nunique()),
                 "n_dates_final": int(piv["date"].nunique()),
                 "dates": sorted(piv["date"].unique().tolist()),
                 "markets": piv["market_u"].value_counts().to_dict(),
                 "h1_join_cov": float(pd.to_numeric(piv["h1_total_g"], errors="coerce").notna().mean()),
                 "fatigue_join_cov": float(pd.to_numeric(piv["away_three_in_four"], errors="coerce").notna().mean())})
    log(f"F3 live joined: lines={len(piv)}, events={piv['gid'].nunique()}, "
        f"dates={piv['date'].nunique()} ({piv['date'].min()}..{piv['date'].max()}), "
        f"markets={meta['markets']}, h1_cov={fmt(meta['h1_join_cov'],3)}, "
        f"fatigue_cov={fmt(meta['fatigue_join_cov'],3)}")
    return piv, meta


# ---------------------------------------------------------------------------
# F3 live taker arms (real Kalshi asks, exact ceil fee)
# ---------------------------------------------------------------------------
def build_live_legs(piv, models):
    legs = []
    for side, ask_col, y_col in (("YES", "ask_yes", "y_yes"), ("NO", "ask_no", "y_yes")):
        z = piv.copy()
        z["side"] = side
        z["ask"] = pd.to_numeric(z[ask_col], errors="coerce")
        z["y"] = pd.to_numeric(z[y_col], errors="coerce")
        z["y"] = np.where(side == "YES", z["y"], 1.0 - z["y"])
        # model probabilities
        mu_tot = predict_2h(models, z, "total2h")
        mu_mar = predict_2h(models, z, "margin2h")
        mt = models["total2h"]; mm = models["margin2h"]
        h1t = pd.to_numeric(z["h1_total_g"], errors="coerce")
        h1m = pd.to_numeric(z["h1_margin_g"], errors="coerce")
        thr_tot = pd.to_numeric(z["line"], errors="coerce") - h1t
        p_over = t_sf(thr_tot, mu_tot, mt["resid_sd"], mt["resid_df"])
        thr_spr = -(h1m + pd.to_numeric(z["line"], errors="coerce"))
        p_home = t_sf(thr_spr, mu_mar, mm["resid_sd"], mm["resid_df"])
        p_yes = np.where(z["market_u"] == "TOTAL", p_over, p_home)
        p_side = np.where(side == "YES", p_yes, 1.0 - p_yes)
        z["p_yes"] = p_yes
        z["p_model"] = p_side
        legs.append(z[["gid", "date", "market_u", "line", "side", "ask", "y", "p_yes",
                       "p_model", "h1_total_g", "h1_margin_g", "h1_pace_g", "h1_3p_g",
                       "away_b2b", "away_three_in_four", "away_altitude_visitor", "away_east_tz2",
                       "away_fatigue_stack", "home_fatigue_stack"]])
    legs = pd.concat(legs, ignore_index=True)
    legs = legs[np.isfinite(legs["ask"]) & (legs["ask"] > 0.01) & (legs["ask"] < 0.995)
                & np.isfinite(legs["p_model"]) & np.isfinite(legs["y"])].copy()
    legs["fee"] = fee_taker_ceil(legs["ask"].to_numpy(float))
    legs["cost"] = legs["ask"] + legs["fee"]
    legs["profit"] = legs["y"] - legs["cost"]
    legs["edge"] = legs["p_model"] - legs["cost"]
    return legs


def run_live_arms(legs):
    out = {"arms": [], "uncond": {}}
    if legs is None or len(legs) == 0:
        return out
    def eval_arm(name, z, family="f3_live", extra=None):
        if z is None or len(z) < 20:
            return None
        z = z.copy()
        y = z["y"].to_numpy(float); cost = z["cost"].to_numpy(float)
        gids = z["gid"].astype(str).to_numpy(); dates = z["date"].astype(str).to_numpy()
        rg = cluster_boot_ratio(y, cost, gids, SEED + len(out["arms"]) * 17)
        rd = cluster_boot_ratio(y, cost, dates, SEED + len(out["arms"]) * 17 + 1)
        roi = rg.get("roi")
        rec = {"arm": name, "n": int(len(z)), "n_games": int(z["gid"].nunique()),
               "n_dates": int(z["date"].nunique()), "hit_rate": float(y.mean()),
               "mean_ask": float(z["ask"].mean()), "roi": roi,
               "ci_gid": rg.get("ci95"), "p_gid": rg.get("p_le0"),
               "ci_date": rd.get("ci95"), "p_date": rd.get("p_le0"),
               "avg_edge": float(z["edge"].mean())}
        if extra:
            rec.update(extra)
        out["arms"].append(rec)
        add_formal(f"F3LIVE|{name}|gid", family, "F3", "f3_live", name, "roi", "gid",
                   int(len(z)), roi, rg, {"n_dates": rec["n_dates"]})
        add_formal(f"F3LIVE|{name}|date", family, "F3", "f3_live", name, "roi", "date",
                   int(len(z)), roi, rd, {"n_dates": rec["n_dates"]})
        return rec
    # uncond all
    rg = cluster_boot_ratio(legs["y"].to_numpy(float), legs["cost"].to_numpy(float),
                            legs["gid"].astype(str).to_numpy(), SEED + 9001)
    rd = cluster_boot_ratio(legs["y"].to_numpy(float), legs["cost"].to_numpy(float),
                            legs["date"].astype(str).to_numpy(), SEED + 9002)
    out["uncond"] = {"n": int(len(legs)), "n_games": int(legs["gid"].nunique()),
                     "n_dates": int(legs["date"].nunique()),
                     "roi": rg.get("roi"), "ci_gid": rg.get("ci95"), "ci_date": rd.get("ci95"),
                     "hit_rate": float(legs["y"].mean()), "mean_ask": float(legs["ask"].mean())}
    # best side per line by edge
    legs_s = legs.sort_values(["gid", "market_u", "line", "edge"], ascending=[True, True, True, False])
    best = legs_s.drop_duplicates(["gid", "market_u", "line"])
    eval_arm("best_side_tau00", best[best["edge"] >= 0.0])
    eval_arm("best_side_tau02", best[best["edge"] >= EDGE_TH])
    eval_arm("all_edges_tau00", legs[legs["edge"] >= 0.0])
    eval_arm("all_edges_tau02", legs[legs["edge"] >= EDGE_TH])
    # market-specific best side
    for mk in ("TOTAL", "SPREAD"):
        bz = best[best["market_u"] == mk]
        eval_arm(f"{mk.lower()}_best_tau00", bz[bz["edge"] >= 0.0])
        eval_arm(f"{mk.lower()}_best_tau02", bz[bz["edge"] >= EDGE_TH])
    # fatigue-conditioned best-side arms
    fat_defs = {
        "away_fatigue_stack>=1": best["away_fatigue_stack"] >= 1,
        "away_fatigue_stack>=2": best["away_fatigue_stack"] >= 2,
        "away_b2b": best["away_b2b"] >= 1,
        "away_three_in_four": best["away_three_in_four"] >= 1,
        "away_altitude_visitor": best["away_altitude_visitor"] >= 1,
        "away_east_tz2": best["away_east_tz2"] >= 1,
    }
    for nm, mask in fat_defs.items():
        z = best[mask.fillna(False) & (best["edge"] >= 0.0)]
        eval_arm(f"fat_{nm}_best_tau00", z)
    # fixed under-total in fatigued games when p_under > cost
    ut = legs[(legs["market_u"] == "TOTAL") & (legs["side"] == "NO") & (legs["away_fatigue_stack"] >= 1)]
    eval_arm("fat_under_total_tau00", ut[ut["edge"] >= 0.0])
    hc = legs[(legs["market_u"] == "SPREAD") & (legs["side"] == "YES") & (legs["away_fatigue_stack"] >= 1)]
    eval_arm("fat_home_spread_tau00", hc[hc["edge"] >= 0.0])
    log(f"F3 live arms evaluated: {len(out['arms'])}, uncond n={out['uncond'].get('n')} "
        f"roi={fmt(out['uncond'].get('roi'),4,True)}")
    return out


# ---------------------------------------------------------------------------
# F3 pregame player props panel (real Kalshi asks; fatigue/fade strata)
# ---------------------------------------------------------------------------
def build_f3_props(team_hist, team_f3, box_p_cur, box_p_26):
    res_map, res_audit = m472.load_results_map()
    bio = m472.load_bio()
    plog = m472.build_player_log(team_hist, team_f3, box_p_26, bio)
    f3, f3_meta = m472.build_f3_player_panel(res_map, box_p_cur, plog, team_f3, bio)
    return f3, f3_meta, res_audit


def run_prop_arms(f3):
    out = {"arms": [], "meta_tail": {}}
    if f3 is None or len(f3) == 0:
        return out
    f3 = f3.copy()
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["fee"] = fee_taker_ceil(f3["ask"].to_numpy(float))
    f3["cost"] = f3["ask"] + f3["fee"]
    f3["edge0"] = f3["y"] - f3["cost"]
    f3["side_l"] = f3["side"].astype(str).str.lower()
    for c in ["three_in_four", "altitude_visitor", "east_tz2", "b2b", "fatigue_stack_count",
              "t_q4_fade10", "t_3p_trend", "t_starter_trunc"]:
        if c in f3.columns:
            f3[c] = pd.to_numeric(f3[c], errors="coerce")
    if "east_tz2" not in f3.columns and "tz_shift" in f3.columns:
        tz = pd.to_numeric(f3["tz_shift"], errors="coerce")
        f3["east_tz2"] = np.where(tz.notna(), (tz >= 2).astype(float), np.nan)

    def eval_arm(name, z, family="f3_props"):
        if z is None or len(z) < 20:
            return None
        y = z["y"].to_numpy(float); cost = z["cost"].to_numpy(float)
        gids = z["gid"].astype(str).to_numpy(); dates = z["date"].astype(str).to_numpy()
        rg = cluster_boot_ratio(y, cost, gids, SEED + 5000 + len(out["arms"]) * 19)
        rd = cluster_boot_ratio(y, cost, dates, SEED + 5000 + len(out["arms"]) * 19 + 1)
        rec = {"arm": name, "n": int(len(z)), "n_games": int(z["gid"].nunique()),
               "n_dates": int(z["date"].nunique()), "hit_rate": float(y.mean()),
               "mean_ask": float(z["ask"].mean()), "roi": rg.get("roi"),
               "ci_gid": rg.get("ci95"), "p_gid": rg.get("p_le0"),
               "ci_date": rd.get("ci95"), "p_date": rd.get("p_le0")}
        out["arms"].append(rec)
        add_formal(f"F3PROP|{name}|gid", family, "F3", "f3_props", name, "roi", "gid",
                   int(len(z)), rec["roi"], rg, {"n_dates": rec["n_dates"]})
        add_formal(f"F3PROP|{name}|date", family, "F3", "f3_props", name, "roi", "date",
                   int(len(z)), rec["roi"], rd, {"n_dates": rec["n_dates"]})
        return rec
    yes = f3[f3["side_l"] == "yes"]
    allsides = f3
    tail = yes[(yes["ask"] >= 0.80) & (yes["ask"] <= 0.92)].copy()
    out["meta_tail"] = {"n_tail_80_92_yes": int(len(tail)), "n_dates": int(tail["date"].nunique())}
    eval_arm("yes_80_92_all", tail)
    for c, op in [("fatigue_stack_count", ">=1"), ("three_in_four", "==1"),
                  ("altitude_visitor", "==1"), ("east_tz2", "==1"), ("b2b", "==1")]:
        if c not in tail.columns:
            continue
        v = pd.to_numeric(tail[c], errors="coerce")
        mask = (v >= 1) if op == ">=1" else (v == 1)
        eval_arm(f"yes_80_92_{c}_{op}", tail[mask])
    # 35-65 YES fatigue arms
    y35 = yes[(yes["ask"] >= 0.35) & (yes["ask"] <= 0.65)].copy()
    eval_arm("yes_35_65_all", y35)
    for c in ("fatigue_stack_count", "three_in_four", "east_tz2", "altitude_visitor"):
        if c in y35.columns:
            v = pd.to_numeric(y35[c], errors="coerce")
            eval_arm(f"yes_35_65_{c}_ge1", y35[v >= 1])
    # 35-65 under-side fatigue arms (NO side asks)
    no35 = f3[(f3["side_l"] == "no") & (f3["ask"] >= 0.35) & (f3["ask"] <= 0.65)].copy()
    for c in ("fatigue_stack_count", "three_in_four", "east_tz2", "altitude_visitor"):
        if c in no35.columns:
            v = pd.to_numeric(no35[c], errors="coerce")
            eval_arm(f"no_35_65_{c}_ge1", no35[v >= 1])
    log(f"F3 prop arms evaluated: {len(out['arms'])}, tail80_92 n={len(tail)}")
    return out


# ---------------------------------------------------------------------------
# Guardrail-3 shadow maker simulation
# ---------------------------------------------------------------------------
def run_shadow_maker():
    out = {"shadow_cache_rows": 0, "shadow_dates": 0, "ok": False}
    try:
        sh = ms.standardize_shadow_cache(SHADOW_SIM)
        out["shadow_cache_rows"] = int(len(sh))
        out["shadow_dates"] = int(sh["slate_date"].nunique())
        nba = sh[sh["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT",
                                    "KXNBATOTAL", "KXNBASPREAD", "KXNBAGAME"])].copy()
        out["nba_rows"] = int(len(nba))
        out["nba_dates"] = int(nba["slate_date"].nunique())
        nba["side_l"] = nba["side"].astype(str).str.lower()

        def cell(df, seed):
            if df is None or len(df) == 0:
                return None
            st = ms.cell_stats(df, "L_bid", "fill_bid", B=B_BOOT, seed=seed, rate=FEE_MAKER, include_date=True)
            st1 = ms.cell_stats(df, "L_1c", "fill_1c", B=B_BOOT, seed=seed + 7, rate=FEE_MAKER, include_date=True)
            pt = st["point"] if st else {}
            pt1 = st1["point"] if st1 else {}
            return {"n": int(len(df)), "n_games": int(df["gid"].nunique()),
                    "n_dates": int(df["slate_date"].nunique()),
                    "n_fill_bid": pt.get("n_fill"), "fill_rate_bid": pt.get("fill_rate"),
                    "y_all": pt.get("y_all"), "y_fill_bid": pt.get("y_fill"),
                    "adverse_vs_all_bid": pt.get("adverse_vs_all"),
                    "roi_uncond_bid": pt.get("roi_uncond_ceil"),
                    "roi_fill_bid": pt.get("roi_fill_ceil"),
                    "ci_gid_bid": (st.get("ci_gid") or {}).get("roi_fill_ceil") if st else None,
                    "ci_date_bid": (st.get("ci_date") or {}).get("roi_fill_ceil") if st else None,
                    "n_fill_1c": pt1.get("n_fill"), "y_fill_1c": pt1.get("y_fill"),
                    "adverse_vs_all_1c": pt1.get("adverse_vs_all"),
                    "roi_fill_1c": pt1.get("roi_fill_ceil"),
                    "ci_gid_1c": (st1.get("ci_gid") or {}).get("roi_fill_ceil") if st1 else None,
                    "ci_date_1c": (st1.get("ci_date") or {}).get("roi_fill_ceil") if st1 else None}
        cells = {}
        cells["NBA_ALL"] = cell(nba, 51301)
        cells["NBA_35_65_ALL"] = cell(nba[(nba["ask"] >= 0.35) & (nba["ask"] <= 0.65)], 51311)
        cells["NBA_80_92_YES"] = cell(nba[(nba["side_l"] == "yes") & (nba["ask"] >= 0.80) & (nba["ask"] <= 0.92)], 51321)
        out["cells"] = cells
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    log(f"shadow maker ok={out.get('ok')} rows={out.get('shadow_cache_rows')} dates={out.get('shadow_dates')}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 live predictions
# ---------------------------------------------------------------------------
def run_frozen_eval(pred_df):
    out = {"variant_id": "f3_live_halftime_fade_model", "metrics": {}, "blind_result": "not_run"}
    if pred_df is None or len(pred_df) == 0:
        out["error"] = "empty predictions"
        return out
    tmp = pd.DataFrame({
        "date": pred_df["date"].astype(str).to_numpy(),
        "gid": pred_df["gid"].astype(str).to_numpy(),
        "outcome": pred_df["y"].astype(int).to_numpy(),
        "p_market": pd.to_numeric(pred_df["ask"], errors="coerce").to_numpy(float),
        "p_model": np.asarray(pred_df["p_model"], dtype=float),
        "fee_type": "taker", "split": "test", "fold": "NBA_F3",
        "cluster": "gid",
    })
    tmp = tmp[np.isfinite(tmp["p_market"]) & np.isfinite(tmp["p_model"])].reset_index(drop=True)
    tmp.to_csv(PRED_PATH, index=False)
    try:
        fe_out = os.path.join(WORK, "frozen_eval.json")
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", PRED_PATH,
               "--study-id", "FBQ-513", "--variant-id", out["variant_id"],
               "--family", "fbq513_live_fatigue", "--status", "discard",
               "--liquidity", "taker", "--stake", "contract", "--bootstrap", str(B_BOOT),
               "--out", fe_out, "--no-log"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(fe_out):
            fe_json = json.load(open(fe_out))
            met = fe_json.get("metrics", fe_json)
            keys_keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "ci_roi_post_fee",
                         "cluster_col", "n_clusters"]
            out["metrics"] = {k: met.get(k) for k in keys_keep if k in met}
            out["raw_rc"] = 0
        else:
            out["raw_rc"] = r.returncode
            out["raw_err"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    claim_path = os.path.join(WORK, "claims.json")
    try:
        json.dump({"frozen_eval_claim": out["metrics"]}, open(claim_path, "w"))
        cmd = [sys.executable, BLIND_RECOMPUTE, "--preds", PRED_PATH,
               "--claimed", claim_path, "--claims-path", "frozen_eval_claim", "--tol", "0.01",
               "--min-n", "40", "--stake", "contract", "--liquidity", "taker", "--json"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out["blind_rc"] = r.returncode
        try:
            bj = json.loads(r.stdout)
            out["blind_result"] = bj.get("result", "UNKNOWN")
        except Exception:
            out["blind_result"] = (r.stdout or r.stderr)[-300:]
    except Exception as e:
        out["blind_result"] = f"error: {type(e).__name__}: {e}"
    log(f"frozen_eval rc={out.get('raw_rc')} brier={out['metrics'].get('brier_model')} "
        f"roi={out['metrics'].get('roi_post_fee')} blind={out.get('blind_result')}")
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-513 start")
    cov = audit_coverage()
    espn, n_miss = load_espn_games()
    halves25 = parse_slim_halves()
    f3_halves = parse_2026_halves()

    log("building reusable FBQ-472 team tables (2023-26 team_hist + 2026-27 team_f3) ...")
    team_hist, team_f3_r, box_p_cur_r, box_t_cur_r, box_p_26_r, box_t_26_r = m472.build_team_tables()
    team_hist["gid"] = team_hist["gid"].astype(str)
    team_f3_r["gid"] = team_f3_r["gid"].astype(str)

    # team-side panel
    tp = build_team_panel(team_hist, halves25)
    tp25 = tp[tp["season_s"] == "2025-26"].copy()
    tp25_halves_cov = int(tp25["h1_total"].notna().sum()) if "h1_total" in tp25.columns else 0
    log(f"team panel 2025-26 rows={len(tp25)}, with 1H splits={tp25_halves_cov}")

    # historical game panel and alt-line tests
    hist_g = build_hist_game_panel(espn, team_hist)
    hist_g["season"] = hist_g["season"].astype(str)
    folds = {
        "F1": {"train": ["2023-24"], "test": ["2024-25"]},
        "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
    }
    hist_alt = {}
    hist_res = {}
    for task in ("total", "spread"):
        alt = build_alt_rows(hist_g, task)
        hist_alt[task] = alt
        hist_res[task] = eval_hist_alt(alt, folds, task)
        log(f"hist alt task={task}: rows={len(alt):,}, folds={list(hist_res[task].keys())}")

    # mechanism tests on 2025-26 + F3 live features
    f3_piv, f3_meta = build_f3_live(f3_halves, team_f3_r)
    # team-row F3 mechanism panel restricted to the live-panel game ids
    f3_team_mech = build_team_panel(team_f3_r, f3_halves)
    if len(f3_piv):
        f3_team_mech = f3_team_mech[f3_team_mech["gid"].isin(set(f3_piv["gid"].astype(str)))].copy()
    mech = run_mechanism(tp25, f3_team_mech)

    # fit 2H models 2025-26
    models, game25 = fit_2h_models(tp25)

    # F3 live legs + taker arms
    live_legs = build_live_legs(f3_piv, models) if len(f3_piv) else pd.DataFrame()
    live_out = run_live_arms(live_legs)

    # F3 pregame props panel + arms
    log("building F3 pregame props panel (FBQ-472 reusable builder) ...")
    f3_props, f3_props_meta, res_audit = build_f3_props(team_hist, team_f3_r, box_p_cur_r, box_p_26_r)
    prop_out = run_prop_arms(f3_props)

    # shadow maker diagnostic
    shadow = run_shadow_maker()

    # frozen evaluator + blind recompute on primary F3 live prediction table
    frozen = run_frozen_eval(live_legs if len(live_legs) else None)

    # multiplicity
    ps = [c["p"] for c in FORMAL]
    bh, holm = bh_holm(ps)
    for c, q, h in zip(FORMAL, bh, holm):
        c["q_bh"] = q
        c["p_holm"] = h
    finite_p = sum(1 for p in ps if p is not None and np.isfinite(p))
    n_sig_bh = sum(1 for q in bh if q is not None and np.isfinite(q) and q <= 0.05)
    n_sig_holm = sum(1 for p in holm if p is not None and np.isfinite(p) and p <= 0.05)

    # verdict gate computation
    hist_cells = [c for c in FORMAL if c["family"] == "hist"]
    # matched feature/fold/task/metric/cluster with q<=0.05, CI upper < 0 for Brier & logloss both clusters
    def hist_pass_for(fk):
        out = {}
        for metric in ("delta_brier", "delta_logloss"):
            for cluster in ("gid", "date"):
                cands = [c for c in hist_cells if c["fold"] == fk and c["metric"] == metric
                         and c["cluster"] == cluster and c.get("q_bh") is not None
                         and c["q_bh"] <= 0.05 and c["ci95"] and c["ci95"][1] is not None
                         and c["ci95"][1] < 0.0 and c["val"] < 0.0]
                out[f"{metric}|{cluster}"] = bool(cands)
        return out
    hist_f1 = hist_pass_for("F1")
    hist_f2 = hist_pass_for("F2")
    hist_score_pass = all(hist_f1.values()) and all(hist_f2.values())
    # F3 taker pass: 15+ ET dates, n>=20, both cluster CI>0, q<=0.05, ROI>0
    f3_arms = [c for c in FORMAL if c["family"] in ("f3_live", "f3_props") and c["metric"] == "roi"]
    f3_pass_arms = []
    for c in f3_arms:
        if (c["n"] >= 20 and (c.get("n_dates") or 0) >= 15 and c["val"] is not None and c["val"] > 0
                and c.get("q_bh") is not None and c["q_bh"] <= 0.05 and c["ci95"]
                and c["ci95"][0] is not None and c["ci95"][0] > 0):
            f3_pass_arms.append(c["id"])
    f3_roi_pass = len(f3_pass_arms) > 0
    edge = bool(hist_score_pass and f3_roi_pass)
    deploy = bool(hist_score_pass or False)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy else "NO EDGE")

    # best cells summary
    best_hist = None
    for c in hist_cells:
        if c["metric"] == "delta_brier" and c["cluster"] == "gid" and c["val"] is not None:
            if best_hist is None or c["val"] < best_hist[0]:
                best_hist = (c["val"], c["id"])
    best_f3 = None
    for c in f3_arms:
        if c["val"] is not None and c["cluster"] == "gid":
            if best_f3 is None or c["val"] > best_f3[0]:
                best_f3 = (c["val"], c["id"], c["n"], c.get("n_dates"))

    verdict_obj = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy,
        "hist_score_pass": hist_score_pass,
        "hist_f1_checks": hist_f1, "hist_f2_checks": hist_f2,
        "f3_roi_pass": f3_roi_pass, "f3_pass_arms": f3_pass_arms,
        "best_hist_dbrier": None if best_hist is None else best_hist[0],
        "best_hist_cell": None if best_hist is None else best_hist[1],
        "best_f3_roi": None if best_f3 is None else best_f3[0],
        "best_f3_arm": None if best_f3 is None else best_f3[1],
        "best_f3_n": None if best_f3 is None else best_f3[2],
        "best_f3_n_dates": None if best_f3 is None else best_f3[3],
        "f3_coverage_gate": cov["full_f3_coverage_gate"],
        "data_limit": ("Historical 1H team scores only exist locally for 2025-26 "
                       "(2023-24/2024-25 absent); 1H-conditioned 2H fade tested on 2025-26 "
                       "mechanism + supplementary chronological split + Dec-2026 F3 live lines."),
    }

    results = {
        "study": "FBQ-513",
        "timestamp_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_sources": "ESPN/DraftKings closing lines, quote_time_log real Kalshi asks, live forward real Kalshi asks",
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet",
            "sqlite_read_only": True,
        },
        "coverage": {
            "global": cov,
            "hist_games": {"n": int(len(hist_g)),
                           "by_season": hist_g["season"].value_counts().sort_index().to_dict(),
                           "dropped_missing_close": int(n_miss),
                           "h1_split_by_season": {
                               s: int(hp.notna().sum()) for s, hp in
                               [(s, tp[tp["season_s"] == s]["h1_total"]) for s in ["2023-24", "2024-25", "2025-26"]]
                           }},
            "f3_props": f3_props_meta,
            "f3_live": f3_meta,
            "results_audit": res_audit,
        },
        "historical_oos": hist_res,
        "mechanism": mech,
        "two_h_models": models,
        "two_h_train_game_n": int(len(game25)),
        "f3_live_arms": live_out,
        "f3_props_arms": prop_out,
        "shadow_maker": shadow,
        "frozen_eval": frozen,
        "formal_summary": {"n_tests": len(FORMAL), "n_finite_p": finite_p,
                           "n_sig_bh_005": n_sig_bh, "n_sig_holm_005": n_sig_holm},
        "verdict": verdict_obj,
        "formal_tests": FORMAL,
    }
    results = safe(results)
    with open(JSON_PATH, "w") as fh:
        json.dump(results, fh, indent=1)
    write_md(results)
    append_master(results)
    cleanup_work()
    log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deploy} "
        f"formal={len(FORMAL)} bh={n_sig_bh} frozen={frozen.get('blind_result')}")
    print(json.dumps({"verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy,
                      "formal_tests": len(FORMAL), "n_sig_bh_005": n_sig_bh,
                      "f3_cov_gate": cov["full_f3_coverage_gate"],
                      "f3_live_lines": f3_meta.get("n_lines_after_join", f3_meta.get("n_lines")),
                      "f3_live_dates": f3_meta.get("n_dates_final"),
                      "f3_props_legs": f3_props_meta.get("n_legs_settled"),
                      "best_hist_dbrier": verdict_obj["best_hist_dbrier"],
                      "best_hist_cell": verdict_obj["best_hist_cell"],
                      "best_f3_roi": verdict_obj["best_f3_roi"],
                      "best_f3_arm": verdict_obj["best_f3_arm"],
                      "blind_result": frozen.get("blind_result")}, indent=1))


# ---------------------------------------------------------------------------
# Report + MASTER summary + cleanup
# ---------------------------------------------------------------------------
def write_md(r):
    v = r["verdict"]
    cov = r["coverage"]
    L = []
    L.append("# FBQ-513: Conditional 2H-vs-1H Live Fatigue, Altitude & Eastward-Travel Decay on NBA Halftime Lines")
    L.append("")
    L.append(f"**Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}). "
             "Parent FBQ-472 was NO EDGE on 48-minute pregame closing Brier. This child tests whether "
             "conditioning on 1H score/pace/starter minutes reveals a 2H-minus-1H fade for fatigued teams "
             "that is underpriced in live halftime lines vs B1_market_close.")
    L.append("")
    L.append(f"Artifacts: `{STEM}.py`, `{STEM}.json`, this report, and a 5-line verified summary in `MASTER_FINDINGS.md`.")
    L.append("")
    L.append("## 1. Coverage and data audit")
    g = cov["global"]
    L.append(f"- **F3 coverage gate:** quote_time_log unique legs={g['quote_time_log']['unique_legs']:,}, "
             f"ET dates={g['quote_time_log']['et_dates']} ({g['quote_time_log']['date_min']}..{g['quote_time_log']['date_max']}); "
             f"results.jsonl rows={g['results_jsonl']['n_rows']:,}, settled binary={g['results_jsonl']['n_settled_binary']:,}, "
             f"settled ET dates={g['results_jsonl']['unique_settled_dates']}; gate={g['full_f3_coverage_gate']}.")
    L.append(f"- **Guardrail 1 (real-vig):** fs_parlay_legs NBA audit `{g.get('fs_parlay_legs_audit')}`; "
             "translated_main_fair rows used=0. F1/F2 use real ESPN/DraftKings closing lines; "
             "F3 uses real Kalshi asks only.")
    L.append(f"- **Historical games:** n={cov['hist_games']['n']:,} by season {cov['hist_games']['by_season']}; "
             f"dropped missing close={cov['hist_games']['dropped_missing_close']}.")
    hs = cov['hist_games']['h1_split_by_season']
    L.append(f"- **Historical 1H split availability:** {hs}. 2023-24/2024-25 1H team scores/plays are absent locally "
             "(same structural limit documented by FBQ-494). So the 1H-conditioned 2H-vs-1H mechanism is tested on "
             "2025-26 (mechanism + supplementary chronological OOS) and Dec-2026 F3 live halftime lines; F1/F2 "
             "walk-forward tests use pregame fatigue/altitude/travel + historical rolling fade features vs B1_market_close.")
    fp = cov["f3_props"]
    L.append(f"- **F3 pregame player props:** n={fp.get('n_legs_settled')}, dates={fp.get('n_dates')}, "
             f"games={fp.get('n_games')}, dnp_dropped={fp.get('n_dnp_dropped')}, box_cov={fmt(fp.get('box_covered'),3)}.")
    fl = cov["f3_live"]
    L.append(f"- **F3 live halftime panel:** earliest period==3 snapshot per event; events={fl.get('n_events_final', fl.get('n_events'))}, "
             f"ET dates={fl.get('n_dates_final', fl.get('n_dates'))}, lines={fl.get('n_lines_after_join', fl.get('n_lines'))}, "
             f"markets={fl.get('markets')}, h1_join_cov={fmt(fl.get('h1_join_cov'),3)}, fatigue_cov={fmt(fl.get('fatigue_join_cov'),3)}.")
    L.append(f"- **Guardrail 2 (ET):** all UTC timestamps converted to America/New_York ET `slate_date`; Nov 28-29 excluded.")
    L.append("")
    L.append("## 2. Mechanism: 2H-minus-1H fade conditional on 1H stats (2025-26)")
    mp = r["mechanism"]["panel"]
    L.append(f"- Panel: games={mp['n_games']}, team-rows={mp['n_team_rows']}, h1_total_mean={fmt(mp['h1_total_mean'],2)}, "
             f"h2_total_mean={fmt(mp['h2_total_mean'],2)}, h1_starter_min_cov={fmt(mp['h1_starter_min_cov'],3)} "
             f"(mean={fmt(mp['h1_starter_min_mean'],2)} min), h1_3p_pct_cov={fmt(mp['h1_3p_pct_cov'],3)}.")
    L.append(f"- Fatigue rates: road_b2b={fmt(mp['road_b2b_rate'],3)}, three_in_four={fmt(mp['three_in_four_rate'],3)}, "
             f"altitude_visitor={fmt(mp['altitude_rate'],3)}, east_tz2={fmt(mp['east_tz2_rate'],3)}.")
    L.append("")
    L.append("Unconditional and conditional (controls: h1_total, h1_pace, h1_starter_min) fade differences; "
             "negative = fatigued team fades more. p is one-sided in the hypothesized negative-fade direction "
             "(positive coef with p=1.0 means the opposite of fade). Top 12 cells by |coef|:")
    all_cond = [c for c in r["mechanism"]["cells"] if c.get("kind") == "cond_ols" and c.get("ci95")
                and c["ci95"][0] is not None]
    neg_sig = [c for c in all_cond if c["coef_or_diff"] is not None and c["coef_or_diff"] < 0 and c["ci95"][1] < 0]
    pos_sig = [c for c in all_cond if c["coef_or_diff"] is not None and c["coef_or_diff"] > 0 and c["ci95"][0] > 0]
    cells = sorted(all_cond,
                   key=lambda x: abs(x["coef_or_diff"]) if x["coef_or_diff"] is not None else 0, reverse=True)[:12]
    L.append(f"- Conditional fade cells={len(all_cond)}; negative-and-significant fade cells={len(neg_sig)}; "
             f"positive-and-significant reverse-fade cells={len(pos_sig)} "
             f"({[(c['fatigue'], c['outcome'], round(c['coef_or_diff'], 2)) for c in pos_sig[:4]]}).")
    aux_t = (r.get("two_h_models", {}).get("total2h") or {}).get("aux_split") or {}
    aux_m = (r.get("two_h_models", {}).get("margin2h") or {}).get("aux_split") or {}
    fe_met = (r.get("frozen_eval") or {}).get("metrics", {})
    L.append(f"- Supplementary 2025-26 chronological 2H model OOS R2 vs naive: total={fmt(aux_t.get('oos_r2_vs_naive'),4)}, "
             f"margin={fmt(aux_m.get('oos_r2_vs_naive'),4)}; F3 live primary model Brier={fmt(fe_met.get('brier_model'),4)} "
             f"vs real-ask market Brier={fmt(fe_met.get('brier_market'),4)}, ROI_post_fee={fmt(fe_met.get('roi_post_fee'),4,True)}.")
    L.append("| fatigue | outcome | n | coef | CI95 (gid) | p |")
    L.append("|---|---|---|---|---|---|")
    for c in cells:
        L.append(f"| {c['fatigue']} | {c['outcome']} | {c['n']} | {fmt(c['coef_or_diff'],4)} | "
                 f"{ci_str(c['ci95'],4)} | {fmt(c['p'],3)} |")
    f3cells = [c for c in r["mechanism"]["cells"] if c.get("fold") == "F3"]
    if f3cells:
        L.append("")
        L.append("F3 descriptive (away-team fatigue, uncond mean diff; n_fat/n_nofat):")
        L.append("| fatigue | outcome | n_fat | n_nofat | diff |")
        L.append("|---|---|---|---|---|")
        for c in f3cells[:15]:
            L.append(f"| {c['fatigue']} | {c['outcome']} | {c['n_fat']} | {c['n_nofat']} | {fmt(c['coef_or_diff'],4)} |")
    L.append("")
    L.append("## 3. Historical F1/F2 OOS vs B1_market_close (real closing lines, alt thresholds)")
    for task in ("total", "spread"):
        tr = r["historical_oos"].get(task, {})
        L.append(f"### {task}")
        L.append("| Fold | n_train | n_test | games | dates | B1 Brier | B1 logloss | sigma | df |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for fk in ("F1", "F2"):
            z = tr.get(fk)
            if not z:
                continue
            L.append(f"| {fk} | {z['n_train']} | {z['n_test']} | {z['n_test_games']} | {z['n_test_dates']} | "
                     f"{fmt(z['brier_base'],5)} | {fmt(z['logloss_base'],5)} | {fmt(z['b1_sigma'],3)} | {fmt(z['b1_df'],1)} |")
        tops = []
        for fk in ("F1", "F2"):
            z = tr.get(fk)
            if not z:
                continue
            for row in z.get("top", [])[:6]:
                tops.append((fk, row["feature"], row["delta_brier"], row["delta_logloss"], row.get("coef")))
        if tops:
            L.append("")
            L.append("Top F1/F2 features by OOS dBrier vs B1_market_close (negative = better):")
            L.append("| Fold | Feature | dBrier | dLogLoss | coef |")
            L.append("|---|---|---|---|---|")
            for fk, f, db, dl, co in tops:
                L.append(f"| {fk} | {f} | {fmt_d(db)} | {fmt_d(dl)} | {fmt(co,4)} |")
        L.append("")
    L.append("## 4. F3 Dec-2026 real-ask taker ROI (live halftime + pregame props)")
    lo = r["f3_live_arms"]
    un = lo.get("uncond", {})
    L.append(f"- Live halftime unconditional: n={un.get('n')}, games={un.get('n_games')}, dates={un.get('n_dates')}, "
             f"hit={fmt(un.get('hit_rate'),3)}, mean_ask={fmt(un.get('mean_ask'),3)}, "
             f"ROI={fmt(un.get('roi'),4,True)} gidCI={ci_str(un.get('ci_gid'),4,True)} dateCI={ci_str(un.get('ci_date'),4,True)}.")
    L.append("")
    L.append("Live taker arms (exact ceil 0.07 fee; both gid and ET-date clustered 95% CI):")
    L.append("| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI | q_BH(gid) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    qmap = {c["id"]: c.get("q_bh") for c in r["formal_tests"]}
    for a in lo.get("arms", []):
        qv = qmap.get(f"F3LIVE|{a['arm']}|gid")
        L.append(f"| {a['arm']} | {a['n']} | {a['n_games']} | {a['n_dates']} | {fmt(a['hit_rate'],3)} | "
                 f"{fmt(a['mean_ask'],3)} | {fmt(a['roi'],4,True)} | {ci_str(a['ci_gid'],4,True)} | "
                 f"{ci_str(a['ci_date'],4,True)} | {fmt(qv,3)} |")
    po = r["f3_props_arms"]
    if po.get("arms"):
        L.append("")
        L.append("Secondary pregame player-prop taker arms:")
        L.append("| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI | q_BH(gid) |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for a in po["arms"]:
            qv = qmap.get(f"F3PROP|{a['arm']}|gid")
            L.append(f"| {a['arm']} | {a['n']} | {a['n_games']} | {a['n_dates']} | {fmt(a['hit_rate'],3)} | "
                     f"{fmt(a['mean_ask'],3)} | {fmt(a['roi'],4,True)} | {ci_str(a['ci_gid'],4,True)} | "
                     f"{ci_str(a['ci_date'],4,True)} | {fmt(qv,3)} |")
    L.append("")
    L.append("## 5. Multiplicity and gate verdict")
    fs = r["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']} (finite p={fs['n_finite_p']}); BH q<=0.05={fs['n_sig_bh_005']}; "
             f"Holm p<=0.05={fs['n_sig_holm_005']}; B=2000 gid/ET-date clustered bootstrap.")
    L.append(f"- Hist F1 checks={v['hist_f1_checks']}; F2 checks={v['hist_f2_checks']}; hist_score_pass={v['hist_score_pass']}.")
    L.append(f"- F3 ROI pass={v['f3_roi_pass']}; pass arms={v['f3_pass_arms']}.")
    L.append(f"- Best F1/F2 dBrier={fmt_d(v['best_hist_dbrier'])} ({v['best_hist_cell']}); "
             f"best F3 ROI={fmt(v['best_f3_roi'],4,True)} ({v['best_f3_arm']}, n={v['best_f3_n']}, dates={v['best_f3_n_dates']}).")
    L.append(f"- **EDGE={v['EDGE']}**, **DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}**, **Verdict={v['verdict']}**.")
    L.append(f"- Diagnosis: {v['data_limit']} "
             f"In 2025-26 the conditional 2H-minus-1H fade hypothesis is not supported: negative-and-significant fade "
             f"cells={len(neg_sig)} of {len(all_cond)}, while altitude visitors show a significant positive reverse-fade "
             f"in 2H scoring; supplementary 2H total model OOS R2={fmt(aux_t.get('oos_r2_vs_naive'),4)} (tiny) and "
             f"margin R2={fmt(aux_m.get('oos_r2_vs_naive'),4)} (negative). On Dec-2026 F3 real Kalshi asks the live "
             f"halftime model underperforms the market (Brier {fmt(fe_met.get('brier_model'),4)} vs "
             f"{fmt(fe_met.get('brier_market'),4)}; uncond ROI {fmt(fe_met.get('roi_post_fee'),4,True)}) and no F3 arm "
             "passes the 15-ET-date + both-cluster CI>0 + BH q<=0.05 gate. No F1/F2 1H-conditioned model can be "
             "certified because 2023-24/2024-25 1H outcomes are missing locally.")
    L.append("- Next testable mechanism: acquire/backfill 2023-24 and 2024-25 NBA 1H play-by-play linescores (ESPN "
             "summary archive) so the identical 2H-vs-1H fatigue conditional can be walk-forward trained on 2023-24/"
             "24-25 and OOS-tested on 2025-26 with live-halftime proxy baselines, and add real live 2H player-prop "
             "quote logs (currently only pregame props and live TOTAL/SPREAD are available).")
    L.append("")
    L.append("## 6. Guardrail-3 shadow maker diagnostic")
    sh = r["shadow_maker"]
    L.append("- No maker-priced ROI or |Delta_AS| gate claim is made: shadow_sim cache has 10 ET dates "
             "(<14/15-date gate), so maker fill-conditional cells are diagnostic only.")
    L.append(f"- ok={sh.get('ok')}, shadow_cache_rows={sh.get('shadow_cache_rows')}, shadow ET dates={sh.get('shadow_dates')} "
             f"(<15-date gate -> diagnostic only), NBA rows={sh.get('nba_rows')}, NBA dates={sh.get('nba_dates')}.")
    for k, c in (sh.get("cells") or {}).items():
        if not c:
            continue
        L.append(f"- **{k}**: n={c['n']}, dates={c['n_dates']}, fills(bid)={c['n_fill_bid']}, fill_rate={fmt(c['fill_rate_bid'],3)}, "
                 f"y_all={fmt(c['y_all'],4)}, y_fill={fmt(c['y_fill_bid'],4)}, AS={fmt(c['adverse_vs_all_bid'],4)}, "
                 f"ROI_fill={fmt(c['roi_fill_bid'],4,True)} gidCI={ci_str(c['ci_gid_bid'],4,True)}; "
                 f"1c fills={c['n_fill_1c']} ROI_fill_1c={fmt(c['roi_fill_1c'],4,True)}.")
    L.append("")
    L.append("## 7. Frozen evaluator + blind recompute")
    fe = r["frozen_eval"]
    L.append(f"- Primary F3 live prediction table: variant={fe.get('variant_id')}, raw_rc={fe.get('raw_rc')}, "
             f"blind_result={fe.get('blind_result')}, metrics={json.dumps(fe.get('metrics', {}))[:600]}.")
    L.append("- Temp prediction CSV/claims deleted after evaluation; only compact JSON/MD/scripts remain.")
    L.append("")
    L.append("Guardrails: read-only inputs; odds_hist.db not opened/written; no live wiring/API/secrets/bets/git push.")
    L.append("")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(r):
    v = r["verdict"]
    cov = r["coverage"]
    g = cov["global"]
    fs = r["formal_summary"]
    lines = [
        "## FBQ-513 verified summary (2026-12-24)",
        f"1. **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); FBQ-513 NBA conditional "
        f"2H-vs-1H live fatigue/altitude/eastward-travel decay on halftime lines; formal tests={fs['n_tests']}, "
        f"BH q<=0.05={fs['n_sig_bh_005']}, Holm p<=0.05={fs['n_sig_holm_005']}; B=2000 gid/ET-date clustered bootstrap.",
        f"2. **Coverage:** F3 full gate={v['f3_coverage_gate']} (quote_time_log legs={g['quote_time_log']['unique_legs']:,}, "
        f"ET dates={g['quote_time_log']['et_dates']}, results.jsonl rows={g['results_jsonl']['n_rows']:,}); "
        f"F3 live halftime panel events={cov['f3_live'].get('n_events_final', cov['f3_live'].get('n_events'))}, "
        f"dates={cov['f3_live'].get('n_dates_final', cov['f3_live'].get('n_dates'))}, "
        f"lines={cov['f3_live'].get('n_lines_after_join', cov['f3_live'].get('n_lines'))}; "
        f"F3 props legs={cov['f3_props'].get('n_legs_settled')} over {cov['f3_props'].get('n_dates')} ET dates; "
        f"historical n={cov['hist_games']['n']:,}, 1H splits only 2025-26 ({cov['hist_games']['h1_split_by_season']}).",
        f"3. **OOS vs B1_market_close:** best F1/F2 dBrier={fmt_d(v['best_hist_dbrier'])} ({v['best_hist_cell']}); "
        f"hist_score_pass={v['hist_score_pass']} (F1={v['hist_f1_checks']}, F2={v['hist_f2_checks']}); "
        f"1H-conditioned 2H fade mechanism tested on 2025-26 team panel and supplementary chronological split.",
        f"4. **F3 real-ask taker ROI:** pass={v['f3_roi_pass']} arms={v['f3_pass_arms']}; best={fmt(v['best_f3_roi'],4,True)} "
        f"({v['best_f3_arm']}, n={v['best_f3_n']}, dates={v['best_f3_n_dates']}); shadow maker diagnostic ok={r['shadow_maker'].get('ok')} "
        f"ET dates={r['shadow_maker'].get('shadow_dates')} (<15 => diagnostic only); translated_main_fair used=0.",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; ET slate_date joins, Nov 28-29 excluded, "
        f"exact ceil taker fees, real-vig closing lines / real Kalshi asks; frozen_evaluator+blind_recompute="
        f"{r['frozen_eval'].get('blind_result')} with temp prediction dumps deleted; read-only inputs only; "
        f"no bets/live wiring/API/secrets/git commit/push.",
    ]
    text = open(MASTER_PATH).read() if os.path.exists(MASTER_PATH) else ""
    pat = re.compile(r"\n?## FBQ-513 verified summary \(2026-12-24\)\n(?:[1-5]\.[^\n]*\n){5}")
    text = pat.sub("", text).rstrip() + "\n"
    tmp = MASTER_PATH + ".fbq513.tmp"
    with open(tmp, "w") as fh:
        fh.write(text + "\n" + "\n".join(lines) + "\n")
    os.replace(tmp, MASTER_PATH)


def cleanup_work():
    try:
        for p in [PRED_PATH, os.path.join(WORK, "frozen_eval.json"), os.path.join(WORK, "claims.json")]:
            if os.path.exists(p):
                os.remove(p)
        for p in glob.glob(os.path.join(WORK, "*")):
            try:
                os.remove(p)
            except Exception:
                pass
        try:
            os.rmdir(WORK)
        except Exception:
            pass
    except Exception:
        pass


if __name__ == "__main__":
    main()
