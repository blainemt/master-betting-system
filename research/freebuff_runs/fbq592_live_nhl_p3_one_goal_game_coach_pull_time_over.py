#!/usr/bin/env python3
"""FBQ-592 - Live in-game NHL P3 1-goal game (10:00..4:00 left) x coach
empty-net pull-time aggressiveness -> live alt-total OVER & favorite -1.5.

Research only: zero live wiring, zero bets/API/secrets, zero SQLite writes.
Read-only local PBP cache / box scores / quote_time_log parquet / pickles.
Writes only compact JSON/MD report + 5-line MASTER_FINDINGS append.
"""
import os, re, sys, json, time, math, gzip, glob, importlib.util, subprocess, warnings
from datetime import datetime
from bisect import bisect_right
import numpy as np
import pandas as pd
import duckdb

warnings.filterwarnings("ignore")
T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq592_live_nhl_p3_one_goal_game_coach_pull_time_over"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
PBP_GLOB = os.path.join(ROOT, "research", "nightly_deep_2026-12-04", "nhl_pbp_cache", "*.json.gz")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
GAMES_ANALYSIS = os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl")
CAPTURE_GLOB = os.path.join(ROOT, "research", "live_game", "capture", "2026-12-*.jsonl")
BATCH_GLOB = os.path.join(ROOT, "research", "live_game", "capture", "joined_ladder", "batches_2026-12-*.jsonl")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
M463_PATH = os.path.join(HERE, "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.py")
MAKER_SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
SETTLED_JSONS = [
    os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", "m_KXNHLTOTAL_settled.json"),
    os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", "m_KXNHLSPREAD_settled.json"),
    os.path.join(ROOT, "research", "nhl", "cos050_cos051_2026-12-22", "m_KXNHLSPREAD_settled.json"),
]
TMP_PREDS = os.path.join(HERE, "_fbq592_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq592_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq592_tmp_claim.json")

STUDY = "FBQ-592"
SEED = 592
B_BOOT = 2000
K_SHRINK = 15.0
LAM_RIDGE = 20.0
MIN_CELL = 20
MIN_DATES = 15
SPREAD_MAX = 0.05
ET = "America/New_York"
BAD_MMDD = {"11-28", "11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
         "NJ": "NJD", "ARI": "UTA"}
KALSHI_CODE_MAP = {
    "ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CAR": "CAR", "CBJ": "CBJ",
    "CGY": "CGY", "CHI": "CHI", "COL": "COL", "DAL": "DAL", "DET": "DET",
    "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
    "NJ": "NJD", "NSH": "NSH", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
    "PHI": "PHI", "PIT": "PIT", "SEA": "SEA", "SJ": "SJS", "STL": "STL",
    "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
    "WPG": "WPG", "WSH": "WSH",
}
PBP_TO_KALSHI = {v: k for k, v in KALSHI_CODE_MAP.items()}
BANDS = [("35_70", 0.35, 0.70), ("ALL_VALID", 0.05, 0.95)]
PRIMARY_BAND = "35_70"


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m463 = _load_mod("fbq463_mod", M463_PATH)
sim = _load_mod("maker_fill_simulator", MAKER_SIM_PATH)
safe = m463.safe
fee_taker_ceil = m463.fee_taker_ceil
boot_mean = m463.boot_mean
boot_ratio = m463.boot_ratio
add_formal = m463.add_formal
apply_multiplicity = m463.apply_multiplicity
_json_clean = m463._json_clean
_fmt = m463._fmt
_ci = m463._ci


def norm_team(x):
    s = str(x or "").strip().upper()
    return ALIAS.get(s, s)


def parse_clock(t):
    try:
        s = str(t)
        if ":" in s:
            m, sec = s.split(":")
            return int(m) * 60 + int(float(sec))
        return int(float(s))
    except Exception:
        return None


def utc_to_et_date(ts):
    try:
        t = pd.Timestamp(ts)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return str(t.tz_convert(ET).date())
    except Exception:
        return None


def utc_to_et_dt(ts):
    try:
        t = pd.Timestamp(ts)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t.tz_convert(ET)
    except Exception:
        return pd.NaT


def logit_p(p):
    p = np.clip(np.asarray(p, dtype=float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def fit_logit(X, y, lam=LAM_RIDGE):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    X, y = X[ok], y[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1] if X.ndim == 2 else 0),
                "sd": np.ones(X.shape[1] if X.ndim == 2 else 0)}
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    w = np.zeros(Z.shape[1] + 1)
    if len(np.unique(y)) < 2:
        p = float(np.mean(y))
        w[0] = math.log(max(p, 1e-4) / max(1 - p, 1e-4))
        return {"w": w, "mu": mu, "sd": sd}
    for _ in range(30):
        z = np.clip(w[0] + Z @ w[1:], -20.0, 20.0)
        p = sigmoid(z)
        g = np.empty_like(w)
        g[0] = np.mean(p - y)
        g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1.0 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = np.mean(W)
        H[0, 1:] = W @ Z / n
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_logit(mod, X):
    X = np.asarray(X, dtype=float)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    z = np.clip(mod["w"][0] + Z @ mod["w"][1:], -20.0, 20.0)
    return sigmoid(z)


def fit_offset_logit(X, y, offset, lam=LAM_RIDGE):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    ok = np.isfinite(y) & np.isfinite(offset) & np.isfinite(X).all(axis=1)
    X, y, offset = X[ok], y[ok], offset[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1] if X.ndim == 2 else 0),
                "sd": np.ones(X.shape[1] if X.ndim == 2 else 0)}
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    w = np.zeros(Z.shape[1] + 1)
    if len(np.unique(y)) < 2:
        return {"w": w, "mu": mu, "sd": sd}
    for _ in range(30):
        z = np.clip(offset + w[0] + Z @ w[1:], -20.0, 20.0)
        p = sigmoid(z)
        g = np.empty_like(w)
        g[0] = np.mean(p - y)
        g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1.0 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = np.mean(W)
        H[0, 1:] = W @ Z / n
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_offset_logit(mod, X, offset):
    X = np.asarray(X, dtype=float)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    z = np.asarray(offset, dtype=float) + mod["w"][0] + Z @ mod["w"][1:]
    return sigmoid(np.clip(z, -20.0, 20.0))


def diff_stats(y, pb, pm, gid, date, seed_off=0):
    y = np.asarray(y, dtype=float)
    pb = np.clip(np.asarray(pb, dtype=float), 0.005, 0.995)
    pm = np.clip(np.asarray(pm, dtype=float), 0.005, 0.995)
    ok = np.isfinite(y) & np.isfinite(pb) & np.isfinite(pm)
    y, pb, pm = y[ok], pb[ok], pm[ok]
    gid = pd.Series(gid).astype(str).to_numpy()[ok] if len(pd.Series(gid)) == len(ok) else np.array(gid, dtype=object)
    date = pd.Series(date).astype(str).to_numpy()[ok] if len(pd.Series(date)) == len(ok) else np.array(date, dtype=object)
    n = len(y)
    if n == 0:
        return {"n": 0, "dBrier": None, "dLogLoss": None,
                "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "n_games": 0, "n_dates": 0,
                "brier_b1": None, "brier_model": None, "ll_b1": None, "ll_model": None}
    db = (y - pb) ** 2 - (y - pm) ** 2
    llb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    llm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    dl = llb - llm
    bg = boot_mean(db, gid, B=B_BOOT, seed=SEED + 11 + seed_off)
    bd = boot_mean(db, date, B=B_BOOT, seed=SEED + 13 + seed_off)
    lg = boot_mean(dl, gid, B=B_BOOT, seed=SEED + 17 + seed_off)
    ld = boot_mean(dl, date, B=B_BOOT, seed=SEED + 19 + seed_off)
    return {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "brier_b1": float(np.mean((y - pb) ** 2)),
        "brier_model": float(np.mean((y - pm) ** 2)),
        "ll_b1": float(np.mean(llb)), "ll_model": float(np.mean(llm)),
        "dBrier": float(np.mean(db)), "dLogLoss": float(np.mean(dl)),
        "ci_gid": bg.get("ci95"), "ci_date": bd.get("ci95"),
        "p_gid": bg.get("p"), "p_date": bd.get("p"),
        "ci_gid_ll": lg.get("ci95"), "ci_date_ll": ld.get("ci95"),
        "p_gid_ll": lg.get("p"), "p_date_ll": ld.get("p"),
    }


def add_diff_formal(tests, cid_prefix, family, fold, y, pb, pm, gid, date, extra=None, seed_off=0):
    ds = diff_stats(y, pb, pm, gid, date, seed_off=seed_off)
    if ds["n"] <= 0:
        return ds
    ex = dict(extra or {})
    ex.update({"n_games": ds["n_games"], "n_dates": ds["n_dates"]})
    add_formal(tests, cid_prefix + "|dBrier", family, fold, "dBrier",
               ds["dBrier"], ds["ci_gid"], ds["ci_date"], ds["p_gid"], ds["p_date"],
               ds["n"], ds["n"], ex)
    add_formal(tests, cid_prefix + "|dLogLoss", family, fold, "dLogLoss",
               ds["dLogLoss"], ds["ci_gid_ll"], ds["ci_date_ll"],
               ds["p_gid_ll"], ds["p_date_ll"], ds["n"], ds["n"], ex)
    return ds


def roi_stats(y, ask, gid, date, seed_off=0):
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    fee = fee_taker_ceil(ask)
    profit = y - (ask + fee)
    cost = ask + fee
    ok = np.isfinite(y) & np.isfinite(ask) & (ask > 0) & (ask < 1)
    y, ask, fee, profit, cost = y[ok], ask[ok], fee[ok], profit[ok], cost[ok]
    gid_all = pd.Series(gid).astype(str).to_numpy()
    date_all = pd.Series(date).astype(str).to_numpy()
    gid = gid_all[ok] if len(gid_all) == len(ok) else np.array(gid, dtype=object)[ok]
    date = date_all[ok] if len(date_all) == len(ok) else np.array(date, dtype=object)[ok]
    n = len(y)
    if n == 0 or cost.sum() <= 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "n_games": 0, "n_dates": 0,
                "hit": None, "mean_ask": None, "mean_fee": None}
    rg = boot_ratio(profit, cost, gid, B=B_BOOT, seed=SEED + 23 + seed_off)
    rd = boot_ratio(profit, cost, date, B=B_BOOT, seed=SEED + 29 + seed_off)
    return {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "roi": float(profit.sum() / cost.sum()),
        "ci_gid": rg.get("ci95"), "ci_date": rd.get("ci95"),
        "p_gid": rg.get("p_le0"), "p_date": rd.get("p_le0"),
        "hit": float(y.mean()), "mean_ask": float(ask.mean()),
        "mean_fee": float(fee.mean()),
    }


# ---------------------------------------------------------------------------
# PBP parser: states, team-game traits, team names
# ---------------------------------------------------------------------------
def parse_pbp():
    log("parsing multi-season NHL PBP cache (read-only gz json)...")
    fs = sorted(glob.glob(PBP_GLOB))
    states, tg_rows = [], []
    team_names = {}
    for f in fs:
        base = os.path.basename(f)
        try:
            yr = int(base[:4])
        except Exception:
            continue
        if yr not in (2023, 2024, 2025, 2026):
            continue
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        gid = str(d.get("id") or base.split(".")[0])
        date = str(d.get("gameDate") or "")[:10]
        if not date:
            continue
        sn = int(d.get("season") or 0)
        season = {20232024: "2023-24", 20242025: "2024-25",
                  20252026: "2025-26", 20262027: "2026-27"}.get(sn)
        ht = d.get("homeTeam") or {}
        at = d.get("awayTeam") or {}
        home, away = norm_team(ht.get("abbrev")), norm_team(at.get("abbrev"))
        if not home or not away or not season:
            continue
        for t in (ht, at):
            ab = norm_team(t.get("abbrev"))
            pn = (t.get("placeName") or {}).get("default", "")
            cn = (t.get("commonName") or {}).get("default", "")
            team_names[ab] = (pn, cn)
        plays = d.get("plays") or []
        if not plays:
            continue
        plays = sorted(plays, key=lambda x: (int(x.get("period") or 0),
                                             int(x.get("sortOrder") or 0),
                                             parse_clock(x.get("time")) or 0))
        hs = 0
        as_ = 0
        cum = dict(sog=0, missed=0, blocked=0, hits=0, gives=0, takes=0,
                   fo=0, pens=0, plays=0)
        p3 = dict(sog=0, goals=0, plays=0)
        p3_team_goals = {home: 0, away: 0}
        last_goal_tsec = None
        last_goal_side = None
        opp, pulled, fpr = {}, {}, {}
        en_for, en_against, ea_gf = {}, {}, {}
        for p in plays:
            per = int(p.get("period") or 0)
            tsec = parse_clock(p.get("time"))
            if tsec is None:
                continue
            rem = (1200.0 - float(tsec)) if per == 3 else None
            typ = str(p.get("type") or p.get("typeDescKey") or "")
            sc = str(p.get("situationCode") or "")
            ph, pa = p.get("homeScore"), p.get("awayScore")
            pre_h, pre_a = hs, as_
            if ph is not None and pa is not None:
                post_h, post_a = int(ph), int(pa)
            else:
                post_h, post_a = pre_h, pre_a
            diff = pre_h - pre_a
            if per == 3 and rem is not None and 240.0 <= rem <= 600.0 and abs(diff) == 1:
                lead_home = diff > 0
                lead_team = home if lead_home else away
                trail_team = away if lead_home else home
                trail_pulled, lead_pulled, sd, trail_pp, trail_sh, lead_pp = 0.0, 0.0, 0.0, 0, 0, 0
                if len(sc) == 4:
                    away_g = sc[0] == "0"
                    away_sk = int(sc[1])
                    home_sk = int(sc[2])
                    home_g = sc[3] == "0"
                    if lead_home:
                        t_g, l_g = away_g, home_g
                        t_sk, l_sk = away_sk, home_sk
                    else:
                        t_g, l_g = home_g, away_g
                        t_sk, l_sk = home_sk, away_sk
                    trail_pulled = int(t_g)
                    lead_pulled = int(l_g)
                    sd = float(t_sk - l_sk)
                    trail_pp = int(t_sk > l_sk)
                    trail_sh = int(t_sk < l_sk)
                    lead_pp = int(l_sk > t_sk)
                total = pre_h + pre_a
                elapsed = 2400.0 + float(tsec)
                states.append(dict(
                    gid=gid, date=date, season=season, home=home, away=away,
                    tsec=float(tsec), rem=float(rem), pre_h=pre_h, pre_a=pre_a,
                    cur_total=float(total), diff=diff, lead_home=int(lead_home),
                    trail_team=trail_team, lead_team=lead_team, sit=sc,
                    trail_pulled=trail_pulled, lead_pulled=lead_pulled,
                    skater_diff_trail=sd, trail_pp=trail_pp, trail_sh=trail_sh,
                    lead_pp=lead_pp,
                    last_goal_age=(float(tsec) - last_goal_tsec) if last_goal_tsec is not None else 600.0,
                    last_goal_lead=(1 if last_goal_side == "lead" else 0) if last_goal_side is not None else -1,
                    p3_goals=p3["goals"], p3_sog=p3["sog"], p3_plays=p3["plays"],
                    p3_lead_goals=p3_team_goals.get(lead_team, 0),
                    p3_trail_goals=p3_team_goals.get(trail_team, 0),
                    cum_sog=cum["sog"], cum_missed=cum["missed"],
                    cum_blocked=cum["blocked"], cum_hits=cum["hits"],
                    cum_gives=cum["gives"], cum_takes=cum["takes"],
                    cum_fo=cum["fo"], cum_pens=cum["pens"],
                    cum_plays=cum["plays"],
                    sot_rate=cum["sog"] / max(elapsed, 1.0) * 60.0,
                    play_rate=cum["plays"] / max(elapsed, 1.0) * 60.0,
                ))
            if per == 3 and len(sc) == 4 and abs(diff) in (1, 2):
                if diff > 0:
                    trail, lead = away, home
                    trail_digit = sc[0]
                else:
                    trail, lead = home, away
                    trail_digit = sc[3]
                margin = abs(diff)
                opp[(trail, margin)] = 1
                if trail_digit == "0":
                    pulled[(trail, margin)] = 1
                    if (trail, margin) not in fpr:
                        fpr[(trail, margin)] = float(rem)
                    if typ == "goal":
                        if diff > 0 and post_h > pre_h:
                            en_for[lead] = en_for.get(lead, 0) + 1
                            en_against[trail] = en_against.get(trail, 0) + 1
                        elif diff < 0 and post_a > pre_a:
                            en_for[lead] = en_for.get(lead, 0) + 1
                            en_against[trail] = en_against.get(trail, 0) + 1
                        elif diff > 0 and post_a > pre_a:
                            ea_gf[trail] = ea_gf.get(trail, 0) + 1
                        elif diff < 0 and post_h > pre_h:
                            ea_gf[trail] = ea_gf.get(trail, 0) + 1
            if per == 3 and typ == "goal" and (post_h + post_a) > (pre_h + pre_a):
                scoring = home if post_h > pre_h else away
                p3_team_goals[scoring] = p3_team_goals.get(scoring, 0) + 1
                lead_before = home if diff > 0 else away
                last_goal_side = "lead" if scoring == lead_before else "trail"
                last_goal_tsec = float(tsec)
            cum["plays"] += 1
            if typ in ("shot-on-goal", "goal"):
                cum["sog"] += 1
            elif typ == "missed-shot":
                cum["missed"] += 1
            elif typ == "blocked-shot":
                cum["blocked"] += 1
            elif typ == "hit":
                cum["hits"] += 1
            elif typ == "giveaway":
                cum["gives"] += 1
            elif typ == "takeaway":
                cum["takes"] += 1
            elif typ == "faceoff":
                cum["fo"] += 1
            elif typ == "penalty":
                cum["pens"] += 1
            if per == 3:
                p3["plays"] += 1
                if typ in ("shot-on-goal", "goal"):
                    p3["sog"] += 1
                if typ == "goal":
                    p3["goals"] += 1
            hs, as_ = post_h, post_a
        gf_h, gf_a = hs, as_
        sog_h = int(pd.to_numeric(ht.get("sog"), errors="coerce") or 0)
        sog_a = int(pd.to_numeric(at.get("sog"), errors="coerce") or 0)
        for team, oppt, hflag, gf, ga, sf, sa in [
                (home, away, 1, gf_h, gf_a, sog_h, sog_a),
                (away, home, 0, gf_a, gf_h, sog_a, sog_h)]:
            opp1 = int((team, 1) in opp)
            opp2 = int((team, 2) in opp)
            pull1 = int((team, 1) in pulled)
            pull2 = int((team, 2) in pulled)
            fpr1 = fpr.get((team, 1), np.nan) if pull1 else np.nan
            fpr2 = fpr.get((team, 2), np.nan) if pull2 else np.nan
            tg_rows.append(dict(
                gid=gid, date=date, season=season, team=team, opp=oppt,
                home=hflag, opp1=opp1, pull1=pull1,
                fpr1=fpr1, early1=int(pull1 and np.isfinite(fpr1) and fpr1 >= 120.0),
                opp2=opp2, pull2=pull2,
                fpr2=fpr2, early2=int(pull2 and np.isfinite(fpr2) and fpr2 >= 120.0),
                en_for=float(en_for.get(team, 0)),
                en_against=float(en_against.get(team, 0)),
                ea_gf=float(ea_gf.get(team, 0)),
                gf=float(gf), ga=float(ga), sog_f=float(sf), sog_a=float(sa),
            ))
    st = pd.DataFrame(states)
    if len(st):
        st = st.drop_duplicates(["gid", "tsec", "pre_h", "pre_a"]).reset_index(drop=True)
        st["date"] = st["date"].astype(str)
        st["date_int"] = st["date"].str.replace("-", "").astype(int)
    tg = pd.DataFrame(tg_rows)
    if len(tg):
        tg["date_int"] = tg["date"].str.replace("-", "").astype(int)
    log(f"PBP parsed: states={len(st):,} games={st['gid'].nunique() if len(st) else 0} "
        f"teamgames={len(tg):,} teams={tg['team'].nunique() if len(tg) else 0}")
    return st, tg, team_names


# ---------------------------------------------------------------------------
# Causal team traits / rolling lookup (strictly before date)
# ---------------------------------------------------------------------------
class TraitLookup:
    def __init__(self, tg):
        self.tg = tg.copy()
        self._tcache, self._rcache, self._lcache = {}, {}, {}
        cols = ["opp1", "pull1", "fpr1", "early1", "opp2", "pull2", "fpr2",
                "early2", "en_for", "en_against", "ea_gf"]
        self.cols = cols
        rows = []
        for (team, d), z in self.tg.groupby(["team", "date_int"]):
            rec = {"team": team, "date_int": int(d), "n_games": float(len(z))}
            for c in cols:
                rec[c] = float(np.nansum(z[c].to_numpy(float)))
            rows.append(rec)
        self.daily = pd.DataFrame(rows).sort_values(["team", "date_int"]).reset_index(drop=True)
        self.team_lookup = {}
        for team, z in self.daily.groupby("team"):
            z = z.sort_values("date_int")
            self.team_lookup[team] = {
                "dates": z["date_int"].to_numpy(np.int64),
                "cum": {c: z[c].cumsum().to_numpy(float) for c in cols + ["n_games"]},
            }
        lg = self.daily.groupby("date_int")[cols + ["n_games"]].sum().sort_index()
        self.lg_dates = lg.index.to_numpy(np.int64)
        self.lg_cum = {c: lg[c].cumsum().to_numpy(float) for c in cols + ["n_games"]}
        # rolling last-10 games per team (by game date, strict < date)
        rolls = {}
        for team, z in self.tg.sort_values(["team", "date_int", "gid"]).groupby("team"):
            arrs = {}
            for c in ["gf", "ga", "sog_f", "sog_a"]:
                pref = np.concatenate([[0.0], np.cumsum(z[c].to_numpy(float))])
                arrs[c] = pref
            rolls[team] = {"dates": z["date_int"].to_numpy(np.int64), "pref": arrs}
        self.roll_lookup = rolls
        # league average rolling feature values per date (for fallback)
        self._lcache_roll = {}

    def league_prior(self, d):
        d = int(d)
        if d in self._lcache:
            return self._lcache[d]
        idx = int(np.searchsorted(self.lg_dates, d, side="left")) - 1
        if idx < 0:
            res = {"pull_rate1": 0.55, "pull_rate2": 0.65, "fpr_mean1": 380.0,
                   "fpr_mean2": 430.0, "early_rate1": 0.18, "early_rate2": 0.12,
                   "en_for": 0.02, "en_against": 0.02, "ea_gf": 0.004,
                   "n_games": 0.0, "pull_aggr": 0.0}
        else:
            c = {k: float(self.lg_cum[k][idx]) for k in self.cols + ["n_games"]}
            n = max(c["n_games"], 1.0)
            res = {
                "pull_rate1": c["pull1"] / max(c["opp1"], 1e-9) if c["opp1"] > 0 else 0.55,
                "pull_rate2": c["pull2"] / max(c["opp2"], 1e-9) if c["opp2"] > 0 else 0.65,
                "fpr_mean1": c["fpr1"] / max(c["pull1"], 1e-9) if c["pull1"] > 0 else 380.0,
                "fpr_mean2": c["fpr2"] / max(c["pull2"], 1e-9) if c["pull2"] > 0 else 430.0,
                "early_rate1": c["early1"] / max(c["pull1"], 1e-9) if c["pull1"] > 0 else 0.18,
                "early_rate2": c["early2"] / max(c["pull2"], 1e-9) if c["pull2"] > 0 else 0.12,
                "en_for": c["en_for"] / n, "en_against": c["en_against"] / n,
                "ea_gf": c["ea_gf"] / n, "n_games": n,
            }
            res["pull_aggr"] = -(res["fpr_mean1"] - 380.0) / 100.0
        self._lcache[d] = res
        return res

    def team_trait(self, team, d):
        key = (team, int(d))
        if key in self._tcache:
            return self._tcache[key]
        base = self.league_prior(d)
        arr = self.team_lookup.get(team)
        if arr is None:
            res = dict(base)
            self._tcache[key] = res
            return res
        idx = int(np.searchsorted(arr["dates"], int(d), side="left")) - 1
        if idx < 0:
            res = dict(base)
            self._tcache[key] = res
            return res
        c = {k: float(arr["cum"][k][idx]) for k in self.cols + ["n_games"]}
        n = max(c["n_games"], 0.0)
        res = {
            "n_games": n,
            "pull_rate1": (c["pull1"] + K_SHRINK * base["pull_rate1"]) / (c["opp1"] + K_SHRINK),
            "pull_rate2": (c["pull2"] + K_SHRINK * base["pull_rate2"]) / (c["opp2"] + K_SHRINK),
            "fpr_mean1": (c["fpr1"] + K_SHRINK * base["fpr_mean1"]) / (c["pull1"] + K_SHRINK),
            "fpr_mean2": (c["fpr2"] + K_SHRINK * base["fpr_mean2"]) / (c["pull2"] + K_SHRINK),
            "early_rate1": (c["early1"] + K_SHRINK * base["early_rate1"]) / (c["pull1"] + K_SHRINK),
            "early_rate2": (c["early2"] + K_SHRINK * base["early_rate2"]) / (c["pull2"] + K_SHRINK),
            "en_for": (c["en_for"] + K_SHRINK * base["en_for"]) / (n + K_SHRINK),
            "en_against": (c["en_against"] + K_SHRINK * base["en_against"]) / (n + K_SHRINK),
            "ea_gf": (c["ea_gf"] + K_SHRINK * base["ea_gf"]) / (n + K_SHRINK),
        }
        res["pull_aggr"] = -(res["fpr_mean1"] - base["fpr_mean1"]) / 100.0
        self._tcache[key] = res
        return res

    def rolling(self, team, d):
        key = (team, int(d))
        if key in self._rcache:
            return self._rcache[key]
        arr = self.roll_lookup.get(team)
        if arr is None:
            res = {k: np.nan for k in ["gf10", "ga10", "sogf10", "soga10"]}
            res["pace10"] = np.nan
            self._rcache[key] = res
            return res
        idx = int(np.searchsorted(arr["dates"], int(d), side="left"))
        lo = max(0, idx - 10)
        n = idx - lo
        if n <= 0:
            res = {k: np.nan for k in ["gf10", "ga10", "sogf10", "soga10"]}
            res["pace10"] = np.nan
            self._rcache[key] = res
            return res
        res = {}
        for k, col in [("gf10", "gf"), ("ga10", "ga"), ("sogf10", "sog_f"), ("soga10", "sog_a")]:
            pref = arr["pref"][col]
            res[k] = float((pref[idx] - pref[lo]) / n)
        res["pace10"] = 0.5 * (res["sogf10"] + res["soga10"])
        self._rcache[key] = res
        return res


TRAIT_COLS = ["pull_rate1", "pull_rate2", "fpr_mean1", "fpr_mean2",
              "early_rate1", "early_rate2", "en_for", "en_against",
              "ea_gf", "pull_aggr"]
ROLL_COLS = ["gf10", "ga10", "sogf10", "soga10", "pace10"]


def attach_side_traits(df, lookup, prefix, team_col, date_int_col="date_int"):
    keys = list(dict.fromkeys(zip(df[team_col].astype(str),
                                  df[date_int_col].astype(int))))
    trm = {k: lookup.team_trait(k[0], k[1]) for k in keys}
    rlm = {k: lookup.rolling(k[0], k[1]) for k in keys}
    ks = list(zip(df[team_col].astype(str), df[date_int_col].astype(int)))
    for c in TRAIT_COLS:
        df[prefix + c] = [trm[k].get(c, np.nan) for k in ks]
    for c in ROLL_COLS:
        df[prefix + c] = [rlm[k].get(c, np.nan) for k in ks]
    return df


# ---------------------------------------------------------------------------
# Box scores (ET slate_date, final scores)
# ---------------------------------------------------------------------------
def parse_nhl_box():
    rows = []
    for f in sorted(glob.glob(BOX_GLOB)):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st_utc = o.get("startTimeUTC")
        if not st_utc or not o.get("homeTeam") or not o.get("awayTeam"):
            continue
        dt_et = utc_to_et_dt(st_utc)
        if pd.isna(dt_et):
            continue
        h, a = o["homeTeam"], o["awayTeam"]
        if h.get("score") is None or a.get("score") is None:
            continue
        if not h.get("abbrev") or not a.get("abbrev"):
            continue
        rows.append(dict(
            gid=str(o.get("id")), date=str(dt_et.date()),
            date_game=str(o.get("gameDate") or "")[:10],
            start_time_utc=str(st_utc),
            team_h=norm_team(h.get("abbrev")), team_a=norm_team(a.get("abbrev")),
            home_score=float(h.get("score")), away_score=float(a.get("score")),
        ))
    g = pd.DataFrame(rows)
    if len(g):
        g["total"] = g["home_score"] + g["away_score"]
        g["margin"] = g["home_score"] - g["away_score"]
        g["date_int"] = g["date"].str.replace("-", "").astype(int)
        g["event_code"] = pd.to_datetime(g["date"]).dt.strftime("%y%b%d").str.upper() + g["team_h"] + g["team_a"]
        g["event_code2"] = pd.to_datetime(g["date"]).dt.strftime("%y%b%d").str.upper() + g["team_a"] + g["team_h"]
    log(f"box scores parsed: {len(g)} games ({g['date'].min() if len(g) else None}..{g['date'].max() if len(g) else None})")
    return g


def map_gk_to_game(gk, by_pair, valid_codes):
    code = str(gk).split("|")[-1]
    m = re.match(r"(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", code)
    if not m:
        return None
    try:
        dt = datetime.strptime(m.group(1), "%y%b%d").date()
    except Exception:
        return None
    rest = m.group(2)
    for i in range(2, len(rest) - 1):
        a, b = rest[:i], rest[i:]
        if a in valid_codes and b in valid_codes:
            pair = frozenset({KALSHI_CODE_MAP.get(a, norm_team(a)),
                              KALSHI_CODE_MAP.get(b, norm_team(b))})
            gr = by_pair.get((str(dt), pair))
            if gr is not None:
                return gr
    return None


# ---------------------------------------------------------------------------
# Global F3 coverage + quote_time_log panels (pregame + live anchors)
# ---------------------------------------------------------------------------
def build_f3_quote_panel():
    log("querying quote_time_log Dec-2026 panels + global coverage audit...")
    files = sorted(glob.glob(QTL_GLOB))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    n_res, res_dates = 0, set()
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=min(res_dates) if res_dates else None,
                           date_max=max(res_dates) if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
    )
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                                      ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(game_id) game_id, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(game_start_utc) game_start_utc,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    # anchors: KXNHLGAME + KXNHLTOTAL pregame tickers per game for live capture games
    qanch = f"""
        WITH base AS (
            SELECT ticker, series, line, game_key, game_id, yes_sub_title,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                                      ORDER BY abs(minutes_to_tip-60), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNHLGAME','KXNHLTOTAL') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(line) line, max(game_key) gk, max(game_id) game_id,
               max(yes_sub_title) sub, max(sd) sd,
               max(minutes_to_tip) mtt, max(yes_bid) yb, max(yes_ask) ya,
               max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    adf = con.execute(qanch).df()
    con.close()
    for c in ["line", "yb", "ya", "nb", "na", "mtt"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
        if c in adf.columns:
            adf[c] = pd.to_numeric(adf[c], errors="coerce")
    qdf["sd"] = qdf["sd"].astype(str)
    adf["sd"] = adf["sd"].astype(str)
    qdf = qdf[(qdf["sd"] >= "2026-12-01") & (qdf["sd"] <= "2026-12-31")].copy()
    qdf = qdf[~qdf["sd"].str[5:10].isin(BAD_MMDD)].copy()
    adf = adf[(adf["sd"] >= "2026-12-01") & (adf["sd"] <= "2026-12-31")].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf["fair_mid_yes"] = 0.5 * (qdf["mid_yes"] + (1.0 - qdf["mid_no"]))
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)
              & (qdf["yb"] >= 0) & (qdf["nb"] >= 0)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    adf["sp_yes"] = adf["ya"] - adf["yb"]
    adf["sp_no"] = adf["na"] - adf["nb"]
    adf["mid_yes"] = (adf["yb"] + adf["ya"]) / 2.0
    adf["mid_no"] = (adf["nb"] + adf["na"]) / 2.0
    adf["fair_mid_yes"] = 0.5 * (adf["mid_yes"] + (1.0 - adf["mid_no"]))
    adf = adf[(adf["sp_yes"] >= -1e-9) & (adf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (adf["sp_no"] >= -1e-9) & (adf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (adf["ya"] > 0) & (adf["ya"] < 1) & (adf["na"] > 0) & (adf["na"] < 1)].copy()
    log(f"F3 ticker panel rows={len(qdf):,} games={qdf['gk'].nunique()} dates={qdf['sd'].nunique()} "
        f"coverage_gate={full_gate}; anchors rows={len(adf):,} games={adf['game_id'].nunique()}")
    return qdf, coverage, adf


def load_settled():
    settled = {}
    for p in SETTLED_JSONS:
        if not os.path.exists(p):
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        arr = d if isinstance(d, list) else d.get("markets", [])
        for m in arr:
            if m.get("result") in ("yes", "no") and m.get("ticker"):
                settled[str(m["ticker"])] = m
    return settled


def build_f3_pregame(f3_tick, gm_raw, lookup):
    log("mapping F3 pregame tickers to box outcomes + traits...")
    g = gm_raw.copy()
    by_pair = {}
    for r in g.itertuples(index=False):
        by_pair[(str(r.date), frozenset({r.team_h, r.team_a}))] = r
    valid_codes = set(KALSHI_CODE_MAP.keys())
    rows = []
    unmatched = 0
    for r in f3_tick.itertuples(index=False):
        gr = map_gk_to_game(r.gk, by_pair, valid_codes)
        if gr is None:
            unmatched += 1
            continue
        rows.append((r.ticker, str(gr.gid), str(gr.date), str(gr.team_h), str(gr.team_a),
                     float(gr.home_score), float(gr.away_score), float(gr.total), float(gr.margin)))
    mp = pd.DataFrame(rows, columns=["ticker", "gid_map", "date_map", "team_h_map", "team_a_map",
                                     "home_score_map", "away_score_map", "total_map", "margin_map"])
    f3 = f3_tick.merge(mp, on="ticker", how="left")
    if unmatched:
        log(f"WARNING F3 ticker game map unmatched={unmatched}")
    f3["gid"] = f3["gid_map"]
    f3["date"] = f3["date_map"]
    f3 = f3[f3["gid"].notna()].copy()
    f3["date_int"] = f3["date"].str.replace("-", "").astype(int)

    def ticker_team(t):
        s = str(t).split("-")[-1]
        s = re.sub(r"\d+$", "", s)
        return KALSHI_CODE_MAP.get(s, norm_team(s))

    f3["ticker_team"] = np.where(f3["market"] == "spread", f3["ticker"].map(ticker_team), "")
    f3["side_is_home"] = np.where(
        (f3["market"] == "spread") & (f3["ticker_team"] == f3["team_h_map"]), 1.0,
        np.where((f3["market"] == "spread") & (f3["ticker_team"] == f3["team_a_map"]), 0.0, np.nan))
    y_total_yes = (f3["total_map"] > f3["line"]).astype(float)
    team_margin = np.where(f3["side_is_home"] == 1.0, f3["margin_map"], -f3["margin_map"])
    y_spread_yes = (team_margin > f3["line"]).astype(float)
    f3["y_yes"] = np.where(f3["market"] == "total", y_total_yes, y_spread_yes)
    f3["team_margin"] = team_margin
    # main total line per game (line whose fair mid closest to 0.5) for line_rel feature
    tot = f3[f3["market"] == "total"].copy()
    tot["dmid"] = (tot["fair_mid_yes"] - 0.5).abs()
    main_line = tot.sort_values(["gid", "dmid"]).groupby("gid")["line"].first().to_dict()
    f3["close_tot"] = f3["gid"].map(main_line).fillna(6.5)
    # traits and rolling
    attach_side_traits(f3, lookup, "h_", "team_h_map")
    attach_side_traits(f3, lookup, "a_", "team_a_map")
    # settlement validation
    settled = load_settled()
    val = {"panel_total": {"n": 0, "agree": 0}, "panel_spread": {"n": 0, "agree": 0},
           "all_mapped_total": {"n": 0, "agree": 0}, "all_mapped_spread": {"n": 0, "agree": 0}}
    for r in f3.itertuples(index=False):
        m = settled.get(str(r.ticker))
        if m is None or not np.isfinite(r.y_yes):
            continue
        key = "panel_total" if r.market == "total" else "panel_spread"
        val[key]["n"] += 1
        val[key]["agree"] += int((str(m.get("result")) == "yes") == bool(int(r.y_yes)))
    # broader validation over settled ticks mapped to box games
    for t, m in settled.items():
        if not (t.startswith("KXNHLTOTAL-") or t.startswith("KXNHLSPREAD-")):
            continue
        ev = str(m.get("event_ticker", ""))
        mm = re.match(r"(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", ev.split("-", 1)[-1])
        if not mm:
            continue
        try:
            dt = datetime.strptime(mm.group(1), "%y%b%d").date()
        except Exception:
            continue
        rest = mm.group(2)
        pair = None
        for i in range(2, len(rest) - 1):
            a, b = rest[:i], rest[i:]
            if a in valid_codes and b in valid_codes:
                pair = frozenset({KALSHI_CODE_MAP.get(a, norm_team(a)),
                                  KALSHI_CODE_MAP.get(b, norm_team(b))})
                break
        if pair is None:
            continue
        gr = by_pair.get((str(dt), pair))
        if gr is None:
            continue
        line = pd.to_numeric(m.get("floor_strike"), errors="coerce")
        if not np.isfinite(line):
            continue
        if t.startswith("KXNHLTOTAL"):
            y = int((gr.home_score + gr.away_score) > line)
            key = "all_mapped_total"
        else:
            team = KALSHI_CODE_MAP.get(re.sub(r"\d+$", "", t.split("-")[-1]),
                                       norm_team(re.sub(r"\d+$", "", t.split("-")[-1])))
            if team not in (gr.team_h, gr.team_a):
                continue
            margin = (gr.home_score - gr.away_score) if team == gr.team_h else (gr.away_score - gr.home_score)
            y = int(margin > line)
            key = "all_mapped_spread"
        val[key]["n"] += 1
        val[key]["agree"] += int((str(m.get("result")) == "yes") == bool(y))
    for k in val:
        val[k]["rate"] = safe(val[k]["agree"] / val[k]["n"]) if val[k]["n"] > 0 else None
    log(f"F3 pregame mapped tickers={len(f3):,} games={f3['gid'].nunique()} dates={f3['date'].nunique()} "
        f"unmatched={unmatched}; settlement={val}")
    return f3, val


# ---------------------------------------------------------------------------
# Historical games + states
# ---------------------------------------------------------------------------
def load_hist_games():
    ga = pd.read_pickle(GAMES_ANALYSIS)
    ga["gid"] = ga["gid"].astype(str)
    cols = ["gid", "season", "team_h", "team_a", "total", "margin", "close_tot",
            "close_p_over", "close_p_ml"]
    ga = ga[[c for c in cols if c in ga.columns]].copy()
    ga = ga.rename(columns={"season": "season_s"})
    ga["date"] = pd.to_datetime(ga["gid"].astype(str).str[:4].map(lambda y: y), errors="coerce").dt.strftime("%Y-%m-%d")
    # games_analysis may lack date; read from PBP/box later by gid if available
    if "date" not in ga.columns or ga["date"].isna().all():
        pass
    return ga


def attach_hist_state_features(st, lookup):
    st = st.copy()
    st["rem_n"] = st["rem"] / 600.0
    st["logit_pover"] = logit_p(st["close_p_over"])
    st["logit_pml"] = logit_p(st["close_p_ml"])
    st["total_rel"] = st["cur_total"] - st["close_tot"]
    st["rem_x_lead"] = st["rem_n"] * st["lead_home"]
    st["pbp_trail_pulled"] = st["trail_pulled"]
    st["pbp_lead_pulled"] = st["lead_pulled"]
    st["pbp_skater_diff"] = st["skater_diff_trail"]
    st["pbp_trail_pp"] = st["trail_pp"]
    st["pbp_last_goal_age"] = np.clip(st["last_goal_age"], 0, 600) / 60.0
    st["pbp_p3_goal_rate"] = st["p3_goals"] / np.maximum(st["p3_plays"], 1)
    st["pbp_p3_sog_rate"] = st["p3_sog"] / np.maximum(st["p3_plays"], 1)
    st["pbp_sot_rate"] = st["sot_rate"]
    st["pbp_play_rate"] = st["play_rate"]
    st["pbp_faceoff_share"] = st["cum_fo"] / np.maximum(st["cum_plays"], 1)
    st["pbp_pens_rate"] = st["cum_pens"] / np.maximum(st["cum_plays"], 1)
    st["pbp_turnover_net"] = (st["cum_takes"] - st["cum_gives"]) / np.maximum(st["cum_plays"], 1)
    st["pbp_goal_margin_p3"] = st["p3_lead_goals"] - st["p3_trail_goals"]
    st["pbp_trail_pulled_x_rem"] = st["pbp_trail_pulled"] * st["rem_n"]
    st["pbp_last_goal_lead_age"] = st["last_goal_lead"] * st["pbp_last_goal_age"]
    st["pbp_skater_x_rem"] = st["pbp_skater_diff"] * st["rem_n"]
    st["pbp_sog_x_late"] = st["pbp_p3_sog_rate"] * (1 - st["rem_n"])
    st["pbp_trail_pp_x_late"] = st["pbp_trail_pp"] * (1 - st["rem_n"])
    # team traits for trail/lead
    attach_side_traits(st, lookup, "trail_", "trail_team")
    attach_side_traits(st, lookup, "lead_", "lead_team")
    st["trail_fpr_x_rem"] = st["trail_fpr_mean1"] / 100.0 * st["rem_n"]
    st["trail_pull_x_rem"] = st["trail_pull_rate1"] * st["rem_n"]
    st["trail_pull_x_late"] = st["trail_pull_rate1"] * (1 - st["rem_n"])
    st["trail_early_x_late"] = st["trail_early_rate1"] * (1 - st["rem_n"])
    st["en_diff"] = st["lead_en_for"] - st["trail_en_against"]
    st["ea_diff"] = st["lead_ea_gf"] - st["trail_ea_gf"]
    st["en_x_early"] = st["en_diff"] * (st["trail_early_rate1"] + 0.05)
    st["ea_x_late"] = st["ea_diff"] * (1 - st["rem_n"])
    st["lead_pull_x_late"] = st["lead_pull_rate1"] * (1 - st["rem_n"])
    st["lead_fpr_x_late"] = st["lead_fpr_mean1"] / 100.0 * (1 - st["rem_n"])
    return st


BASE_F = ["rem_n", "logit_pover", "logit_pml", "total_rel", "rem_x_lead"]
COACH_F = [
    "trail_pull_rate1", "trail_pull_rate2", "trail_fpr_mean1", "trail_fpr_mean2",
    "trail_early_rate1", "trail_early_rate2", "trail_pull_aggr",
    "lead_pull_rate1", "lead_fpr_mean1", "lead_early_rate1", "lead_pull_aggr",
    "lead_en_for", "lead_ea_gf", "trail_en_against", "trail_ea_gf",
    "trail_fpr_x_rem", "trail_pull_x_rem", "trail_pull_x_late",
    "trail_early_x_late", "en_diff", "ea_diff", "en_x_early", "ea_x_late",
    "lead_pull_x_late", "lead_fpr_x_late",
]
PBP_F = [
    "pbp_trail_pulled", "pbp_lead_pulled", "pbp_skater_diff", "pbp_trail_pp",
    "pbp_last_goal_age", "pbp_p3_goal_rate", "pbp_p3_sog_rate", "pbp_sot_rate",
    "pbp_play_rate", "pbp_faceoff_share", "pbp_pens_rate", "pbp_turnover_net",
    "pbp_goal_margin_p3", "pbp_trail_pulled_x_rem", "pbp_last_goal_lead_age",
    "pbp_skater_x_rem", "pbp_sog_x_late", "pbp_trail_pp_x_late",
]
MODELS_LIVE = {
    "coach": COACH_F,
    "pbp": PBP_F,
    "full": COACH_F + PBP_F,
}


def fit_live_models(st, target, features_base=BASE_F):
    Xb = st[features_base].to_numpy(float)
    y = st[target].to_numpy(float)
    base = fit_logit(Xb, y, LAM_RIDGE)
    pb = pred_logit(base, Xb)
    off = logit_p(pb)
    models = {"base": base, "target": target, "feats": {}}
    for tag, feats in MODELS_LIVE.items():
        X = st[features_base + feats].to_numpy(float)
        models["feats"][tag] = {"fit": fit_offset_logit(X, y, off, LAM_RIDGE),
                                "cols": features_base + feats}
    return models, pb


def predict_live_models(models, df):
    Xb = df[BASE_F].to_numpy(float)
    pb = pred_logit(models["base"], Xb)
    off = logit_p(pb)
    out = {"base": pb}
    for tag, fd in models["feats"].items():
        out[tag] = pred_offset_logit(fd["fit"], df[fd["cols"]].to_numpy(float), off)
    return out


# ---------------------------------------------------------------------------
# Live capture + live Kalshi ladder quotes
# ---------------------------------------------------------------------------
def load_live_capture():
    log("loading Dec-2026 live capture snapshots/finals...")
    recs, finals, team_by_event = {}, {}, {}
    finals_ts = {}
    for f in sorted(glob.glob(CAPTURE_GLOB)):
        with open(f, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("league", "")).lower() != "nhl":
                    continue
                gid = str(o.get("event_id"))
                ha, aa = norm_team(o.get("home_abbr")), norm_team(o.get("away_abbr"))
                if ha and aa:
                    team_by_event[gid] = (ha, aa, o.get("short", ""))
                ts = str(o.get("fetched_at") or "")
                is_fin = bool(o.get("is_final")) or str(o.get("status", "")).lower() in ("post", "final")
                if is_fin and o.get("home_score") is not None and o.get("away_score") is not None:
                    if gid not in finals_ts or ts > finals_ts[gid]:
                        finals_ts[gid] = ts
                        finals[gid] = (float(o["home_score"]), float(o["away_score"]))
                if o.get("period") != 3:
                    continue
                try:
                    hs, as_ = float(o.get("home_score")), float(o.get("away_score"))
                    rem = float(o.get("sec_remaining"))
                except Exception:
                    continue
                if abs(hs - as_) != 1 or not (240.0 <= rem <= 600.0):
                    continue
                key = (gid, ts)
                if key in recs:
                    continue
                d_et = utc_to_et_date(ts)
                if not d_et:
                    continue
                recs[key] = dict(
                    event_id=gid, fetched_at=ts, date=d_et,
                    home_abbr=ha, away_abbr=aa, short=o.get("short", ""),
                    period=int(o.get("period")), clock_sec=float(o.get("clock_sec") or rem),
                    sec_remaining=rem, home_score=hs, away_score=as_,
                    margin_home=hs - as_, cur_total=hs + as_,
                    summary_ok=o.get("summary_ok"), n_plays=o.get("n_plays"),
                    pbp_period=o.get("pbp_period"), pbp_clock_sec=o.get("pbp_clock_sec"),
                    pbp_home_score=o.get("pbp_home_score"), pbp_away_score=o.get("pbp_away_score"),
                    last_play_wallclock=o.get("last_play_wallclock"),
                    last_play_type=o.get("last_play_type"),
                    sb_situation=o.get("sb_situation"),
                )
    st = pd.DataFrame(list(recs.values()))
    if len(st):
        st["date"] = st["date"].astype(str)
        st["date_int"] = st["date"].str.replace("-", "").astype(int)
        st["rem"] = st["sec_remaining"]
        st["rem_n"] = st["rem"] / 600.0
        st["lead_home"] = (st["margin_home"] > 0).astype(int)
        st["trail_team"] = np.where(st["lead_home"] == 1, st["away_abbr"], st["home_abbr"])
        st["lead_team"] = np.where(st["lead_home"] == 1, st["home_abbr"], st["away_abbr"])
        st["sid"] = np.arange(len(st))
    # finals frame
    fin_rows = []
    for gid, (hs, as_) in finals.items():
        ha, aa, short = team_by_event.get(gid, ("", "", ""))
        fin_rows.append(dict(event_id=gid, final_home=hs, final_away=as_,
                             final_total=hs + as_, final_margin=hs - as_,
                             home_abbr=ha, away_abbr=aa, short=short))
    fin = pd.DataFrame(fin_rows)
    log(f"live capture: P3 1-goal states={len(st)} games={st['event_id'].nunique() if len(st) else 0} "
        f"dates={st['date'].nunique() if len(st) else 0} finals={len(fin)}")
    return st, fin, team_by_event


def build_live_anchors(adf, team_by_event):
    anchors = {}
    if len(adf) == 0:
        return anchors
    adf = adf.copy()
    # map game_id to home/away for suffix matching
    for gid, z in adf.groupby("game_id"):
        gid = str(gid)
        if gid not in team_by_event:
            continue
        ha, aa, _ = team_by_event[gid]
        tot = z[z["series"] == "KXNHLTOTAL"].copy()
        if len(tot):
            tot["dmid"] = (pd.to_numeric(tot["fair_mid_yes"], errors="coerce") - 0.5).abs()
            row = tot.sort_values("dmid").iloc[0]
            close_tot = float(row["line"])
            close_p_over = float(np.clip(row["fair_mid_yes"], 0.005, 0.995))
        else:
            close_tot, close_p_over = 6.5, 0.5
        gm = z[z["series"] == "KXNHLGAME"].copy()
        pml = np.nan
        if len(gm):
            for rr in gm.itertuples(index=False):
                suf = str(rr.ticker).split("-")[-1]
                suf_ab = KALSHI_CODE_MAP.get(suf, norm_team(suf))
                if suf_ab == ha:
                    pml = float(np.clip(rr.fair_mid_yes, 0.005, 0.995))
                    break
                if suf_ab == aa and not np.isfinite(pml):
                    pml = float(np.clip(1.0 - rr.fair_mid_yes, 0.005, 0.995))
        if not np.isfinite(pml):
            pml = 0.5
        anchors[gid] = dict(close_tot=close_tot, close_p_over=close_p_over,
                            close_p_ml=float(pml), anchor_ok=1)
    return anchors


def build_live_quotes(states, fin, team_by_event):
    log("building live alt-total OVER & favorite -1.5 quote states from joined_ladder batches...")
    batches = {}
    for f in sorted(glob.glob(BATCH_GLOB)):
        with open(f, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("league", "")).lower() != "nhl":
                    continue
                ts = str(o.get("batch_ts") or "")
                try:
                    tsec = pd.Timestamp(ts).value / 1e9
                except Exception:
                    continue
                key = (str(o.get("event_id")), str(o.get("market", "")).upper())
                batches.setdefault(key, []).append((tsec, ts, o))
    for k in batches:
        batches[k].sort(key=lambda x: x[0])
    times = {k: [x[0] for x in v] for k, v in batches.items()}
    fin_map = {str(r.event_id): r for r in fin.itertuples(index=False)} if len(fin) else {}
    rows = []
    n_no_batch = 0
    for s in states.itertuples(index=False):
        if not (np.isfinite(s.home_score) and np.isfinite(s.away_score)):
            continue
        ev = str(s.event_id)
        fm = fin_map.get(ev)
        if fm is None:
            continue
        try:
            fetch_sec = pd.Timestamp(s.fetched_at).value / 1e9
        except Exception:
            continue
        cur_total = float(s.home_score + s.away_score)
        leading_home = s.margin_home > 0
        leading_ab = norm_team(s.home_abbr if leading_home else s.away_abbr)
        leading_code = PBP_TO_KALSHI.get(leading_ab, leading_ab)
        for market in ("TOTAL", "SPREAD"):
            arr = batches.get((ev, market))
            if not arr:
                n_no_batch += 1
                continue
            ts_list = times[(ev, market)]
            j = bisect_right(ts_list, fetch_sec) - 1
            if j < 0:
                n_no_batch += 1
                continue
            bsec, bts, bo = arr[j]
            age = fetch_sec - bsec
            if age < 0 or age > 300.0:
                n_no_batch += 1
                continue
            rungs = bo.get("rungs") or []
            chosen = None
            if market == "TOTAL":
                target_line = cur_total + 0.5
                for rg in rungs:
                    try:
                        ln = float(rg.get("line"))
                    except Exception:
                        continue
                    if abs(ln - target_line) < 1e-6:
                        chosen = rg
                        break
                if chosen is None:
                    continue
                try:
                    line = float(chosen["line"])
                    yb, ya = float(chosen.get("yes_bid")), float(chosen.get("yes_ask"))
                    nb, na = float(chosen.get("no_bid")), float(chosen.get("no_ask"))
                except Exception:
                    continue
                if not (0 < ya < 1 and 0 < na < 1 and yb >= 0 and nb >= 0):
                    continue
                sp_y, sp_n = ya - yb, na - nb
                if sp_y > SPREAD_MAX + 1e-9 or sp_n > SPREAD_MAX + 1e-9 or sp_y < -1e-9 or sp_n < -1e-9:
                    continue
                fair_mid = 0.5 * ((yb + ya) / 2.0 + (1.0 - (nb + na) / 2.0))
                y = float(fm.final_total > line)
                if not np.isfinite(y):
                    continue
                rows.append(dict(
                    sid=int(s.sid), event_id=ev, date=str(s.date), date_int=int(s.date_int),
                    gid=ev, arm="alt_total_next", target="y_next", line=line,
                    ticker=str(chosen.get("ticker", "")),
                    yes_bid=yb, yes_ask=ya, no_bid=nb, no_ask=na,
                    fair_mid_yes=fair_mid, ask=ya, y=y,
                    batch_ts=bts, batch_age=age,
                ))
            else:
                for rg in rungs:
                    try:
                        ln = float(rg.get("line"))
                    except Exception:
                        continue
                    tick = str(rg.get("ticker", ""))
                    base_code = re.sub(r"\d+$", "", tick.split("-")[-1])
                    if base_code != leading_code:
                        continue
                    fstrike = pd.to_numeric(rg.get("floor_strike"), errors="coerce")
                    if not (abs(abs(ln) - 1.5) < 1e-6 or (np.isfinite(fstrike) and abs(fstrike - 1.5) < 1e-6)):
                        continue
                    try:
                        yb, ya = float(rg.get("yes_bid")), float(rg.get("yes_ask"))
                        nb, na = float(rg.get("no_bid")), float(rg.get("no_ask"))
                    except Exception:
                        continue
                    if not (0 < ya < 1 and 0 < na < 1 and yb >= 0 and nb >= 0):
                        continue
                    sp_y, sp_n = ya - yb, na - nb
                    if sp_y > SPREAD_MAX + 1e-9 or sp_n > SPREAD_MAX + 1e-9 or sp_y < -1e-9 or sp_n < -1e-9:
                        continue
                    fair_mid = 0.5 * ((yb + ya) / 2.0 + (1.0 - (nb + na) / 2.0))
                    lead_margin = fm.final_margin if leading_home else -fm.final_margin
                    y = float(lead_margin >= 2.0)
                    rows.append(dict(
                        sid=int(s.sid), event_id=ev, date=str(s.date), date_int=int(s.date_int),
                        gid=ev, arm="fav15", target="y_fav15", line=1.5,
                        ticker=tick, yes_bid=yb, yes_ask=ya, no_bid=nb, no_ask=na,
                        fair_mid_yes=fair_mid, ask=ya, y=y,
                        batch_ts=bts, batch_age=age,
                    ))
                    break
    lq = pd.DataFrame(rows)
    log(f"live quote rows={len(lq)} events={lq['event_id'].nunique() if len(lq) else 0} "
        f"dates={lq['date'].nunique() if len(lq) else 0} arms="
        f"{lq['arm'].value_counts().to_dict() if len(lq) else {}} no_batch={n_no_batch}")
    return lq


# ---------------------------------------------------------------------------
# Historical live-state WF study
# ---------------------------------------------------------------------------
def run_hist_live(st, tests, results):
    log("historical live-state WF F1/F2 vs B1_live_market...")
    out = {"data": {}, "folds": {}, "models": {}, "targets": ["y_next", "y_fav15", "y_plus2"]}
    for fold in FOLDS:
        fname = fold["name"]
        tr = st[st["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
        te = st[st["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        out["data"][fname] = dict(train_seasons=fold["train"], test_seasons=fold["test"],
                                  train_n_states=int(len(tr)), test_n_states=int(len(te)),
                                  train_n_games=int(tr["gid"].nunique()),
                                  test_n_games=int(te["gid"].nunique()),
                                  train_n_dates=int(tr["date"].nunique()),
                                  test_n_dates=int(te["date"].nunique()),
                                  gid_overlap=int(overlap))
        fold_res = {}
        for target in ["y_next", "y_fav15", "y_plus2"]:
            models, pb_tr = fit_live_models(tr, target)
            preds_te = predict_live_models(models, te)
            pb = preds_te["base"]
            fold_res[target] = {"base_rate_test": safe(te[target].mean())}
            for tag in MODELS_LIVE:
                pm = preds_te[tag]
                ds = add_diff_formal(
                    tests, f"live|{tag}|{target}|{fname}",
                    "FBQ592_HIST_LIVE", fname, te[target].to_numpy(float),
                    pb, pm, te["gid"].astype(str).to_numpy(),
                    te["date"].astype(str).to_numpy(),
                    extra={"target": target, "model": tag,
                           "baseline": "B1_live_market", "arm": "ALL"},
                    seed_off=hash((tag, target, fname)) % 97)
                fold_res[target][tag] = {
                    "n": ds["n"], "n_games": ds["n_games"], "n_dates": ds["n_dates"],
                    "base_rate": safe(te[target].mean()),
                    "brier_b1": safe(ds["brier_b1"], 6), "brier_model": safe(ds["brier_model"], 6),
                    "dBrier": safe(ds["dBrier"], 6), "dLogLoss": safe(ds["dLogLoss"], 6),
                    "dBrier_ci_gid": ds["ci_gid"], "dBrier_ci_date": ds["ci_date"],
                    "p_gid": ds["p_gid"], "p_date": ds["p_date"],
                    "brier_b1_base": safe(float(np.mean((te[target].to_numpy(float) - pb) ** 2)), 6),
                }
            out["models"].setdefault(fname, {})[target] = {
                "coef": {tag: [safe(x, 6) for x in models["feats"][tag]["fit"]["w"][:8]]
                         for tag in MODELS_LIVE}
            }
        out["folds"][fname] = fold_res
        log(f"hist live {fname}: train={len(tr)} test={len(te)} gid_overlap={overlap}")
    # final models for F3 live
    final_models = {}
    for target in ["y_next", "y_fav15", "y_plus2"]:
        models, pb_all = fit_live_models(st, target)
        final_models[target] = models
    out["final_models"] = final_models
    return out


def predict_live_states_all(st, lookup, anchors):
    st = st.copy()
    # map anchors
    got = [anchors.get(str(ev), None) for ev in st["event_id"]]
    st["anchor_ok"] = [1 if g is not None else 0 for g in got]
    st["close_tot"] = [g["close_tot"] if g else 6.5 for g in got]
    st["close_p_over"] = [g["close_p_over"] if g else 0.5 for g in got]
    st["close_p_ml"] = [g["close_p_ml"] if g else 0.5 for g in got]
    st["logit_pover"] = logit_p(st["close_p_over"])
    st["logit_pml"] = logit_p(st["close_p_ml"])
    st["total_rel"] = st["cur_total"] - st["close_tot"]
    st["rem_x_lead"] = st["rem_n"] * st["lead_home"]
    attach_side_traits(st, lookup, "trail_", "trail_team")
    attach_side_traits(st, lookup, "lead_", "lead_team")
    st["trail_fpr_x_rem"] = st["trail_fpr_mean1"] / 100.0 * st["rem_n"]
    st["trail_pull_x_rem"] = st["trail_pull_rate1"] * st["rem_n"]
    st["trail_pull_x_late"] = st["trail_pull_rate1"] * (1 - st["rem_n"])
    st["trail_early_x_late"] = st["trail_early_rate1"] * (1 - st["rem_n"])
    st["en_diff"] = st["lead_en_for"] - st["trail_en_against"]
    st["ea_diff"] = st["lead_ea_gf"] - st["trail_ea_gf"]
    st["en_x_early"] = st["en_diff"] * (st["trail_early_rate1"] + 0.05)
    st["ea_x_late"] = st["ea_diff"] * (1 - st["rem_n"])
    st["lead_pull_x_late"] = st["lead_pull_rate1"] * (1 - st["rem_n"])
    st["lead_fpr_x_late"] = st["lead_fpr_mean1"] / 100.0 * (1 - st["rem_n"])
    for c in PBP_F:
        if c not in st.columns:
            st[c] = np.nan
    return st


# ---------------------------------------------------------------------------
# Historical pregame tickers + B1_market_close
# ---------------------------------------------------------------------------
def fit_b1_market(tr_games):
    tr = tr_games.copy()
    Xt = np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float),
                          logit_p(tr["close_p_over"].to_numpy(float))])
    tcol = "total" if "total" in tr.columns else "final_total"
    mcol = "margin" if "margin" in tr.columns else "final_margin"
    yt = tr[tcol].to_numpy(float)
    bt, *_ = np.linalg.lstsq(Xt, yt, rcond=None)
    res_t = yt - Xt @ bt
    Xm = np.column_stack([np.ones(len(tr)), logit_p(tr["close_p_ml"].to_numpy(float)),
                          tr["close_tot"].to_numpy(float)])
    ym = tr[mcol].to_numpy(float)
    bm, *_ = np.linalg.lstsq(Xm, ym, rcond=None)
    res_m = ym - Xm @ bm
    return {"bt": bt, "bm": bm, "res_t": res_t, "res_m": res_m}


def pred_b1_market(mod, df):
    df = df.copy()
    n = len(df)
    out = np.full(n, np.nan)
    if n == 0:
        return out
    mt = (df["market"] == "total").to_numpy()
    ms = ~mt
    if mt.any():
        sub = df.loc[mt]
        mu = mod["bt"][0] + mod["bt"][1] * sub["close_tot"].to_numpy(float) + \
            mod["bt"][2] * logit_p(sub["close_p_over"].to_numpy(float))
        line = sub["line"].to_numpy(float)
        p = (mod["res_t"][None, :] > (line - mu)[:, None]).mean(axis=1)
        out[mt] = p
    if ms.any():
        sub = df.loc[ms]
        mu = mod["bm"][0] + mod["bm"][1] * logit_p(sub["close_p_ml"].to_numpy(float)) + \
            mod["bm"][2] * sub["close_tot"].to_numpy(float)
        line = sub["line"].to_numpy(float)
        side_home = sub["side_is_home"].to_numpy(float)
        p_home = (mod["res_m"][None, :] > (line - mu)[:, None]).mean(axis=1)
        p_away = (mod["res_m"][None, :] < (-line - mu)[:, None]).mean(axis=1)
        out[ms] = np.where(side_home == 1.0, p_home, p_away)
    return np.clip(out, 0.005, 0.995)


def add_pregame_features(df):
    df = df.copy()
    for c in TRAIT_COLS:
        if "h_" + c not in df.columns:
            df["h_" + c] = np.nan
            df["a_" + c] = np.nan
    for c in ROLL_COLS:
        if "h_" + c not in df.columns:
            df["h_" + c] = np.nan
            df["a_" + c] = np.nan
    s = df["side_is_home"].fillna(0.0)
    df["line_rel"] = np.where(df["market"] == "total", df["line"] - df["close_tot"],
                              df["line"] - 1.5)
    # total-oriented features
    df["fpr_sum"] = (df["h_fpr_mean1"] + df["a_fpr_mean1"]) / 2.0 / 100.0
    df["early_sum"] = (df["h_early_rate1"] + df["a_early_rate1"]) / 2.0
    df["pull_sum"] = (df["h_pull_rate1"] + df["a_pull_rate1"]) / 2.0
    df["fpr_diff"] = (df["h_fpr_mean1"] - df["a_fpr_mean1"]) / 100.0
    df["early_diff"] = df["h_early_rate1"] - df["a_early_rate1"]
    df["en_sum"] = df["h_en_for"] + df["a_en_for"]
    df["en_diff"] = df["h_en_for"] - df["a_en_for"]
    df["ea_sum"] = df["h_ea_gf"] + df["a_ea_gf"]
    df["ea_diff"] = df["h_ea_gf"] - df["a_ea_gf"]
    df["en_ag_sum"] = df["h_en_against"] + df["a_en_against"]
    df["en_x_early"] = df["en_sum"] * (df["early_sum"] + 0.05)
    df["en_x_line"] = df["en_sum"] * df["line_rel"]
    df["ea_x_line"] = df["ea_sum"] * df["line_rel"]
    df["gf_sum10"] = df["h_gf10"] + df["a_gf10"]
    df["ga_sum10"] = df["h_ga10"] + df["a_ga10"]
    df["sog_sum10"] = df["h_sogf10"] + df["a_sogf10"]
    df["pace_sum10"] = df["h_pace10"] + df["a_pace10"]
    df["gf_diff10"] = df["h_gf10"] - df["a_gf10"]
    df["ga_diff10"] = df["h_ga10"] - df["a_ga10"]
    df["sog_diff10"] = df["h_sogf10"] - df["a_sogf10"]
    # side-oriented features (spread: side vs opponent)
    for c in TRAIT_COLS + ROLL_COLS:
        df["side_" + c] = np.where(s == 1.0, df["h_" + c], df["a_" + c])
        df["opp_" + c] = np.where(s == 1.0, df["a_" + c], df["h_" + c])
    df["side_fpr1"] = df["side_fpr_mean1"] / 100.0
    df["opp_fpr1"] = df["opp_fpr_mean1"] / 100.0
    df["side_fpr_minus_opp"] = df["side_fpr1"] - df["opp_fpr1"]
    df["side_early1"] = df["side_early_rate1"]
    df["opp_early1"] = df["opp_early_rate1"]
    df["side_early_minus_opp"] = df["side_early1"] - df["opp_early1"]
    df["side_en_for"] = df["side_en_for"]
    df["opp_en_for"] = df["opp_en_for"]
    df["side_en_ag"] = df["side_en_against"]
    df["opp_en_ag"] = df["opp_en_against"]
    df["side_ea"] = df["side_ea_gf"]
    df["opp_ea"] = df["opp_ea_gf"]
    df["side_gf_minus_opp10"] = df["side_gf10"] - df["opp_gf10"]
    df["side_ga_minus_opp10"] = df["side_ga10"] - df["opp_ga10"]
    df["side_sog_minus_opp10"] = df["side_sogf10"] - df["opp_sogf10"]
    df["side_fpr_x_line"] = df["side_fpr1"] * df["line_rel"]
    df["opp_fpr_x_line"] = df["opp_fpr1"] * df["line_rel"]
    df["side_ml_interact"] = df["side_early_minus_opp"] * np.where(s == 1.0, 1.0, -1.0)
    return df


PRE_COACH_TOTAL = [
    "fpr_sum", "early_sum", "pull_sum", "fpr_diff", "early_diff",
    "en_sum", "en_diff", "ea_sum", "ea_diff", "en_ag_sum",
    "en_x_early", "en_x_line", "ea_x_line", "line", "line_rel",
]
PRE_COACH_SPREAD = [
    "side_fpr1", "opp_fpr1", "side_fpr_minus_opp", "side_early1", "opp_early1",
    "side_early_minus_opp", "side_en_for", "opp_en_for", "side_en_ag", "opp_en_ag",
    "side_ea", "opp_ea", "side_fpr_x_line", "opp_fpr_x_line", "side_ml_interact",
    "line", "line_rel", "side_is_home",
]
PRE_FULL_TOTAL = PRE_COACH_TOTAL + [
    "gf_sum10", "ga_sum10", "sog_sum10", "pace_sum10",
    "gf_diff10", "ga_diff10", "sog_diff10",
]
PRE_FULL_SPREAD = PRE_COACH_SPREAD + [
    "side_gf_minus_opp10", "side_ga_minus_opp10", "side_sog_minus_opp10",
]
PRE_MODELS = {
    "coach": {"total": PRE_COACH_TOTAL, "spread": PRE_COACH_SPREAD},
    "full": {"total": PRE_FULL_TOTAL, "spread": PRE_FULL_SPREAD},
}


def build_hist_tickers(gm, lookup):
    rows = []
    for r in gm.itertuples(index=False):
        base = dict(gid=str(r.gid), date=str(r.date), date_int=int(r.date_int),
                    season=str(r.season), team_h=str(r.team_h), team_a=str(r.team_a),
                    close_tot=float(r.close_tot), close_p_over=float(r.close_p_over),
                    close_p_ml=float(r.close_p_ml), final_total=float(r.final_total),
                    final_margin=float(r.final_margin))
        for line in [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]:
            d = dict(base)
            d.update(market="total", line=float(line), side_is_home=np.nan,
                     y_yes=float(r.final_total > line))
            rows.append(d)
        for line in [1.5, 2.5]:
            d = dict(base)
            d.update(market="spread", line=float(line), side_is_home=1.0,
                     y_yes=float(r.final_margin > line))
            rows.append(d)
            d = dict(base)
            d.update(market="spread", line=float(line), side_is_home=0.0,
                     y_yes=float(-r.final_margin > line))
            rows.append(d)
    df = pd.DataFrame(rows)
    attach_side_traits(df, lookup, "h_", "team_h")
    attach_side_traits(df, lookup, "a_", "team_a")
    df = add_pregame_features(df)
    return df


def run_hist_pregame(hist_tick, hist_games, tests, results):
    log("historical pregame WF F1/F2 tickers vs B1_market_close...")
    out = {"data": {}, "folds": {}, "models": {}}
    for fold in FOLDS:
        fname = fold["name"]
        tr_g = hist_games[hist_games["season"].astype(str).isin(fold["train"])].copy()
        te_g = hist_games[hist_games["season"].astype(str).isin(fold["test"])].copy()
        tr_t = hist_tick[hist_tick["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
        te_t = hist_tick[hist_tick["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
        b1 = fit_b1_market(tr_g)
        tr_t["p_b1"] = pred_b1_market(b1, tr_t)
        te_t["p_b1"] = pred_b1_market(b1, te_t)
        out["data"][fname] = dict(train_seasons=fold["train"], test_seasons=fold["test"],
                                  train_games=int(len(tr_g)), test_games=int(len(te_g)),
                                  train_tickers=int(len(tr_t)), test_tickers=int(len(te_t)),
                                  gid_overlap=int(len(set(tr_t["gid"]) & set(te_t["gid"]))))
        fold_res = {}
        for tag in PRE_MODELS:
            fold_res[tag] = {}
            for market in ["total", "spread"]:
                feats = PRE_MODELS[tag][market]
                trm = tr_t[tr_t["market"] == market].copy()
                tem = te_t[te_t["market"] == market].copy().reset_index(drop=True)
                trm_fit = trm[(trm["p_b1"] >= 0.02) & (trm["p_b1"] <= 0.98)].copy()
                tem_eval = tem[(tem["p_b1"] >= 0.02) & (tem["p_b1"] <= 0.98)].copy().reset_index(drop=True)
                mod = fit_offset_logit(
                    trm_fit[feats].to_numpy(float), trm_fit["y_yes"].to_numpy(float),
                    logit_p(trm_fit["p_b1"].to_numpy(float)), LAM_RIDGE)
                pm = pred_offset_logit(mod, tem_eval[feats].to_numpy(float),
                                       logit_p(tem_eval["p_b1"].to_numpy(float)))
                ds = add_diff_formal(
                    tests, f"pre|{tag}|{fname}|{market}", "FBQ592_HIST_PREGAME", fname,
                    tem_eval["y_yes"].to_numpy(float),
                    tem_eval["p_b1"].to_numpy(float), pm,
                    tem_eval["gid"].astype(str).to_numpy(), tem_eval["date"].astype(str).to_numpy(),
                    extra={"market": market, "model": tag, "baseline": "B1_market_close"},
                    seed_off=hash((tag, market, fname)) % 89)
                fold_res[tag][market] = {
                    "n_train_tickers": int(len(trm_fit)), "n_test_tickers": int(ds["n"]),
                    "n_games": ds["n_games"], "n_dates": ds["n_dates"],
                    "brier_b1": safe(ds["brier_b1"], 6), "brier_model": safe(ds["brier_model"], 6),
                    "dBrier": safe(ds["dBrier"], 6), "dLogLoss": safe(ds["dLogLoss"], 6),
                    "ci_gid": ds["ci_gid"], "ci_date": ds["ci_date"],
                    "coef_top": sorted(
                        [{"feat": f, "coef": safe(c, 6)} for f, c in zip(feats, mod["w"][1:])],
                        key=lambda x: abs(x["coef"] or 0), reverse=True)[:6],
                }
        out["folds"][fname] = fold_res
        log(f"hist pregame {fname}: train_games={len(tr_g)} test_games={len(te_g)} "
            f"test_tickers={len(te_t)}")
    # final models on all historical tickers for F3
    b1_all = fit_b1_market(hist_games)
    hist_all = hist_tick.copy()
    hist_all["p_b1"] = pred_b1_market(b1_all, hist_all)
    final_models = {}
    for tag in PRE_MODELS:
        final_models[tag] = {}
        for market in ["total", "spread"]:
            feats = PRE_MODELS[tag][market]
            trm = hist_all[hist_all["market"] == market].copy()
            trm = trm[(trm["p_b1"] >= 0.02) & (trm["p_b1"] <= 0.98)].copy()
            mod = fit_offset_logit(trm[feats].to_numpy(float), trm["y_yes"].to_numpy(float),
                                   logit_p(trm["p_b1"].to_numpy(float)), LAM_RIDGE)
            final_models[tag][market] = {"fit": mod, "feats": feats}
    out["final_models"] = final_models
    out["b1_all"] = b1_all
    return out


def run_f3_pregame(f3, hist_pregame_out, tests, results):
    log("F3 Dec-2026 pregame real Kalshi ask panel...")
    f3 = f3.copy()
    # main total line already set as close_tot; add features
    f3 = add_pregame_features(f3)
    f3["p_mid"] = np.clip(f3["fair_mid_yes"].astype(float), 0.005, 0.995)
    final_models = hist_pregame_out["final_models"]
    for tag in PRE_MODELS:
        f3["p_" + tag] = np.nan
        for market in ["total", "spread"]:
            fd = final_models[tag][market]
            m = f3["market"] == market
            if not m.any():
                continue
            pm = pred_offset_logit(fd["fit"], f3.loc[m, fd["feats"]].to_numpy(float),
                                   logit_p(f3.loc[m, "p_mid"].to_numpy(float)))
            f3.loc[m, "p_" + tag] = pm
    # probability formal tests on informative tickers
    prob = {}
    for tag in PRE_MODELS:
        prob[tag] = {}
        for market in ["total", "spread"]:
            sub = f3[(f3["market"] == market) & (f3["p_mid"] >= 0.02) & (f3["p_mid"] <= 0.98)].copy()
            sub = sub[sub["p_" + tag].notna()]
            ds = add_diff_formal(
                tests, f"f3preprob|{tag}|{market}", "FBQ592_F3_PREGAME_PROB", "F3",
                sub["y_yes"].to_numpy(float), sub["p_mid"].to_numpy(float),
                sub["p_" + tag].to_numpy(float),
                sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                extra={"market": market, "model": tag, "baseline": "Kalshi_mid"},
                seed_off=hash((tag, market)) % 71)
            prob[tag][market] = {
                "n": ds["n"], "n_games": ds["n_games"], "n_dates": ds["n_dates"],
                "brier_mid": safe(ds["brier_b1"], 6), "brier_model": safe(ds["brier_model"], 6),
                "dBrier": safe(ds["dBrier"], 6), "dLogLoss": safe(ds["dLogLoss"], 6),
                "ci_gid": ds["ci_gid"], "ci_date": ds["ci_date"],
                "p_gid": ds["p_gid"], "p_date": ds["p_date"],
            }
    # side legs
    legs = []
    for r in f3.itertuples(index=False):
        for side in (1, 0):
            y = float(r.y_yes) if side == 1 else float(1.0 - r.y_yes)
            ask = float(r.ya) if side == 1 else float(r.na)
            bid = float(r.yb) if side == 1 else float(r.nb)
            mid = float(r.fair_mid_yes) if side == 1 else float(1.0 - r.fair_mid_yes)
            row = dict(
                gid=str(r.gid), date=str(r.date), date_int=int(r.date_int),
                team_h=str(r.team_h_map), team_a=str(r.team_a_map), market=str(r.market),
                line=float(r.line), ticker=str(r.ticker), side_yes=side,
                ask=ask, bid=bid, p_mid=mid, y=y,
                p_coach=float(r.p_coach) if side == 1 else float(1.0 - r.p_coach),
                p_full=float(r.p_full) if side == 1 else float(1.0 - r.p_full),
            )
            legs.append(row)
    legs = pd.DataFrame(legs)
    if len(legs):
        legs["band"] = "ALL_VALID"
        legs["in_35_70"] = ((legs["ask"] >= 0.35 - 1e-9) & (legs["ask"] <= 0.70 + 1e-9)).astype(int)
        legs["fee"] = fee_taker_ceil(legs["ask"].to_numpy(float))
        legs["profit"] = legs["y"].to_numpy(float) - (legs["ask"].to_numpy(float) + legs["fee"].to_numpy(float))
    bands_out = {"band_counts": {}, "cells": {}}
    for b, lo, hi in BANDS:
        zb = legs[(legs["ask"] >= lo - 1e-9) & (legs["ask"] <= hi + 1e-9)].copy()
        bands_out["band_counts"][b] = {
            "n": int(len(zb)), "n_games": int(zb["gid"].nunique()) if len(zb) else 0,
            "n_dates": int(zb["date"].nunique()) if len(zb) else 0,
            "yes": int((zb["side_yes"] == 1).sum()) if len(zb) else 0,
            "no": int((zb["side_yes"] == 0).sum()) if len(zb) else 0,
        }
        for market in ["total", "spread"]:
            for tag in PRE_MODELS:
                for arm in ["ALL", "YES", "NO", "EDGE_ASK", "EDGE_MID"]:
                    sub = zb[zb["market"] == market].copy()
                    if arm == "YES":
                        sub = sub[sub["side_yes"] == 1]
                    elif arm == "NO":
                        sub = sub[sub["side_yes"] == 0]
                    elif arm == "EDGE_ASK":
                        sub = sub[(sub["p_" + tag].to_numpy(float) - sub["ask"].to_numpy(float)) >= 0.02]
                    elif arm == "EDGE_MID":
                        sub = sub[(sub["p_" + tag].to_numpy(float) - sub["p_mid"].to_numpy(float)) >= 0.02]
                    cid = f"f3pre|{tag}|{market}|{b}|{arm}"
                    stt = roi_stats(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                                    sub["gid"].astype(str).to_numpy(),
                                    sub["date"].astype(str).to_numpy(),
                                    seed_off=hash((tag, market, b, arm)) % 67)
                    ds = diff_stats(sub["y"].to_numpy(float), sub["p_mid"].to_numpy(float),
                                    sub["p_" + tag].to_numpy(float),
                                    sub["gid"].astype(str).to_numpy(),
                                    sub["date"].astype(str).to_numpy(),
                                    seed_off=hash((tag, market, b, arm)) % 53)
                    cells = bands_out["cells"].setdefault(b, {}).setdefault(market, {}).setdefault(tag, {})
                    cells[arm] = {
                        "n": stt["n"], "n_games": stt["n_games"], "n_dates": stt["n_dates"],
                        "mean_ask": safe(stt["mean_ask"], 5), "hit": safe(stt["hit"], 5),
                        "taker_roi_ceil": safe(stt["roi"], 6),
                        "roi_ci_gid": stt["ci_gid"], "roi_ci_date": stt["ci_date"],
                        "dBrier": safe(ds["dBrier"], 6), "dLogLoss": safe(ds["dLogLoss"], 6),
                        "p_gid_roi": stt["p_gid"], "p_date_roi": stt["p_date"],
                    }
                    if stt["n"] > 0 and stt["roi"] is not None:
                        add_formal(tests, cid + "|taker_roi_ceil", "FBQ592_F3_PREGAME_TAKER",
                                   "F3", "taker_roi_ceil", stt["roi"],
                                   stt["ci_gid"], stt["ci_date"], stt["p_gid"], stt["p_date"],
                                   stt["n"], stt["n"],
                                   {"band_market": f"{b}__{market}", "model": tag, "arm": arm,
                                    "n_dates": stt["n_dates"], "n_games": stt["n_games"],
                                    "mean_ask": safe(stt["mean_ask"], 5), "hit": safe(stt["hit"], 5)})
    fs3 = {
        "n_tickers": int(f3["ticker"].nunique()),
        "n_games": int(f3["gid"].nunique()),
        "n_dates": int(f3["date"].nunique()),
        "date_min": str(f3["date"].min()) if len(f3) else None,
        "date_max": str(f3["date"].max()) if len(f3) else None,
        "n_side_legs": int(len(legs)),
        "band_counts": bands_out["band_counts"],
        "prob_cells": prob,
        "taker_cells": bands_out["cells"],
    }
    log(f"F3 pregame: tickers={fs3['n_tickers']} games={fs3['n_games']} dates={fs3['n_dates']} "
        f"legs={fs3['n_side_legs']} bands={fs3['band_counts']}")
    return f3, legs, fs3


def run_f3_live(states_cap, lookup, anchors, fin, lq, hist_live_out, tests, results):
    log("F3 live capture panel: states vs B1_live_market + matched live Kalshi asks...")
    st = predict_live_states_all(states_cap, lookup, anchors)
    # attach finals / outcomes
    fin_map = {str(r.event_id): r for r in fin.itertuples(index=False)} if len(fin) else {}
    st["final_home"] = [getattr(fin_map.get(str(ev)), "final_home", np.nan) for ev in st["event_id"]]
    st["final_away"] = [getattr(fin_map.get(str(ev)), "final_away", np.nan) for ev in st["event_id"]]
    st["final_total"] = [getattr(fin_map.get(str(ev)), "final_total", np.nan) for ev in st["event_id"]]
    st["final_margin"] = [getattr(fin_map.get(str(ev)), "final_margin", np.nan) for ev in st["event_id"]]
    st["y_next"] = (st["final_total"] > st["cur_total"]).astype(float)
    st["y_plus2"] = (st["final_total"] > st["cur_total"] + 1.5).astype(float)
    st["y_fav15"] = np.where(st["lead_home"] == 1, st["final_margin"] >= 2,
                             st["final_margin"] <= -2).astype(float)
    st = st[st["final_total"].notna()].copy()
    final_models = hist_live_out["final_models"]
    for target in ["y_next", "y_fav15", "y_plus2"]:
        preds = predict_live_models(final_models[target], st)
        for k, v in preds.items():
            st["p_" + k + "_" + target] = v
    # probability OOS vs B1_live_market on anchor-ok states
    live_prob = {}
    st_a = st[st["anchor_ok"] == 1].copy()
    for target in ["y_next", "y_fav15", "y_plus2"]:
        pb = st_a["p_base_" + target].to_numpy(float)
        for tag in MODELS_LIVE:
            pm = st_a["p_" + tag + "_" + target].to_numpy(float)
            ds = add_diff_formal(
                tests, f"f3live|{tag}|{target}", "FBQ592_F3_LIVE", "F3",
                st_a[target].to_numpy(float), pb, pm,
                st_a["event_id"].astype(str).to_numpy(), st_a["date"].astype(str).to_numpy(),
                extra={"model": tag, "target": target, "baseline": "B1_live_market"},
                seed_off=hash((tag, target)) % 43)
            live_prob.setdefault(tag, {})[target] = {
                "n_states": ds["n"], "n_games": ds["n_games"], "n_dates": ds["n_dates"],
                "brier_b1": safe(ds["brier_b1"], 6), "brier_model": safe(ds["brier_model"], 6),
                "dBrier": safe(ds["dBrier"], 6), "dLogLoss": safe(ds["dLogLoss"], 6),
                "ci_gid": ds["ci_gid"], "ci_date": ds["ci_date"],
                "p_gid": ds["p_gid"], "p_date": ds["p_date"],
            }
    # live quote taker + probability vs Kalshi mid
    live_quotes_out = {"rows": int(len(lq)), "n_games": int(lq["gid"].nunique()) if len(lq) else 0,
                       "n_dates": int(lq["date"].nunique()) if len(lq) else 0,
                       "date_min": str(lq["date"].min()) if len(lq) else None,
                       "date_max": str(lq["date"].max()) if len(lq) else None,
                       "by_arm": {}, "cells": {}}
    if len(lq):
        lq = lq.copy()
        # merge state predictions
        smap = st.set_index("sid")[["p_base_y_next", "p_coach_y_next", "p_pbp_y_next", "p_full_y_next",
                                    "p_base_y_fav15", "p_coach_y_fav15", "p_pbp_y_fav15", "p_full_y_fav15"]]
        lq = lq.merge(smap, left_on="sid", right_index=True, how="left")
        lq["p_base"] = np.where(lq["target"] == "y_fav15", lq["p_base_y_fav15"], lq["p_base_y_next"])
        for tag in MODELS_LIVE:
            lq["p_" + tag] = np.where(lq["target"] == "y_fav15", lq["p_" + tag + "_y_fav15"],
                                      lq["p_" + tag + "_y_next"])
        lq["fee"] = fee_taker_ceil(lq["ask"].to_numpy(float))
        lq["profit"] = lq["y"].to_numpy(float) - (lq["ask"].to_numpy(float) + lq["fee"].to_numpy(float))
        for arm_name, za in lq.groupby("arm"):
            live_quotes_out["by_arm"][arm_name] = {
                "n": int(len(za)), "n_games": int(za["gid"].nunique()),
                "n_dates": int(za["date"].nunique()),
                "mean_ask": safe(za["ask"].mean(), 5), "hit": safe(za["y"].mean(), 5),
            }
            for tag in MODELS_LIVE:
                # probability vs Kalshi mid
                ds = add_diff_formal(
                    tests, f"f3liveq|{tag}|{arm_name}", "FBQ592_F3_LIVE_Q", "F3",
                    za["y"].to_numpy(float), za["fair_mid_yes"].to_numpy(float),
                    za["p_" + tag].to_numpy(float),
                    za["gid"].astype(str).to_numpy(), za["date"].astype(str).to_numpy(),
                    extra={"model": tag, "arm": arm_name, "baseline": "Kalshi_mid"},
                    seed_off=hash((tag, arm_name)) % 41)
                stt = roi_stats(za["y"].to_numpy(float), za["ask"].to_numpy(float),
                                za["gid"].astype(str).to_numpy(), za["date"].astype(str).to_numpy(),
                                seed_off=hash((tag, arm_name)) % 37)
                live_quotes_out["cells"].setdefault(arm_name, {})[tag] = {
                    "n": stt["n"], "n_games": stt["n_games"], "n_dates": stt["n_dates"],
                    "hit": safe(stt["hit"], 5), "mean_ask": safe(stt["mean_ask"], 5),
                    "taker_roi_ceil": safe(stt["roi"], 6),
                    "roi_ci_gid": stt["ci_gid"], "roi_ci_date": stt["ci_date"],
                    "dBrier": safe(ds["dBrier"], 6), "dLogLoss": safe(ds["dLogLoss"], 6),
                    "q_bh_gid": None,
                }
                if stt["n"] > 0 and stt["roi"] is not None:
                    add_formal(tests, f"f3livetaker|{tag}|{arm_name}|taker_roi_ceil",
                               "FBQ592_F3_LIVE_TAKER", "F3", "taker_roi_ceil", stt["roi"],
                               stt["ci_gid"], stt["ci_date"], stt["p_gid"], stt["p_date"],
                               stt["n"], stt["n"],
                               {"model": tag, "arm": arm_name, "n_dates": stt["n_dates"],
                                "n_games": stt["n_games"], "mean_ask": safe(stt["mean_ask"], 5),
                                "hit": safe(stt["hit"], 5)})
        # pooled live quotes across arms
        for tag in MODELS_LIVE:
            ds = add_diff_formal(
                tests, f"f3liveq|{tag}|POOLED", "FBQ592_F3_LIVE_Q", "F3",
                lq["y"].to_numpy(float), lq["fair_mid_yes"].to_numpy(float),
                lq["p_" + tag].to_numpy(float),
                lq["gid"].astype(str).to_numpy(), lq["date"].astype(str).to_numpy(),
                extra={"model": tag, "arm": "POOLED", "baseline": "Kalshi_mid"},
                seed_off=hash((tag, "POOLED")) % 31)
            stt = roi_stats(lq["y"].to_numpy(float), lq["ask"].to_numpy(float),
                            lq["gid"].astype(str).to_numpy(), lq["date"].astype(str).to_numpy(),
                            seed_off=hash((tag, "POOLED")) % 29)
            live_quotes_out["cells"].setdefault("POOLED", {})[tag] = {
                "n": stt["n"], "n_games": stt["n_games"], "n_dates": stt["n_dates"],
                "hit": safe(stt["hit"], 5), "mean_ask": safe(stt["mean_ask"], 5),
                "taker_roi_ceil": safe(stt["roi"], 6),
                "roi_ci_gid": stt["ci_gid"], "roi_ci_date": stt["ci_date"],
                "dBrier": safe(ds["dBrier"], 6), "dLogLoss": safe(ds["dLogLoss"], 6),
            }
            if stt["n"] > 0 and stt["roi"] is not None:
                add_formal(tests, f"f3livetaker|{tag}|POOLED|taker_roi_ceil",
                           "FBQ592_F3_LIVE_TAKER", "F3", "taker_roi_ceil", stt["roi"],
                           stt["ci_gid"], stt["ci_date"], stt["p_gid"], stt["p_date"],
                           stt["n"], stt["n"],
                           {"model": tag, "arm": "POOLED", "n_dates": stt["n_dates"],
                            "n_games": stt["n_games"], "mean_ask": safe(stt["mean_ask"], 5),
                            "hit": safe(stt["hit"], 5)})
    live_cov_gate = bool(live_quotes_out["rows"] >= 50 and live_quotes_out["n_dates"] >= MIN_DATES
                         and live_quotes_out["n_games"] >= MIN_DATES)
    live_states_summary = {
        "states_total": int(len(st)), "states_anchor_ok": int(len(st_a)),
        "games_total": int(st["event_id"].nunique()), "dates_total": int(st["date"].nunique()),
        "date_min": str(st["date"].min()) if len(st) else None,
        "date_max": str(st["date"].max()) if len(st) else None,
        "base_rate_y_next": safe(st["y_next"].mean()),
        "base_rate_y_fav15": safe(st["y_fav15"].mean()),
        "base_rate_y_plus2": safe(st["y_plus2"].mean()),
        "prob_cells": live_prob,
        "live_quotes": live_quotes_out,
        "live_coverage_gate": live_cov_gate,
        "live_quote_dates": live_quotes_out["n_dates"],
        "live_quote_games": live_quotes_out["n_games"],
        "live_quote_rows": live_quotes_out["rows"],
    }
    log(f"F3 live: states={len(st)} anchor_ok={len(st_a)} quotes={len(lq)} "
        f"live_quote_dates={live_quotes_out['n_dates']} coverage_gate={live_cov_gate}")
    return live_states_summary


CREATIVE_FEATS = [
    "pbp_p3_goal_rate", "pbp_p3_sog_rate", "pbp_trail_pulled", "pbp_last_goal_age",
    "pbp_turnover_net", "trail_pull_aggr", "trail_fpr_mean1", "lead_fpr_mean1",
    "trail_early_rate1", "lead_en_for", "trail_ea_gf", "en_x_early",
]


def run_t2735u(st, tests, results):
    log("t2735u creative PBP/coach feature WF screening...")
    rows = []
    for fold in FOLDS:
        fname = fold["name"]
        tr = st[st["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
        te = st[st["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
        for target in ["y_next", "y_fav15"]:
            base_fit = fit_logit(tr[BASE_F].to_numpy(float), tr[target].to_numpy(float), LAM_RIDGE)
            pb_tr = pred_logit(base_fit, tr[BASE_F].to_numpy(float))
            pb_te = pred_logit(base_fit, te[BASE_F].to_numpy(float))
            off_tr = logit_p(pb_tr)
            off_te = logit_p(pb_te)
            for feat in CREATIVE_FEATS:
                Xtr = tr[BASE_F + [feat]].to_numpy(float)
                Xte = te[BASE_F + [feat]].to_numpy(float)
                mod = fit_offset_logit(Xtr, tr[target].to_numpy(float), off_tr, LAM_RIDGE)
                pm = pred_offset_logit(mod, Xte, off_te)
                ds = add_diff_formal(
                    tests, f"t2735u|{feat}|{fname}|{target}", "FBQ592_T2735U_CREATIVE", fname,
                    te[target].to_numpy(float), pb_te, pm,
                    te["gid"].astype(str).to_numpy(), te["date"].astype(str).to_numpy(),
                    extra={"feature": feat, "target": target, "baseline": "B1_live_market"},
                    seed_off=hash((feat, fname, target)) % 23)
                rows.append({
                    "feature": feat, "fold": fname, "target": target,
                    "n": ds["n"], "dBrier": safe(ds["dBrier"], 6),
                    "dLogLoss": safe(ds["dLogLoss"], 6),
                    "ci_gid": ds["ci_gid"], "p_gid": ds["p_gid"], "p_date": ds["p_date"],
                })
    rows_sorted = sorted(rows, key=lambda x: (x["dBrier"] if x["dBrier"] is not None else -99), reverse=True)
    out = {"new_creative": CREATIVE_FEATS, "source": "local PBP situationCode/goal/play events + causal coach traits",
           "n_cells": len(rows), "top10": rows_sorted[:10],
           "n_positive_dBrier": int(sum(1 for r in rows if (r["dBrier"] or 0) > 0))}
    log(f"t2735u: cells={len(rows)} positive_dBrier={out['n_positive_dBrier']} top={rows_sorted[0] if rows_sorted else None}")
    return out


def run_maker_sim(f3_legs, lq):
    log("running maker_fill_simulator standardization on fbq404_work/shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    if "side" in sdf.columns:
        sdf["side_l"] = sdf["side"].astype(str).str.lower()
    else:
        sdf["side_l"] = ""
    nhl = sdf[sdf["sport"].astype(str).str.upper() == "NHL"].copy() if "sport" in sdf.columns else sdf.iloc[0:0]
    panel_tickers = set(f3_legs["ticker"].astype(str)) if len(f3_legs) else set()
    live_tickers = set(lq["ticker"].astype(str)) if len(lq) else set()
    direct_overlap = int(sum(1 for t in sdf["ticker"] if t.startswith("KXNHLTOTAL-") or t.startswith("KXNHLSPREAD-")))
    panel_overlap = int(sum(1 for t in nhl["ticker"] if t in panel_tickers or t in live_tickers))
    out.update({
        "available": True,
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
        "panel_tickers": int(len(panel_tickers)),
        "live_tickers": int(len(live_tickers)),
        "overlap_rows_nhl_panel": panel_overlap,
        "overlap_rows_kxnhl_game_series": direct_overlap,
        "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"],
        "maker_claim": False,
        "note": ("shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with "
                 "FBQ-592 game-line panels. maker_fill_simulator was run per CoS-064 Guardrail 3; "
                 "no maker-priced ROI/EDGE claim is made."),
    })
    try:
        if "L_bid" in sdf.columns and "fill_bid" in sdf.columns:
            stg = sim.cell_stats(sdf, "L_bid", "fill_bid", B=B_BOOT, seed=SEED + 77, include_date=True)
            if stg is not None:
                pt = stg.get("point", {})
                out["generic_shadow_cell"] = {
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": safe(pt.get("fill_rate"), 6),
                    "y_all": safe(pt.get("y_all"), 6), "y_fill": safe(pt.get("y_fill"), 6),
                    "adverse_vs_all": safe(pt.get("adverse_vs_all"), 6),
                    "roi_fill_ceil": safe(pt.get("roi_fill_ceil"), 6),
                    "roi_uncond_ceil": safe(pt.get("roi_uncond_ceil"), 6),
                    "p_roi_fill_pos_gid": safe((stg.get("ci_gid", {}) or {}).get("p_roi_fill_pos"), 6),
                }
    except Exception as e:
        out["generic_error"] = str(e)
    log(f"maker sim: nhl_rows={len(nhl)} series={out['nhl_series_counts']} "
        f"overlap_panel={panel_overlap} kxnhl_direct={direct_overlap}")
    return out


def run_frozen_eval(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 pregame taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None
        variant = None
        pcol = "p_full"
        if gates.get("edge_hits") and all(k in gates["edge_hits"][0] for k in ("band", "market", "model", "arm")):
            h = gates["edge_hits"][0]
            bm = legs[(legs["band"] == h["band"]) & (legs["market"] == h["market"])].copy()
            p_h = "p_" + h["model"]
            if h["arm"] == "EDGE_ASK":
                mask = (bm[p_h].to_numpy(float) - bm["ask"].to_numpy(float)) >= 0.02
            elif h["arm"] == "EDGE_MID":
                mask = (bm[p_h].to_numpy(float) - bm["p_mid"].to_numpy(float)) >= 0.02
            elif h["arm"] == "YES":
                mask = bm["side_yes"].to_numpy() == 1
            elif h["arm"] == "NO":
                mask = bm["side_yes"].to_numpy() == 0
            else:
                mask = np.ones(len(bm), dtype=bool)
            if int(mask.sum()) >= 40:
                sub = bm.loc[mask].copy()
                variant = f"FBQ592_F3_{h['model']}_{h['band']}_{h['market']}_{h['arm']}"
                pcol = p_h
        def _bmask(df, band_name):
            for bb, lo, hi in BANDS:
                if bb == band_name:
                    return (df["ask"].to_numpy(float) >= lo - 1e-9) & (df["ask"].to_numpy(float) <= hi + 1e-9)
            return np.ones(len(df), dtype=bool)
        if sub is None:
            mask = _bmask(legs, PRIMARY_BAND)
            sub = legs[mask].copy()
            variant = f"FBQ592_F3_full_{PRIMARY_BAND}_POOLED_ALL"
        if len(sub) < 40:
            for b, _lo, _hi in BANDS:
                mask = _bmask(legs, b)
                if int(mask.sum()) >= 40:
                    sub = legs[mask].copy()
                    variant = f"FBQ592_F3_full_{b}_POOLED_ALL"
                    break
        fsum["variant"] = variant
        if sub is None or len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["p_mid"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ592", "--variant-id", variant,
               "--family", "fbq592_live_nhl_p3_pull", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def test_pass(t, require_dates=None, min_n=MIN_CELL):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg, qd = t.get("q_bh_p_gid"), t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if (t.get("n_a") or 0) < min_n:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or int(nd) < int(require_dates):
            return False
    return True


def compute_gates(results, tests):
    by_id = {t["id"]: t for t in tests}
    deploy_hits = []
    for tag in MODELS_LIVE:
        for target in ["y_next", "y_fav15", "y_plus2"]:
            ok = True
            vals = {}
            for fold in ["F1", "F2"]:
                t1 = by_id.get(f"live|{tag}|{target}|{fold}|dBrier")
                t2 = by_id.get(f"live|{tag}|{target}|{fold}|dLogLoss")
                if not (test_pass(t1) and test_pass(t2)):
                    ok = False
                    break
                vals[fold] = {"F1_est": t1.get("est"), "F2_est": t2.get("est")}
            if ok:
                deploy_hits.append({
                    "model": tag, "target": target, "baseline": "B1_live_market",
                    "F1_dBrier": by_id.get(f"live|{tag}|{target}|F1|dBrier", {}).get("est"),
                    "F2_dBrier": by_id.get(f"live|{tag}|{target}|F2|dBrier", {}).get("est"),
                    "F1_dLogLoss": by_id.get(f"live|{tag}|{target}|F1|dLogLoss", {}).get("est"),
                    "F2_dLogLoss": by_id.get(f"live|{tag}|{target}|F2|dLogLoss", {}).get("est"),
                })
    # F3 pregame probability hits vs Kalshi mid
    f3_prob_hits = []
    for tag in PRE_MODELS:
        for market in ["total", "spread"]:
            t1 = by_id.get(f"f3preprob|{tag}|{market}|dBrier")
            t2 = by_id.get(f"f3preprob|{tag}|{market}|dLogLoss")
            if test_pass(t1) and test_pass(t2):
                f3_prob_hits.append({"model": tag, "market": market,
                                     "dBrier": t1.get("est"), "dLogLoss": t2.get("est")})
    # F3 live probability hits vs B1_live_market (9 dates; not 15-date F3 quote gate)
    f3_live_prob_hits = []
    for tag in MODELS_LIVE:
        for target in ["y_next", "y_fav15", "y_plus2"]:
            t1 = by_id.get(f"f3live|{tag}|{target}|dBrier")
            t2 = by_id.get(f"f3live|{tag}|{target}|dLogLoss")
            if test_pass(t1) and test_pass(t2):
                f3_live_prob_hits.append({"model": tag, "target": target,
                                          "dBrier": t1.get("est"), "dLogLoss": t2.get("est"),
                                          "n_dates": (t1.get("extra") or {}).get("n_dates")})
    # F3 live taker hits requiring 15 ET dates
    edge_hits = []
    for t in tests:
        if not t["family"] == "FBQ592_F3_LIVE_TAKER":
            continue
        if not t["id"].endswith("|taker_roi_ceil"):
            continue
        if test_pass(t, require_dates=MIN_DATES):
            edge_hits.append({"id": t["id"], "est": t.get("est"), "n": t.get("n_a"),
                              "n_dates": (t.get("extra") or {}).get("n_dates"),
                              "model": (t.get("extra") or {}).get("model"),
                              "arm": (t.get("extra") or {}).get("arm")})
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("full_f3_coverage_gate"))
    live_gate = bool((results.get("f3_live_study", {}) or {}).get("live_coverage_gate"))
    # deployable fix per prompt: beats BOTH OOS on F1/F2 AND F3 Brier/logloss (or AS) with BH<=0.05
    deploy_fix_hits = []
    if deploy_hits and (f3_prob_hits or f3_live_prob_hits):
        deploy_fix_hits = deploy_hits
    EDGE = bool(len(edge_hits) > 0 and f3_gate and live_gate)
    DEPLOYABLE_FIX = bool(len(deploy_fix_hits) > 0 and f3_gate)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_fix_hits,
        "hist_live_deploy_hits": deploy_hits,
        "f3_pregame_prob_hits": f3_prob_hits,
        "f3_live_prob_hits": f3_live_prob_hits,
        "full_f3_coverage_gate": f3_gate,
        "f3_live_coverage_gate": live_gate,
        "note": ("EDGE requires beating B1_live_market OOS on F1 & F2 dBrier/dLogLoss "
                 "(clustered 95% CI > 0, BH q<=0.05, n>=20) AND positive net-of-fee "
                 "taker ROI on 15+ ET-date live F3 real Kalshi asks (plus F3 coverage gate). "
                 "Local live Kalshi ladder batches cover only 3 ET dates (Dec 9-13 captures), "
                 "so live quote coverage gate is false; maker overlap zero."),
    }


# ---------------------------------------------------------------------------
# Report + MASTER append
# ---------------------------------------------------------------------------
def write_report(res):
    L = []
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    hs = res["hist_live_study"]
    hp = res["hist_pregame_study"]
    f3p = res["f3_pregame_study"]
    f3l = res["f3_live_study"]
    L.append("# FBQ-592 - Live In-Game NHL P3 1-Goal Game (10:00..4:00 Left) x Coach Empty-Net Pull-Time Aggressiveness -> Live Alt-Total OVER & Favorite -1.5")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {SEED}  |  B={B_BOOT}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Global quote_time_log audit: rows={cov['quote_time_log']['rows']:,}, "
             f"unique legs={cov['quote_time_log']['unique_legs']:,}, "
             f"games={cov['quote_time_log']['unique_games']:,}, "
             f"ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled ET dates={cov['results_jsonl']['unique_settled_dates']}.")
    L.append(f"- Global full F3 coverage gate (15+ ET dates / 23k+ legs): **{cov['full_f3_coverage_gate']}**.")
    L.append(f"- F3 pregame real Kalshi panel: tickers={f3p['n_tickers']:,}, games={f3p['n_games']}, "
             f"ET dates={f3p['n_dates']} ({f3p['date_min']}..{f3p['date_max']}), "
             f"side legs={f3p['n_side_legs']:,}; band counts="
             f"`{json.dumps(_json_clean(f3p.get('band_counts', {})), default=str)[:700]}`; "
             f"Nov 28-29 excluded.")
    L.append(f"- Settlement validation (box final scores vs Kalshi settled JSON; FBQ-496 style): "
             f"`{json.dumps(_json_clean(cov.get('settlement_validation', {})), default=str)[:700]}`.")
    L.append(f"- Historical F1/F2: games={cov['hist_games']:,} per fold; PBP states="
             f"{cov['pbp_states_hist']:,} across {cov['pbp_games']:,} games; "
             f"zero gid overlap in folds.")
    L.append(f"- Live capture: P3 1-goal states={f3l['states_total']} games={f3l['games_total']} "
             f"ET dates={f3l['dates_total']} ({f3l['date_min']}..{f3l['date_max']}); "
             f"anchored states={f3l['states_anchor_ok']}.")
    L.append(f"- Live real Kalshi ladder quotes: rows={f3l['live_quotes']['rows']} "
             f"games={f3l['live_quotes']['n_games']} ET dates={f3l['live_quotes']['n_dates']} "
             f"({f3l['live_quotes']['date_min']}..{f3l['live_quotes']['date_max']}); "
             f"live coverage gate=False (<15 ET dates).")
    L.append("")
    L.append("## 2. Historical OOS live-state results (F1/F2) vs B1_live_market")
    L.append("")
    L.append("| Fold | Target | Model | n states | games | dates | B1 Brier | Model Brier | dBrier | dBrier CI(gid) | dBrier CI(date) | dLogLoss |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for fold in ["F1", "F2"]:
        for target in ["y_next", "y_fav15", "y_plus2"]:
            rec = hs["folds"].get(fold, {}).get(target, {})
            for tag in MODELS_LIVE:
                c = rec.get(tag, {})
                if not c:
                    continue
                L.append(f"| {fold} | {target} | {tag} | {c.get('n', 0):,} | {c.get('n_games', 0)} | "
                         f"{c.get('n_dates', 0)} | {_fmt(c.get('brier_b1'), 5)} | "
                         f"{_fmt(c.get('brier_model'), 5)} | {_fmt(c.get('dBrier'), 5)} | "
                         f"{_ci(c.get('dBrier_ci_gid'))} | {_ci(c.get('dBrier_ci_date'))} | "
                         f"{_fmt(c.get('dLogLoss'), 5)} |")
    L.append("")
    L.append("## 3. Historical OOS pregame ticker results (F1/F2) vs B1_market_close")
    L.append("")
    L.append("| Fold | Market | Model | n tickers | games | dates | B1 Brier | Model Brier | dBrier | dBrier CI(gid) | dBrier CI(date) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for fold in ["F1", "F2"]:
        for market in ["total", "spread"]:
            for tag in PRE_MODELS:
                c = hp["folds"].get(fold, {}).get(tag, {}).get(market, {})
                if not c:
                    continue
                L.append(f"| {fold} | {market} | {tag} | {c.get('n_test_tickers', 0):,} | "
                         f"{c.get('n_games', 0)} | {c.get('n_dates', 0)} | "
                         f"{_fmt(c.get('brier_b1'), 5)} | {_fmt(c.get('brier_model'), 5)} | "
                         f"{_fmt(c.get('dBrier'), 5)} | {_ci(c.get('ci_gid'))} | {_ci(c.get('ci_date'))} |")
    L.append("")
    L.append("## 4. F3 Dec-2026 pregame real Kalshi ask results")
    L.append("")
    L.append("| Band | Market | Model | Arm | n | dates | ask | hit | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | dLogLoss |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for b, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            rec = f3p.get("taker_cells", {}).get(b, {}).get(market, {})
            for tag in PRE_MODELS:
                for arm in ["ALL", "YES", "NO", "EDGE_ASK", "EDGE_MID"]:
                    c = rec.get(tag, {}).get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    L.append(f"| {b} | {market} | {tag} | {arm} | {c.get('n', 0):,} | "
                             f"{c.get('n_dates', 0)} | {_fmt(c.get('mean_ask'), 4)} | "
                             f"{_fmt(c.get('hit'), 4)} | {_fmt(c.get('taker_roi_ceil'), 4)} | "
                             f"{_ci(c.get('roi_ci_gid'))} | {_ci(c.get('roi_ci_date'))} | "
                             f"{_fmt(c.get('dBrier'), 5)} | {_fmt(c.get('dLogLoss'), 5)} |")
    L.append("")
    L.append("## 5. F3 live capture panel (state model vs B1_live_market + live Kalshi asks)")
    L.append("")
    L.append(f"- Live state probability OOS (anchor-ok states={f3l['states_anchor_ok']}): "
             f"`{json.dumps(_json_clean(f3l.get('prob_cells', {})), default=str)[:1600]}`")
    L.append(f"- Live Kalshi quote cells: "
             f"`{json.dumps(_json_clean(f3l.get('live_quotes', {}).get('cells', {})), default=str)[:1600]}`")
    L.append("")
    L.append("## 6. t2735u creative PBP/coach features")
    L.append("")
    L.append(f"- New creative candidates: `{json.dumps(_json_clean(res.get('t2735u_features', {})), default=str)[:1500]}`")
    L.append("")
    L.append("## 7. Maker fill-conditional diagnostic")
    L.append("")
    L.append(f"- `{json.dumps(_json_clean(res.get('maker_sim', {})), default=str)[:1500]}`")
    L.append("")
    L.append("## 8. Multiplicity, gates & verdict")
    L.append("")
    L.append(f"- Formal cells: **{fs['n_tests']}**; BH q<=0.05 (gid/date): "
             f"**{fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}**; Holm <=0.05 (gid/date): "
             f"**{fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}**.")
    L.append(f"- Gates: EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, "
             f"verdict=**{g['verdict']}**; hist_live_deploy_hits={len(g['hist_live_deploy_hits'])}, "
             f"f3_pregame_prob_hits={len(g['f3_pregame_prob_hits'])}, "
             f"f3_live_prob_hits={len(g['f3_live_prob_hits'])}, "
             f"live_taker_15date_hits={len(g['edge_hits'])}; "
             f"full_f3_coverage_gate={g['full_f3_coverage_gate']}, "
             f"f3_live_coverage_gate={g['f3_live_coverage_gate']}.")
    L.append(f"- Gate note: {g['note']}")
    L.append("")
    L.append("## 9. Frozen evaluator + blind recompute")
    L.append("")
    L.append(f"- Primary row variant: `{res.get('frozen_evaluator', {}).get('variant')}` "
             f"({res.get('frozen_evaluator', {}).get('preds_rows')} rows, "
             f"{res.get('frozen_evaluator', {}).get('n_dates')} dates)")
    L.append(f"- frozen_evaluator: `{json.dumps(_json_clean(res.get('frozen_evaluator')), default=str)[:1000]}`")
    L.append(f"- blind_recompute: `{json.dumps(_json_clean(res.get('blind_recompute')), default=str)[:1000]}`")
    L.append("- Temp prediction CSV/JSON deleted after evaluation; no raw prediction dumps retained.")
    L.append("")
    L.append("## 10. Guardrail audit & reproducibility")
    L.append("")
    L.append("- Real-vig closing anchors only for F1/F2 (`games_analysis.pkl` close_tot/close_p_over/close_p_ml); "
             "`translated_main_fair` rows used = 0; no synthetic-ask ROI claim.")
    L.append("- F3 pregame uses real Kalshi asks from quote_time_log (spread<=0.05, asks in (0,1), "
             "exact ceil taker fees), ET `slate_date` from game_start_utc, Nov 28-29 excluded, global "
             "15+ ET dates / 23k+ legs coverage gate checked; outcomes from box final scores validated "
             "against Kalshi settled JSON.")
    L.append("- Live F3 uses real Dec-2026 live Kalshi ladder asks from joined_ladder batches (latest prior "
             "batch <=300s, spread<=0.05, exact ceil taker fees); only 3 ET dates available (Dec 9-13 "
             "captures) so live 15-date quote coverage gate is false and no live F3 ROI/EDGE claim is made.")
    L.append("- Maker diagnostic ran `maker_fill_simulator.py` standardization on "
             "`fbq404_work/shadow_sim.parquet`; zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim.")
    L.append("- Historical PBP cache 2026-27 covers through Dec 3; causal coach traits for F3/live use games "
             "strictly before each ET slate_date. Coach identity absent locally; franchise team is proxy. "
             "Local schemas have no coach id; team trait shrinkage K=15 toward league prior.")
    L.append("- No SQLite database opened or written; read-only derived parquet/pkl/json/gz PBP cache only; "
             "no live wiring/bets/APIs/secrets/git push.")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `{STEM}.json`; "
             f"report: `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    f3p = res["f3_pregame_study"]
    f3l = res["f3_live_study"]
    lines = [
        "",
        "## FBQ-592 verified summary (2026-12-25)",
        f"1. **FBQ-592 live NHL P3 1-goal (10:00..4:00 left) x coach empty-net pull-time -> live alt-total OVER & favorite -1.5: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={fs['n_tests']}, "
        f"BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}, Holm={fs['n_holm_gid_le05']}; B=2000 gid/date cluster bootstrap).",
        f"2. **Coverage:** F1/F2 real-vig games={cov['hist_games']:,}/fold (translated_main_fair used=0), "
        f"PBP P3 1-goal states={cov['pbp_states_hist']:,} across {cov['pbp_games']:,} games; "
        f"F3 pregame real Kalshi tickers={f3p['n_tickers']:,} / side legs={f3p['n_side_legs']:,} / "
        f"{f3p['n_dates']} ET dates ({f3p['date_min']}..{f3p['date_max']}); global F3 coverage gate={cov['full_f3_coverage_gate']}; "
        f"settlement validation={cov.get('settlement_validation', {}).get('panel_total', {}).get('rate')}/"
        f"{cov.get('settlement_validation', {}).get('panel_spread', {}).get('rate')}.",
        f"3. **Live/F3:** capture states={f3l['states_total']} games={f3l['games_total']} dates={f3l['dates_total']}; "
        f"matched live Kalshi quote rows={f3l['live_quotes']['rows']} dates={f3l['live_quotes']['n_dates']} "
        f"(live 15-date coverage gate={g['f3_live_coverage_gate']}); hist_live_deploy_hits={len(g['hist_live_deploy_hits'])}, "
        f"f3_pregame_prob_hits={len(g['f3_pregame_prob_hits'])}, live_taker_hits={len(g['edge_hits'])}; "
        f"maker shadow overlap rows={res.get('maker_sim', {}).get('overlap_rows_nhl_panel')} "
        f"(NHL series={res.get('maker_sim', {}).get('nhl_series_counts')}); no maker claim.",
        f"4. **Guardrails:** zero translated_main_fair/synthetic-ask rows; F1/F2 real-vig closing anchors; "
        f"F3 real asks spread<=0.05 exact ceil fees ET slate_date Nov 28-29 excluded; maker_fill_simulator.py run on "
        f"fbq404_work/shadow_sim.parquet (zero game-line overlap); frozen_evaluator="
        f"{res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')} ROI, "
        f"blind={res.get('blind_recompute', {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
        f"no SQLite opened/written, no live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-592 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-592 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    tests = []
    qdf, coverage, adf = build_f3_quote_panel()
    gm_raw = parse_nhl_box()
    st_pbp, tg, team_names = parse_pbp()
    lookup = TraitLookup(tg)
    # historical states
    ga = pd.read_pickle(GAMES_ANALYSIS)
    ga["gid"] = ga["gid"].astype(str)
    ga["season_s"] = ga["season"].map({2023: "2023-24", 2024: "2024-25",
                                        2025: "2025-26", 2026: "2026-27"})
    ga["date"] = ga["date"].astype(str).str[:10]
    ga_cols = ["gid", "season_s", "date", "team_h", "team_a", "total", "margin",
               "close_tot", "close_p_over", "close_p_ml"]
    ga = ga[[c for c in ga_cols if c in ga.columns]].copy()
    ga = ga.rename(columns={"total": "final_total", "margin": "final_margin"})
    st = st_pbp[st_pbp["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    st = st.merge(ga[["gid", "season_s", "final_total", "final_margin",
                      "close_tot", "close_p_over", "close_p_ml"]],
                  left_on=["gid", "season"], right_on=["gid", "season_s"], how="left")
    st = st[st["final_total"].notna() & st["close_tot"].notna()
            & st["close_p_over"].notna() & st["close_p_ml"].notna()].copy()
    st["y_next"] = (st["final_total"] > st["cur_total"]).astype(float)
    st["y_plus2"] = (st["final_total"] > st["cur_total"] + 1.5).astype(float)
    st["y_fav15"] = np.where(st["lead_home"] == 1, st["final_margin"] >= 2,
                             st["final_margin"] <= -2).astype(float)
    st = attach_hist_state_features(st, lookup)
    log(f"hist states merged={len(st):,} games={st['gid'].nunique():,} dates={st['date'].nunique()} "
        f"years={st['season'].value_counts().to_dict()} base_y_next={st['y_next'].mean():.4f}")
    hist_live_out = run_hist_live(st, tests, {})
    # historical pregame tickers
    hist_games = ga.rename(columns={"season_s": "season"}).copy()
    hist_games = hist_games[hist_games["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"])].copy()
    hist_games = hist_games[hist_games["date"].notna()].copy()
    hist_games["date_int"] = hist_games["date"].str.replace("-", "").astype(int)
    hist_games["close_p_over"] = pd.to_numeric(hist_games["close_p_over"], errors="coerce")
    hist_games["close_p_ml"] = pd.to_numeric(hist_games["close_p_ml"], errors="coerce")
    hist_games["close_tot"] = pd.to_numeric(hist_games["close_tot"], errors="coerce")
    hist_games = hist_games.dropna(subset=["final_total", "final_margin", "close_tot",
                                           "close_p_over", "close_p_ml"]).copy()
    hist_tick = build_hist_tickers(hist_games, lookup)
    hist_pregame_out = run_hist_pregame(hist_tick, hist_games, tests, {})
    # F3 pregame
    f3, settlement_val = build_f3_pregame(qdf, gm_raw, lookup)
    f3, f3_legs, f3_pregame_summary = run_f3_pregame(f3, hist_pregame_out, tests, {})
    f3_pregame_summary["settlement_validation"] = settlement_val
    # live capture
    states_cap, fin_cap, team_by_event = load_live_capture()
    anchors = build_live_anchors(adf, team_by_event)
    lq = build_live_quotes(states_cap, fin_cap, team_by_event)
    f3_live_summary = run_f3_live(states_cap, lookup, anchors, fin_cap, lq, hist_live_out, tests, {})
    # t2735u
    t2735u_out = run_t2735u(st, tests, {})
    # maker sim
    maker_out = run_maker_sim(f3_legs, lq)
    # multiplicity
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": len(tests),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "n_q_fam_gid_le05": int(sum(1 for t in tests if (t.get("q_fam_p_gid") or 1) <= 0.05)),
        "n_sig_any": int(sum(1 for t in tests if ((t.get("q_bh_p_gid") or 1) <= 0.05
                                                   or (t.get("q_bh_p_date") or 1) <= 0.05))),
    }
    # compact live summary with q values
    by_id = {t["id"]: t for t in tests}
    for arm_name, rec in f3_live_summary.get("live_quotes", {}).get("cells", {}).items():
        for tag, c in rec.items():
            tt = by_id.get(f"f3liveq|{tag}|{arm_name}|dBrier")
            c["q_bh_gid"] = tt.get("q_bh_p_gid") if tt else None
    results = {
        "study": STUDY, "stem": STEM, "generated": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": None,
        "data_coverage": {
            "quote_time_log": coverage["quote_time_log"],
            "results_jsonl": coverage["results_jsonl"],
            "by_sport": coverage["by_sport"],
            "full_f3_coverage_gate": coverage["full_f3_coverage_gate"],
            "hist_games": int(len(hist_games)),
            "pbp_states_hist": int(len(st)),
            "pbp_games": int(st["gid"].nunique()),
            "settlement_validation": settlement_val,
        },
        "hist_live_study": {k: v for k, v in hist_live_out.items() if k != "final_models"},
        "hist_pregame_study": {k: v for k, v in hist_pregame_out.items()
                               if k not in ("final_models", "b1_all")},
        "f3_pregame_study": f3_pregame_summary,
        "f3_live_study": f3_live_summary,
        "t2735u_features": t2735u_out,
        "maker_sim": maker_out,
        "formal_summary": formal_summary,
        "formal_tests": tests,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "realvig_hist_anchor": "games_analysis.pkl close_tot/close_p_over/close_p_ml",
            "f3_real_asks": "quote_time_log KXNHLTOTAL/KXNHLSPREAD spread<=0.05 exact ceil taker fee",
            "f3_live_real_asks": "joined_ladder batches latest prior <=300s spread<=0.05 exact ceil taker fee",
            "et_slate_date": True,
            "full_f3_coverage_gate": coverage["full_f3_coverage_gate"],
            "live_coverage_gate": f3_live_summary["live_coverage_gate"],
            "maker_sim_run": True,
            "sqlite_opened": False,
        },
        "limitations": [
            "Coach identity absent from local schemas; franchise team is coach proxy (same as FBQ-581).",
            "Live Kalshi ladder batches cover only 3 ET dates (Dec 9-13 captures); live 15-date F3 gate is false.",
            "PBP cache 2026-27 covers through Dec 3 2026; F3/live team traits are causal per ET date.",
            "results.jsonl has no KXNHLTOTAL/KXNHLSPREAD rows; F3 line outcomes use box final scores validated against Kalshi settled JSON (FBQ-496 precedent).",
            "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; no maker-priced ROI claim.",
            "F1/F2 have no real Kalshi game-line asks; B1_live_market/B1_market_close are train-fit market-anchored empirical residual models; no F1/F2 ROI claim.",
        ],
    }
    gates = compute_gates(results, tests)
    results["gates"] = gates
    results["verdict"] = gates["verdict"]
    # compact summaries
    hist_summaries = []
    for fold in ["F1", "F2"]:
        for target in ["y_next", "y_fav15", "y_plus2"]:
            rec = hist_live_out["folds"].get(fold, {}).get(target, {})
            for tag in MODELS_LIVE:
                c = rec.get(tag, {})
                if c and c.get("n"):
                    tt = by_id.get(f"live|{tag}|{target}|{fold}|dBrier", {})
                    hist_summaries.append({
                        "fold": fold, "target": target, "model": tag, "n": c.get("n"),
                        "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["hist_summaries"] = {"live_cells": hist_summaries[:60]}
    f3_summaries = []
    for b, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            rec = f3_pregame_summary.get("taker_cells", {}).get(b, {}).get(market, {})
            for tag in PRE_MODELS:
                c = rec.get(tag, {}).get("ALL", {})
                if c and c.get("n"):
                    tt = by_id.get(f"f3pre|{tag}|{market}|{b}|ALL|taker_roi_ceil", {})
                    f3_summaries.append({
                        "band_market": f"{b}__{market}", "model": tag, "n": c.get("n"),
                        "n_dates": c.get("n_dates"), "taker_roi_ceil": c.get("taker_roi_ceil"),
                        "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["f3_summaries"] = {"ALL_cells": f3_summaries[:40]}
    frozen_sum, blind_sum = run_frozen_eval(f3_legs, gates)
    results["frozen_evaluator"] = frozen_sum
    results["blind_recompute"] = blind_sum
    results["runtime_sec"] = round(time.time() - T0, 1)
    # no-overwrite guard: target files must not be git-tracked
    for pth in (JSON_PATH, MD_PATH):
        try:
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked {pth}")
        except FileNotFoundError:
            pass
    with open(JSON_PATH, "w") as fh:
        json.dump(_json_clean(results), fh, indent=2, default=str)
    write_report(results)
    append_master(results)
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} tests={formal_summary['n_tests']} "
        f"qsig={formal_summary['n_sig_any']} edge={len(gates['edge_hits'])} "
        f"deploy={len(gates['deployable_hits'])} "
        f"frozen_roi={frozen_sum.get('metrics', {}).get('roi_post_fee')}")
    print(json.dumps({"verdict": gates["verdict"], "EDGE": gates["EDGE"],
                      "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
                      "formal": formal_summary,
                      "edge_hits": gates["edge_hits"],
                      "deployable_hits": gates["deployable_hits"]}, default=str))


if __name__ == "__main__":
    main()
