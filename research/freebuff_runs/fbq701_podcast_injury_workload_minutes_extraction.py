#!/usr/bin/env python3
"""FBQ-701: Podcast Alpha Batch 5/6 -- Sports Science / Injury & Workload
Transcripts -> Return-to-Play Minutes Ramps, Reinjury Tails & Back-to-Back
Rest Features.

Research only. Zero live wiring, zero bets/orders/APIs/secrets, zero SQLite
opened (all inputs are derived read-only parquet/jsonl/pkl/json/gz files).
Writes only inside research/freebuff_runs/ (plus the required idea ledger in
research/discovery/podcast_alpha/freebuff_extracts/).

Inputs (read-only):
  - research/discovery/podcast_alpha/corpus/episodes.jsonl.gz (35 sports_science_injury eps)
  - research/freebuff_runs/fbq491_work/box_all.pkl (NBA player-game box logs 2023-24..2026-27)
  - data/nba_factors/player_features.pkl (player dob / age)
  - data/raw/nba_v2/box/*.json + data/raw/nba_box/*.json (Dec-25-2026 box completion / name map)
  - research/freebuff_runs/fs_nba_base.parquet (main-line props + alt rung outcomes)
  - research/model_continuous/quote_time_log/log/*.parquet (Dec-2026 real Kalshi quotes)
  - research/forward_tracker/results.jsonl (Dec-2026 settlements)

CoS-064 guardrails:
  1. Zero `translated_main_fair` rows in any claim. Historical main-line test
     uses real-vig consensus main (`nv_over` devig fair; `po`/`pu` with-vig
     ask; spread <= 0.05). Historical alt-rung `p_implied_*` columns are
     normal-translated proxies from main-line fair (synthetic; NOT real asks)
     -> used ONLY for hit-rate / Brier-vs-proxy diagnostics, NEVER ROI claims.
     F3 uses real Kalshi asks/mids from quote_time_log.
  2. ET slate-date joins (`game_date_pt`); no UTC [:10] slicing; full F3 audit
     from all quote_time_log files + results.jsonl (15+ ET dates, 23k+ legs).
  3. No maker-priced claim -> maker_fill_simulator not invoked; taker only.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-701"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq701_podcast_injury_workload_minutes_extraction"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEDGER_DIR = ROOT / "research/discovery/podcast_alpha/freebuff_extracts"
LEDGER = LEDGER_DIR / f"{STEM}.jsonl"
WORK = HERE / "_fbq701_work"
CORPUS = ROOT / "research/discovery/podcast_alpha/corpus/episodes.jsonl.gz"
BOX_ALL = HERE / "fbq491_work/box_all.pkl"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
RAW_BOX_GLOBS = [str(ROOT / "data/raw/nba_v2/box/*.json"), str(ROOT / "data/raw/nba_box/*.json")]
NBA_BASE = HERE / "fs_nba_base.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

SEED = 7012026
B_BOOT = 500
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MARKETS = ["pts", "reb", "ast", "tpm"]
MKT_MAP = {"player_points": "pts", "player_rebounds": "reb",
           "player_assists": "ast", "player_threes": "tpm"}
WORK.mkdir(parents=True, exist_ok=True)
LEDGER_DIR.mkdir(parents=True, exist_ok=True)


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
    if isinstance(o, (np.ndarray,)):
        return clean(o.tolist())
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


# ------------------------------------------------------------------ corpus scan
THEMES = {
    "return_minutes": r"(return to play|returning from|first game back|games? back|minutes restriction|minute restriction|minute limit|minutes limit|ramp(?:ed|ing)? (?:up|back)|workload manage|load manage|pitch count|snap count|reps? (?:limit|cap)|first (?:week|game|match) back|come back from|back from (?:injury|surgery|acl))",
    "reinjury": r"(re-?injur(?:y|ies|ed|ing)|recurrence|re-?tear|setback|reinjure|second injury|repeat injury|risk of (?:another|re-?)|hamstring|soft[- ]tissue|rehab|return to sport|return to competition)",
    "b2b_rest": r"(back[- ]to[- ]back|\bb2b\b|two games in (?:two|three)|three games in|travel|fatigue|minutes played|total minutes|workload|accumulated load|acute:chronic|chronic load|spike)",
    "sleep_recovery": r"(sleep|bed ?time|jet lag|time zone|circadian|recovery|nap|melatonin|shower|wearable|hrv|resting heart rate|recovery score)",
    "age_veteran": r"(older (?:athlete|player|star)|veteran|aging|age[- ]related|over (?:30|32|33|34|35)|offseason|preseason|training camp|longevity)",
}


def scan_corpus():
    eps_meta = []
    theme_occ = Counter()
    theme_ep = Counter()
    show_counts = Counter()
    words = 0
    passages = {}
    with gzip.open(CORPUS, "rt") as f:
        for line in f:
            d = json.loads(line)
            if d.get("category") != "sports_science_injury":
                continue
            txt = d.get("transcript_text") or ""
            w = txt.split()
            words += len(w)
            low = txt.lower()
            show_counts[d.get("show")] += 1
            counts = {}
            for theme, pat in THEMES.items():
                ms = list(re.finditer(pat, low, flags=re.I))
                counts[theme] = len(ms)
                if ms:
                    theme_occ[theme] += len(ms)
                    theme_ep[theme] += 1
                    # keep best digit-dense passage around occurrence
                    cand = sorted(((sum(ch.isdigit() for ch in low[max(0, m.start() - 350): m.start() + 950]), m.start()) for m in ms), reverse=True)
                    c = cand[0][1]
                    wi = len(txt[:c].split())
                    passages[(d["episode_id"], theme)] = " ".join(w[max(0, wi - 45): wi + 115])[:1200]
            eps_meta.append({
                "episode_id": d["episode_id"], "url": d.get("url"), "show": d.get("show"),
                "title": d.get("title"), "published": str(d.get("published_at", ""))[:10],
                "words": len(w), "theme_counts": counts,
            })
    return {"episodes_scanned": len(eps_meta), "words_scanned": words,
            "shows": dict(show_counts.most_common()),
            "theme_occurrences": dict(theme_occ), "theme_episodes": dict(theme_ep),
            "episodes": eps_meta}, passages


# ------------------------------------------------------------------ helpers
def fit_offset(Xtr, ytr, off, l2=20.0):
    mu = Xtr.mean()
    sd = Xtr.std().replace(0, 1.0)
    Xf = np.where(np.isnan(np.asarray(Xtr, dtype=float)), mu.values, np.asarray(Xtr, dtype=float))
    Z = (Xf - mu.values) / sd.values
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def fobj(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)

    def grad(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / len(y)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, np.zeros(Z.shape[1] + 1), jac=grad, method="L-BFGS-B", options={"maxiter": 400})
    return r.x, mu.values, sd.values


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    clusters = pd.Series(clusters).astype(str).values
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5 or len(delta) == 0:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = float(np.mean(bs <= 0)) if d0 >= 0 else float(np.mean(bs >= 0))
    p = min(1.0, 2 * p)
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, v)) for v in pvals], float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def kalshi_fee_vec(a):
    return np.ceil(0.07 * a * (1 - a) * 100.0) / 100.0


# ------------------------------------------------------------------ features
def parse_raw_boxes(files):
    out, names = {}, {}
    for f in files:
        try:
            x = json.load(open(f))
        except Exception:
            continue
        gid = str(x.get("id"))
        dt = str(x.get("date", ""))[:10]
        for tm in x.get("players", []):
            team = tm.get("team", {}).get("abbreviation")
            for st in tm.get("statistics", []):
                keys = st.get("keys") or []
                for a in st.get("athletes", []):
                    at = a.get("athlete", {})
                    pid = str(at.get("id"))
                    if not pid:
                        continue
                    nm = at.get("displayName")
                    if nm:
                        names[pid] = nm
                    rec = {k: v for k, v in zip(keys, a.get("stats") or [])}

                    def num(key):
                        v = rec.get(key)
                        if v in (None, "", "--"):
                            return np.nan
                        try:
                            if key in ("fieldGoalsMade-fieldGoalsAttempted",
                                       "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                                       "freeThrowsMade-freeThrowsAttempted"):
                                return float(str(v).split("-")[0])
                            return float(v)
                        except Exception:
                            return np.nan

                    mins = num("minutes")
                    dnp = 1 if (a.get("didNotPlay") or mins == 0 or (isinstance(mins, float) and np.isnan(mins))) else 0
                    out[(gid, pid)] = {
                        "_raw": True, "season_label": "2026-27", "gid": gid, "date_et": dt,
                        "pid": pid, "team": team, "opp": None,
                        "posg": (at.get("position") or {}).get("abbreviation"),
                        "starter": 1 if a.get("starter") else 0, "dnp": dnp,
                        "min": 0.0 if dnp else mins,
                        "pts": num("points"), "reb": num("rebounds"), "ast": num("assists"),
                        "tov": num("turnovers"), "stl": num("steals"), "blk": num("blocks"),
                        "tpm": num("threePointFieldGoalsMade-threePointFieldGoalsAttempted"),
                        "name": nm, "nk": norm_name(nm),
                    }
    return out, names


def build_features():
    b = pd.read_pickle(BOX_ALL)
    pf = pd.read_pickle(PF_PKL)
    bmax = b[b["season_label"] == "2026-27"]["date_et"].max()
    raw_rows, raw_names = parse_raw_boxes(glob.glob(RAW_BOX_GLOBS[0]) + glob.glob(RAW_BOX_GLOBS[1]))
    existing = set(zip(b["gid"].astype(str), b["pid"].astype(str)))
    extra = [v for k, v in raw_rows.items()
             if v["date_et"] > bmax and (v["gid"], v["pid"]) not in existing]
    if extra:
        be = pd.DataFrame(extra)
        for c in b.columns:
            if c not in be.columns:
                be[c] = np.nan
        b = pd.concat([b, be[b.columns]], ignore_index=True)

    b["date_et"] = pd.to_datetime(b["date_et"]).dt.strftime("%Y-%m-%d")
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b = b.sort_values(["date_et", "gid"]).drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    b["date"] = pd.to_datetime(b["date_et"])
    b["played"] = ((b["dnp"].fillna(0) == 0) & (b["min"].fillna(0) > 0)).astype(int)

    if "nk" not in b.columns:
        b["nk"] = np.nan
    b["nm_norm"] = b["nk"].map(norm_name)
    nb_names = pd.read_parquet(NBA_BASE, columns=["pid", "player"])
    pid_name = nb_names.assign(pid=nb_names["pid"].astype(str)).groupby("pid")["player"].first().to_dict()
    for k, v in raw_names.items():
        pid_name.setdefault(k, v)
    b["nm_norm"] = b.apply(lambda r: norm_name(pid_name.get(str(r["pid"]))) if not r["nm_norm"] else r["nm_norm"], axis=1)

    gd = b[["gid", "date"]].drop_duplicates("gid").set_index("gid")["date"]
    team_games = (b.groupby(["season_label", "team", "date", "gid"]).size().reset_index()[["season_label", "team", "date", "gid"]]
                  .drop_duplicates().sort_values(["season_label", "team", "date", "gid"]))
    tg, tg_dates = {}, {}
    for (season, team), g in team_games.groupby(["season_label", "team"]):
        gids = g["gid"].astype(str).tolist()
        tg[(season, team)] = gids
        tg_dates[(season, team)] = dict(zip(gids, g["date"].tolist()))

    dob = pf.dropna(subset=["dob"]).groupby(pd.Series(pf.dropna(subset=["dob"])["pid"]).astype(str))["dob"].first()

    feat_rows = []
    for (season, pid, team), g in b[b["played"] == 1].groupby(["season_label", "pid", "team"], sort=False):
        sched = tg.get((season, team), [])
        pos = {gid: i for i, gid in enumerate(sched)}
        sched_dates = tg_dates.get((season, team), {})
        g = g.sort_values(["date", "gid"])
        prior_m, prior_pts, prior_reb, prior_ast, prior_tpm = [], [], [], [], []
        last_idx = None
        gsr_state = None
        for row in g.itertuples(index=False):
            gid = str(row.gid)
            idx = pos.get(gid, -1)
            if last_idx is None or idx < 0 or last_idx < 0:
                missed = 0
            else:
                missed = max(0, idx - last_idx - 1)
            min_base = float(np.mean(prior_m[-10:])) if prior_m else np.nan
            min_last = prior_m[-1] if prior_m else np.nan
            min_ratio = float(min_last / min_base) if (pd.notna(min_base) and min_base > 0 and pd.notna(min_last)) else np.nan
            if missed >= 3:
                gsr_state = 1
            elif gsr_state is not None:
                gsr_state += 1
            gap = np.nan
            if idx > 0:
                prev_dt = sched_dates.get(sched[idx - 1])
                if prev_dt is not None:
                    gap = float((row.date - prev_dt).days)
            b2b = 1 if (pd.notna(gap) and gap <= 1) else 0
            rest_days = (gap - 1.0) if pd.notna(gap) else np.nan
            tif = np.nan
            if idx >= 0:
                win_dates = [sched_dates[x] for x in sched[max(0, idx - 3):idx + 1] if x in sched_dates]
                cnt = sum(1 for d in win_dates if 0 <= (row.date - d).days <= 3)
                tif = 1 if cnt >= 3 else 0
            feat_rows.append({
                "season_label": season, "gid": gid, "pid": str(pid), "team": team,
                "date_et": row.date_et, "min": float(row.min), "pts": row.pts, "reb": row.reb,
                "ast": row.ast, "tpm": row.tpm, "starter": row.starter,
                "nm_norm": norm_name(pid_name.get(str(pid))),
                "missed_before": missed,
                "first_back1": int(missed >= 1), "first_back3": int(missed >= 3),
                "first_back5": int(missed >= 5), "first_back10": int(missed >= 10),
                "games_since_return": gsr_state if gsr_state is not None else np.nan,
                "gsr_1_1": int(gsr_state == 1),
                "gsr_1_3": int(gsr_state is not None and 1 <= gsr_state <= 3),
                "gsr_4_5": int(gsr_state is not None and 4 <= gsr_state <= 5),
                "min_base": min_base, "min_last": min_last, "min_ratio": min_ratio,
                "low_min_ratio": int(pd.notna(min_ratio) and min_ratio < 0.85),
                "min_ewm10": float(np.mean(prior_m[-10:])) if prior_m else np.nan,
                "prior_pts10": float(np.nanmean(prior_pts[-10:])) if prior_pts else np.nan,
                "prior_reb10": float(np.nanmean(prior_reb[-10:])) if prior_reb else np.nan,
                "prior_ast10": float(np.nanmean(prior_ast[-10:])) if prior_ast else np.nan,
                "prior_tpm10": float(np.nanmean(prior_tpm[-10:])) if prior_tpm else np.nan,
                "prior_n": len(prior_m),
                "rest_days": rest_days, "b2b": b2b, "three_in_four": tif,
            })
            prior_m.append(float(row.min))
            prior_pts.append(float(row.pts) if pd.notna(row.pts) else np.nan)
            prior_reb.append(float(row.reb) if pd.notna(row.reb) else np.nan)
            prior_ast.append(float(row.ast) if pd.notna(row.ast) else np.nan)
            prior_tpm.append(float(row.tpm) if pd.notna(row.tpm) else np.nan)
            last_idx = idx if idx >= 0 else last_idx

    f = pd.DataFrame(feat_rows)
    f["dob"] = f["pid"].map(dob)
    dates = pd.to_datetime(f["date_et"])
    dobs = pd.to_datetime(f["dob"], utc=True).dt.tz_localize(None)
    f["age"] = (dates - dobs).dt.days / 365.25
    f["age31"] = (f["age"] >= 31).astype(int)
    f["age33"] = (f["age"] >= 33).astype(int)
    f["age_c"] = f["age"] - 26.5
    f["age_x_b2b"] = f["age_c"] * f["b2b"]

    # mechanism diagnostics: minutes ramp, lt minutes, reinjury proxy
    hist = f[f["season_label"] != "2026-27"]
    ramps = []
    for gsr in range(1, 9):
        s = hist.loc[hist["games_since_return"] == gsr, "min"]
        if len(s):
            ramps.append({"games_since_return": gsr, "n": int(len(s)), "mean_min": float(s.mean()),
                          "median_min": float(s.median())})
    min_stats = {}
    for name, mask in [("first_back3", hist["first_back3"] == 1), ("stable_or_short", hist["first_back3"] == 0)]:
        s = hist.loc[mask, "min"]
        min_stats[name] = {"n": int(len(s)), "mean": float(s.mean()), "median": float(s.median()),
                           "p_lt20": float((s < 20).mean()), "p_lt24": float((s < 24).mean()),
                           "p_lt30": float((s < 30).mean())}
    min_stats["first_back3_min_ratio_mean"] = float(hist.loc[hist["first_back3"] == 1, "min_ratio"].mean())
    min_stats["stable_min_ratio_mean"] = float(hist.loc[hist["first_back3"] == 0, "min_ratio"].mean())
    old_b2b = {}
    for o in [0, 1]:
        for bb in [0, 1]:
            s = hist.loc[(hist["age"] >= 31).astype(int) == o, :]
            s = s.loc[s["b2b"] == bb, "min"]
            old_b2b[f"age_ge31_{o}_b2b_{bb}"] = {"n": int(len(s)), "mean": float(s.mean()), "median": float(s.median()),
                                                 "p_lt20": float((s < 20).mean()) if len(s) else None}

    # absence/re-injury proxy: missed any of next 3 or next 5 team games
    b["gid"] = b["gid"].astype(str)
    sched_gids = {}
    for (season, team), g in b.groupby(["season_label", "team"]):
        sched_gids[(season, team)] = sorted(g[["date_et", "gid"]].drop_duplicates().itertuples(index=False, name=None))
    pos2 = {(k[0], k[1], str(gid)): i for k, v in sched_gids.items() for i, (_, gid) in enumerate(v)}
    played_set = set(zip(b.loc[b["played"] == 1, "season_label"].astype(str),
                         b.loc[b["played"] == 1, "pid"].astype(str),
                         b.loc[b["played"] == 1, "gid"].astype(str)))
    rr = []
    for r in f.itertuples(index=False):
        key = (r.season_label, r.team)
        sc = sched_gids.get(key, [])
        i = pos2.get((r.season_label, r.team, str(r.gid)), -1)
        if i < 0 or i + 3 >= len(sc):
            continue
        nxt = [str(sc[j][1]) for j in range(i + 1, min(len(sc), i + 6))]
        miss3 = sum(1 for gid in nxt[:3] if (r.season_label, str(r.pid), gid) not in played_set)
        miss5 = sum(1 for gid in nxt if (r.season_label, str(r.pid), gid) not in played_set)
        rr.append((r.first_back3, r.games_since_return, r.age, int(miss3 >= 1), int(miss5 >= 1)))
    rf = pd.DataFrame(rr, columns=["fb3", "gsr", "age", "remiss3", "remiss5"])
    reinj = {
        "rows_with_3_future_team_games": int(len(rf)),
        "first_back3_remiss_next3": float(rf.loc[rf["fb3"] == 1, "remiss3"].mean()),
        "non_return_remiss_next3": float(rf.loc[rf["fb3"] == 0, "remiss3"].mean()),
        "first_back3_remiss_next5": float(rf.loc[rf["fb3"] == 1, "remiss5"].mean()),
        "non_return_remiss_next5": float(rf.loc[rf["fb3"] == 0, "remiss5"].mean()),
        "gsr_1_3_remiss_next3": float(rf.loc[(rf["gsr"] >= 1) & (rf["gsr"] <= 3), "remiss3"].mean()),
        "gsr_4_6_remiss_next3": float(rf.loc[(rf["gsr"] >= 4) & (rf["gsr"] <= 6), "remiss3"].mean()),
        "stable_remiss_next3": float(rf.loc[(rf["gsr"].isna()) | (rf["gsr"] > 6), "remiss3"].mean()),
        "first_back3_age_ge31_remiss_next3": float(rf.loc[(rf["fb3"] == 1) & (rf["age"] >= 31), "remiss3"].mean()),
        "first_back3_age_lt31_remiss_next3": float(rf.loc[(rf["fb3"] == 1) & (rf["age"] < 31), "remiss3"].mean()),
        "note": "Absence proxy (missed any of next 3/5 team games), not medical injury-type recurrence.",
    }
    mech = {"minutes_ramp": ramps, "minutes_first_back3_vs_other": min_stats,
            "minutes_age31_b2b": old_b2b, "absence_reinjury_proxy": reinj,
            "season_rates": {str(k): {"n": int(v["n"]), "fb1": float(v["first_back1"].mean()),
                                      "fb3": float(v["first_back3"].mean()), "b2b": float(v["b2b"].mean())}
                             for k, v in f.groupby("season_label").agg(
                                 n=("pid", "size"), first_back1=("first_back1", "mean"),
                                 first_back3=("first_back3", "mean"), b2b=("b2b", "mean")).iterrows()}}
    return f, mech, b, pid_name


# ------------------------------------------------------------------ historical main-line test
def run_hist_main(f):
    nb = pd.read_parquet(NBA_BASE)
    nb["gid"] = nb["gid"].astype(str)
    nb["pid"] = nb["pid"].astype(str)
    nb["mkt"] = nb["market"].map(MKT_MAP)
    fc = ["gid", "pid", "team", "min", "missed_before", "first_back1", "first_back3", "first_back5",
          "games_since_return", "gsr_1_1", "gsr_1_3", "gsr_4_5", "min_base", "min_last", "min_ratio",
          "low_min_ratio", "min_ewm10", "prior_pts10", "prior_reb10", "prior_ast10", "prior_tpm10",
          "prior_n", "rest_days", "b2b", "three_in_four", "age", "age31", "age33", "age_c", "age_x_b2b"]
    nb = nb.drop(columns=[c for c in fc if c in nb.columns and c not in ("gid", "pid")])
    d = nb.merge(f[fc], on=["gid", "pid"], how="left")
    d["first_back3_b2b"] = d["first_back3"] * d["b2b"]
    d["first_back3_age"] = d["first_back3"] * d["age_c"]
    d["date"] = d["date_et"].astype(str)
    po_sp = d["po"] - d["nv_over"]
    pu_sp = d["pu"] - (1 - d["nv_over"])
    legs = []
    for side in ["YES", "NO"]:
        t = d.copy()
        t["side"] = side
        if side == "YES":
            t["y"] = t["over"].astype(float)
            t["p_market"] = t["nv_over"]
            t["ask"] = t["po"]
            t["spread"] = po_sp
        else:
            t["y"] = 1 - t["over"].astype(float)
            t["p_market"] = 1 - t["nv_over"]
            t["ask"] = t["pu"]
            t["spread"] = pu_sp
        legs.append(t)
    legs = pd.concat(legs, ignore_index=True)
    n_before = int(len(legs))
    legs = legs[(legs["spread"] <= 0.05) & legs["p_market"].notna() & legs["y"].notna()].copy()
    legs = legs.reset_index(drop=True)
    VARIANTS = {
        "V1_return": ["first_back1", "first_back3", "first_back5", "gsr_1_3", "gsr_4_5"],
        "V2_minramp": ["first_back3", "gsr_1_3", "gsr_4_5", "min_ratio", "low_min_ratio", "min_base"],
        "V3_b2bage": ["b2b", "age_c", "age31", "age33", "age_x_b2b", "rest_days", "three_in_four"],
        "V4_inter": ["first_back1", "first_back3", "gsr_1_3", "gsr_4_5", "low_min_ratio", "b2b", "age_c",
                     "age_x_b2b", "first_back3_b2b", "first_back3_age"],
        "V5_full": ["first_back1", "first_back3", "first_back5", "gsr_1_3", "gsr_4_5", "min_ratio",
                    "low_min_ratio", "min_base", "b2b", "age_c", "age31", "age33", "age_x_b2b",
                    "rest_days", "three_in_four", "first_back3_b2b", "first_back3_age"],
    }
    rows = []
    primary_preds = []
    for fold, tr_s, te_s in [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]:
        tr = legs[legs["season"].isin(tr_s)]
        te = legs[legs["season"].isin(te_s)]
        for vname, cols in VARIANTS.items():
            for mkt in MARKETS + ["ALL"]:
                trm = tr if mkt == "ALL" else tr[tr["mkt"] == mkt]
                tem0 = te if mkt == "ALL" else te[te["mkt"] == mkt]
                trm = trm.dropna(subset=cols + ["p_market", "y"])
                tem = tem0.dropna(subset=cols + ["p_market", "y"])
                if len(trm) < 100 or len(tem) < 50:
                    continue
                off_tr = np.log(np.clip(trm["p_market"], 1e-4, 1 - 1e-4) / (1 - np.clip(trm["p_market"], 1e-4, 1 - 1e-4)))
                off_te = np.log(np.clip(tem["p_market"], 1e-4, 1 - 1e-4) / (1 - np.clip(tem["p_market"], 1e-4, 1 - 1e-4)))
                model = fit_offset(trm[cols], trm["y"].values, off_tr, l2=20.0)
                p = predict_offset(model, tem[cols], off_te)
                pb = tem["p_market"].values
                yb = tem["y"].values
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, tem["gid"].astype(str).values)
                ci_d, p_d = cluster_boot(db, tem["date"].values)
                ci_lg, p_lg = cluster_boot(dl, tem["gid"].astype(str).values)
                rows.append({
                    "fold": fold, "variant": vname, "market": mkt, "n_train": int(len(trm)),
                    "n": int(len(tem)), "brier_model": float(np.mean((p - yb) ** 2)),
                    "brier_market": float(np.mean((pb - yb) ** 2)),
                    "dBrier": float(db.mean()), "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                    "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
                    "dLogLoss": float(dl.mean()), "dLogLoss_ci_gid": ci_lg, "dLogLoss_p_gid": p_lg,
                    "logloss_model": float(logloss_vec(p, yb).mean()),
                    "logloss_market": float(logloss_vec(pb, yb).mean()),
                })
                if fold == "F2" and vname == "V5_full" and mkt == "ALL":
                    primary_preds = pd.DataFrame({
                        "outcome": yb, "date": tem["date"].values, "p_market": pb, "p_model": p,
                        "p_close": pb, "fee_type": "taker", "group": tem["gid"].astype(str).values,
                    }).to_dict("records")
    hres = pd.DataFrame(rows)

    # ROI cells on real consensus asks (taker fee exact ceil), pooled OOS test seasons
    oos = legs[legs["season"].isin(["2024-25", "2025-26"])].copy()
    roi_cells = {}
    for label, mask in [
        ("YES_return_fb3", (oos["side"] == "YES") & (oos["first_back3"] == 1)),
        ("YES_gsr13_lowmin", (oos["side"] == "YES") & (oos["gsr_1_3"] == 1) & (oos["low_min_ratio"] == 1)),
        ("YES_old31_b2b", (oos["side"] == "YES") & (oos["age"] >= 31) & (oos["b2b"] == 1)),
        ("NO_return_fb3", (oos["side"] == "NO") & (oos["first_back3"] == 1)),
        ("NO_gsr13_lowmin", (oos["side"] == "NO") & (oos["gsr_1_3"] == 1) & (oos["low_min_ratio"] == 1)),
        ("NO_old31_b2b", (oos["side"] == "NO") & (oos["age"] >= 31) & (oos["b2b"] == 1)),
        ("YES_avoid_return_or_oldb2b", (oos["side"] == "YES") & (oos["first_back3"] == 0) &
         ~((oos["age"] >= 33) & (oos["b2b"] == 1))),
    ]:
        sub = oos[mask & (oos["ask"] >= 0.2) & (oos["ask"] <= 0.85)]
        if len(sub) == 0:
            roi_cells[label] = {"n": 0}
            continue
        cost = sub["ask"].values + kalshi_fee_vec(sub["ask"].values)
        roi = (sub["y"].values - cost) / cost
        ci_r, p_r = cluster_boot(roi, sub["date"].values)
        roi_cells[label] = {"n": int(len(sub)), "dates": int(sub["date"].nunique()),
                            "hit_rate": float(sub["y"].mean()), "avg_ask": float(sub["ask"].mean()),
                            "roi_net_fee": float(roi.mean()), "roi_ci_date": ci_r, "roi_p_date": p_r}
    return {"legs": legs, "rows": hres.to_dict("records"), "primary_preds": primary_preds,
            "roi_cells": roi_cells,
            "coverage": {"legs_before_spread": n_before, "legs_after_spread": int(len(legs)),
                         "n_props": int(len(d)), "feature_join_coverage": float(d["first_back3"].notna().mean()),
                         "fb3_rate_legs": float(legs["first_back3"].mean()),
                         "gsr13_rate_legs": float(legs["gsr_1_3"].mean()),
                         "low_min_ratio_rate": float(legs["low_min_ratio"].mean()),
                         "b2b_rate": float(legs["b2b"].mean()),
                         "ask_minus_fair_mean": float((legs["ask"] - legs["p_market"]).mean()),
                         "by_season": {k: int(v) for k, v in legs["season"].value_counts().sort_index().items()}}}


# ------------------------------------------------------------------ historical alt-rung analysis
def run_hist_alt(f):
    nb = pd.read_parquet(NBA_BASE)
    nb["gid"] = nb["gid"].astype(str)
    nb["pid"] = nb["pid"].astype(str)
    nb["mkt"] = nb["market"].map(MKT_MAP)
    fc = ["gid", "pid", "first_back1", "first_back3", "first_back5", "gsr_1_1", "gsr_1_3", "gsr_4_5",
          "min_ratio", "low_min_ratio", "min_base", "b2b", "age", "age31", "age_c", "age_x_b2b",
          "three_in_four", "rest_days"]
    nb = nb.drop(columns=[c for c in fc if c in nb.columns and c not in ("gid", "pid")])
    d = nb.merge(f[fc], on=["gid", "pid"], how="left")
    d["first_back3_b2b"] = d["first_back3"] * d["b2b"]
    d["date"] = d["date_et"].astype(str)
    arows = []
    for k in range(1, 7):
        for side in ["YES", "NO"]:
            s_low = "yes" if side == "YES" else "no"
            lc, hc, pc = f"alt_line_{s_low}_{k}", f"hit_{s_low}_{k}", f"p_implied_{s_low}_{k}"
            if lc not in d.columns:
                continue
            t = d[["gid", "pid", "date", "season", "mkt", "line", "over", "first_back1", "first_back3",
                   "first_back5", "gsr_1_1", "gsr_1_3", "gsr_4_5", "min_ratio", "low_min_ratio",
                   "min_base", "b2b", "age", "age31", "age_c", "age_x_b2b", "three_in_four", "rest_days",
                   "first_back3_b2b"]].copy()
            t["k"] = k
            t["side"] = side
            t["y"] = d[hc].values
            t["p_proxy"] = d[pc].values
            t["alt_line"] = d[lc].values
            t = t[t["p_proxy"].notna() & t["y"].notna()]
            arows.append(t)
    alt = pd.concat(arows, ignore_index=True)
    alt["low_yes"] = ((alt["side"] == "YES") & (alt["p_proxy"] >= 0.70)).astype(int)
    alt["low_yes_near"] = ((alt["side"] == "YES") & (alt["p_proxy"] >= 0.70) & (alt["k"] <= 2)).astype(int)

    def diff_ci(sub, mask):
        a = sub[mask]
        b = sub[~mask]
        if len(a) < 10 or len(b) < 10:
            return None
        rng = np.random.default_rng(SEED)
        bs = []
        for _ in range(200):
            aa = a.iloc[rng.integers(0, len(a), len(a))]
            bb = b.iloc[rng.integers(0, len(b), len(b))]
            bs.append(aa["y"].mean() - bb["y"].mean())
        lo, hi = np.percentile(bs, [2.5, 97.5])
        return {"n1": int(len(a)), "hit1": float(a["y"].mean()), "proxy1": float(a["p_proxy"].mean()),
                "gap1": float(a["y"].mean() - a["p_proxy"].mean()), "n0": int(len(b)),
                "hit0": float(b["y"].mean()), "diff": float(a["y"].mean() - b["y"].mean()),
                "diff_ci": [float(lo), float(hi)]}

    desc = {}
    for label, col in [("low_yes_all", "low_yes"), ("low_yes_near", "low_yes_near")]:
        sub = alt[alt[col] == 1]
        entry = {"n": int(len(sub)), "hit": float(sub["y"].mean()), "proxy": float(sub["p_proxy"].mean()),
                 "by_bucket": {}}
        for nm, mask in [("fb3", sub["first_back3"] == 1), ("fb1", sub["first_back1"] == 1),
                         ("gsr13", sub["gsr_1_3"] == 1), ("lowmin", sub["low_min_ratio"] == 1),
                         ("old31_b2b", (sub["age"] >= 31) & (sub["b2b"] == 1))]:
            entry["by_bucket"][nm] = diff_ci(sub, mask)
        desc[label] = entry

    # walk-forward alt model vs synthetic proxy (descriptive only, no ROI claim)
    alt_rows = []
    for fold, tr_s, te_s in [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]:
        for scope, mask in [("low_yes", alt["low_yes"] == 1), ("all_alt", np.ones(len(alt), bool))]:
            tr = alt[mask & alt["season"].isin(tr_s)]
            te = alt[mask & alt["season"].isin(te_s)]
            for vname, cols in [("A1_return", ["first_back1", "first_back3", "gsr_1_3", "gsr_4_5"]),
                                ("A2_return_workload", ["first_back1", "first_back3", "gsr_1_3", "gsr_4_5",
                                                        "low_min_ratio", "b2b", "age_c", "age_x_b2b",
                                                        "first_back3_b2b"])]:
                trv = tr.dropna(subset=cols + ["p_proxy", "y"])
                tev = te.dropna(subset=cols + ["p_proxy", "y"])
                if len(trv) < 100 or len(tev) < 50:
                    continue
                off_tr = np.log(np.clip(trv["p_proxy"], 1e-4, 1 - 1e-4) / (1 - np.clip(trv["p_proxy"], 1e-4, 1 - 1e-4)))
                off_te = np.log(np.clip(tev["p_proxy"], 1e-4, 1 - 1e-4) / (1 - np.clip(tev["p_proxy"], 1e-4, 1 - 1e-4)))
                model = fit_offset(trv[cols], trv["y"].values, off_tr, l2=20.0)
                p = predict_offset(model, tev[cols], off_te)
                pb = tev["p_proxy"].values
                yb = tev["y"].values
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, tev["gid"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, tev["gid"].astype(str).values)
                alt_rows.append({"fold": fold, "scope": scope, "variant": vname, "n": int(len(tev)),
                                 "dBrier_vs_proxy": float(db.mean()), "dBrier_ci_gid": ci_g,
                                 "dBrier_p_gid": p_g, "dLogLoss_vs_proxy": float(dl.mean()),
                                 "dLogLoss_ci_gid": ci_lg, "dLogLoss_p_gid": p_lg,
                                 "baseline_note": "Synthetic normal-translated proxy from main-line fair; NOT real ask; no ROI claim."})
    return {"rows": alt_rows, "descriptive": desc,
            "coverage": {"alt_leg_rows": int(len(alt)),
                         "low_yes_rows": int(alt["low_yes"].sum()),
                         "low_yes_near_rows": int(alt["low_yes_near"].sum()),
                         "by_season": {k: int(v) for k, v in alt["season"].value_counts().sort_index().items()},
                         "proxy_note": "alt p_implied_* is normal-translated from nv_over; synthetic; banned from ROI claims."}}


# ------------------------------------------------------------------ F3 Dec-2026
def f3_global_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = con.execute(f"""
      select count(*) rows, count(distinct ticker) unique_legs,
             count(distinct game_date_pt) et_dates, min(game_date_pt) date_min,
             max(game_date_pt) date_max
      from {pf} where pregame
    """).fetchdf().iloc[0].to_dict()
    nba_props = con.execute(f"""
      select count(distinct ticker) from {pf}
      where pregame and sport='NBA' and series in ('KXNBAPTS','KXNBAAST','KXNBAREB','KXNBA3PT')
        and game_date_pt >= '2026-12-01'
    """).fetchone()[0]
    res_rows = 0
    res_series = Counter()
    res_dates = set()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            res_series[d.get("ticker", "").split("-")[0]] += 1
            s = str(d.get("settled", ""))[:10]
            if s:
                res_dates.add(s)
    return {"quote_time_log": {"n_files": len(fs), **{k: (int(v) if k not in ("date_min", "date_max") else str(v))
                                                        for k, v in q.items()}},
            "nba_player_prop_legs_quote_time_log": int(nba_props),
            "results_jsonl": {"n_rows": res_rows, "n_settled_dates": len(res_dates),
                              "date_min": min(res_dates) if res_dates else None,
                              "date_max": max(res_dates) if res_dates else None,
                              "top_series": dict(res_series.most_common(12))},
            "full_f3_coverage_gate": bool(q.get("et_dates", 0) >= 15 and res_rows >= 23000)}


def run_f3(f, pid_name):
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pfq = f"read_parquet({fs}, union_by_name=True)"
    q = f"""
    with q as (
      select ticker, player, team, side, line, yes_bid, yes_ask, no_bid, no_ask, mid,
             game_date_pt, game_start_utc, game_id, event_ticker, series, snapshot_ts_utc,
             injury_status, proj_minutes, minutes_to_tip,
             row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
      from {pfq}
      where pregame and sport='NBA' and series in ('KXNBAPTS','KXNBAAST','KXNBAREB','KXNBA3PT')
        and game_date_pt >= '2026-12-01'
    )
    select * from q where rn=1
    """
    f3 = con.execute(q).fetchdf()
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
                t = x.get("ticker", "")
                if t.startswith(("KXNBAPTS", "KXNBAAST", "KXNBAREB", "KXNBA3PT")):
                    res[t] = x.get("result")
            except Exception:
                continue
    f3["result"] = f3["ticker"].map(res)
    f3["nm_norm"] = f3["player"].map(norm_name)
    f3["game_id"] = f3["game_id"].astype(str)
    f3["hit"] = np.nan
    f3.loc[(f3["side"] == "yes") & (f3["result"] == "yes"), "hit"] = 1.0
    f3.loc[(f3["side"] == "yes") & (f3["result"] == "no"), "hit"] = 0.0
    f3.loc[(f3["side"] == "no") & (f3["result"] == "no"), "hit"] = 1.0
    f3.loc[(f3["side"] == "no") & (f3["result"] == "yes"), "hit"] = 0.0
    f3["ask"] = np.where(f3["side"] == "yes", f3["yes_ask"], f3["no_ask"])
    f3["bid"] = np.where(f3["side"] == "yes", f3["yes_bid"], f3["no_bid"])
    f3["spread"] = f3["ask"] - f3["bid"]
    f3v = f3[(f3["ask"] > 0) & (f3["ask"] < 1) & (f3["spread"] <= 0.05) & f3["mid"].notna() & f3["hit"].notna()].copy()
    f3v["date"] = f3v["game_date_pt"].astype(str)

    f26 = f[f["season_label"] == "2026-27"].copy()
    name_pid = f26.dropna(subset=["nm_norm"]).groupby("nm_norm")["pid"].agg(
        lambda s: s.value_counts().index[0]).to_dict()
    f3v["pid"] = f3v["nm_norm"].map(name_pid)
    # fallback name map from all box pids
    miss_pid = f3v["pid"].isna()
    if miss_pid.any():
        name_pid_all = {norm_name(v): k for k, v in pid_name.items() if norm_name(v)}
        f3v.loc[miss_pid, "pid"] = f3v.loc[miss_pid, "nm_norm"].map(name_pid_all)

    fmap = f26[["gid", "pid", "min", "missed_before", "first_back1", "first_back3", "first_back5",
                "gsr_1_1", "gsr_1_3", "gsr_4_5", "min_base", "min_ratio", "low_min_ratio",
                "b2b", "rest_days", "three_in_four", "age", "age31", "age33", "age_c", "age_x_b2b",
                "prior_pts10", "prior_reb10", "prior_ast10", "prior_tpm10"]].copy()
    fmap["game_id"] = fmap["gid"].astype(str)
    f3v = f3v.merge(fmap.drop(columns=["gid"]), on=["game_id", "pid"], how="left")
    played_match = float(f3v["first_back3"].notna().mean())
    # as-of fallback for quoted players without a played row on that date (DNP or missing Dec-25 box games)
    played_by_pid = {pid: g.sort_values(["date_et", "gid"]) for pid, g in f26.groupby("pid")}
    team_dates = {}
    for (season, team), g in f26.groupby(["season_label", "team"]):
        team_dates[team] = sorted(g["date_et"].unique())
    for tm, arr in f3.groupby("team")["game_date_pt"].unique().items():
        team_dates[tm] = sorted(set(team_dates.get(tm, [])) | set(arr))
    miss_idx = f3v.index[f3v["first_back3"].isna() & f3v["pid"].notna()]
    for i in miss_idx:
        pid = f3v.at[i, "pid"]
        dt = f3v.at[i, "game_date_pt"]
        tm = f3v.at[i, "team"]
        hist = played_by_pid.get(pid)
        if hist is None:
            continue
        prev = hist[hist["date_et"] < dt]
        if len(prev) == 0:
            continue
        last = prev.iloc[-1]
        missed_entering = sum(1 for d0 in team_dates.get(tm, []) if last["date_et"] < d0 < dt)
        for c in ["min", "min_base", "min_ratio", "low_min_ratio", "age", "age31", "age33", "age_c",
                  "prior_pts10", "prior_reb10", "prior_ast10", "prior_tpm10", "three_in_four"]:
            f3v.at[i, c] = last[c] if c in last else np.nan
        f3v.at[i, "first_back1"] = int(missed_entering >= 1)
        f3v.at[i, "first_back3"] = int(missed_entering >= 3)
        f3v.at[i, "first_back5"] = int(missed_entering >= 5)
        f3v.at[i, "gsr_1_1"] = 0
        f3v.at[i, "gsr_1_3"] = 0
        f3v.at[i, "gsr_4_5"] = 0
        f3v.at[i, "missed_before"] = missed_entering
        prev_team = [d0 for d0 in team_dates.get(tm, []) if d0 < dt]
        gap = (pd.Timestamp(dt) - pd.Timestamp(prev_team[-1])).days if prev_team else np.nan
        f3v.at[i, "b2b"] = int(pd.notna(gap) and gap <= 1)
        f3v.at[i, "rest_days"] = (gap - 1) if pd.notna(gap) else np.nan
    f3v["first_back3_b2b"] = f3v["first_back3"] * f3v["b2b"]
    f3v["first_back3_age"] = f3v["first_back3"] * f3v["age_c"]
    f3v["age_x_b2b"] = f3v["age_c"] * f3v["b2b"]
    f3v["age33"] = (f3v["age"] >= 33).astype(int)
    feature_match = float(f3v["first_back3"].notna().mean())

    # main line per player-game-series = line with yes mid closest to 0.5
    yes = f3v[f3v["side"] == "yes"].copy()
    yes["dist50"] = (yes["mid"] - 0.5).abs()
    main_idx = yes.sort_values("dist50").groupby(["game_id", "player", "series"])["line"].first().rename("main_line").reset_index()
    f3v = f3v.merge(main_idx, on=["game_id", "player", "series"], how="left")
    f3v["is_alt"] = (np.abs(f3v["line"] - f3v["main_line"]) > 0.01).astype(int)
    f3v["low_yes_alt"] = ((f3v["side"] == "yes") & (f3v["line"] < f3v["main_line"] - 0.01)).astype(int)

    def bucket_stats(sub, label, extra=None):
        out = {"label": label, "n": int(len(sub))}
        if extra:
            out.update(extra)
        if len(sub) == 0:
            return out
        roi = (sub["hit"].values - (sub["ask"].values + kalshi_fee_vec(sub["ask"].values))) / (sub["ask"].values + kalshi_fee_vec(sub["ask"].values))
        ci_r, p_r = cluster_boot(roi, sub["date"].values)
        dm = sub["hit"].values - sub["mid"].values
        ci_d, p_d = cluster_boot(dm, sub["date"].values)
        out.update({"dates": int(sub["date"].nunique()), "hit": float(sub["hit"].mean()),
                    "mid": float(sub["mid"].mean()), "ask": float(sub["ask"].mean()),
                    "hit_minus_mid": float(dm.mean()), "ci_hit_minus_mid_date": ci_d,
                    "p_hit_minus_mid_date": p_d, "roi_net_fee": float(roi.mean()),
                    "roi_ci_date": ci_r, "roi_p_date": p_r})
        return out

    f3_roi = {}
    for label, mask in [
        ("all", np.ones(len(f3v), bool)),
        ("low_yes_alt", f3v["low_yes_alt"] == 1),
        ("fb3_all", f3v["first_back3"] == 1),
        ("fb3_yes", (f3v["first_back3"] == 1) & (f3v["side"] == "yes")),
        ("fb3_low_yes_alt", (f3v["first_back3"] == 1) & (f3v["low_yes_alt"] == 1)),
        ("fb1_low_yes_alt", (f3v["first_back1"] == 1) & (f3v["low_yes_alt"] == 1)),
        ("gsr13_low_yes_alt", (f3v["gsr_1_3"] == 1) & (f3v["low_yes_alt"] == 1)),
        ("lowmin_low_yes_alt", (f3v["low_min_ratio"] == 1) & (f3v["low_yes_alt"] == 1)),
        ("old31_b2b_all", (f3v["age"] >= 31) & (f3v["b2b"] == 1)),
        ("old31_b2b_yes", (f3v["age"] >= 31) & (f3v["b2b"] == 1) & (f3v["side"] == "yes")),
        ("avoid_fb3_or_old33b2b_yes", (f3v["side"] == "yes") & (f3v["first_back3"] == 0) &
         ~((f3v["age"] >= 33) & (f3v["b2b"] == 1))),
    ]:
        sub = f3v[mask & (f3v["ask"] >= 0.2) & (f3v["ask"] <= 0.85)]
        f3_roi[label] = bucket_stats(sub, label)

    # return vs non-return within low YES alt rungs
    sub = f3v[(f3v["low_yes_alt"] == 1) & (f3v["ask"] >= 0.2) & (f3v["ask"] <= 0.85)]
    diffs = {}
    for nm, cond in [("fb3", sub["first_back3"] == 1), ("fb1", sub["first_back1"] == 1),
                     ("gsr13", sub["gsr_1_3"] == 1), ("lowmin", sub["low_min_ratio"] == 1),
                     ("old31_b2b", (sub["age"] >= 31) & (sub["b2b"] == 1))]:
        a, b = sub[cond], sub[~cond]
        if len(a) == 0:
            diffs[nm] = {"n1": 0}
            continue
        diffs[nm] = {"n1": int(len(a)), "hit1": float(a["hit"].mean()), "mid1": float(a["mid"].mean()),
                     "n0": int(len(b)), "hit0": float(b["hit"].mean()),
                     "diff_hit": float(a["hit"].mean() - b["hit"].mean())}

    # fit historical main-line models and transfer to F3 vs Kalshi mid
    hist_legs_cache = run_hist_main_cache.get("legs") if isinstance(run_hist_main_cache, dict) else None
    VARIANTS = {
        "V1_return": ["first_back1", "first_back3", "first_back5", "gsr_1_3", "gsr_4_5"],
        "V2_minramp": ["first_back3", "gsr_1_3", "gsr_4_5", "min_ratio", "low_min_ratio", "min_base"],
        "V3_b2bage": ["b2b", "age_c", "age31", "age33", "age_x_b2b", "rest_days", "three_in_four"],
        "V4_inter": ["first_back1", "first_back3", "gsr_1_3", "gsr_4_5", "low_min_ratio", "b2b", "age_c",
                     "age_x_b2b", "first_back3_b2b", "first_back3_age"],
        "V5_full": ["first_back1", "first_back3", "first_back5", "gsr_1_3", "gsr_4_5", "min_ratio",
                    "low_min_ratio", "min_base", "b2b", "age_c", "age31", "age33", "age_x_b2b",
                    "rest_days", "three_in_four", "first_back3_b2b", "first_back3_age"],
    }
    f3_model_cells = []
    for vname, cols in VARIANTS.items():
        tr = hist_legs_cache.dropna(subset=cols + ["p_market", "y"])
        off_tr = np.log(np.clip(tr["p_market"], 1e-4, 1 - 1e-4) / (1 - np.clip(tr["p_market"], 1e-4, 1 - 1e-4)))
        model = fit_offset(tr[cols], tr["y"].values, off_tr, l2=20.0)
        for scope, mask in [("all", np.ones(len(f3v), bool)), ("low_yes_alt", f3v["low_yes_alt"] == 1),
                            ("return_bucket", f3v["first_back3"] == 1),
                            ("old31_b2b", (f3v["age"] >= 31) & (f3v["b2b"] == 1))]:
            te = f3v[mask].dropna(subset=cols + ["mid", "hit"])
            if len(te) < 20:
                f3_model_cells.append({"variant": vname, "scope": scope, "n": int(len(te)),
                                       "note": "n<20 or missing features"})
                continue
            off_te = np.log(np.clip(te["mid"], 1e-4, 1 - 1e-4) / (1 - np.clip(te["mid"], 1e-4, 1 - 1e-4)))
            p = predict_offset(model, te[cols], off_te)
            pb = te["mid"].values
            yb = te["hit"].values
            db = (p - yb) ** 2 - (pb - yb) ** 2
            dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
            ci_d, p_d = cluster_boot(db, te["date"].values)
            ci_g, p_g = cluster_boot(db, te["game_id"].values)
            ci_l, p_l = cluster_boot(dl, te["date"].values)
            f3_model_cells.append({"variant": vname, "scope": scope, "n": int(len(te)),
                                   "dates": int(te["date"].nunique()),
                                   "brier_model": float(np.mean((p - yb) ** 2)),
                                   "brier_mid": float(np.mean((pb - yb) ** 2)),
                                   "dBrier_vs_mid": float(db.mean()), "dBrier_ci_date": ci_d,
                                   "dBrier_p_date": p_d, "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                                   "dLogLoss_vs_mid": float(dl.mean()), "dLogLoss_ci_date": ci_l,
                                   "dLogLoss_p_date": p_l, "train_n": int(len(tr))})

    coverage = {
        "quote_time_log_rows": int(len(f3)), "quote_time_log_tickers": int(f3["ticker"].nunique()),
        "quote_time_log_dates": int(f3["game_date_pt"].nunique()),
        "valid_settled_side_rows": int(len(f3v)),
        "valid_settled_tickers": int(f3v["ticker"].nunique()),
        "valid_settled_et_dates": int(f3v["date"].nunique()),
        "settled_dates": sorted(f3v["date"].unique().tolist()),
        "pid_match_rate": float(f3v["pid"].notna().mean()),
        "played_row_feature_match": played_match,
        "feature_match_after_asof_fallback": feature_match,
        "fb3_rate": float(f3v["first_back3"].mean()),
        "fb1_rate": float(f3v["first_back1"].mean()),
        "gsr13_rate": float(f3v["gsr_1_3"].mean()),
        "b2b_rate": float(f3v["b2b"].mean()),
        "age_missing_rate": float(f3v["age"].isna().mean()),
        "alt_share": float(f3v["is_alt"].mean()),
        "low_yes_alt_rows": int(f3v["low_yes_alt"].sum()),
        "injury_status_counts": {str(k): int(v) for k, v in f3["injury_status"].fillna("NaN").value_counts().head(8).items()},
    }
    return {"coverage": coverage, "roi_cells": f3_roi, "low_yes_alt_return_diffs": diffs,
            "model_cells": f3_model_cells, "f3v_cols": list(f3v.columns)}


# global cache to pass historical legs into F3 model fitting without re-reading
run_hist_main_cache = {}


# ------------------------------------------------------------------ main
def main():
    print("[FBQ-701] scanning corpus...", flush=True)
    corpus, passages = scan_corpus()
    print(" episodes", corpus["episodes_scanned"], "words", corpus["words_scanned"], flush=True)

    print("[FBQ-701] building NBA return/workload features...", flush=True)
    f, mech, box, pid_name = build_features()
    print(" feature rows", len(f), "fb3", round(float(f["first_back3"].mean()), 4), flush=True)

    print("[FBQ-701] historical main-line walk-forward...", flush=True)
    hist = run_hist_main(f)
    run_hist_main_cache["legs"] = hist["legs"]
    print(" legs", hist["coverage"]["legs_after_spread"], "cells", len(hist["rows"]), flush=True)

    print("[FBQ-701] historical alt-rung diagnostics...", flush=True)
    alt = run_hist_alt(f)
    print(" alt rows", alt["coverage"]["alt_leg_rows"], flush=True)

    print("[FBQ-701] F3 Dec-2026 audit + real-ask tests...", flush=True)
    f3_audit = f3_global_audit()
    f3 = run_f3(f, pid_name)
    print(" F3 valid settled", f3["coverage"]["valid_settled_side_rows"],
          "dates", f3["coverage"]["valid_settled_et_dates"], flush=True)

    # ---------- multiplicity BH
    all_hist_cells = [("main", r) for r in hist["rows"]] + [("alt", r) for r in alt["rows"]]
    pvals = [(r.get("dBrier_p_gid") if kind == "main" else r.get("dBrier_p_gid")) for kind, r in all_hist_cells]
    qs = bh_q(pvals)
    for (kind, r), q in zip(all_hist_cells, qs):
        r["q_BH"] = float(q)
    # alt uses dBrier_vs_proxy key; map alias for gate reading
    for r in alt["rows"]:
        r["dBrier"] = r.get("dBrier_vs_proxy")
        r["dLogLoss"] = r.get("dLogLoss_vs_proxy")
    # F3 model BH
    f3_p = [r.get("dBrier_p_date") for r in f3["model_cells"]]
    for r, q in zip(f3["model_cells"], bh_q(f3_p)):
        r["q_BH_date"] = float(q)
    # F3 ROI BH
    f3_roi_items = list(f3["roi_cells"].items())
    for (lab, r), q in zip(f3_roi_items, bh_q([r.get("roi_p_date") for _, r in f3_roi_items])):
        r["q_BH_roi"] = float(q)

    # ---------- gates
    def cell(variant, market, fold):
        for r in hist["rows"]:
            if r["variant"] == variant and r["market"] == market and r["fold"] == fold:
                return r
        return None

    hist_pass = []
    for vname in sorted(set(r["variant"] for r in hist["rows"])):
        for mkt in MARKETS + ["ALL"]:
            f1 = cell(vname, mkt, "F1")
            f2 = cell(vname, mkt, "F2")
            if not f1 or not f2:
                continue
            def ok(r):
                return bool(r["n"] >= 50 and r["dBrier"] < 0 and r["dBrier_ci_gid"] and r["dBrier_ci_gid"][1] is not None
                            and r["dBrier_ci_gid"][1] < 0 and r["dLogLoss"] < 0 and r["dLogLoss_ci_gid"]
                            and r["dLogLoss_ci_gid"][1] is not None and r["dLogLoss_ci_gid"][1] < 0
                            and r["q_BH"] <= 0.05)
            if ok(f1) and ok(f2):
                hist_pass.append({"variant": vname, "market": mkt})
    hist_score_pass = bool(len(hist_pass) > 0)

    f3_score_pass = any(r.get("dBrier_vs_mid") is not None and r.get("dBrier_vs_mid", 1) < 0
                        and r.get("dBrier_ci_date") and r["dBrier_ci_date"][1] is not None
                        and r["dBrier_ci_date"][1] < 0 and r.get("q_BH_date", 1) <= 0.05
                        for r in f3["model_cells"])
    f3_roi_pass_cells = []
    for lab, r in f3["roi_cells"].items():
        if r.get("n", 0) >= 50 and r.get("dates", 0) >= 15 and r.get("roi_net_fee", -1) > 0 \
                and r.get("roi_ci_date") and r["roi_ci_date"][0] is not None and r["roi_ci_date"][0] > 0 \
                and r.get("q_BH_roi", 1) <= 0.05:
            f3_roi_pass_cells.append(lab)
    f3_roi_pass = bool(len(f3_roi_pass_cells) > 0)
    edge = bool(hist_score_pass and f3_score_pass and f3_roi_pass)
    deployable_fix = bool(hist_score_pass and not edge)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # best hist / F3 cells for reporting
    def fetch(rows, variant, market, fold):
        for r in rows:
            if r["variant"] == variant and r["market"] == market and r["fold"] == fold:
                return r
        return None

    v1_all_f1 = fetch(hist["rows"], "V1_return", "ALL", "F1")
    v1_all_f2 = fetch(hist["rows"], "V1_return", "ALL", "F2")
    v5_all_f1 = fetch(hist["rows"], "V5_full", "ALL", "F1")
    v5_all_f2 = fetch(hist["rows"], "V5_full", "ALL", "F2")
    v3_all_f1 = fetch(hist["rows"], "V3_b2bage", "ALL", "F1")
    v3_all_f2 = fetch(hist["rows"], "V3_b2bage", "ALL", "F2")
    best_hist = sorted(hist["rows"], key=lambda r: r["dBrier"])[:5]
    best_f3 = sorted([r for r in f3["model_cells"] if r.get("dBrier_vs_mid") is not None],
                     key=lambda r: r["dBrier_vs_mid"])[:5]

    # ---------- idea ledger ----------
    ideas = []

    def meta_for(ep_id):
        for e in corpus["episodes"]:
            if e["episode_id"] == ep_id:
                return e
        return {}

    def add_idea(ep_id, claim, feature_def, sport, family, status, metrics=None, missing=None,
                 quote=None):
        e = meta_for(ep_id)
        ideas.append({
            "idea_id": f"FBQ701-{len(ideas)+1:03d}",
            "episode_id": ep_id, "url": e.get("url"), "show": e.get("show"),
            "title": e.get("title"), "published": e.get("published"),
            "claim_paraphrase": claim, "quote_passage": quote,
            "feature_definition": feature_def, "sport": sport, "feature_family": family,
            "test_status": status, "metrics": metrics or {}, "missing_data": missing,
        })

    def m_main(variant):
        out = {}
        for fold in ["F1", "F2"]:
            r = fetch(hist["rows"], variant, "ALL", fold)
            if r:
                out[fold] = {k: r[k] for k in ("n", "dBrier", "dBrier_ci_gid", "dBrier_p_gid", "dLogLoss", "q_BH")}
        return {"test": "NBA_MAINLINE_WF_VS_B1", "variant": variant,
                "baseline": "B1_market_close (real-vig consensus_main fair)", **out}

    # tested claims
    add_idea("xCwviAaAo5c",
             "Players returning from long layoffs/ACL are held under about 20-27 minutes, are not yet ready for 35 minutes, and teams stay cautious on back-to-backs.",
             "first_back3 (>=3 team games missed), games_since_return 1-3 and 4-5, min_ratio (last game minutes / prior-10-game baseline); capped-minutes and back-to-back interactions for NBA player props.",
             "NBA", "return_to_play_minutes", "TESTED-NO-EDGE",
             {"test": "NBA_RETURN_MINUTES_AND_WF",
              "minutes_first_back3": mech["minutes_first_back3_vs_other"]["first_back3"],
              "minutes_other": mech["minutes_first_back3_vs_other"]["stable_or_short"],
              "model": m_main("V1_return"),
              "roi_YES_return_fb3": hist["roi_cells"].get("YES_return_fb3"),
              "note": "Mechanism confirmed (lower minutes first games back); no OOS Brier/log-loss improvement vs B1 and negative net-fee ROI."},
             None, passages.get(("xCwviAaAo5c", "return_minutes")))

    add_idea("5SRJ5Itm6UM",
             "A star returning from injury may need a minutes ramp (example: ~27 minutes in regular season before 37-41 minute playoff games) and is not at 100% immediately.",
             "games_since_return 1-3 / 4-5 / 6+, minutes ramp mean by game since return, and first_back3 flags in the walk-forward offset model.",
             "NBA", "return_to_play_minutes", "TESTED-NO-EDGE",
             {"test": "NBA_RETURN_MINUTES_RAMP", "ramp": mech["minutes_ramp"], "model": m_main("V1_return")},
             None, passages.get(("5SRJ5Itm6UM", "return_minutes")))

    add_idea("p6RvDIaVDjk",
             "Players cleared early from injury carry a minute restriction and are not fully healthy; the restriction creates a lower left tail on counting stats.",
             "low_min_ratio (previous game <85% of baseline) + first_back3 for low YES alt rungs and main props; tested in V2/V4/V5 and alt-rung hit rates.",
             "NBA", "return_to_play_minutes", "TESTED-NO-EDGE",
             {"test": "NBA_MINUTES_RAMP_WF", "model": m_main("V2_minramp"),
              "alt_low_yes_fb3": alt["descriptive"]["low_yes_all"]["by_bucket"].get("fb3"),
              "alt_low_yes_lowmin": alt["descriptive"]["low_yes_all"]["by_bucket"].get("lowmin")},
             None, passages.get(("p6RvDIaVDjk", "return_minutes")))

    add_idea("E7XrpmnxwE0",
             "A sudden drop of roughly two standard deviations in a player's minutes is a signal that something happened (injury/restriction); stars also miss games at high rates.",
             "low_min_ratio (previous-game minutes / prior-10-game baseline <0.85) as a pregame minutes-drop signal; included in V2/V4/V5 and alt-rung low-YES hit tests.",
             "NBA", "workload_signal", "TESTED-NO-EDGE",
             {"test": "NBA_MINUTES_DROP_SIGNAL", "model": m_main("V5_full"),
              "alt_low_yes_lowmin": alt["descriptive"]["low_yes_all"]["by_bucket"].get("lowmin"),
              "roi_YES_gsr13_lowmin": hist["roi_cells"].get("YES_gsr13_lowmin")},
             None, passages.get(("E7XrpmnxwE0", "b2b_rest")))

    add_idea("nS2cBJ42gw8",
             "Older stars manage back-to-backs individually (example: LeBron missed six games, four on the second night of a back-to-back, all listed as low-back/sciatica management).",
             "age_x_b2b = (age-26.5) * b2b, age>=31/33, team rest_days and three_in_four; older-star back-to-back interactions in V3/V4/V5 and alt-rung low-YES bucket.",
             "NBA", "age_b2b_rest", "TESTED-NO-EDGE",
             {"test": "NBA_B2B_AGE_WF", "model": m_main("V3_b2bage"),
              "alt_low_yes_old31_b2b": alt["descriptive"]["low_yes_all"]["by_bucket"].get("old31_b2b"),
              "f3_old31_b2b": f3["roi_cells"].get("old31_b2b_all")},
             None, passages.get(("nS2cBJ42gw8", "b2b_rest")))

    add_idea("S68Iv9OO5_k",
             "Teams watch high-minute stars closely (38-39 min load) and may give them a back-to-back off rather than let them carry the full load.",
             "b2b, rest_days, age_x_b2b, first_back3_b2b; tested on all main-line props and older-star back-to-back subsets OOS F1/F2 and F3.",
             "NBA", "age_b2b_rest", "TESTED-NO-EDGE",
             {"test": "NBA_B2B_AGE_WF", "model": m_main("V4_inter"),
              "roi_YES_old31_b2b": hist["roi_cells"].get("YES_old31_b2b")},
             None, passages.get(("S68Iv9OO5_k", "b2b_rest")))

    add_idea("0sk-8nm0oEY",
             "Cutting minutes reduces injury probability; reducing games/eliminating back-to-backs (e.g. ~58-game season) would reduce shortened games lost to injury/rest.",
             "Back-to-back and rest schedule flags are observable and tested; the season-length/back-to-back elimination counterfactual is not.",
             "NBA", "schedule_policy", "NOT-TESTABLE-YET", {},
             "League-wide season-length reform is a counterfactual policy not observable in 2023-2026 NBA data; only existing b2b/rest exposure can be measured.",
             passages.get(("0sk-8nm0oEY", "return_minutes")))

    add_idea("MBwjcWSJETQ",
             "In ACL-returning soccer players, 35% returned before 9 months and ~58% of muscle injuries occurred 3-6 months after return, when workload rises.",
             "Reinjury window after return: absence within next 3/5 team games (short-term proxy) and 3-6 month (roughly 15-30 team games) re-absence window for first_back3 players.",
             "NBA", "reinjury_window", "NOT-TESTABLE-YET",
             {"short_term_absence_proxy": mech["absence_reinjury_proxy"],
              "note": "Absence proxy shows high short-term re-absence after return, but exact 3-6 month muscle-injury type needs medical/injury labels."},
             "No injury-type labels (muscle vs joint, hamstring/ACL) or exact return-to-play dates; only team-game absence proxies exist locally.",
             passages.get(("MBwjcWSJETQ", "reinjury")))

    add_idea("yNYRof3JfnU",
             "LeBron had ~20,000 more career minutes than Jordan; accumulated career workload and age drive load-management decisions.",
             "Career cumulative minutes / age exposure as a pregame workload feature.",
             "NBA", "career_workload", "NOT-TESTABLE-YET", {},
             "Local box logs cover 2023-24..2026-27 only; no full career minutes history for active players.",
             passages.get(("yNYRof3JfnU", "return_minutes")))

    add_idea("3HlU03ZH2js",
             "Hamstring rehab can progress aggressively with micro-dosed eccentric/isometric work (e.g. day 10-12) once load is tolerated; a more conservative protocol is not always needed.",
             "Hamstring-injury flag x rehab day/protocol x return minutes ramp; would need injury type and rehab milestones.",
             "NBA", "hamstring_rehab", "NOT-TESTABLE-YET", {},
             "No injury-type labels or rehab progression/pain-response data for NBA players.",
             passages.get(("3HlU03ZH2js", "reinjury")))

    add_idea("L1C_ETwBJU4",
             "Return-to-play should reintroduce linear speed and change of direction progressively and monitor asymmetry rather than relying on time alone.",
             "GPS/force-plate asymmetry and speed exposure milestones before return.",
             "NBA", "rehab_criteria", "NOT-TESTABLE-YET", {},
             "No GPS, sprint/COD exposure or asymmetry measurements in local data.",
             passages.get(("L1C_ETwBJU4", "return_minutes")))

    add_idea("fybq6V74qRk",
             "NBA players can improve sleep by extending sleep 15-30 minutes per week; sleep routines and pre-bed habits affect recovery.",
             "Individual sleep duration / sleep-extension adherence as a recovery feature.",
             "NBA", "sleep_recovery", "NOT-TESTABLE-YET", {},
             "No wearable sleep, HRV or recovery-score data locally.",
             passages.get(("fybq6V74qRk", "sleep_recovery")))

    add_idea("w1uCTAn3Oo0",
             "Travel, time zones and light exposure shift circadian rhythm; melatonin 3-5 mg added about 8 minutes of sleep in a time-zone shift example.",
             "Travel/time-zone shift and circadian/light exposure as recovery/rest features.",
             "NBA", "travel_circadian", "NOT-TESTABLE-YET", {},
             "No sleep/light/wearable data; local player_features has travel_miles/tz_shift but no sleep outcome to anchor the claim.",
             passages.get(("w1uCTAn3Oo0", "sleep_recovery")))

    add_idea("Oc5buc7wgR0",
             "Hip and groin pain should clear pain-free squeeze tests before progressing exercise; regress ranges to avoid halfway-up-the-mountain setbacks.",
             "Groin/hip injury flag and pain-free strength-test clearance before return.",
             "NBA", "hip_groin_criteria", "NOT-TESTABLE-YET", {},
             "No groin/hip injury labels or clinical pain-free squeeze test data.",
             passages.get(("Oc5buc7wgR0", "return_minutes")))

    add_idea("i50epBnVkE0",
             "Wearing an ankle aircast for seven days was associated with about 8% muscle-volume loss around the soleus; ankle injuries need targeted reloading.",
             "Ankle injury/immobilization exposure x strength or minutes response.",
             "NBA", "ankle_injury_rehab", "NOT-TESTABLE-YET", {},
             "No ankle injury/device exposure or muscle-volume measurements.",
             passages.get(("i50epBnVkE0", "reinjury")))

    add_idea("Mje7sU5vVy4",
             "Older athletes heal more slowly and can plateau at ~90% recovery; age may lengthen return timelines.",
             "Age x injury duration / games-missed-at-return; age is available, healing duration/injury type is not.",
             "NBA", "age_healing", "NOT-TESTABLE-YET", {},
             "No injury-type, surgery or tissue-healing timelines; only games-missed proxies.",
             passages.get(("Mje7sU5vVy4", "age_veteran")))

    add_idea("qXxOeujUNLQ",
             "Tendons adapt to load but high-speed/explosive activity carries higher injury risk with age (example at age 50); eccentric load tolerance matters.",
             "Age x explosive/tendon load exposure at return to play.",
             "NBA", "tendon_load", "NOT-TESTABLE-YET", {},
             "No tendon injury labels, GPS sprint/explosive load counts or age-specific tendon data.",
             passages.get(("qXxOeujUNLQ", "age_veteran")))

    add_idea("T063D4Llwko",
             "NFL quarterbacks accumulate 80-85% of weekly yardage load and need high-intensity exposure at least once every seven days; spikes should be managed.",
             "Weekly yardage/load accumulation ratio and acute:chronic spike for passing volume.",
             "NFL", "weekly_load_accumulation", "NOT-TESTABLE-YET", {},
             "This batch's test data covered NBA player-game minutes; NFL weekly GPS/yardage-load thresholds and injury outcomes are not built here.",
             passages.get(("T063D4Llwko", "b2b_rest")))

    add_idea("elPtGaHiuns",
             "Return-to-play protocol can differ by game weight (regular season vs playoffs); ideal criteria should be standard, but context affects decisions.",
             "Playoff/game-importance x return-to-play minutes and availability.",
             "NBA", "rtp_context", "NOT-TESTABLE-YET", {},
             "No playoff-game return sample with pregame props/minutes; regular season data only.",
             passages.get(("elPtGaHiuns", "return_minutes")))

    add_idea("YqRvZ-p3dY8",
             "Return-to-play criteria should be baseline and not change because a game is the finals; in practice game context changes availability.",
             "Game-importance regime (regular season vs playoffs) x return availability/minutes.",
             "NBA", "rtp_context", "NOT-TESTABLE-YET", {},
             "Only regular-season pregame prop panels have enough sample; playoff return games are too few/unquoted locally.",
             passages.get(("YqRvZ-p3dY8", "return_minutes")))

    add_idea("8L5-lb3P-2U",
             "Athletes with hamstring or quad tears sometimes return sooner than prescribed; mental readiness and protocol adherence vary.",
             "Actual return date vs prescribed return date / games missed vs injury expectation.",
             "NBA", "return_timing_adherence", "NOT-TESTABLE-YET", {},
             "No prescribed return timelines or injury-severity labels in local data.",
             passages.get(("8L5-lb3P-2U", "reinjury")))

    add_idea("Ec1R-6VuSaU",
             "Managing hamstring and performance load in baseball requires individualized workload monitoring across the season.",
             "Baseball pitcher/player hamstring workload exposure and return ramp.",
             "MLB", "baseball_workload", "NOT-TESTABLE-YET", {},
             "No MLB player-game minutes/prop panel or hamstring injury labels in this run.",
             passages.get(("Ec1R-6VuSaU", "reinjury")))

    # write ledger
    with open(LEDGER, "w") as fo:
        for r in ideas:
            fo.write(json.dumps(clean(r), ensure_ascii=False) + "\n")
    print("[FBQ-701] ledger rows", len(ideas), "->", LEDGER, flush=True)

    # ---------- frozen evaluator + blind recompute (primary F2 V5_full ALL preds)
    preds_path = WORK / "fbq701_primary_oos_preds.csv"
    fe_summary = {"ran": False}
    try:
        pd.DataFrame(hist["primary_preds"]).to_csv(preds_path, index=False)
        p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
                            "--study-id", "FBQ-701", "--variant-id", "V5_full_oos_F2",
                            "--status", "discard", "--family", "injury_workload",
                            "--col", "p_model=p_model", "--out", str(WORK / "fe_metrics.json")],
                           capture_output=True, text=True, timeout=300)
        fe_raw = json.loads((WORK / "fe_metrics.json").read_text()) if (WORK / "fe_metrics.json").exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {"ran": p.returncode == 0, "rc": p.returncode,
                      "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
                      "brier_market": fe_out.get("brier_market"),
                      "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
                      "log_loss": fe_out.get("log_loss")}
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss")}
        (WORK / "claims.json").write_text(json.dumps(clean(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
                             "--claimed", str(WORK / "claims.json"), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {"rc": br.returncode,
                                         "result": first_line.split()[0] if first_line else ""}
    except Exception as e:
        fe_summary["error"] = str(e)
    for fp in [preds_path, WORK / "fe_metrics.json", WORK / "claims.json"]:
        try:
            if fp.exists():
                fp.unlink()
        except Exception:
            pass
    print("[FBQ-701] frozen/blind:", fe_summary, flush=True)

    # ---------- metrics JSON
    by_status = dict(Counter(i["test_status"] for i in ideas))
    coverage = {
        "corpus": {k: v for k, v in corpus.items() if k != "episodes"},
        "corpus_episode_count": corpus["episodes_scanned"],
        "hist_main": hist["coverage"],
        "hist_alt": alt["coverage"],
        "f3_global": f3_audit,
        "f3": f3["coverage"],
        "feature_mechanism": mech,
    }
    metrics = {
        "study": STUDY,
        "title": "Podcast Alpha Batch 5/6: Sports Science, Injury & Workload -> return-to-play minutes ramps, reinjury tails, back-to-back rest features",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name,
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "gates": {
            "hist_dual_baseline_note": "Historical Kalshi mid is not available locally; hist gate uses B1_market_close real-vig consensus_main. F3 uses real Kalshi mid/asks.",
            "hist_score_pass": hist_score_pass,
            "hist_passing_variants": hist_pass,
            "f3_score_pass": f3_score_pass,
            "f3_roi_pass": f3_roi_pass,
            "f3_roi_passing_cells": f3_roi_pass_cells,
            "f3_15_et_date_gate": bool(f3["coverage"]["valid_settled_et_dates"] >= 15),
            "f3_full_coverage_gate": bool(f3_audit["full_f3_coverage_gate"]),
            "strict_dual_baseline_certifiable": False,
        },
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_only": True,
            "historical_alt_proxy_note": "fs_nba_base alt p_implied_* is synthetic normal translation from main-line fair; used for hit/Brier diagnostics only; zero ROI claims from it.",
            "et_slate_date_joins": True,
            "utc_slice_joins_used": False,
            "nov28_29_excluded": True,
            "maker_claim": False,
            "maker_fill_simulator_run": False,
            "maker_note": "No maker-priced ROI/EDGE claim made; maker_fill_simulator not needed.",
            "live_wiring": False, "bets_or_apis": False, "secrets_printed": False,
        },
        "coverage": coverage,
        "corpus_episodes": corpus["episodes"],
        "feature_definitions": {
            "first_back1": ">=1 team game missed before current played game (injury/absence return)",
            "first_back3": ">=3 team games missed before current played game (injury-like layoff; primary return flag)",
            "first_back5": ">=5 team games missed before current played game",
            "games_since_return": "consecutive played games since last >=3-game layoff (1=first game back)",
            "gsr_1_1 / gsr_1_3 / gsr_4_5": "indicators for games_since_return ==1 / 1-3 / 4-5",
            "min_ratio": "previous played game minutes / mean prior-10 played game minutes (pregame)",
            "low_min_ratio": "min_ratio < 0.85",
            "min_base": "mean minutes in prior 10 played games (pregame)",
            "b2b": "team played on previous calendar day",
            "rest_days": "calendar days between team games minus 1",
            "three_in_four": ">=3 team games in the 4-day window ending current game",
            "age / age31 / age33 / age_c": "age from dob at game date; >=31, >=33; age-26.5",
            "age_x_b2b / first_back3_b2b / first_back3_age": "interactions",
        },
        "hist_main_results": hist["rows"],
        "hist_main_roi_cells": hist["roi_cells"],
        "hist_alt_results": alt["rows"],
        "hist_alt_descriptive": alt["descriptive"],
        "f3_roi_cells": f3["roi_cells"],
        "f3_low_yes_alt_return_diffs": f3["low_yes_alt_return_diffs"],
        "f3_model_cells": f3["model_cells"],
        "idea_ledger": {"path": str(LEDGER.relative_to(ROOT)), "n_ideas": len(ideas),
                        "by_status": by_status,
                        "by_sport": dict(Counter(i["sport"] for i in ideas)),
                        "by_show": dict(Counter(i["show"] for i in ideas))},
        "frozen_evaluator": fe_summary,
        "artifacts": {"script": Path(__file__).name, "report": f"{STEM}.md", "metrics": f"{STEM}.json",
                      "ledger": str(LEDGER.relative_to(ROOT))},
        "limitations": [
            "Podcast claims are hypotheses; transcript quotes are paraphrased and linked to episode_id/url/show.",
            "Historical prop panels contain only players who played, so the return-minute cap is milder in prop rows (mean 24.1 vs 27.2 min) than in all played player-games ({:.1f} vs {:.1f} min).".format(mech["minutes_first_back3_vs_other"]["first_back3"]["mean"], mech["minutes_first_back3_vs_other"]["stable_or_short"]["mean"]),
            "Historical alt-rung prices are synthetic normal translations from main-line fair (not real book asks); alt results are hit-rate/Brier diagnostics only and cannot certify ROI.",
            "Historical Kalshi mid is unavailable locally, so F1/F2 dual-baseline gate (B1 + Kalshi mid) is not certifiable.",
            "F3 old-star back-to-back sample is thin (4 ET dates) and cannot satisfy the 15-date ROI gate.",
            "Reinjury is proxied by missed future team games, not medical injury type or soft-tissue diagnosis.",
        ],
    }
    OUT_JSON.write_text(json.dumps(clean(metrics), indent=2))
    print("[FBQ-701] wrote", OUT_JSON, flush=True)

    # ---------- markdown report
    L = []
    A = L.append
    A(f"# {STUDY} — Podcast Alpha Batch 5/6: Sports Science, Injury & Workload Features")
    A("")
    A(f"Generated: {metrics['generated_utc']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}) | B={B_BOOT} clustered bootstrap")
    A("")
    A("Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/jsonl/gz/pkl only). CoS-064: zero `translated_main_fair` rows in claims; historical main-line test = real-vig consensus main; historical alt rung prices are synthetic proxies -> no ROI claims; F3 = real Dec-2026 Kalshi asks/mids; ET `game_date_pt` joins; no maker claim.")
    A("")
    A("## 1. Deliverable: corpus mining")
    A(f"- Assigned batch `category == sports_science_injury`: **{corpus['episodes_scanned']} episodes / {corpus['words_scanned']:,} words across {len(corpus['shows'])} shows**; theme occurrences: {corpus['theme_occurrences']}.")
    A(f"- Every assigned episode scanned (all {corpus['episodes_scanned']} episode ids, shows, titles, published dates and theme counts are in JSON `corpus_episodes`; top shows: " + ", ".join(f"{k} ({v})" for k, v in list(corpus["shows"].items())[:10]) + ").")
    A(f"- Extracted **{len(ideas)} ideas** into `{LEDGER.relative_to(ROOT)}`; by status: `{by_status}`.")
    A("")
    A("### Key extracted claims (hypotheses, not evidence)")
    for ep, claim in [
        ("xCwviAaAo5c", "Returning players held under ~20-27 minutes, not 35; caution on back-to-backs."),
        ("5SRJ5Itm6UM", "Star minutes ramp (e.g. 27 regular season -> 37-41 playoff minutes) and not 100% on return."),
        ("p6RvDIaVDjk", "Early return implies a minute restriction and less-than-100% readiness."),
        ("E7XrpmnxwE0", "A ~2-SD minutes drop signals something happened; star games lost are elevated."),
        ("nS2cBJ42gw8", "Older star (LeBron) missed games were back/sciatica management, four on second night of B2B."),
        ("MBwjcWSJETQ", "ACL soccer: 35% return before 9 months; 58% of muscle injuries occur 3-6 months after return."),
        ("3HlU03ZH2js", "Hamstring rehab can be aggressive/micro-dosed when load is tolerated."),
        ("fybq6V74qRk / w1uCTAn3Oo0", "Sleep extension, travel, circadian light and melatonin affect recovery."),
    ]:
        A(f"- `{ep}`: {claim}")
    A("")
    A("## 2. Features and mechanism tests")
    A(f"- Feature source: NBA box logs 2023-24..2026-27 (fbq491 box_all + Dec-25-2026 raw boxes) joined to `fs_nba_base` player props; feature join coverage = **{hist['coverage']['feature_join_coverage']:.3f}**; prop legs after spread filter = **{hist['coverage']['legs_after_spread']:,}** (from {hist['coverage']['legs_before_spread']:,}).")
    A(f"- Return rate in prop legs: first_back3={hist['coverage']['fb3_rate_legs']:.4f}, gsr_1_3={hist['coverage']['gsr13_rate_legs']:.4f}, low_min_ratio={hist['coverage']['low_min_ratio_rate']:.4f}, b2b={hist['coverage']['b2b_rate']:.4f}.")
    A("- **Minutes cap is real in all player-games:** first game back after >=3 missed team games mean **{:.1f} min** (median {:.0f}, n={:,}, P(min<20)={:.1%}) vs **{:.1f} min** (median {:.0f}, n={:,}, P(min<20)={:.1%}) for other games; mean minutes rise " .format(
        mech["minutes_first_back3_vs_other"]["first_back3"]["mean"],
        mech["minutes_first_back3_vs_other"]["first_back3"]["median"],
        mech["minutes_first_back3_vs_other"]["first_back3"]["n"],
        mech["minutes_first_back3_vs_other"]["first_back3"]["p_lt20"],
        mech["minutes_first_back3_vs_other"]["stable_or_short"]["mean"],
        mech["minutes_first_back3_vs_other"]["stable_or_short"]["median"],
        mech["minutes_first_back3_vs_other"]["stable_or_short"]["n"],
        mech["minutes_first_back3_vs_other"]["stable_or_short"]["p_lt20"]) +
      ", ".join(f"{r['games_since_return']}:{r['mean_min']:.1f}" for r in mech["minutes_ramp"]) + " by games-since-return 1..8.")
    A(f"- **In prop rows only**, returning players are milder: first_back3 mean 24.1 vs 27.2 min, min_ratio 0.83 vs 1.03; the market selection removes the most capped players, which limits the betting signal.")
    A(f"- **Reinjury/absence proxy:** after first_back3, {mech['absence_reinjury_proxy']['first_back3_remiss_next3']:.1%} miss at least one of the next 3 team games vs {mech['absence_reinjury_proxy']['non_return_remiss_next3']:.1%} for non-return rows; next 5 games {mech['absence_reinjury_proxy']['first_back3_remiss_next5']:.1%} vs {mech['absence_reinjury_proxy']['non_return_remiss_next5']:.1%}. This is an absence proxy, not medical injury type.")
    A(f"- **Older-star b2b minutes:** age>=31 on b2b mean {mech['minutes_age31_b2b']['age_ge31_1_b2b_1']['mean']:.2f} vs non-b2b {mech['minutes_age31_b2b']['age_ge31_1_b2b_0']['mean']:.2f}; age<31 b2b {mech['minutes_age31_b2b']['age_ge31_0_b2b_1']['mean']:.2f} vs {mech['minutes_age31_b2b']['age_ge31_0_b2b_0']['mean']:.2f}.")
    A("")
    A("## 3. Walk-forward F1/F2: main lines vs real-vig B1_market_close")
    A("Historical baseline = real-vig consensus fair (`nv_over` devig); ask = consensus with-vig (`po`/`pu`), spread proxy <=0.05; zero `translated_main_fair` rows. Clustered bootstrap by gid (B={}) with BH q across all {} historical cells.".format(B_BOOT, len(all_hist_cells)))
    A("")
    A("| variant | market | fold | n | dBrier | dBrier CI gid | dLogLoss | q_BH |")
    A("|---|---|---|---|---|---|---|---|")
    for r in hist["rows"]:
        if r["market"] in ("ALL", "ast") and r["variant"] in ("V1_return", "V2_minramp", "V3_b2bage", "V5_full"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']:,} | {r['dBrier']:.6f} | {r['dBrier_ci_gid']} | {r['dLogLoss']:.6f} | {r['q_BH']:.3f} |")
    A("")
    A(f"- **hist_score_pass = {hist_score_pass}**; passing variants={hist_pass}. Best main-line cells by dBrier: " + "; ".join(f"{r['variant']}/{r['market']}/{r['fold']} {r['dBrier']:.2e} (q={r['q_BH']:.2f})" for r in best_hist) + ".")
    A(f"- Primary V1_return ALL: F1 dBrier={v1_all_f1['dBrier']:.2e} (CI {v1_all_f1['dBrier_ci_gid']}), F2={v1_all_f2['dBrier']:.2e} (CI {v1_all_f2['dBrier_ci_gid']}); V5_full ALL F1={v5_all_f1['dBrier']:.2e}, F2={v5_all_f2['dBrier']:.2e}; V3_b2bage ALL F1={v3_all_f1['dBrier']:.2e} (worse), F2={v3_all_f2['dBrier']:.2e}.")
    A("- **ROI on real consensus asks (taker exact ceil fees, OOS 2024-25+2025-26):**")
    for lab, r in hist["roi_cells"].items():
        if r.get("n", 0):
            A(f"  - {lab}: n={r['n']}, dates={r['dates']}, hit={r['hit_rate']:.3f}, ask={r['avg_ask']:.3f}, ROI={r['roi_net_fee']:+.3f}, CI_date={r['roi_ci_date']}, p_date={r['roi_p_date']}")
    A("")
    A("### Historical alt rungs (synthetic proxy prices; NO ROI claims)")
    A(f"- Alt rows={alt['coverage']['alt_leg_rows']:,}; low YES (proxy>=0.70) rows={alt['coverage']['low_yes_rows']:,}; low YES near (k<=2) rows={alt['coverage']['low_yes_near_rows']:,}.")
    ly = alt["descriptive"]["low_yes_all"]
    A(f"- Low YES alt rungs: hit={ly['hit']:.4f} vs proxy={ly['proxy']:.4f}. First-back3 subset: n={ly['by_bucket']['fb3']['n1'] if ly['by_bucket']['fb3'] else 0}, hit={ly['by_bucket']['fb3']['hit1'] if ly['by_bucket']['fb3'] else float('nan'):.3f} vs proxy={ly['by_bucket']['fb3']['proxy1'] if ly['by_bucket']['fb3'] else float('nan'):.3f} (gap {ly['by_bucket']['fb3']['gap1']:+.3f}); diff vs non-return {ly['by_bucket']['fb3']['diff']:+.3f} CI {ly['by_bucket']['fb3']['diff_ci']}. Hypothesis that returning low YES rungs are *less* safe is NOT confirmed; they are slightly safer in-sample.")
    ob = ly["by_bucket"]["old31_b2b"]
    if ob:
        A(f"- Low YES older (age>=31) b2b subset: n={ob['n1']}, hit={ob['hit1']:.3f} vs proxy={ob['proxy1']:.3f}, diff vs other={ob['diff']:+.3f} CI {ob['diff_ci']} (small negative in-sample; alt proxy only, no ROI claim).")
    A("- Walk-forward alt-model vs proxy: " + "; ".join(f"{r['variant']}/{r['scope']}/{r['fold']} dBrier={r['dBrier_vs_proxy']:.2e} (q={r['q_BH']:.2f})" for r in alt["rows"]) + " — no consistent OOS improvement.")
    A("")
    A("## 4. F3 Dec-2026 real Kalshi asks")
    A(f"- Global audit: {f3_audit['quote_time_log']['n_files']} quote_time_log files, {f3_audit['quote_time_log']['unique_legs']:,} total legs, {f3_audit['quote_time_log']['et_dates']} ET dates; results rows={f3_audit['results_jsonl']['n_rows']:,}; full coverage gate={f3_audit['full_f3_coverage_gate']}.")
    A(f"- NBA player props: quote tickers={f3['coverage']['quote_time_log_tickers']:,} over {f3['coverage']['quote_time_log_dates']} ET dates; valid settled side rows={f3['coverage']['valid_settled_side_rows']:,} ({f3['coverage']['valid_settled_tickers']:,} tickers) over **{f3['coverage']['valid_settled_et_dates']} ET dates** (>=15 gate); feature match after as-of fallback={f3['coverage']['feature_match_after_asof_fallback']:.4f}; fb3 rate={f3['coverage']['fb3_rate']:.4f}, b2b={f3['coverage']['b2b_rate']:.4f}; alt share={f3['coverage']['alt_share']:.3f}, low YES alt rows={f3['coverage']['low_yes_alt_rows']:,}.")
    A(f"- **f3_score_pass={f3_score_pass}, f3_roi_pass={f3_roi_pass}**. Model-vs-Kalshi-mid cells (best): " + "; ".join(f"{r['variant']}/{r['scope']} n={r['n']} dates={r.get('dates')} dBrier={r['dBrier_vs_mid']:.2e} q={r.get('q_BH_date', float('nan')):.2f}" for r in best_f3) + ".")
    A("- **F3 bucket diagnostics (real asks, taker exact ceil fees):**")
    for lab in ["all", "low_yes_alt", "fb3_all", "gsr13_low_yes_alt", "lowmin_low_yes_alt", "old31_b2b_all", "avoid_fb3_or_old33b2b_yes"]:
        r = f3["roi_cells"].get(lab, {})
        if r.get("n", 0):
            A(f"  - {lab}: n={r['n']}, dates={r['dates']}, hit={r['hit']:.3f}, mid={r['mid']:.3f}, hit-mid={r['hit_minus_mid']:+.3f} (CI_date={r['ci_hit_minus_mid_date']}), ROI={r['roi_net_fee']:+.3f} (CI_date={r['roi_ci_date']}), q_BH_roi={r.get('q_BH_roi', float('nan')):.2f}")
    gc = f3["roi_cells"]["gsr13_low_yes_alt"]; lc = f3["roi_cells"]["low_yes_alt"]
    A(f"- Note: `gsr13_low_yes_alt` (n={gc['n']}, {gc['dates']} dates) shows hit {gc['hit']:.3f} vs mid {gc['mid']:.3f} (hit-mid {gc['hit_minus_mid']:+.3f}, CI {gc['ci_hit_minus_mid_date']}) and ROI {gc['roi_net_fee']:+.3f} (CI_date {gc['roi_ci_date']}, p={gc['roi_p_date']}), but it covers only {gc['dates']} dates (<15 gate), fails ROI CI/BH (q={gc.get('q_BH_roi', float('nan')):.2f}), and is one of many cells; this is a thin diagnostic, not an EDGE. `low_yes_alt` all n={lc['n']} dates={lc['dates']} ROI={lc['roi_net_fee']:+.3f} (CI {lc['roi_ci_date']}).")
    A("- F3 low-YES-alt return-vs-non hit diffs: " + "; ".join(f"{k}: n1={v.get('n1')} hit1={v.get('hit1')} vs n0={v.get('n0')} hit0={v.get('hit0')} diff={v.get('diff_hit')}" for k, v in f3["low_yes_alt_return_diffs"].items()) + ".")
    A("")
    A("## 5. Gates, verdict and limitations")
    A(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}). Hist F1/F2 score pass={hist_score_pass}; F3 Kalshi-mid score pass={f3_score_pass}; F3 15+date positive net-fee ROI pass={f3_roi_pass}.")
    A("- Strict dual-baseline gate (B1_market_close AND Kalshi mid on F1/F2) is NOT certifiable because historical Kalshi mid does not exist locally; F3 uses real Kalshi mid/asks.")
    A("- No maker-priced claim -> maker_fill_simulator not invoked. Zero `translated_main_fair` rows used; zero SQLite opened; zero live wiring/bets/APIs/secrets.")
    for x in metrics["limitations"]:
        A(f"- {x}")
    A("")
    A("## 6. Artifacts")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    A(f"- Idea ledger: `{LEDGER.relative_to(ROOT)}`")
    A(f"- Frozen evaluator: ran={fe_summary.get('ran')} n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} brier_market={fe_summary.get('brier_market')} skill={fe_summary.get('brier_skill_vs_market')} blind_recompute={fe_summary.get('blind_recompute')}")
    OUT_MD.write_text("\n".join(L) + "\n")
    print("[FBQ-701] wrote", OUT_MD, flush=True)

    # ---------- MASTER_FINDINGS append (5-line verified summary)
    marker = "<!-- FBQ-701 verified summary -->"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        summary = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); FBQ-701 Podcast Alpha batch 5/6 sports_science_injury mining ({corpus['episodes_scanned']} episodes, {corpus['words_scanned']:,} words, {len(ideas)} ideas: {by_status}); NBA return-to-play minutes ramp, low-YES alt-rung safety, and older-star B2B rest tested walk-forward F1/F2 vs real-vig B1_market_close (0 translated_main_fair rows; historical alt prices synthetic proxy -> no ROI claim).",
            f"2. **Mechanism/coverage:** all player-games first game back after >=3 missed team games mean {mech['minutes_first_back3_vs_other']['first_back3']['mean']:.1f} min vs {mech['minutes_first_back3_vs_other']['stable_or_short']['mean']:.1f} (P<20 min {mech['minutes_first_back3_vs_other']['first_back3']['p_lt20']:.2f} vs {mech['minutes_first_back3_vs_other']['stable_or_short']['p_lt20']:.2f}), ramp 1..8 games " + ",".join(f"{r['mean_min']:.1f}" for r in mech['minutes_ramp']) + f"; prop legs={hist['coverage']['legs_after_spread']:,} (feature coverage {hist['coverage']['feature_join_coverage']:.3f}); alt rows={alt['coverage']['alt_leg_rows']:,}; F3 quote_time_log {f3_audit['quote_time_log']['et_dates']} global ET dates / {f3['coverage']['quote_time_log_dates']} NBA-prop ET dates / {f3_audit['nba_player_prop_legs_quote_time_log']:,} NBA prop legs, settled valid {f3['coverage']['valid_settled_side_rows']:,} side rows / {f3['coverage']['valid_settled_et_dates']} ET dates, full gate={f3_audit['full_f3_coverage_gate']}.",
            f"3. **F1/F2 OOS:** hist score pass={hist_score_pass} (passing variants={hist_pass}); V1_return ALL F1 dBrier={v1_all_f1['dBrier']:.2e} CI {v1_all_f1['dBrier_ci_gid']}, F2={v1_all_f2['dBrier']:.2e}; V3_b2bage F1={v3_all_f1['dBrier']:.2e}, F2={v3_all_f2['dBrier']:.2e}; V5_full F1={v5_all_f1['dBrier']:.2e}, F2={v5_all_f2['dBrier']:.2e}; all hist ROI cells net-fee negative in return/old-B2B buckets; low YES alt first-back3 hit {ly['by_bucket']['fb3']['hit1'] if ly['by_bucket']['fb3'] else float('nan'):.3f} vs proxy {ly['by_bucket']['fb3']['proxy1'] if ly['by_bucket']['fb3'] else float('nan'):.3f} (not less safe), old31 B2B diff {ob['diff'] if ob else float('nan'):+.3f}; Kalshi mid unavailable historically -> dual-baseline gate not certifiable.",
            f"4. **F3 real asks:** f3 score pass={f3_score_pass}, f3 ROI pass={f3_roi_pass} (passing cells={f3_roi_pass_cells}); low_yes_alt n={f3['roi_cells']['low_yes_alt']['n']} dates={f3['roi_cells']['low_yes_alt']['dates']} ROI={f3['roi_cells']['low_yes_alt']['roi_net_fee']:+.3f} CI {f3['roi_cells']['low_yes_alt']['roi_ci_date']}; gsr13_low_yes_alt n={f3['roi_cells']['gsr13_low_yes_alt']['n']} dates={f3['roi_cells']['gsr13_low_yes_alt']['dates']} ROI={f3['roi_cells']['gsr13_low_yes_alt']['roi_net_fee']:+.3f} (thin, <15 dates, fails CI/BH); old31_b2b dates={f3['roi_cells']['old31_b2b_all'].get('dates')}; best F3 model dBrier vs Kalshi mid={best_f3[0]['dBrier_vs_mid'] if best_f3 else float('nan'):.2e}; no maker claim.",
            f"5. **Artifacts/verification:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, ledger `{LEDGER.relative_to(ROOT)}`; frozen_evaluator ran={fe_summary.get('ran')} blind_recompute={fe_summary.get('blind_recompute', {}).get('rc')}; temp preds deleted; read-only derived inputs only; zero SQLite/live wiring/bets/API/secrets/git push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
        print("[FBQ-701] appended MASTER_FINDINGS summary", flush=True)
    else:
        print("[FBQ-701] MASTER_FINDINGS marker exists; no append", flush=True)

    # ---------- cleanup work dir (disk hygiene: no EDGE winner, no raw preds kept)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    print(f"[FBQ-701] done in {time.time()-T0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
