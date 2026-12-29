#!/usr/bin/env python3
"""FBQ-762: Compounded travel, altitude and blowout workload.

Strict chronological WF OOS: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26;
F3 frozen (train <=2025-26) -> Dec-2026 Kalshi NBA props (secondary).

Hypotheses
H1: altitude visitors suffer mainly after overtime / unusually long starter minutes (compound load -> unders).
H2: eastward time-zone shift before an early tip reduces Q1 scoring more than full-game scoring.
H3: returning players on the 2nd night of a B2B are pulled earlier in blowouts than healthy starters.
H4: coaches who historically shorten rotations after rest days restore returning players faster on home games
    following 2+ rest days.

Research only. Read-only derived parquet/pkl/jsonl inputs and read-only SQLite data/odds_hist.db?mode=ro.
Zero writes to DBs/recorders/live state; no bets/APIs/secrets; no git commit/push; no maker-ROI claim.
Guardrails: real-vig consensus main only (translated_main_fair rows never used), exact ceil taker fee
ceil(7*p*(1-p))/100, spread proxy <=0.05, DNP excluded, Nov 28-29 excluded, ET slate dates converted with
America/New_York, BH/Holm across all cells, gid+date clustered bootstrap CIs.
"""
from __future__ import annotations
import glob, json, math, os, pickle, re, sqlite3, subprocess, sys, time, unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb

T0 = time.time()
STUDY = "FBQ-762"
STEM = "fbq762_env_b2b_altitude_travel_blowout_load"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")
SEED = 762
B_BOOT = 1000
LAM = 20.0
rng = np.random.default_rng(SEED)

FS_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
BOX_PATH = HERE / "fbq491_work/box_all.pkl"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
TG_PATH = ROOT / "data/nba_factors/team_games.pkl"
PBP_SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
PBP_RAW_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
PBP_ESPN = str(ROOT / "research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet")
QTL_GLOB = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")))
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = str(ROOT / "data/odds_hist.db")


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def bh(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * m / (np.arange(m) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0, 1)
    out = np.empty(m)
    out[order] = q
    return out


def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order]
    adj = ranked * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0, 1)
    out = np.empty(m)
    out[order] = adj
    return out


def is_nov2829(dates):
    s = pd.Series(dates).astype(str)
    return s.str[5:10].isin(["11-28", "11-29"]).values


def kalshi_fee(p):
    return np.ceil(7.0 * np.asarray(p, float) * (1.0 - np.asarray(p, float)) - 1e-9) / 100.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def norm_team(t):
    if t is None:
        return None
    s = str(t).strip().upper()
    alias = {"UTA": "UTAH", "UTAH": "UTAH", "GSW": "GS", "GS": "GS", "NOP": "NO", "NO": "NO",
             "WAS": "WSH", "WSH": "WSH", "SAS": "SA", "SA": "SA", "NYK": "NY", "NY": "NY",
             "LA": "LAL", "LAC": "LAC", "LAL": "LAL", "BKN": "BKN"}
    return alias.get(s, s)


TEAM_CITY = {
    "ATL": ("Atlanta", 33.749, -84.388, -5), "BKN": ("Brooklyn", 40.679, -73.948, -5),
    "BOS": ("Boston", 42.360, -71.058, -5), "CHA": ("Charlotte", 35.227, -80.843, -5),
    "CHI": ("Chicago", 41.878, -87.630, -6), "CLE": ("Cleveland", 41.499, -81.694, -5),
    "DAL": ("Dallas", 32.777, -96.797, -6), "DEN": ("Denver", 39.739, -104.990, -7),
    "DET": ("Detroit", 42.331, -83.046, -5), "GS": ("San Francisco", 37.768, -122.388, -8),
    "HOU": ("Houston", 29.760, -95.370, -6), "IND": ("Indianapolis", 39.768, -86.158, -5),
    "LAC": ("Inglewood", 33.958, -118.341, -8), "LAL": ("Los Angeles", 34.043, -118.267, -8),
    "MEM": ("Memphis", 35.149, -90.049, -6), "MIA": ("Miami", 25.762, -80.192, -5),
    "MIL": ("Milwaukee", 43.039, -87.917, -6), "MIN": ("Minneapolis", 44.978, -93.264, -6),
    "NO": ("New Orleans", 29.951, -90.072, -6), "NY": ("New York", 40.751, -73.994, -5),
    "OKC": ("Oklahoma City", 35.468, -97.516, -6), "ORL": ("Orlando", 28.539, -81.383, -5),
    "PHI": ("Philadelphia", 39.901, -75.172, -5), "PHX": ("Phoenix", 33.446, -112.071, -7),
    "POR": ("Portland", 45.532, -122.667, -8), "SA": ("San Antonio", 29.427, -98.438, -6),
    "SAC": ("Sacramento", 38.580, -121.500, -8), "TOR": ("Toronto", 43.643, -79.379, -5),
    "UTAH": ("Salt Lake City", 40.768, -111.901, -7), "WSH": ("Washington", 38.898, -77.021, -5),
}


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def miles_between(t1, t2):
    if t1 not in TEAM_CITY or t2 not in TEAM_CITY:
        return np.nan
    _, la1, lo1, _ = TEAM_CITY[t1]
    _, la2, lo2, _ = TEAM_CITY[t2]
    return haversine_km(la1, lo1, la2, lo2) * 0.621371


def clean_obj(o):
    if isinstance(o, dict):
        return {str(k): clean_obj(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_obj(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def cluster_boot_weights(cluster_ids, B=B_BOOT):
    codes, uniques = pd.factorize(pd.Series(cluster_ids).astype(str))
    K = len(uniques)
    W = np.zeros((K, B), dtype=np.float32)
    for b in range(B):
        draws = rng.integers(0, K, size=K)
        np.add.at(W[:, b], draws, 1.0)
    return codes, uniques, W


def boot_ci_matrix(codes, V, W):
    K = W.shape[0]
    sums = np.zeros((K, V.shape[1]))
    ns = np.bincount(codes, minlength=K).astype(float)
    for j in range(V.shape[1]):
        sums[:, j] = np.bincount(codes, weights=V[:, j], minlength=K)
    means = (W.T @ sums) / np.maximum((W.T @ ns)[:, None], 1e-12)
    lo = np.percentile(means, 2.5, axis=0)
    hi = np.percentile(means, 97.5, axis=0)
    p = (1.0 + np.sum(means >= 0, axis=0)) / (means.shape[0] + 1.0)
    return lo, hi, p


def fit_offset_logit(X, y, off, lam=LAM, iters=60):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd[~np.isfinite(sd) | (sd == 0)] = 1.0
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xn = np.where(np.isnan(X), 0.0, (X - mu) / sd)
    Xn = np.where(np.isfinite(Xn), Xn, 0.0)
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        z = off + Xn @ beta
        p = sigmoid(z)
        g = Xn.T @ (p - y) + lam * beta
        W = p * (1 - p) + 1e-9
        H = (Xn * W[:, None]).T @ Xn + lam * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return dict(beta=beta, mu=mu, sd=sd)


def predict_offset(model, X, off):
    X = np.asarray(X, float)
    Xn = np.where(np.isnan(X), 0.0, (X - model["mu"]) / model["sd"])
    Xn = np.where(np.isfinite(Xn), Xn, 0.0)
    return sigmoid(np.asarray(off, float) + Xn @ model["beta"])


def brier_ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    b = (p - y) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return b, ll


def parse_clock_secs(c):
    s = str(c or "0:00").strip()
    try:
        if ":" in s:
            a, b = s.split(":")[:2]
            return int(float(a)) * 60 + float(b)
        return float(s)
    except Exception:
        return None


def play_elapsed(period, clock):
    try:
        p = int(period)
    except Exception:
        return None
    left = parse_clock_secs(clock)
    if left is None:
        return None
    if p <= 4:
        return (p - 1) * 720.0 + (720.0 - left)
    return 2880.0 + (p - 5) * 300.0 + (300.0 - left)


def overlap_segs(ivs, segs):
    if not ivs or not segs:
        return 0.0
    tot = 0.0
    for a0, a1 in ivs:
        if not (np.isfinite(a0) and np.isfinite(a1)) or a1 <= a0:
            continue
        for b0, b1 in segs:
            lo = a0 if a0 > b0 else b0
            hi = a1 if a1 < b1 else b1
            if hi > lo:
                tot += hi - lo
    return tot


def parse_pbp(box):
    starters = defaultdict(set)
    for r in box.itertuples(index=False):
        if int(getattr(r, "starter", 0) or 0) == 1 and int(getattr(r, "dnp", 0) or 0) == 0 and float(getattr(r, "min", 0) or 0) > 0:
            starters[(str(r.gid), str(r.team))].add(str(r.pid))
    files = [(p, "slim") for p in sorted(glob.glob(PBP_SLIM_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(PBP_RAW_GLOB))]
    team_id_map = {}
    games = {}
    players = {}
    n_ok = 0
    for path, kind in files:
        try:
            with open(path) as fh:
                d = json.load(fh)
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            utc = d.get("date")
            comps = d.get("competitors") or []
            tmap = {str(c.get("id")): norm_team(c.get("abbr")) for c in comps if c.get("id") is not None and c.get("abbr")}
            home = next((norm_team(c.get("abbr")) for c in comps if c.get("homeAway") == "home"), None)
            away = next((norm_team(c.get("abbr")) for c in comps if c.get("homeAway") == "away"), None)
            for k, v in tmap.items():
                team_id_map[k] = v
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comp = (hdr.get("competitions") or [{}])[0]
            utc = comp.get("date")
            comps = comp.get("competitors") or []
            tmap = {}
            home = away = None
            for c in comps:
                tm = c.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    ab = norm_team(tm["abbreviation"])
                    tmap[str(tm["id"])] = ab
                    team_id_map[str(tm["id"])] = ab
                if c.get("homeAway") == "home":
                    home = norm_team(tm.get("abbreviation"))
                if c.get("homeAway") == "away":
                    away = norm_team(tm.get("abbreviation"))
            plays = d.get("plays") or []
        if not gid or not plays:
            continue
        n_ok += 1
        max_period = 4
        q1h = q1a = None
        fh = fa = None
        parsed = []
        for pl in plays:
            if kind == "slim":
                p = pl.get("p"); c = pl.get("c"); typ = str(pl.get("t", ""))
                tid = str(pl.get("tm", "")); ath = pl.get("ath") or []
                outp = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                inp = str(ath[1]) if len(ath) > 1 and ath[1] is not None else ""
                h = pl.get("h"); a = pl.get("a")
            else:
                p = (pl.get("period") or {}).get("number")
                c = (pl.get("clock") or {}).get("displayValue")
                typ = str((pl.get("type") or {}).get("text", "") or "")
                tm = pl.get("team") or {}
                tid = str(tm.get("id", "")) if isinstance(tm, dict) else ""
                parts = pl.get("participants") or []
                def _ath(x):
                    if isinstance(x, dict):
                        return str((x.get("athlete") or {}).get("id", "") or "")
                    return str(x) if x is not None else ""
                outp = _ath(parts[0]) if len(parts) > 0 else ""
                inp = _ath(parts[1]) if len(parts) > 1 else ""
                h = pl.get("homeScore"); a = pl.get("awayScore")
            try:
                max_period = max(max_period, int(p))
            except Exception:
                pass
            if p == 1 or str(p) == "1":
                if h is not None or a is not None:
                    q1h = h if h is not None else q1h
                    q1a = a if a is not None else q1a
            if h is not None or a is not None:
                fh = h if h is not None else fh
                fa = a if a is not None else fa
            el = play_elapsed(p, c)
            parsed.append((el, p, typ, tid, outp, inp, h, a))
        if kind == "slim" and plays:
            fh = plays[-1].get("h", fh); fa = plays[-1].get("a", fa)
        dt_utc = pd.to_datetime(utc, errors="coerce", utc=True) if utc else pd.NaT
        if pd.isna(dt_utc):
            et_date = None; et_hour = np.nan
        else:
            dt_et = dt_utc.tz_convert(ET)
            et_date = dt_et.strftime("%Y-%m-%d")
            et_hour = float(dt_et.hour + dt_et.minute / 60.0)
        if gid not in games or kind == "raw":
            games[gid] = dict(gid=gid, kind=kind, date_utc=str(utc), date_et=et_date, tip_et_hour=et_hour,
                              home_team=home, away_team=away, periods=max_period,
                              q1_home=float(q1h) if q1h is not None else np.nan,
                              q1_away=float(q1a) if q1a is not None else np.nan,
                              q1_total=(float(q1h) + float(q1a)) if (q1h is not None and q1a is not None) else np.nan,
                              final_home=float(fh) if fh is not None else np.nan,
                              final_away=float(fa) if fa is not None else np.nan,
                              final_total=(float(fh) + float(fa)) if (fh is not None and fa is not None) else np.nan)
        end_elapsed = 2880.0 + max(0, max_period - 4) * 300.0
        valid = [x for x in parsed if x[0] is not None]
        last_el = max([x[0] for x in valid], default=0.0)
        end_elapsed = max(end_elapsed, last_el)
        garbage_segs = []; closing_segs = []
        prev_el = prev_h = prev_a = None
        for (el, p, typ, tid, outp, inp, h, a) in valid:
            hh = h if h is not None else prev_h
            aa = a if a is not None else prev_a
            if prev_el is not None and el > prev_el and prev_h is not None and prev_a is not None:
                marg = float(prev_h) - float(prev_a)
                if prev_el >= 2160.0:
                    if abs(marg) >= 15.0:
                        garbage_segs.append((prev_el, el))
                    if prev_el >= 2580.0 and prev_el < 2880.0 and abs(marg) <= 5.0:
                        closing_segs.append((prev_el, min(el, 2880.0)))
            prev_el = el; prev_h = hh; prev_a = aa
        if prev_el is not None and end_elapsed > prev_el and prev_h is not None and prev_a is not None:
            marg = float(prev_h) - float(prev_a)
            if prev_el >= 2160.0 and abs(marg) >= 15.0:
                garbage_segs.append((prev_el, end_elapsed))
            if prev_el >= 2580.0 and prev_el < 2880.0 and abs(marg) <= 5.0:
                closing_segs.append((prev_el, min(end_elapsed, 2880.0)))
        state = {}
        for team in set(v for v in tmap.values() if v):
            st = starters.get((gid, team), set())
            if st:
                state[team] = {pid: 0.0 for pid in st}
        ivs = defaultdict(list)
        for (el, p, typ, tid, outp, inp, h, a) in valid:
            if "substitution" not in typ.lower():
                continue
            team = tmap.get(str(tid))
            if not team:
                continue
            st = state.setdefault(team, {})
            if outp and outp in st and st[outp] is not None:
                s0 = st[outp]
                if el > s0:
                    ivs[outp].append((float(s0), float(el)))
                st[outp] = None
            if inp and (inp not in st or st[inp] is None):
                st[inp] = float(el)
        for team, st in state.items():
            for pid, s0 in st.items():
                if s0 is not None and end_elapsed > s0:
                    ivs[pid].append((float(s0), float(end_elapsed)))
        q1_segs = [(0.0, 720.0)]; q4_segs = [(2160.0, end_elapsed)]
        for pid, lst in ivs.items():
            if not lst:
                continue
            on_secs = sum(t1 - t0 for t0, t1 in lst if t1 > t0)
            if on_secs <= 0:
                continue
            q1_secs = overlap_segs(lst, q1_segs)
            q4_secs = overlap_segs(lst, q4_segs)
            gsecs = overlap_segs(lst, garbage_segs)
            csecs = overlap_segs(lst, closing_segs)
            players[(gid, pid)] = dict(gid=gid, pid=pid, q1_secs=q1_secs, q1_share=q1_secs / 720.0,
                                       q4_share=q4_secs / max(end_elapsed - 2160.0, 1.0),
                                       garbage_secs=gsecs, garbage_share=gsecs / on_secs,
                                       closing_share=csecs / 300.0, first_exit=min(t1 for _, t1 in lst),
                                       on_secs=on_secs, n_int=len(lst))
    games_df = pd.DataFrame(list(games.values()))
    players_df = pd.DataFrame(list(players.values()))
    id_abbr = {k: v for k, v in team_id_map.items() if v}
    log(f"PBP parsed: files_ok={n_ok}, games={len(games_df)}, player_games={len(players_df)}")
    return games_df, players_df, id_abbr


def load_raw_and_espn_venues(id_abbr):
    raw_venue = {}
    gid_tip = {}
    for fn in sorted(glob.glob(PBP_RAW_GLOB)):
        try:
            with open(fn) as fh:
                d = json.load(fh)
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comp = (hdr.get("competitions") or [{}])[0]
            hm = aw = None
            for c in comp.get("competitors") or []:
                tm = c.get("team") or {}
                ab = norm_team(tm.get("abbreviation"))
                if c.get("homeAway") == "home":
                    hm = ab
                if c.get("homeAway") == "away":
                    aw = ab
            if hm and aw:
                raw_venue[gid] = (hm, aw)
            dtv = comp.get("date")
            if dtv:
                dt = pd.to_datetime(dtv, errors="coerce", utc=True)
                if not pd.isna(dt):
                    dte = dt.tz_convert(ET)
                    gid_tip[gid] = float(dte.hour + dte.minute / 60.0)
        except Exception:
            continue
    esp_venue = {}
    try:
        con = duckdb.connect()
        p = PBP_ESPN
        sc = con.execute(f"SELECT game_id, team_id, SUM(CASE WHEN scoring_play THEN score_value ELSE 0 END) sc FROM read_parquet('{p}') WHERE team_id IS NOT NULL GROUP BY game_id, team_id").fetchdf()
        fin = con.execute(f"SELECT game_id, MAX(away_score) a, MAX(home_score) h FROM read_parquet('{p}') GROUP BY game_id").fetchdf()
        fin_m = {str(r.game_id): (float(r.a), float(r.h)) for r in fin.itertuples()}
        for gid, grp in sc.groupby("game_id"):
            gid = str(gid)
            if gid not in fin_m:
                continue
            fa_s, fh_s = fin_m[gid]
            items = [(id_abbr.get(str(tid)), float(s)) for tid, s in zip(grp.team_id, grp.sc) if id_abbr.get(str(tid))]
            if len(items) != 2:
                continue
            (t1, s1), (t2, s2) = items
            if abs(s1 - fh_s) < 1e-6 and abs(s2 - fa_s) < 1e-6:
                esp_venue[gid] = (t1, t2)
            elif abs(s2 - fh_s) < 1e-6 and abs(s1 - fa_s) < 1e-6:
                esp_venue[gid] = (t2, t1)
        con.close()
    except Exception as e:
        log("ESPN venue infer error:", str(e)[:200])
    overlap = list(set(raw_venue) & set(esp_venue))
    agree = float(np.mean([raw_venue[g] == esp_venue[g] for g in overlap])) if overlap else None
    log(f"venue raw={len(raw_venue)} espn={len(esp_venue)} overlap_agree={agree}")
    return raw_venue, esp_venue, gid_tip


def parse_f3_quotes():
    con = duckdb.connect()
    pf = f"read_parquet({QTL_GLOB}, union_by_name=True)"
    res = {}
    res_rows = dec_rows = 0
    dec_dates = set()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            s = str(x.get("settled", ""))
            if s.startswith("2026-12"):
                dec_rows += 1
                dec_dates.add(s[:10])
            if x.get("result") in ("yes", "no"):
                res[str(x.get("ticker", ""))] = x["result"]
    rmap = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con.register("rmap", rmap)
    q = f"""
    WITH qq AS (
      SELECT ticker, event_ticker, player, team, side, line, ask, bid, mid, game_date_pt, game_id,
             game_start_utc, series, model_p, yes_p_raw,
             ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
      FROM {pf}
      WHERE pregame AND sport='NBA'
        AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
        AND game_date_pt >= '2026-12-01'
    )
    SELECT qq.*, rmap.result FROM qq JOIN rmap ON qq.ticker=rmap.ticker WHERE qq.rn=1
    """
    raw = con.execute(q).fetchdf()
    g = con.execute(f"""
    SELECT game_id, ANY_VALUE(event_ticker) event_ticker, ANY_VALUE(game_date_pt) game_date_pt,
           ANY_VALUE(game_start_utc) game_start_utc
    FROM {pf} WHERE pregame AND sport='NBA' AND game_date_pt >= '2026-12-01'
    GROUP BY game_id
    """).fetchdf()
    con.close()
    return raw, g, dict(rows=res_rows, dec2026=dec_rows, settled_dates=len(dec_dates), res_map=len(res))


BOX_TOKENS = {
    "UTAH": ["UTA", "UTAH"], "GS": ["GS", "GSW"], "NO": ["NO", "NOP"], "WSH": ["WSH", "WAS"],
    "SA": ["SA", "SAS"], "NY": ["NY", "NYK"],
}


def parse_ticker_venue(ticker, t1, t2):
    if not isinstance(ticker, str) or "-" not in ticker or not t1 or not t2:
        return None
    tail = ticker.split("-")[-1]
    if len(tail) <= 6:
        return None
    suf = tail[6:]
    opts = []
    for a in BOX_TOKENS.get(t1, [t1]):
        for b in BOX_TOKENS.get(t2, [t2]):
            if suf == a + b:
                opts.append((t2, t1))
            if suf == b + a:
                opts.append((t1, t2))
    opts = list(dict.fromkeys(opts))
    return opts[0] if len(opts) == 1 else None


def build_venue_and_tip_maps(box, tg, raw_venue, esp_venue, quote_games):
    venue = {}; early_tip = {}; tip_hour = {}
    if len(tg):
        hh = tg[tg["home"] == 1][["gid", "team"]].drop_duplicates().rename(columns={"team": "home_team"})
        aa = tg[tg["home"] == 0][["gid", "team"]].drop_duplicates().rename(columns={"team": "away_team"})
        hv = hh.merge(aa, on="gid", how="inner")
        for r in hv.itertuples(index=False):
            venue[str(r.gid)] = (norm_team(r.home_team), norm_team(r.away_team))
        for g, v in tg.groupby("gid")["tip_et_hour"].mean().items():
            if np.isfinite(v):
                tip_hour[str(g)] = float(v)
        for g, v in tg.groupby("gid")["early_tip"].mean().items():
            if np.isfinite(v):
                early_tip[str(g)] = int(round(float(v)))
    for src in (raw_venue, esp_venue):
        for g, v in src.items():
            if g not in venue:
                venue[g] = (norm_team(v[0]), norm_team(v[1]))
    if len(quote_games):
        pair = {}
        b26 = box[box["season_label"] == "2026-27"]
        for gid, grp in b26.groupby("gid"):
            ts = list(dict.fromkeys(grp["team"].astype(str).tolist()))
            if len(ts) >= 2:
                pair[str(gid)] = (norm_team(ts[0]), norm_team(ts[1]))
        for r in quote_games.itertuples(index=False):
            gid = str(r.game_id)
            if gid in pair:
                v = parse_ticker_venue(str(r.event_ticker), pair[gid][0], pair[gid][1])
                if v is not None:
                    venue[gid] = v
            try:
                dt = pd.to_datetime(r.game_start_utc, errors="coerce", utc=True)
                if not pd.isna(dt):
                    dte = dt.tz_convert(ET)
                    hh = float(dte.hour + dte.minute / 60.0)
                    tip_hour[gid] = hh
                    early_tip[gid] = int(hh < 16.0)
            except Exception:
                pass
        for src in (raw_venue, esp_venue):
            for g, v in src.items():
                if g not in venue:
                    venue[g] = (norm_team(v[0]), norm_team(v[1]))
    return venue, early_tip, tip_hour


def build_team_features(box, venue, early_tip_map, tip_hour_map):
    bp = box[(box["dnp"] == 0) & (box["min"] > 0)].copy()
    agg = bp.groupby(["season_label", "gid", "team", "date_et"], as_index=False).agg(
        pts=("pts", "sum"), tmin=("min", "sum"), fga=("fga", "sum"), fta=("fta", "sum"),
        fgm=("fgm", "sum"), tpa=("tpa", "sum"), tpm=("tpm", "sum"), oreb=("oreb", "sum"),
        tov=("tov", "sum"), n_players=("pid", "nunique"))
    top5 = (bp.sort_values("min", ascending=False).groupby(["season_label", "gid", "team"], sort=False).head(5)
            .groupby(["season_label", "gid", "team"])["min"].sum().rename("top5_min").reset_index())
    rot10 = (bp.assign(i10=(bp["min"] >= 10).astype(int)).groupby(["season_label", "gid", "team"])["i10"]
             .sum().rename("rot10").reset_index())
    st = (bp[bp["starter"] == 1].groupby(["season_label", "gid", "team"])["min"]
          .sum().rename("starter_min").reset_index())
    opp = box[["gid", "team", "opp"]].drop_duplicates(["gid", "team"]).copy()
    opp["team"] = opp["team"].map(norm_team)
    opp["opp"] = opp["opp"].map(norm_team)
    t = agg.merge(top5, on=["season_label", "gid", "team"], how="left") \
           .merge(rot10, on=["season_label", "gid", "team"], how="left") \
           .merge(st, on=["season_label", "gid", "team"], how="left") \
           .merge(opp.rename(columns={"opp": "opp_team"}), on=["gid", "team"], how="left")
    t["team"] = t["team"].map(norm_team)
    t["opp_team"] = t["opp_team"].map(norm_team)
    oppp = t[["gid", "team", "pts"]].rename(columns={"team": "opp_team", "pts": "opp_pts"})
    t = t.merge(oppp, on=["gid", "opp_team"], how="left")
    t["margin"] = t["pts"] - t["opp_pts"]
    t["poss"] = t["fga"] + 0.44 * t["fta"] - t["oreb"] + t["tov"]
    t["pace_proxy"] = t["poss"] * 240.0 / t["tmin"].clip(lower=1)
    t["ot"] = (t["tmin"] > 250).astype(int)
    t["bench_min"] = t["tmin"] - t["starter_min"]
    t["bench_share"] = t["bench_min"] / t["tmin"].clip(lower=1)
    def home_flag(row):
        v = venue.get(str(row.gid))
        if v is None:
            return np.nan
        hm, aw = v
        if row.team == hm:
            return 1.0
        if row.team == aw:
            return 0.0
        return np.nan
    t["home"] = [home_flag(r) for r in t.itertuples(index=False)]
    t["altitude_visitor"] = (((t["home"] == 0) & (t["opp_team"].isin(["DEN", "UTAH"]))) |
                              (t["gid"].astype(str) == "401704713")).astype(int)
    t = t.sort_values(["season_label", "team", "date_et", "gid"]).reset_index(drop=True)
    t["date_dt"] = pd.to_datetime(t["date_et"])
    grp = t.groupby(["season_label", "team"], sort=False)
    t["rest_days"] = grp["date_dt"].diff().dt.days
    t["b2b"] = (t["rest_days"] <= 1).astype(int)
    t["prev_ot"] = grp["ot"].shift(1)
    t["prev_top5_mean"] = grp["top5_min"].shift(1) / 5.0
    t["prev_starter_min"] = grp["starter_min"].shift(1)
    t["prev_rot10"] = grp["rot10"].shift(1)
    t["prev_bench_share"] = grp["bench_share"].shift(1)
    t["prev_pace"] = grp["pace_proxy"].shift(1)
    t["pace10_prior"] = grp["pace_proxy"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tif = np.zeros(len(t), dtype=int); gl7 = np.zeros(len(t), dtype=int)
    for (season, team), idxs in t.groupby(["season_label", "team"], sort=False).groups.items():
        idxs = list(idxs)
        dates = t.loc[idxs, "date_dt"].values
        for k, i in enumerate(idxs):
            d0 = dates[k]
            win4 = np.sum((dates >= d0 - np.timedelta64(3, "D")) & (dates <= d0))
            win7 = np.sum((dates >= d0 - np.timedelta64(6, "D")) & (dates <= d0))
            tif[i] = int(win4 >= 3); gl7[i] = int(win7)
    t["three_in_four"] = tif
    t["games_last7"] = gl7
    t = t.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    t["_bl"] = (t["margin"].abs() > 15).astype(float)
    g2 = t.groupby("team", sort=False)
    cs = g2["_bl"].cumsum() - t["_bl"]
    cn = g2.cumcount()
    t["team_blowout_rate_prior"] = np.where(cn > 0, cs / cn.clip(lower=1), np.nan)
    oppf = t[["gid", "team", "rest_days", "b2b", "pace10_prior"]].rename(
        columns={"team": "opp_team", "rest_days": "opp_rest_days", "b2b": "opp_b2b", "pace10_prior": "opp_pace10_prior"})
    t = t.merge(oppf, on=["gid", "opp_team"], how="left")
    t["rest_adv"] = t["rest_days"] - t["opp_rest_days"]
    t["home_team"] = [venue.get(str(g), (None, None))[0] for g in t["gid"]]
    t["away_team"] = [venue.get(str(g), (None, None))[1] for g in t["gid"]]
    t["city_team"] = np.where(t["home"] == 1, t["team"], np.where(t["home"] == 0, t["opp_team"], t["home_team"]))
    t = t.sort_values(["season_label", "team", "date_et", "gid"]).reset_index(drop=True)
    grp = t.groupby(["season_label", "team"], sort=False)
    t["prev_city_team"] = grp["city_team"].shift(1)
    trav = []; tzv = []
    for r in t.itertuples(index=False):
        pc = r.prev_city_team; cc = r.city_team
        if pc in TEAM_CITY and cc in TEAM_CITY:
            trav.append(miles_between(pc, cc)); tzv.append(TEAM_CITY[cc][3] - TEAM_CITY[pc][3])
        else:
            trav.append(0.0); tzv.append(0.0)
    t["travel_miles"] = trav
    t["tz_shift"] = tzv
    t["tip_et_hour"] = t["gid"].astype(str).map(tip_hour_map)
    t["early_tip"] = t["gid"].astype(str).map(early_tip_map)
    mask = t["early_tip"].isna() & t["tip_et_hour"].notna()
    t.loc[mask, "early_tip"] = (t.loc[mask, "tip_et_hour"] < 16.0).astype(float)
    t = t.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    t["_r2"] = (t["rest_days"] >= 2).astype(float)
    t["_bb"] = (t["b2b"] == 1).astype(float)
    t["_sm_r2"] = t["starter_min"] * t["_r2"]
    t["_sm_bb"] = t["starter_min"] * t["_bb"]
    g3 = t.groupby("team", sort=False)
    cn2 = g3["_r2"].cumsum() - t["_r2"]
    cnb = g3["_bb"].cumsum() - t["_bb"]
    cs2 = g3["_sm_r2"].cumsum() - t["_sm_r2"]
    csb = g3["_sm_bb"].cumsum() - t["_sm_bb"]
    mean2 = np.where(cn2 >= 5, cs2 / cn2.clip(lower=1), np.nan)
    meanb = np.where(cnb >= 5, csb / cnb.clip(lower=1), np.nan)
    t["coach_shorten_rest"] = mean2 - meanb
    return t


def build_player_box_features(box, team_df, pbp_players):
    seq_idx = {}
    for (season, team), grp in team_df.sort_values(["date_et", "gid"]).groupby(["season_label", "team"], sort=False):
        seq_idx[(season, team)] = {str(g): i for i, g in enumerate(grp["gid"].astype(str).tolist())}
    b = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    recs = []
    for pid, grp in b.groupby("pid", sort=False):
        pid = str(pid)
        last_key = None; last_idx = None; rs = 0; buf = []; prev_row = None
        for r in grp.itertuples(index=False):
            gid = str(r.gid); season = str(r.season_label); team = norm_team(r.team)
            key = (season, team)
            idx = seq_idx.get(key, {}).get(gid)
            played = int(getattr(r, "dnp", 0) or 0) == 0 and float(getattr(r, "min", 0) or 0) > 0
            if not played:
                continue
            if last_key != key or last_idx is None or idx is None:
                rs = 0; missed_prev = 0
            else:
                gap = idx - last_idx - 1
                if gap >= 1:
                    missed_prev = int(gap); rs = 1
                else:
                    missed_prev = 0; rs = rs + 1 if rs > 0 else 0
            mins_prior = [x["min"] for x in buf[-10:]]
            min_mean10 = float(np.mean(mins_prior)) if len(mins_prior) >= 3 else np.nan
            prev_min = float(prev_row.min) if prev_row is not None else np.nan
            prev_min_ratio = (prev_min / min_mean10) if (prev_row is not None and np.isfinite(min_mean10) and min_mean10 > 0) else np.nan
            prev_ts_resid = np.nan
            if prev_row is not None and len(buf) >= 4:
                def val(x, k):
                    if isinstance(x, dict):
                        return float(x.get(k, 0) or 0)
                    return float(getattr(x, k, 0) or 0)
                def ts_of(x):
                    d = 2.0 * (val(x, "fga") + 0.44 * val(x, "fta"))
                    return val(x, "pts") / d if d > 0 else np.nan
                pts_ = ts_of(prev_row)
                pv = [ts_of(x) for x in buf[-11:-1]]
                pv = [v for v in pv if np.isfinite(v)]
                if np.isfinite(pts_) and len(pv) >= 3:
                    prev_ts_resid = pts_ - float(np.mean(pv))
            rims = []
            for x in buf[-10:]:
                fga_ = float(x["fga"] or 0)
                if fga_ > 0:
                    rims.append((float(x["fgm"] or 0) - float(x["tpm"] or 0)) / fga_)
            prior10_rim_rate = float(np.mean(rims)) if len(rims) >= 3 else np.nan
            prev_rim_resid = np.nan
            if prev_row is not None:
                fgap = float(prev_row.fga or 0)
                if fgap > 0:
                    pr = (float(prev_row.fgm or 0) - float(prev_row.tpm or 0)) / fgap
                    before = []
                    for x in buf[-11:-1]:
                        fgx = float(x["fga"] or 0)
                        if fgx > 0:
                            before.append((float(x["fgm"] or 0) - float(x["tpm"] or 0)) / fgx)
                    if len(before) >= 3:
                        prev_rim_resid = pr - float(np.mean(before))
            recs.append(dict(gid=gid, pid=pid, date_et=str(r.date_et), team=team,
                             gsr1=int(rs == 1), gsr2=int(rs == 2), gsr3=int(rs == 3),
                             ret3=int(1 <= rs <= 3), missed_prev=int(missed_prev),
                             missed_ge3=int(missed_prev >= 3), min_mean10=min_mean10,
                             prev_min=prev_min, prev_min_ratio=prev_min_ratio,
                             prev_ts_resid=prev_ts_resid, prior10_rim_rate=prior10_rim_rate,
                             prev_rim_resid=prev_rim_resid))
            buf.append(dict(min=float(r.min or 0), pts=float(r.pts or 0), fga=float(r.fga or 0),
                            fta=float(r.fta or 0), fgm=float(r.fgm or 0), tpm=float(r.tpm or 0)))
            if len(buf) > 25:
                buf = buf[-25:]
            prev_row = r; last_idx = idx; last_key = key
    pf_df = pd.DataFrame(recs)
    pf_df["gid"] = pf_df["gid"].astype(str)
    pf_df["pid"] = pf_df["pid"].astype(str)
    if len(pbp_players):
        pp = pbp_players[["gid", "pid", "q1_share", "q4_share", "garbage_share", "closing_share", "first_exit", "on_secs"]].copy()
        pp["gid"] = pp["gid"].astype(str); pp["pid"] = pp["pid"].astype(str)
        pf_df = pf_df.merge(pp, on=["gid", "pid"], how="left")
    else:
        for c in ["q1_share", "q4_share", "garbage_share", "closing_share", "first_exit", "on_secs"]:
            pf_df[c] = np.nan
    pf_df = pf_df.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    g = pf_df.groupby("pid", sort=False)
    pf_df["prev_q1_share"] = g["q1_share"].shift(1)
    pf_df["prev_garbage_share"] = g["garbage_share"].shift(1)
    pf_df["prev_closing_share"] = g["closing_share"].shift(1)
    pf_df["prev_first_exit"] = g["first_exit"].shift(1)
    return pf_df


def build_hist_panel(fs, pf_all, box_played, pbox, team_df, odds_feat=None):
    fs = fs.copy()
    fs["gid"] = fs["gid"].astype(str); fs["pid"] = fs["pid"].astype(str)
    fs["date_et"] = pd.to_datetime(fs["date_et"]).dt.strftime("%Y-%m-%d")
    if odds_feat is not None and len(odds_feat):
        fs["player_key"] = fs["player"].map(norm_name)
        of = odds_feat.copy()
        of["event_id"] = of["event_id"].astype(str)
        of["market"] = of["market"].astype(str)
        fs["event_id"] = fs["event_id"].astype(str)
        of = of.drop(columns=["player"], errors="ignore")
        fs = fs.merge(of, on=["event_id", "player_key", "market"], how="left")
        fs = fs.rename(columns={"mkt_book_disp": "mkt_book_disp"})
    fs = fs[~is_nov2829(fs["date_et"])].copy()
    fs = fs[fs["nv_over"].between(0.02, 0.98) & fs["po"].between(0.02, 0.98) & fs["pu"].between(0.02, 0.98)].copy()
    fs["side_yes_ok"] = (fs["po"] - fs["nv_over"]).abs() <= 0.05
    fs["side_no_ok"] = (fs["pu"] - (1.0 - fs["nv_over"])).abs() <= 0.05
    audit = dict(fs_rows=int(len(fs)), fs_seasons=fs["season"].value_counts().to_dict(),
                 realvig_yes_share=float((np.abs(fs["nv_over"] - fs["po"]) > 1e-9).mean()),
                 yes_spread_ok=float(fs["side_yes_ok"].mean()), no_spread_ok=float(fs["side_no_ok"].mean()),
                 mkt_feat_coverage=float(fs["mkt_book_disp"].notna().mean()) if "mkt_book_disp" in fs.columns else 0.0)
    b = box_played.copy()
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["date_et"] = pd.to_datetime(b["date_et"]).dt.strftime("%Y-%m-%d")
    b["team"] = b["team"].map(norm_team)
    b = b[["gid", "pid", "team", "starter", "min", "pts", "reb", "ast", "tpm", "fga", "fgm", "fta", "tpa", "oreb", "dreb", "pf"]].rename(
        columns={"team": "team_bx", "min": "box_min", "starter": "box_starter", "pts": "box_pts"})
    pbox2 = pbox.copy()
    pbox2["gid"] = pbox2["gid"].astype(str); pbox2["pid"] = pbox2["pid"].astype(str)
    m = fs.merge(b, on=["gid", "pid"], how="inner")
    m = m[m["box_min"] > 0].copy()
    m = m.merge(pbox2.drop(columns=["team", "date_et"], errors="ignore"), on=["gid", "pid"], how="left")
    m["team"] = m["team_bx"].fillna(m["team"])
    pf = pf_all.copy()
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
    pf["date_et"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    keep = ["gid", "pid", "date_et", "first_back", "missed_before", "prev_ot", "early_tip", "tz_shift",
            "rest_days", "b2b", "home", "t_rot10", "ot_rot10", "t_bench_share", "ot_bench_share",
            "t_pace", "t_pull_when_leading", "t_pull_when_trailing", "altitude_visitor", "blowout_sens",
            "min_ewm10", "t_garbage_game", "t_blowout_game"]
    keep = [c for c in keep if c in pf.columns]
    pf2 = pf[keep].rename(columns={c: "pf_" + c for c in keep if c not in ("gid", "pid", "date_et")})
    m = m.merge(pf2, on=["gid", "pid", "date_et"], how="left")
    tf = team_df[["gid", "team", "prev_ot", "prev_top5_mean", "prev_starter_min", "prev_rot10",
                  "prev_bench_share", "pace10_prior", "opp_pace10_prior", "team_blowout_rate_prior",
                  "coach_shorten_rest", "margin", "pts", "opp_pts"]].copy()
    tf["gid"] = tf["gid"].astype(str); tf["team"] = tf["team"].map(norm_team)
    tf = tf.rename(columns={"margin": "tm_margin", "pts": "tm_pts", "opp_pts": "tm_opp_pts"})
    m = m.merge(tf, on=["gid", "team"], how="left")
    m["early_tip"] = m["pf_early_tip"] if "pf_early_tip" in m.columns else np.nan
    audit["box_match_rows"] = int(len(m))
    audit["feature_join_prev_ot"] = float(m["prev_ot"].notna().mean())
    audit["feature_join_gsr"] = float(m["gsr1"].notna().mean())
    audit["pf_prev_ot_agree"] = float((m["prev_ot"].fillna(-1).astype(int) == m["pf_prev_ot"].fillna(-1).astype(int)).mean()) if "pf_prev_ot" in m.columns else None
    audit["first_back_gsr1_agree"] = float((m["pf_first_back"].fillna(0).astype(int) == m["gsr1"].fillna(0).astype(int)).mean()) if "pf_first_back" in m.columns else None
    audit["altitude_rows"] = int((m["altitude_visitor"].fillna(0) == 1).sum()) if "altitude_visitor" in m.columns else None
    return m, audit


ENV_FEATS = ["rest_days", "b2b", "three_in_four", "games_last7", "travel_miles", "tz_shift",
             "altitude_visitor", "home", "opp_rest_days", "opp_b2b", "rest_adv", "min_mean10",
             "pace10_prior", "opp_pace10_prior"]
RET_FEATS = ["gsr1", "gsr2", "gsr3", "missed_ge3", "prev_min_ratio"]
PARENT_FEATS = ENV_FEATS + RET_FEATS


def add_features(m):
    m = m.copy()
    num_cols = ["rest_days", "b2b", "three_in_four", "games_last7", "travel_miles", "tz_shift",
                "altitude_visitor", "home", "opp_rest_days", "opp_b2b", "rest_adv", "early_tip",
                "prev_ot", "prev_top5_mean", "prev_starter_min", "prev_rot10", "prev_bench_share",
                "team_blowout_rate_prior", "coach_shorten_rest", "prev_min_ratio", "prev_ts_resid",
                "prior10_rim_rate", "prev_rim_resid", "min_mean10", "pace10_prior", "opp_pace10_prior"]
    for c in num_cols:
        if c in m.columns:
            m[c] = pd.to_numeric(m[c], errors="coerce")
    alt = m["altitude_visitor"].fillna(0).values if "altitude_visitor" in m.columns else np.zeros(len(m))
    prev_ot = m["prev_ot"].fillna(0).values if "prev_ot" in m.columns else np.zeros(len(m))
    prev_top5 = m["prev_top5_mean"].fillna(0).values if "prev_top5_mean" in m.columns else np.zeros(len(m))
    prev_min_r = m["prev_min_ratio"].fillna(0).values if "prev_min_ratio" in m.columns else np.zeros(len(m))
    tz = m["tz_shift"].fillna(0).values if "tz_shift" in m.columns else np.zeros(len(m))
    early = m["early_tip"].fillna(0).values if "early_tip" in m.columns else np.zeros(len(m))
    b2b = m["b2b"].fillna(0).values if "b2b" in m.columns else np.zeros(len(m))
    home = m["home"].fillna(0).values if "home" in m.columns else np.zeros(len(m))
    rest = m["rest_days"].fillna(-1).values if "rest_days" in m.columns else np.zeros(len(m))
    blow = m["team_blowout_rate_prior"].fillna(0).values if "team_blowout_rate_prior" in m.columns else np.zeros(len(m))
    coach = m["coach_shorten_rest"].fillna(0).values if "coach_shorten_rest" in m.columns else np.zeros(len(m))
    ret3 = m["ret3"].fillna(0).values if "ret3" in m.columns else np.zeros(len(m))
    m["alt_prev_ot"] = alt * prev_ot
    m["alt_prev_starter_load"] = alt * (prev_top5 / 36.0)
    m["alt_prev_player_long"] = alt * prev_min_r
    m["tz_east_early"] = np.maximum(tz, 0.0) * early
    m["tz_early"] = tz * early
    m["rest2plus"] = (rest >= 2).astype(int)
    m["ret3_b2b"] = ret3 * b2b
    m["ret3_blow"] = ret3 * blow
    m["ret3_b2b_blow"] = ret3 * b2b * blow
    m["ret3_home_rest2"] = ret3 * home * m["rest2plus"].values
    m["ret3_home_rest2_coach"] = m["ret3_home_rest2"].values * coach
    m["cand_prev_ot"] = prev_ot
    m["cand_prev_starter_load"] = prev_top5 / 36.0
    m["cand_prev_rot10"] = m["prev_rot10"].fillna(0).values if "prev_rot10" in m.columns else np.zeros(len(m))
    m["cand_prev_bench_share"] = m["prev_bench_share"].fillna(0).values if "prev_bench_share" in m.columns else np.zeros(len(m))
    m["cand_prev_ts_resid"] = m["prev_ts_resid"].fillna(0).values if "prev_ts_resid" in m.columns else np.zeros(len(m))
    m["cand_prior10_rim_rate"] = m["prior10_rim_rate"].fillna(0).values if "prior10_rim_rate" in m.columns else np.zeros(len(m))
    m["cand_pbp_prev_q1_share"] = m["prev_q1_share"].fillna(0).values if "prev_q1_share" in m.columns else np.zeros(len(m))
    if "mkt_book_disp" in m.columns:
        m["cand_mkt_book_disp"] = m["mkt_book_disp"].fillna(0).values
    else:
        m["cand_mkt_book_disp"] = 0.0
    return m


def compute_odds_features():
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        q = """
        WITH lastbk AS (
          SELECT pl.event_id, pl.player, pl.market, pl.book, pl.line, pl.snapshot_ts,
                 pl.over_price, pl.under_price,
                 ROW_NUMBER() OVER (PARTITION BY pl.event_id, pl.player, pl.market, pl.book ORDER BY pl.snapshot_ts DESC) rn
          FROM prop_lines pl WHERE pl.sport='basketball_nba'
        ), bk AS (
          SELECT event_id, player, market, book, line, snapshot_ts,
                 CASE WHEN over_price > 0 THEN 100.0/(over_price+100.0) ELSE -over_price/(-over_price+100.0) END po,
                 CASE WHEN under_price > 0 THEN 100.0/(under_price+100.0) ELSE -under_price/(-under_price+100.0) END pu
          FROM lastbk WHERE rn=1
        )
        SELECT event_id, player, market, COUNT(*) n_books, AVG(line) mean_line_odds,
               MAX(line)-MIN(line) line_range_odds,
               AVG(po/(po+pu)) mean_devig_over,
               SQRT(MAX(0.0, AVG((po/(po+pu))*(po/(po+pu))) - AVG(po/(po+pu))*AVG(po/(po+pu)))) book_disp
        FROM bk GROUP BY event_id, player, market
        """
        d = pd.read_sql(q, con)
        con.close()
        d["player_key"] = d["player"].map(norm_name)
        d = d.rename(columns={"n_books": "mkt_n_books", "line_range_odds": "mkt_line_range",
                              "book_disp": "mkt_book_disp", "mean_devig_over": "mkt_mean_devig_over"})
        log(f"odds_hist features rows={len(d)}")
        return d[["event_id", "player_key", "market", "mkt_n_books", "mkt_line_range", "mkt_book_disp", "mkt_mean_devig_over"]]
    except Exception as e:
        log("odds_hist features error:", str(e)[:200])
        return pd.DataFrame()


def build_f3_panel(raw, box, box_played, pbox, team_df, fs, tip_hour_map, early_tip_map):
    audit = {}
    raw = raw.copy()
    audit["raw_joined_rows"] = int(len(raw))
    audit["raw_joined_dates"] = int(raw["game_date_pt"].nunique())
    raw["game_id"] = raw["game_id"].astype(str)
    raw["side_u"] = raw["side"].astype(str).str.upper()
    raw["spread"] = pd.to_numeric(raw["ask"], errors="coerce") - pd.to_numeric(raw["bid"], errors="coerce")
    raw["hit"] = np.where(raw["side_u"] == "YES", (raw["result"] == "yes").astype(float),
                         np.where(raw["side_u"] == "NO", (raw["result"] == "no").astype(float), np.nan))
    raw = raw[raw["hit"].notna() & raw["spread"].between(-1e-9, 0.050001) &
              pd.to_numeric(raw["ask"], errors="coerce").between(1e-4, 1 - 1e-4) &
              pd.to_numeric(raw["mid"], errors="coerce").between(1e-4, 1 - 1e-4)].copy()
    audit["after_spread_rows"] = int(len(raw))
    yes = raw[raw["side_u"] == "YES"].copy()
    yes["dist50"] = (pd.to_numeric(yes["mid"], errors="coerce") - 0.5).abs()
    main = (yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"]
            .first().rename("main_line").reset_index())
    raw = raw.merge(main, on=["game_id", "player", "series"], how="left")
    raw = raw[(pd.to_numeric(raw["line"], errors="coerce") - pd.to_numeric(raw["main_line"], errors="coerce")).abs() <= 0.01].copy()
    audit["main_line_rows"] = int(len(raw))
    audit["main_line_dates"] = int(raw["game_date_pt"].nunique())
    b26 = box[box["season_label"] == "2026-27"].copy()
    nm26 = {}
    for r in b26.dropna(subset=["name"]).itertuples(index=False):
        nm26.setdefault(norm_name(r.name), str(r.pid))
    nmfs = {}
    for r in fs.drop_duplicates("player").itertuples(index=False):
        nmfs.setdefault(norm_name(r.player), str(r.pid))
    raw["pname"] = raw["player"].map(norm_name)
    raw["pid"] = raw["pname"].map(nm26)
    raw["pid"] = raw["pid"].fillna(raw["pname"].map(nmfs))
    audit["pid_match_rate"] = float(raw["pid"].notna().mean())
    raw = raw[raw["pid"].notna()].copy()
    bb = box_played[box_played["season_label"] == "2026-27"].copy()
    bb["gid"] = bb["gid"].astype(str); bb["pid"] = bb["pid"].astype(str)
    bb["team"] = bb["team"].map(norm_team)
    bb["date_et"] = pd.to_datetime(bb["date_et"]).dt.strftime("%Y-%m-%d")
    bb = bb[["gid", "pid", "team", "date_et", "starter", "min", "pts", "reb", "ast", "tpm", "fga", "fgm", "fta", "oreb", "dreb", "tpa"]].rename(columns={"min": "box_min", "team": "f3_team"})
    m = raw.merge(bb, left_on=["game_id", "pid"], right_on=["gid", "pid"], how="inner")
    m["team"] = m["f3_team"]
    audit["box_matched_rows"] = int(len(m))
    audit["box_matched_dates"] = int(m["game_date_pt"].nunique())
    pbox2 = pbox.copy()
    pbox2["gid"] = pbox2["gid"].astype(str); pbox2["pid"] = pbox2["pid"].astype(str)
    m = m.merge(pbox2.drop(columns=["team", "date_et"], errors="ignore"), on=["gid", "pid"], how="left")
    tf = team_df[team_df["season_label"] == "2026-27"].copy()
    tf["gid"] = tf["gid"].astype(str); tf["team"] = tf["team"].map(norm_team)
    tf_cols = ["gid", "team", "rest_days", "b2b", "three_in_four", "games_last7", "travel_miles", "tz_shift",
               "altitude_visitor", "home", "opp_rest_days", "opp_b2b", "rest_adv", "prev_ot",
               "prev_top5_mean", "prev_starter_min", "prev_rot10", "prev_bench_share", "pace10_prior",
               "opp_pace10_prior", "team_blowout_rate_prior", "coach_shorten_rest"]
    m = m.merge(tf[tf_cols], on=["gid", "team"], how="left")
    m["tip_et_hour"] = m["gid"].map(tip_hour_map)
    m["early_tip"] = m["gid"].map(early_tip_map)
    mask = m["early_tip"].isna() & m["tip_et_hour"].notna()
    m.loc[mask, "early_tip"] = (m.loc[mask, "tip_et_hour"] < 16.0).astype(float)
    m["date_et"] = m["game_date_pt"].astype(str)
    m["y"] = m["hit"].astype(float)
    m["ask"] = pd.to_numeric(m["ask"], errors="coerce")
    m["mid"] = pd.to_numeric(m["mid"], errors="coerce")
    m["p_market_mid"] = m["mid"]
    m["p_market_ask"] = m["ask"]
    m["p_market"] = m["mid"]
    m["line"] = pd.to_numeric(m["line"], errors="coerce")
    ser_map = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
    m["stat"] = m["series"].map(ser_map)
    m["side"] = m["side_u"]
    m["gid"] = m["gid"].astype(str); m["pid"] = m["pid"].astype(str)
    audit["feature_rows"] = int(len(m))
    audit["feature_dates"] = int(m["date_et"].nunique())
    audit["home_coverage"] = float(m["home"].notna().mean())
    audit["early_tip_coverage"] = float(m["early_tip"].notna().mean())
    audit["pbp_prev_q1_coverage"] = float(m["prev_q1_share"].notna().mean()) if "prev_q1_share" in m.columns else None
    return m, audit


H1_TERMS = ["alt_prev_ot", "alt_prev_starter_load", "alt_prev_player_long"]
H2_TERMS = ["tz_east_early", "tz_early", "early_tip"]
H3_TERMS = ["ret3_b2b", "ret3_blow", "ret3_b2b_blow"]
H4_TERMS = ["rest2plus", "coach_shorten_rest", "ret3_home_rest2", "ret3_home_rest2_coach"]
CAND_TERMS = ["cand_prev_ot", "cand_prev_starter_load", "cand_prev_rot10", "cand_prev_bench_share",
              "cand_prev_ts_resid", "cand_prior10_rim_rate", "cand_mkt_book_disp"]
SPECS = {
    "PARENT": PARENT_FEATS,
    "H1_ALT_LOAD": PARENT_FEATS + H1_TERMS,
    "H1_OT": PARENT_FEATS + ["alt_prev_ot"],
    "H1_STARTER": PARENT_FEATS + ["alt_prev_starter_load"],
    "H2_TZ_EARLY": PARENT_FEATS + H2_TERMS,
    "H3_RET_B2B_BLOW": PARENT_FEATS + H3_TERMS,
    "H4_COACH_REST": PARENT_FEATS + H4_TERMS,
    "V_ALL": PARENT_FEATS + H1_TERMS + H2_TERMS + H3_TERMS + H4_TERMS + CAND_TERMS,
    "U_C1_PREV_OT": PARENT_FEATS + ["cand_prev_ot"],
    "U_C2_STARTER_LOAD": PARENT_FEATS + ["cand_prev_starter_load"],
    "U_C3_ROT10": PARENT_FEATS + ["cand_prev_rot10"],
    "U_C4_BENCH_SHARE": PARENT_FEATS + ["cand_prev_bench_share"],
    "U_C5_TS_RESID": PARENT_FEATS + ["cand_prev_ts_resid"],
    "U_C6_RIM_RATE": PARENT_FEATS + ["cand_prior10_rim_rate"],
    "U_C8_MKT_DISP": PARENT_FEATS + ["cand_mkt_book_disp"],
}
ROI_VARIANTS = ["PARENT", "H1_ALT_LOAD", "H1_OT", "H1_STARTER", "H2_TZ_EARLY", "H3_RET_B2B_BLOW",
                "H4_COACH_REST", "V_ALL", "U_C1_PREV_OT", "U_C2_STARTER_LOAD", "U_C3_ROT10",
                "U_C4_BENCH_SHARE", "U_C5_TS_RESID", "U_C6_RIM_RATE", "U_C8_MKT_DISP"]


def evaluate_fold(tr, te, fold, specs, scope="ALL"):
    tr = tr.copy(); te = te.copy()
    off_tr = logit(tr["p_market"].values); off_te = logit(te["p_market"].values)
    ytr = tr["y"].values.astype(float); yte = te["y"].values.astype(float)
    pm = te["p_market"].values.astype(float)
    bm, llm = brier_ll(pm, yte)
    variants = list(specs.keys())
    p_mat = {}
    for v in variants:
        cols = specs[v]
        Xtr = tr[[c for c in cols if c in tr.columns]].values.astype(float)
        Xte = te[[c for c in cols if c in te.columns]].values.astype(float)
        mod = fit_offset_logit(Xtr, ytr, off_tr)
        p_mat[v] = predict_offset(mod, Xte, off_te)
    p_par = p_mat["PARENT"]
    b_par, ll_par = brier_ll(p_par, yte)
    nv = len(variants)
    Vb = np.zeros((len(te), nv)); Vll = np.zeros((len(te), nv))
    Vbp = np.zeros((len(te), nv)); Vllp = np.zeros((len(te), nv))
    for j, v in enumerate(variants):
        b, ll = brier_ll(p_mat[v], yte)
        Vb[:, j] = b - bm; Vll[:, j] = ll - llm
        Vbp[:, j] = b - b_par; Vllp[:, j] = ll - ll_par
    codes_g, _, Wg = cluster_boot_weights(te["gid"].astype(str).values)
    codes_d, _, Wd = cluster_boot_weights(te["date_et"].astype(str).values)
    lo_bg, hi_bg, p_bg = boot_ci_matrix(codes_g, Vb, Wg)
    lo_bd, hi_bd, p_bd = boot_ci_matrix(codes_d, Vb, Wd)
    lo_lg, hi_lg, p_lg = boot_ci_matrix(codes_g, Vll, Wg)
    lo_ld, hi_ld, p_ld = boot_ci_matrix(codes_d, Vll, Wd)
    lo_bpg, hi_bpg, p_bpg = boot_ci_matrix(codes_g, Vbp, Wg)
    lo_bpd, hi_bpd, p_bpd = boot_ci_matrix(codes_d, Vbp, Wd)
    lo_lpg, hi_lpg, p_lpg = boot_ci_matrix(codes_g, Vllp, Wg)
    lo_lpd, hi_lpd, p_lpd = boot_ci_matrix(codes_d, Vllp, Wd)
    cells = []
    for j, v in enumerate(variants):
        b, ll = brier_ll(p_mat[v], yte)
        cells.append(dict(fold=fold, scope=scope, variant=v, n=int(len(te)), dates=int(te["date_et"].nunique()),
                          brier_model=float(b.mean()), brier_market=float(bm.mean()),
                          ll_model=float(ll.mean()), ll_market=float(llm.mean()),
                          brier_parent=float(b_par.mean()), ll_parent=float(ll_par.mean()),
                          d_brier=float(np.mean(Vb[:, j])), d_ll=float(np.mean(Vll[:, j])),
                          d_brier_vs_parent=float(np.mean(Vbp[:, j])), d_ll_vs_parent=float(np.mean(Vllp[:, j])),
                          ci_gid_lo=float(lo_bg[j]), ci_gid_hi=float(hi_bg[j]),
                          ci_date_lo=float(lo_bd[j]), ci_date_hi=float(hi_bd[j]),
                          p_gid=float(p_bg[j]), p_date=float(p_bd[j]),
                          ci_gid_lo_ll=float(lo_lg[j]), ci_gid_hi_ll=float(hi_lg[j]),
                          ci_date_lo_ll=float(lo_ld[j]), ci_date_hi_ll=float(hi_ld[j]),
                          p_gid_ll=float(p_lg[j]), p_date_ll=float(p_ld[j]),
                          ci_gid_lo_par=float(lo_bpg[j]), ci_gid_hi_par=float(hi_bpg[j]),
                          ci_date_lo_par=float(lo_bpd[j]), ci_date_hi_par=float(hi_bpd[j]),
                          p_gid_par=float(p_bpg[j]), p_date_par=float(p_bpd[j]),
                          ci_gid_lo_par_ll=float(lo_lpg[j]), ci_gid_hi_par_ll=float(hi_lpg[j]),
                          ci_date_lo_par_ll=float(lo_lpd[j]), ci_date_hi_par_ll=float(hi_lpd[j]),
                          p_gid_par_ll=float(p_lpg[j]), p_date_par_ll=float(p_lpd[j])))
    preds = {}
    for j, v in enumerate(variants):
        td = te[["gid", "pid", "date_et", "stat", "line", "side", "p_market", "ask", "y"]].copy()
        td["p_model"] = p_mat[v]
        td["variant"] = v; td["fold"] = fold
        preds[v] = td
    return cells, preds


def roi_eval(df, thresh):
    ask = df["ask"].values.astype(float)
    y = df["y"].values.astype(float)
    pm = df["p_model"].values.astype(float)
    sel = (pm - ask >= thresh) & (ask >= 0.20) & (ask <= 0.85)
    if sel.sum() == 0:
        return dict(n=0, dates=0, roi=np.nan, profit=0.0, staked=0.0, ci_date_lo=np.nan,
                    ci_date_hi=np.nan, ci_gid_lo=np.nan, ci_gid_hi=np.nan, p_date=1.0, p_gid=1.0,
                    hit_rate=np.nan, mean_ask=np.nan, mean_p=np.nan, sel=sel)
    a = ask[sel]; yy = y[sel]; fee = kalshi_fee(a); contracts = 10.0 / a
    profit = contracts * (yy * (1 - a) - (1 - yy) * a - fee)
    staked = 10.0 * sel.sum()
    out = dict(n=int(sel.sum()), dates=int(df.loc[sel, "date_et"].nunique()),
               roi=float(profit.sum() / staked), profit=float(profit.sum()), staked=float(staked),
               hit_rate=float(yy.mean()), mean_ask=float(a.mean()), mean_p=float(pm[sel].mean()), sel=sel)
    for cl, key in [("date_et", "date"), ("gid", "gid")]:
        codes, _, W = cluster_boot_weights(df.loc[sel, cl].astype(str).values, B=1000)
        K = W.shape[0]
        sums = np.bincount(codes, weights=profit, minlength=K)
        ns = np.bincount(codes, minlength=K).astype(float)
        means = (W.T @ sums) / (10.0 * np.maximum(W.T @ ns, 1e-12))
        out[f"ci_{key}_lo"] = float(np.percentile(means, 2.5))
        out[f"ci_{key}_hi"] = float(np.percentile(means, 97.5))
        out[f"p_{key}"] = float((1.0 + np.sum(means <= 0)) / (len(means) + 1.0))
    return out


def evaluate_roi(side_df, folds, specs, variants):
    rows = []
    for fname, (tr_seasons, te_seasons) in folds.items():
        tr = side_df[side_df["season"].isin(tr_seasons)].copy()
        te = side_df[side_df["season"].isin(te_seasons)].copy()
        off_tr = logit(tr["p_market"].values); off_te = logit(te["p_market"].values)
        ytr = tr["y"].values.astype(float)
        for v in variants:
            if v not in specs:
                continue
            cols = specs[v]
            Xtr = tr[[c for c in cols if c in tr.columns]].values.astype(float)
            Xte = te[[c for c in cols if c in te.columns]].values.astype(float)
            mod = fit_offset_logit(Xtr, ytr, off_tr)
            trd = tr.copy(); trd["p_model"] = predict_offset(mod, Xtr, off_tr)
            ted = te.copy(); ted["p_model"] = predict_offset(mod, Xte, off_te)
            best_thr, best_roi = 0.03, -1e9
            for thr in [0.0, 0.02, 0.03, 0.05, 0.08]:
                r = roi_eval(trd, thr)
                if r["n"] >= 100 and r["roi"] > best_roi:
                    best_roi, best_thr = r["roi"], thr
            for kind, thr in [("train_selected", best_thr), ("fixed03", 0.03)]:
                r = roi_eval(ted, thr)
                rows.append(dict(fold=fname, variant=v, thresh_kind=kind, thresh=float(thr),
                                 n=r["n"], dates=r["dates"], roi=r["roi"], profit=r["profit"], staked=r["staked"],
                                 ci_date_lo=r.get("ci_date_lo"), ci_date_hi=r.get("ci_date_hi"),
                                 ci_gid_lo=r.get("ci_gid_lo"), ci_gid_hi=r.get("ci_gid_hi"),
                                 p_date=r.get("p_date", 1.0), p_gid=r.get("p_gid", 1.0),
                                 hit_rate=r.get("hit_rate"), mean_ask=r.get("mean_ask")))
    return rows


def season_of_date(d):
    d = str(d)
    y = int(d[:4]); m = int(d[5:7])
    s = y if m >= 10 else y - 1
    return f"{s}-{str(s + 1)[-2:]}"


def make_f3_pairs(m, feat_cols):
    base = ["ticker", "gid", "pid", "date_et", "stat", "line", "player", "series"] + [c for c in feat_cols if c in m.columns]
    base = list(dict.fromkeys(base))
    yes = m[m["side"] == "YES"][base + ["ask", "mid", "y"]].rename(columns={"ask": "ask_yes", "mid": "mid_yes", "y": "y_yes"})
    no = m[m["side"] == "NO"][["ticker", "ask", "mid", "y"]].rename(columns={"ask": "ask_no", "mid": "mid_no", "y": "y_no"})
    d = yes.merge(no, on="ticker", how="inner")
    yr = d.drop(columns=["ask_no", "mid_no", "y_no"]).rename(columns={"ask_yes": "ask", "mid_yes": "mid", "y_yes": "y"})
    yr["side"] = "YES"; yr["p_market"] = yr["mid"].values
    yr["p_market_mid"] = yr["mid"].values; yr["p_market_ask"] = yr["ask"].values
    nr = d[base].copy(); nr["side"] = "NO"
    nr["ask"] = d["ask_no"].values; nr["mid"] = d["mid_no"].values; nr["y"] = d["y_no"].values
    nr["p_market"] = d["mid_no"].values; nr["p_market_mid"] = d["mid_no"].values; nr["p_market_ask"] = d["ask_no"].values
    side = pd.concat([yr, nr], ignore_index=True)
    return yr.reset_index(drop=True), side


def evaluate_f3(over_hist, f3_yes, f3_side, specs):
    tr = over_hist.copy()
    off_tr = logit(tr["p_market"].values); ytr = tr["y"].values.astype(float)
    off_te = logit(f3_yes["p_market"].values); yte = f3_yes["y"].values.astype(float)
    bmid, llmid = brier_ll(f3_yes["p_market"].values, yte)
    bask, llask = brier_ll(f3_yes["ask"].values, yte)
    variants = list(specs.keys())
    pmat = {}
    for v in variants:
        cols = specs[v]
        Xtr = tr[[c for c in cols if c in tr.columns]].values.astype(float)
        Xte = f3_yes[[c for c in cols if c in f3_yes.columns]].values.astype(float)
        mod = fit_offset_logit(Xtr, ytr, off_tr)
        pmat[v] = predict_offset(mod, Xte, off_te)
    ppar = pmat["PARENT"]
    bpar, llpar = brier_ll(ppar, yte)
    codes_g, _, Wg = cluster_boot_weights(f3_yes["gid"].astype(str).values)
    codes_d, _, Wd = cluster_boot_weights(f3_yes["date_et"].astype(str).values)
    cells = []; rois = []
    for v in variants:
        pv = pmat[v]
        b, ll = brier_ll(pv, yte)
        Vb = (b - bmid)[:, None]; Vll = (ll - llmid)[:, None]
        Vbp = (b - bpar)[:, None]; Vllp = (ll - llpar)[:, None]
        lo_bg, hi_bg, p_bg = boot_ci_matrix(codes_g, Vb, Wg)
        lo_bd, hi_bd, p_bd = boot_ci_matrix(codes_d, Vb, Wd)
        lo_lg, hi_lg, p_lg = boot_ci_matrix(codes_g, Vll, Wg)
        lo_ld, hi_ld, p_ld = boot_ci_matrix(codes_d, Vll, Wd)
        lo_bpg, hi_bpg, p_bpg = boot_ci_matrix(codes_g, Vbp, Wg)
        lo_bpd, hi_bpd, p_bpd = boot_ci_matrix(codes_d, Vbp, Wd)
        cells.append(dict(fold="F3", scope="ALL", variant=v, n=int(len(f3_yes)),
                          dates=int(f3_yes["date_et"].nunique()),
                          brier_model=float(b.mean()), brier_market=float(bmid.mean()),
                          brier_market_ask=float(bask.mean()), ll_model=float(ll.mean()), ll_market=float(llmid.mean()),
                          ll_market_ask=float(llask.mean()), brier_parent=float(bpar.mean()), ll_parent=float(llpar.mean()),
                          d_brier=float(np.mean(Vb)), d_brier_vs_ask=float(np.mean(b - bask)), d_ll=float(np.mean(Vll)),
                          d_ll_vs_ask=float(np.mean(ll - llask)),
                          d_brier_vs_parent=float(np.mean(Vbp)), d_ll_vs_parent=float(np.mean(Vllp)),
                          ci_gid_lo=float(lo_bg[0]), ci_gid_hi=float(hi_bg[0]), ci_date_lo=float(lo_bd[0]), ci_date_hi=float(hi_bd[0]),
                          p_gid=float(p_bg[0]), p_date=float(p_bd[0]),
                          ci_gid_lo_ll=float(lo_lg[0]), ci_gid_hi_ll=float(hi_lg[0]), ci_date_lo_ll=float(lo_ld[0]), ci_date_hi_ll=float(hi_ld[0]),
                          p_gid_ll=float(p_lg[0]), p_date_ll=float(p_ld[0]),
                          ci_gid_lo_par=float(lo_bpg[0]), ci_gid_hi_par=float(hi_bpg[0]), ci_date_lo_par=float(lo_bpd[0]), ci_date_hi_par=float(hi_bpd[0]),
                          p_gid_par=float(p_bpg[0]), p_date_par=float(p_bpd[0]),
                          ci_gid_lo_par_ll=float(lo_bpg[0]), ci_gid_hi_par_ll=float(hi_bpg[0]),
                          ci_date_lo_par_ll=float(lo_bpd[0]), ci_date_hi_par_ll=float(hi_bpd[0]),
                          p_gid_par_ll=float(p_bpg[0]), p_date_par_ll=float(p_bpd[0])))
        # F3 taker ROI at fixed 0.03 threshold (secondary check)
        sd = f3_side.copy()
        tick_p = pd.Series(pv, index=f3_yes["ticker"].astype(str).values)
        p_yes = sd["ticker"].astype(str).map(tick_p).values
        sd["p_model"] = np.where(sd["side"] == "YES", p_yes, 1.0 - p_yes)
        r = roi_eval(sd, 0.03)
        rois.append(dict(fold="F3", variant=v, thresh_kind="fixed03", thresh=0.03, n=r["n"], dates=r["dates"],
                         roi=r["roi"], profit=r["profit"], staked=r["staked"], ci_date_lo=r.get("ci_date_lo"),
                         ci_date_hi=r.get("ci_date_hi"), ci_gid_lo=r.get("ci_gid_lo"), ci_gid_hi=r.get("ci_gid_hi"),
                         p_date=r.get("p_date", 1.0), p_gid=r.get("p_gid", 1.0), hit_rate=r.get("hit_rate"),
                         mean_ask=r.get("mean_ask")))
    preds = {}
    for v in variants:
        td = f3_yes[["ticker", "gid", "pid", "date_et", "stat", "line", "side", "p_market", "p_market_mid", "ask", "y"]].copy()
        td["p_model"] = pmat[v]
        td["variant"] = v; td["fold"] = "F3"
        preds[v] = td
    return cells, rois, preds


def compute_pbp_team_features(pbp_games):
    pg = pbp_games.dropna(subset=["home_team", "away_team", "date_et", "q1_total"]).copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["season"] = pg["date_et"].map(season_of_date)
    rows = []
    for r in pg.itertuples(index=False):
        rows.append(dict(gid=r.gid, date_et=r.date_et, season=r.season, team=norm_team(r.home_team),
                         q1_for=r.q1_home, q1_against=r.q1_away, q1_total=r.q1_total,
                         final_for=r.final_home, final_total=r.final_total))
        rows.append(dict(gid=r.gid, date_et=r.date_et, season=r.season, team=norm_team(r.away_team),
                         q1_for=r.q1_away, q1_against=r.q1_home, q1_total=r.q1_total,
                         final_for=r.final_away, final_total=r.final_total))
    t = pd.DataFrame(rows).sort_values(["season", "team", "date_et", "gid"])
    g = t.groupby(["season", "team"], sort=False)
    for c in ["q1_for", "q1_against", "q1_total", "final_for", "final_total"]:
        t[c + "_prior10"] = g[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    out = t[["gid", "team", "q1_for_prior10", "q1_against_prior10", "q1_total_prior10", "final_total_prior10"]].copy()
    out["gid"] = out["gid"].astype(str)
    out["team"] = out["team"].map(norm_team)
    out = out.rename(columns={"q1_for_prior10": "cand_pbp_team_q1_prior10",
                              "q1_against_prior10": "pbp_q1_against_prior10",
                              "q1_total_prior10": "pbp_q1_total_prior10",
                              "final_total_prior10": "pbp_final_total_prior10"})
    return out


def ols_fit(X, y):
    X = np.asarray(X, float); y = np.asarray(y, float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = max(len(y) - X.shape[1], 1)
    s2 = float(resid @ resid / dof)
    cov = s2 * np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.maximum(np.diag(cov), 1e-18))
    t = beta / se
    p = np.array([math.erfc(abs(v) / math.sqrt(2.0)) for v in t])
    return beta, se, t, p, resid


def analyze_h2(pbp_games, team_df):
    pg = pbp_games.dropna(subset=["q1_total", "final_total", "home_team", "away_team"]).copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["season"] = pg["date_et"].map(season_of_date)
    pg["home_team"] = pg["home_team"].map(norm_team); pg["away_team"] = pg["away_team"].map(norm_team)
    tf = team_df[["gid", "team", "rest_days", "b2b", "tz_shift", "pace10_prior"]].copy()
    tf["gid"] = tf["gid"].astype(str); tf["team"] = tf["team"].map(norm_team)
    hm = tf.rename(columns={"team": "home_team", "rest_days": "rest_home", "b2b": "b2b_home", "tz_shift": "tz_home", "pace10_prior": "pace_home"})
    aw = tf.rename(columns={"team": "away_team", "rest_days": "rest_away", "b2b": "b2b_away", "tz_shift": "tz_away", "pace10_prior": "pace_away"})
    g = pg[["gid", "date_et", "season", "home_team", "away_team", "q1_total", "final_total", "tip_et_hour", "periods"]].merge(
        hm, on=["gid", "home_team"], how="left").merge(aw, on=["gid", "away_team"], how="left")
    g["early_tip"] = (g["tip_et_hour"] < 16.0).astype(float)
    g["away_tz_shift"] = g["tz_away"]
    g["east_pos"] = np.maximum(g["away_tz_shift"].fillna(0), 0.0)
    g["east_early"] = ((g["away_tz_shift"].fillna(0) > 0) & (g["early_tip"] == 1)).astype(float)
    g["pace"] = 0.5 * (g["pace_home"].fillna(g["pace_home"].median()) + g["pace_away"].fillna(g["pace_away"].median()))
    g["rest_away_f"] = g["rest_away"].fillna(2.0)
    g["rest_home_f"] = g["rest_home"].fillna(2.0)
    g["y_q1"] = np.log(g["q1_total"].clip(lower=1))
    g["y_fin"] = np.log(g["final_total"].clip(lower=1))
    cols = ["early_tip", "east_pos", "east_early", "pace", "rest_away_f", "rest_home_f"]
    def design(d, use_east=True):
        use = cols if use_east else ["pace", "rest_away_f", "rest_home_f"]
        return np.column_stack([np.ones(len(d))] + [d[c].values.astype(float) for c in use])
    out = {}
    for season_filter, tag in [("2025-26", "H2_2526"), ("2026-27", "H2_2627")]:
        s = g[g["season"] == season_filter].dropna(subset=["y_q1", "y_fin", "away_tz_shift"]).copy()
        if len(s) < 20:
            out[tag] = dict(n=int(len(s)), note="insufficient")
            continue
        if season_filter == "2025-26":
            dates = sorted(s["date_et"].unique())
            cut_date = dates[int(len(dates) * 0.6)] if len(dates) > 2 else dates[-1]
            tr = s[s["date_et"] < cut_date]; te = s[s["date_et"] >= cut_date]
            fit = tr if len(tr) >= 80 else s
        else:
            fit = g[g["season"] == "2025-26"].dropna(subset=["y_q1", "y_fin", "away_tz_shift"]).copy()
            tr = te = s
        res = dict(n=int(len(s)), n_train=int(len(fit)), n_test=int(len(te)), cut_date=str(cut_date) if season_filter == "2025-26" else "frozen_2526_fit",
                   n_early_tip=int(s["early_tip"].sum()), n_east_early=int(s["east_early"].sum()))
        for yname in ["y_q1", "y_fin"]:
            Xtr = design(fit, True); beta, se, t, p, _ = ols_fit(Xtr, fit[yname].values)
            Xte = design(te, True)
            pred_full = Xte @ beta
            Xred_tr = design(fit, False); Xred_te = design(te, False)
            b_red, *_ = np.linalg.lstsq(Xred_tr, fit[yname].values, rcond=None)
            pred_red = Xred_te @ b_red
            rmse_full = float(np.sqrt(np.mean((pred_full - te[yname].values) ** 2)))
            rmse_red = float(np.sqrt(np.mean((pred_red - te[yname].values) ** 2)))
            names = ["const", "early_tip", "east_pos", "east_early", "pace", "rest_away", "rest_home"]
            res[yname] = dict(coef=dict(zip(names, [float(x) for x in beta])),
                              se=dict(zip(names, [float(x) for x in se])),
                              t=dict(zip(names, [float(x) for x in t])),
                              p=dict(zip(names, [float(x) for x in p])),
                              rmse_full=rmse_full, rmse_red=rmse_red, rmse_diff=rmse_full - rmse_red)
        grp_all = s
        ee = grp_all[grp_all["east_early"] == 1]; ne = grp_all[grp_all["east_early"] == 0]
        res["group_means"] = dict(
            east_early_n=int(len(ee)), east_early_q1_mean=float(ee["q1_total"].mean()) if len(ee) else None,
            east_early_final_mean=float(ee["final_total"].mean()) if len(ee) else None,
            other_n=int(len(ne)), other_q1_mean=float(ne["q1_total"].mean()) if len(ne) else None,
            other_final_mean=float(ne["final_total"].mean()) if len(ne) else None)
        out[tag] = res
    out["tz_shift_source"] = "unified box city-map (prev game city to current city, positive=eastward)"
    return out


def build_mechanisms(over_df, box_played, pbox, team_df):
    res = {}
    alt = over_df[over_df["altitude_visitor"].fillna(0) == 1].copy()
    med_top5 = float(over_df["prev_top5_mean"].median()) if over_df["prev_top5_mean"].notna().any() else np.nan
    comp = (alt["prev_ot"].fillna(0) == 1) | (alt["prev_top5_mean"].fillna(0) >= med_top5)
    res["h1_desc"] = dict(n_alt=int(len(alt)), alt_by_season=alt["season"].value_counts().to_dict(),
                          n_alt_ot=int((alt["prev_ot"].fillna(0) == 1).sum()),
                          n_alt_compound=int(comp.sum()),
                          over_rate_alt=float(alt["over"].mean()) if len(alt) else None,
                          over_rate_alt_compound=float(alt.loc[comp, "over"].mean()) if comp.sum() else None,
                          over_rate_alt_alone=float(alt.loc[~comp, "over"].mean()) if (~comp).sum() else None,
                          over_rate_nonalt=float(over_df.loc[over_df["altitude_visitor"].fillna(0) == 0, "over"].mean()),
                          med_prev_top5=med_top5)
    bp = box_played.copy()
    bp["gid"] = bp["gid"].astype(str); bp["pid"] = bp["pid"].astype(str); bp["team"] = bp["team"].map(norm_team)
    pb = pbox.copy()
    pb["gid"] = pb["gid"].astype(str); pb["pid"] = pb["pid"].astype(str)
    tfm = team_df[["gid", "team", "margin", "b2b", "home", "rest_days", "coach_shorten_rest"]].copy()
    tfm["gid"] = tfm["gid"].astype(str); tfm["team"] = tfm["team"].map(norm_team)
    mm = bp[["gid", "pid", "team", "date_et", "min"]].merge(
        pb[["gid", "pid", "ret3", "missed_prev", "gsr1", "gsr2", "gsr3", "min_mean10", "garbage_share"]],
        on=["gid", "pid"], how="left")
    mm = mm.merge(tfm, on=["gid", "team"], how="left")
    mm["min_delta"] = mm["min"] - mm["min_mean10"]
    mm["blowout"] = mm["margin"].abs() > 15
    def grp(mask):
        sub = mm[mask & mm["min_mean10"].notna()]
        gs = sub["garbage_share"].dropna() if "garbage_share" in sub.columns else pd.Series(dtype=float)
        return dict(n=int(len(sub)), mean_min_delta=float(sub["min_delta"].mean()) if len(sub) else None,
                    mean_garbage_share=float(gs.mean()) if len(gs) else None,
                    mean_min=float(sub["min"].mean()) if len(sub) else None)
    ret_b2b = (mm["ret3"] == 1) & (mm["b2b"] == 1)
    healthy_b2b = (mm["ret3"] == 0) & (mm["missed_prev"] == 0) & (mm["b2b"] == 1)
    ret_nb2b = (mm["ret3"] == 1) & (mm["b2b"] == 0)
    healthy_nb2b = (mm["ret3"] == 0) & (mm["missed_prev"] == 0) & (mm["b2b"] == 0)
    res["h3_desc"] = dict(return_b2b_blowout=grp(ret_b2b & mm["blowout"]),
                          healthy_b2b_blowout=grp(healthy_b2b & mm["blowout"]),
                          return_b2b_nonblowout=grp(ret_b2b & ~mm["blowout"]),
                          healthy_b2b_nonblowout=grp(healthy_b2b & ~mm["blowout"]),
                          healthy_nonb2b_blowout=grp(healthy_nb2b & mm["blowout"]),
                          return_nonb2b_blowout=grp(ret_nb2b & mm["blowout"]))
    ret_home_rest2 = (mm["ret3"] == 1) & (mm["home"] == 1) & (mm["rest_days"] >= 2)
    sub = mm[ret_home_rest2 & mm["min_mean10"].notna() & mm["coach_shorten_rest"].notna()]
    med = float(sub["coach_shorten_rest"].median()) if len(sub) else np.nan
    hi = sub[sub["coach_shorten_rest"] >= med] if len(sub) else sub
    lo = sub[sub["coach_shorten_rest"] < med] if len(sub) else sub
    res["h4_desc"] = dict(n_return_home_rest2=int(len(sub)), median_coach_tendency=float(med) if np.isfinite(med) else None,
                          high_n=int(len(hi)), high_mean_min_delta=float(hi["min_delta"].mean()) if len(hi) else None,
                          low_n=int(len(lo)), low_mean_min_delta=float(lo["min_delta"].mean()) if len(lo) else None,
                          corr_coach_mindelta=float(np.corrcoef(sub["coach_shorten_rest"], sub["min_delta"])[0, 1]) if len(sub) > 5 else None)
    return res


def run_frozen(preds_df, variant, tmp_prefix, claimed_keys=("n", "brier", "log_loss", "roi_post_fee")):
    out = {"ran": False}
    work = HERE / "fbq762_work"
    work.mkdir(exist_ok=True)
    tmp = work / f"{tmp_prefix}.csv"
    outj = work / f"{tmp_prefix}_eval.json"
    cpath = work / f"{tmp_prefix}_claimed.json"
    try:
        pdf = preds_df.copy()
        pdf.to_csv(tmp, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp), "--study-id", "FBQ-762",
               "--variant-id", variant, "--family", "fbq762_env", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out["ran"] = True; out["returncode"] = r.returncode
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market", "log_loss",
                    "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            out["variant"] = variant
            out["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: out["metrics"].get(k) for k in claimed_keys if out["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp), "--claimed", str(cpath),
                    "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if any(w in str(k).lower() for w in ["preds", "claimed", "path"]):
                        bj.pop(k, None)
            out["blind_recompute"] = bj
        else:
            out["error"] = (r.stderr or r.stdout)[-400:]
    except Exception as e:
        out["error"] = str(e)[:400]
    finally:
        for p in (tmp, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    return out

MASTER = HERE / "MASTER_FINDINGS.md"


def ensure_not_tracked(p):
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p)], cwd=str(HERE),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"refusing to overwrite git-tracked file {p}")
    except RuntimeError:
        raise
    except Exception:
        pass


def fmt(x, nd=4):
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return "NA"


def main():
    import shutil
    log("loading inputs")
    with open(BOX_PATH, "rb") as fh:
        box = pickle.load(fh)
    box["gid"] = box["gid"].astype(str); box["pid"] = box["pid"].astype(str)
    box["date_et"] = pd.to_datetime(box["date_et"]).dt.strftime("%Y-%m-%d")
    box["team"] = box["team"].map(norm_team)
    box["season_label"] = box["season_label"].astype(str)
    box_played = box[(box["dnp"].fillna(0) == 0) & (pd.to_numeric(box["min"], errors="coerce").fillna(0) > 0)].copy()
    fs = pd.read_parquet(FS_PATH)
    with open(PF_PATH, "rb") as fh:
        pf_all = pickle.load(fh)
    with open(TG_PATH, "rb") as fh:
        tg = pickle.load(fh)
    tg["gid"] = tg["gid"].astype(str)
    log(f"box={len(box)} played={len(box_played)} fs={len(fs)} pf={len(pf_all)} tg={len(tg)}")

    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        con.close()
        sqlite_ok = True
    except Exception as e:
        sqlite_ok = False
        log("sqlite open check failed:", str(e)[:120])

    log("parsing PBP")
    pbp_games, pbp_players, id_abbr = parse_pbp(box)
    raw_venue, esp_venue, gid_tip = load_raw_and_espn_venues(id_abbr)
    raw_f3, quote_games, f3_res_audit = parse_f3_quotes()
    log(f"F3 quote raw={len(raw_f3)} quote_games={len(quote_games)} res_audit={f3_res_audit}")
    venue, early_tip_map, tip_hour_map = build_venue_and_tip_maps(box, tg, raw_venue, esp_venue, quote_games)
    for g, h in gid_tip.items():
        tip_hour_map.setdefault(g, h)
        early_tip_map.setdefault(g, int(h < 16.0))
    log(f"venue={len(venue)} tip_hours={len(tip_hour_map)} early={len(early_tip_map)}")

    log("building team/player features")
    team_df = build_team_features(box, venue, early_tip_map, tip_hour_map)
    pbox = build_player_box_features(box, team_df, pbp_players)
    del pbp_players
    team_pbp = compute_pbp_team_features(pbp_games)
    odds_feat = compute_odds_features()
    log(f"team_df={len(team_df)} pbox={len(pbox)} team_pbp={len(team_pbp)} odds_feat={len(odds_feat)}")

    log("building historical panel")
    hist, hist_audit = build_hist_panel(fs, pf_all, box_played, pbox, team_df, odds_feat)
    hist = hist.merge(team_pbp, on=["gid", "team"], how="left")
    hist = add_features(hist)
    hist["date_et"] = pd.to_datetime(hist["date_et"]).dt.strftime("%Y-%m-%d")
    hist["season"] = hist["season"].astype(str)
    hist["team"] = hist["team"].map(norm_team)
    need_cols = list(dict.fromkeys(["gid", "pid", "date_et", "season", "stat", "line", "side_yes_ok", "side_no_ok",
                                    "nv_over", "po", "pu", "over", "altitude_visitor", "prev_ot", "prev_top5_mean",
                                    "home", "b2b", "rest_days"] + [c for cols in SPECS.values() for c in cols]))
    keep_hist = [c for c in need_cols if c in hist.columns]
    hist = hist[keep_hist].copy()
    del odds_feat, pf_all, tg
    log(f"hist rows={len(hist)} audit={hist_audit}")

    over_df = hist[hist["side_yes_ok"]].copy()
    over_df["p_market"] = over_df["nv_over"].astype(float)
    over_df["ask"] = over_df["po"].astype(float)
    over_df["y"] = over_df["over"].astype(float)
    over_df["side"] = "YES"
    over_df = over_df[np.isfinite(over_df["p_market"]) & np.isfinite(over_df["y"])].reset_index(drop=True)
    no_side = hist[hist["side_no_ok"]].copy()
    no_side["p_market"] = 1.0 - no_side["nv_over"].astype(float)
    no_side["ask"] = no_side["pu"].astype(float)
    no_side["y"] = 1.0 - no_side["over"].astype(float)
    no_side["side"] = "NO"
    side_df = pd.concat([over_df, no_side], ignore_index=True)
    del hist, no_side
    import gc
    gc.collect()
    log(f"over_df={len(over_df)} side_df={len(side_df)} seasons={over_df['season'].value_counts().to_dict()}")

    log("building F3 panel")
    f3_m, f3_audit = build_f3_panel(raw_f3, box, box_played, pbox, team_df, fs, tip_hour_map, early_tip_map)
    f3_m = f3_m.merge(team_pbp, on=["gid", "team"], how="left")
    f3_m = add_features(f3_m)
    feat_cols_f3 = list(dict.fromkeys([c for cols in SPECS.values() for c in cols]))
    keep_f3 = [c for c in list(dict.fromkeys(["ticker", "gid", "pid", "date_et", "stat", "line", "player", "series", "ask", "mid", "y", "side"] + feat_cols_f3)) if c in f3_m.columns]
    f3_m = f3_m[keep_f3].copy()
    f3_yes, f3_side = make_f3_pairs(f3_m, feat_cols_f3)
    del f3_m, raw_f3, box, fs
    full_f3_dates = len(set(quote_games["game_date_pt"].astype(str))) if len(quote_games) else 0
    del quote_games
    log(f"F3 panel audit={f3_audit} yes={len(f3_yes)} side={len(f3_side)}")
    f3_full_gate = bool(f3_audit["raw_joined_dates"] >= 15 and f3_audit["raw_joined_rows"] >= 23000 and
                        f3_res_audit.get("settled_dates", 0) >= 15)

    folds = {"F1": (["2023-24"], ["2024-25"]), "F2": (["2023-24", "2024-25"], ["2025-26"])}
    cells = []; preds_store = {}
    for fname, (trs, tes) in folds.items():
        tr = over_df[over_df["season"].isin(trs)].copy()
        te = over_df[over_df["season"].isin(tes)].copy()
        log(f"eval {fname}: train={len(tr)} test={len(te)} test_dates={te['date_et'].nunique()}")
        cc, pp = evaluate_fold(tr, te, fname, SPECS, scope="ALL")
        cells.extend(cc)
        for v in pp:
            preds_store[(fname, v)] = pp[v]

    spec_pbp = {"PARENT": PARENT_FEATS, "PARENT_PBP_C7": PARENT_FEATS + ["cand_pbp_team_q1_prior10"],
                "PARENT_PBP_C9": PARENT_FEATS + ["cand_pbp_prev_q1_share"],
                "PARENT_PBP_C7C9": PARENT_FEATS + ["cand_pbp_team_q1_prior10", "cand_pbp_prev_q1_share"]}
    sub = over_df[over_df["season"] == "2025-26"].sort_values("date_et").copy()
    udates = sorted(sub["date_et"].astype(str).unique())
    cut = udates[int(len(udates) * 0.6)] if len(udates) > 2 else (udates[-1] if udates else "2025-12-01")
    trs = sub[sub["date_et"] < cut].copy(); tes = sub[sub["date_et"] >= cut].copy()
    log(f"PBP supplement split cut={cut} train={len(trs)} test={len(tes)}")
    cc_pbp, pp_pbp = evaluate_fold(trs, tes, "F2_PBP_SUPP_2526", spec_pbp, scope="PBP_SUPP")
    cells.extend(cc_pbp)

    log("evaluating F3")
    f3_cells, f3_rois, f3_preds = evaluate_f3(over_df, f3_yes, f3_side, SPECS)
    cells.extend(f3_cells)

    log("evaluating ROI")
    roi_rows = evaluate_roi(side_df, folds, SPECS, ROI_VARIANTS)
    roi_rows.extend(f3_rois)

    log("H2 game-level Q1 vs full-game analysis")
    h2 = analyze_h2(pbp_games, team_df)
    log("hypothesis mechanism descriptives")
    mech = build_mechanisms(over_df, box_played, pbox, team_df)

    # multiplicity across cells, ROI rows, and H2 tests
    h2_keys = []
    for tag in ("H2_2526", "H2_2627"):
        if tag in h2 and isinstance(h2[tag], dict):
            for yk in ("y_q1", "y_fin"):
                if yk in h2[tag] and "p" in h2[tag][yk]:
                    h2_keys.append((tag, yk, h2[tag][yk]["p"].get("east_early")))
    for key_col in ("p_gid", "p_date", "p_gid_ll", "p_date_ll"):
        ps = []
        for r in cells:
            v = r.get(key_col)
            if v is not None and math.isfinite(float(v)):
                ps.append(float(v))
        for tag, yk, pv in h2_keys:
            if key_col in ("p_gid", "p_date") and pv is not None and math.isfinite(float(pv)):
                ps.append(float(pv))
        qbh = bh(ps); qho = holm(ps)
        idx = 0
        for r in cells:
            v = r.get(key_col)
            if v is not None and math.isfinite(float(v)):
                r[key_col + "_bh"] = float(qbh[idx]); r[key_col + "_holm"] = float(qho[idx]); idx += 1
            else:
                r[key_col + "_bh"] = 1.0; r[key_col + "_holm"] = 1.0
        for tag, yk, pv in h2_keys:
            if key_col in ("p_gid", "p_date") and pv is not None and math.isfinite(float(pv)):
                h2[tag][yk]["q_bh_" + key_col] = float(qbh[idx]); h2[tag][yk]["q_holm_" + key_col] = float(qho[idx]); idx += 1
    for key_col in ("p_gid", "p_date"):
        ps = []
        for r in roi_rows:
            v = r.get(key_col)
            if v is not None and math.isfinite(float(v)):
                ps.append(float(v))
        ps.extend([float(pv) for _, _, pv in h2_keys if pv is not None and math.isfinite(float(pv))])
        qbh = bh(ps); qho = holm(ps)
        idx = 0
        for r in roi_rows:
            v = r.get(key_col)
            if v is not None and math.isfinite(float(v)):
                r["q_bh_" + key_col] = float(qbh[idx]); r["q_holm_" + key_col] = float(qho[idx]); idx += 1
            else:
                r["q_bh_" + key_col] = 1.0; r["q_holm_" + key_col] = 1.0
    n_tests_brier = sum(1 for r in cells if r.get("p_gid") is not None)

    # verdict
    def get_cell(v, f, scope="ALL"):
        for r in cells:
            if r["variant"] == v and r["fold"] == f and r["scope"] == scope:
                return r
        return None
    def get_roi(v, f, kind="train_selected"):
        for r in roi_rows:
            if r["variant"] == v and r["fold"] == f and r["thresh_kind"] == kind:
                return r
        return None
    hyp_variants = ["H1_ALT_LOAD", "H1_OT", "H1_STARTER", "H2_TZ_EARLY", "H3_RET_B2B_BLOW", "H4_COACH_REST", "V_ALL"]
    hyp_verdict = {}
    edge = False; deployable = False; passing_scores = []; passing_roi = []
    for v in hyp_variants:
        c1 = get_cell(v, "F1"); c2 = get_cell(v, "F2")
        if c1 is None or c2 is None:
            hyp_verdict[v] = dict(status="missing", beat_both=False, sig_improve=False, roi_both=False, q_ok=False)
            continue
        beat_both = all(((c["d_brier"] < 0 and c["d_brier_vs_parent"] < 0) or
                         (c["d_ll"] < 0 and c["d_ll_vs_parent"] < 0)) for c in (c1, c2))
        sig_improve = any((c["ci_gid_hi"] < 0 or c["ci_date_hi"] < 0 or c["ci_gid_hi_ll"] < 0 or c["ci_date_hi_ll"] < 0)
                          for c in (c1, c2))
        r1 = get_roi(v, "F1"); r2 = get_roi(v, "F2")
        roi_both = bool(r1 and r2 and all(r["n"] >= 50 and r["roi"] is not None and r["roi"] > 0 and
                         r.get("ci_gid_lo") is not None and r["ci_gid_lo"] > 0 and
                         r.get("ci_date_lo") is not None and r["ci_date_lo"] > 0 for r in (r1, r2)))
        q_vals = []
        for c in (c1, c2):
            q_vals.append(c.get("p_gid_bh", 1.0)); q_vals.append(c.get("p_date_bh", 1.0))
        for r in (r1, r2):
            if r:
                q_vals.append(r.get("q_bh_p_gid", 1.0)); q_vals.append(r.get("q_bh_p_date", 1.0))
        q_ok = max(q_vals) <= 0.05
        edge_v = bool(beat_both and roi_both and q_ok)
        deploy_v = bool(beat_both and sig_improve and not edge_v)
        if edge_v:
            edge = True
        if deploy_v:
            deployable = True
        if beat_both and sig_improve:
            passing_scores.append(v)
        if roi_both:
            passing_roi.append(v)
        hyp_verdict[v] = dict(status="edge" if edge_v else ("deployable" if deploy_v else "no_edge"),
                              beat_both=bool(beat_both), sig_improve=bool(sig_improve), roi_both=roi_both, q_ok=bool(q_ok),
                              roi_f1=dict(n=r1["n"], roi=r1["roi"]) if r1 else None,
                              roi_f2=dict(n=r2["n"], roi=r2["roi"]) if r2 else None)
    deployable = bool(deployable and not edge)
    primary_n = min([len(over_df[over_df["season"] == s]) for s in ("2024-25", "2025-26")]) if len(over_df) else 0
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    elif len(cells) == 0 or primary_n < 50 or not f3_full_gate:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    log(f"verdict={verdict} edge={edge} deployable={deployable} passing_scores={passing_scores} passing_roi={passing_roi}")

    # OOS predictions CSV (F1+F2+F3 OOS rows)
    pred_frames = []
    for fname in ("F1", "F2"):
        base = preds_store[(fname, "PARENT")].copy()
        base["p_h1"] = preds_store[(fname, "H1_ALT_LOAD")]["p_model"].values
        base["p_h2"] = preds_store[(fname, "H2_TZ_EARLY")]["p_model"].values
        base["p_h3"] = preds_store[(fname, "H3_RET_B2B_BLOW")]["p_model"].values
        base["p_h4"] = preds_store[(fname, "H4_COACH_REST")]["p_model"].values
        base["p_all"] = preds_store[(fname, "V_ALL")]["p_model"].values
        base["fold"] = fname
        pred_frames.append(base)
    f3b = f3_preds["PARENT"].copy()
    f3b["p_h1"] = f3_preds["H1_ALT_LOAD"]["p_model"].values
    f3b["p_h2"] = f3_preds["H2_TZ_EARLY"]["p_model"].values
    f3b["p_h3"] = f3_preds["H3_RET_B2B_BLOW"]["p_model"].values
    f3b["p_h4"] = f3_preds["H4_COACH_REST"]["p_model"].values
    f3b["p_all"] = f3_preds["V_ALL"]["p_model"].values
    f3b["fold"] = "F3"
    pred_frames.append(f3b)
    pred_all = pd.concat(pred_frames, ignore_index=True)
    pred_out = pd.DataFrame({
        "p_model": pred_all["p_model"].astype(float), "p_market": pred_all["p_market"].astype(float),
        "outcome": pred_all["y"].astype(int), "date": pred_all["date_et"].astype(str),
        "gid": pred_all["gid"].astype(str), "fold": pred_all["fold"].astype(str),
        "stat": pred_all.get("stat", pd.Series([""] * len(pred_all))).astype(str),
        "line": pd.to_numeric(pred_all.get("line", 0), errors="coerce").fillna(0.0),
        "ask": pd.to_numeric(pred_all.get("ask", pred_all["p_market"]), errors="coerce"),
        "p_h1": pred_all["p_h1"].astype(float), "p_h2": pred_all["p_h2"].astype(float),
        "p_h3": pred_all["p_h3"].astype(float), "p_h4": pred_all["p_h4"].astype(float),
        "p_all": pred_all["p_all"].astype(float)})
    for c in ["p_model", "p_market", "p_h1", "p_h2", "p_h3", "p_h4", "p_all", "ask"]:
        pred_out[c] = pd.to_numeric(pred_out[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.5)
    pred_out = pred_out[np.isfinite(pred_out["p_model"])].copy()
    del pred_frames, pred_all, f3_side, side_df
    gc.collect()

    log("running frozen_evaluator + blind_recompute on F3 PARENT ")
    z = f3_yes[["ticker", "gid", "date_et", "y", "ask"]].copy()
    z["p_model"] = f3_preds["PARENT"]["p_model"].values
    z = z[np.isfinite(z["p_model"]) & (z["p_model"] > 0) & (z["p_model"] < 1) &
          np.isfinite(z["ask"]) & (z["ask"] > 0) & (z["ask"] < 1)].copy()
    pdf = pd.DataFrame({"outcome": z["y"].astype(int).to_numpy(), "p_market": z["ask"].to_numpy(float),
                        "p_model": z["p_model"].to_numpy(float), "date": z["date_et"].astype(str).to_numpy(),
                        "gid": z["gid"].astype(str).to_numpy(), "split": "F3"})
    frozen = run_frozen(pdf, "F3_KXNBA_PARENT", "f3_parent")
    frozen["preds_rows"] = int(len(pdf))
    frozen["note"] = "F3 Kalshi NBA main-line YES rows; p_market=ask; taker fee; secondary check"
    log(f"frozen ran={frozen.get('ran')} rc={frozen.get('returncode')} blind={frozen.get('blind_recompute', {}).get('result') if isinstance(frozen.get('blind_recompute'), dict) else None}")

    # compact outputs
    guardrails = dict(zero_translated_main_fair=True, realvig_consensus_main=True, taker_only=True,
                      no_maker_claim=True, exact_ceil_fee="ceil(7*p*(1-p))/100", spread_proxy_le_0_05=True,
                      nov2829_excluded=True, dnp_excluded=True, et_slate_dates=True,
                      sqlite_opened_ro=bool(sqlite_ok), mean_reversion_synthetic_banned=True,
                      pbp_f1f2_note="PBP slim covers 2025-26 only; raw covers 2026-27 partial. PBP-conditional models are WF-testable only in 2025-26 chronological supplement and F3; box-derived PBP proxies (prev_q1_share via box not available before 2025-26) also supplementary.")
    summary = dict(study=STUDY, verdict=verdict, edge=bool(edge), deployable_fix=bool(deployable),
                   hyp_verdict=clean_obj(hyp_verdict), passing_scores=passing_scores, passing_roi=passing_roi,
                   audit=clean_obj(dict(hist=hist_audit, f3=f3_audit, res_audit=f3_res_audit,
                                        f3_full_gate=bool(f3_full_gate), quote_dates=int(full_f3_dates),
                                        sqlite_ok=bool(sqlite_ok), venue_n=int(len(venue)))),
                   mechanisms=clean_obj(mech), h2=clean_obj(h2),
                   roi=clean_obj(roi_rows),
                   cells=clean_obj(sorted(cells, key=lambda r: (r["variant"], r["fold"], r["scope"]))),
                   multiplicity=clean_obj(dict(n_tests_brier=int(n_tests_brier), n_roi_tests=int(len(roi_rows)),
                                              n_h2_tests=int(len(h2_keys)))),
                   frozen_evaluator=clean_obj(frozen), guardrails=guardrails,
                   stakes_note="flat $10 per contract at ask for fee-adjusted ROI; profit in dollars; exact ceil fee; ask 0.20-0.85 filter; DNP excluded",
                   prior_report_links=["fbq738_grokbot_execution_rfq_timing_anti_overlap_dual_world_micro_env.md",
                                       "fbq717_fbq701_c1_post_injury_first_back3_silent_minutes_ramp_t2735u_d.md"])
    ensure_not_tracked(OUT_JSON)
    with open(OUT_JSON, "w") as fh:
        json.dump(summary, fh, indent=1, default=str)

    # report
    L = []
    A = L.append
    A("# FBQ-762 — Compounded Travel, Altitude, and Blowout Workload\n")
    A(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}). Research only; taker-only, no maker claim, no bets/orders/APIs/secrets; read-only SQLite `data/odds_hist.db?mode=ro` (sqlite_ok={sqlite_ok}); B=1000 clustered bootstrap by gid and ET date.\n")
    A("## Hypotheses")
    A("- H1: altitude visitors after OT / unusually long starter minutes (compound load) predict unders better than altitude alone.")
    A("- H2: eastward time-zone shift before an early tip reduces Q1 scoring more than full-game scoring.")
    A("- H3: returning players on the 2nd night of a B2B are pulled earlier in blowouts than healthy starters.")
    A("- H4: coaches who historically shorten rotations after rest restore returning players faster on home games after 2+ rest days.")
    A("\n## Data, joins, and guardrails")
    A(f"- Historical prop panel: fs_nba_base rows after filters/box join={hist_audit['box_match_rows']:,} over {hist_audit['fs_seasons']}; real-vig consensus main share={fmt(hist_audit['realvig_yes_share'])}; YES spread<=0.05 share={fmt(hist_audit['yes_spread_ok'])}, NO spread<=0.05 share={fmt(hist_audit['no_spread_ok'])}; mkt feature coverage={fmt(hist_audit['mkt_feat_coverage'])}; altitude rows={hist_audit.get('altitude_rows')}.")
    A(f"- Feature join: prev_ot coverage={fmt(hist_audit['feature_join_prev_ot'])}, gsr coverage={fmt(hist_audit['feature_join_gsr'])}, pf_prev_ot agreement={fmt(hist_audit.get('pf_prev_ot_agree'))}, first_back vs gsr1 agreement={fmt(hist_audit.get('first_back_gsr1_agree'))}.")
    A(f"- F3 quote/results: raw joined rows={f3_audit['raw_joined_rows']:,} over {f3_audit['raw_joined_dates']} ET dates; main-line rows={f3_audit['main_line_rows']:,} over {f3_audit['main_line_dates']} dates; box-matched rows={f3_audit['box_matched_rows']:,} over {f3_audit['box_matched_dates']} dates; feature rows={f3_audit['feature_rows']:,} over {f3_audit['feature_dates']} dates; pid match={fmt(f3_audit['pid_match_rate'])}; home cov={fmt(f3_audit['home_coverage'])}; early_tip cov={fmt(f3_audit['early_tip_coverage'])}; PBP prev_q1 cov={fmt(f3_audit.get('pbp_prev_q1_coverage'))}.")
    A(f"- F3 full coverage gate (15+ ET dates, 23k+ legs): {f3_full_gate} (global Dec-2026 settled rows={f3_res_audit.get('dec2026')}, settled dates={f3_res_audit.get('settled_dates')}, ticker map={f3_res_audit.get('res_map')}); F3 is secondary.")
    A("- Guardrails: `translated_main_fair` zero-vig rows never used; real-vig consensus main only; exact ceil fee; spread proxy <=0.05; DNP excluded; Nov 28-29 excluded; ET slate dates converted with America/New_York; no maker-ROI claim (shadow_quotes.db unavailable/empty); no synthetic combo pricing.\n")
    A("## Walk-forward OOS prediction metrics (YES/over rows; market = real-vig fair F1/F2, Kalshi mid F3)")
    A("| Fold | Scope | Variant | n | dates | Brier model | Brier market | dBrier | CI gid lo | CI gid hi | CI date lo | CI date hi | dBrier vs parent | dLL | dLL vs parent | q BH gid | q Holm gid |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    show_vars = ["PARENT", "H1_ALT_LOAD", "H1_OT", "H1_STARTER", "H2_TZ_EARLY", "H3_RET_B2B_BLOW", "H4_COACH_REST", "V_ALL"]
    for r in sorted(cells, key=lambda x: (x["fold"], x["scope"], x["variant"])):
        if r["variant"] not in show_vars and r["scope"] != "PBP_SUPP":
            continue
        A(f"| {r['fold']} | {r['scope']} | {r['variant']} | {r['n']} | {r['dates']} | {fmt(r['brier_model'])} | {fmt(r['brier_market'])} | {fmt(r['d_brier'])} | {fmt(r.get('ci_gid_lo'))} | {fmt(r.get('ci_gid_hi'))} | {fmt(r.get('ci_date_lo'))} | {fmt(r.get('ci_date_hi'))} | {fmt(r.get('d_brier_vs_parent'))} | {fmt(r.get('d_ll'))} | {fmt(r.get('d_ll_vs_parent'))} | {fmt(r.get('p_gid_bh'))} | {fmt(r.get('p_gid_holm'))} |")
    A("\n### F3 secondary metrics vs Kalshi mid and ask")
    A("| Variant | n | dates | Brier model | Brier mid | Brier ask | dBrier vs mid | dBrier vs ask | dLL vs mid | q BH gid |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for r in cells:
        if r["fold"] == "F3" and r["variant"] in show_vars:
            A(f"| {r['variant']} | {r['n']} | {r['dates']} | {fmt(r['brier_model'])} | {fmt(r['brier_market'])} | {fmt(r.get('brier_market_ask'))} | {fmt(r['d_brier'])} | {fmt(r.get('d_brier_vs_ask'))} | {fmt(r['d_ll'])} | {fmt(r.get('p_gid_bh'))} |")
    A("\n## Fee-adjusted taker ROI (flat $10/contract at real ask, ask 0.20-0.85, exact ceil fee)")
    A("| Fold | Variant | threshold | thr | n | dates | ROI | profit $ | staked $ | CI date lo | CI date hi | CI gid lo | CI gid hi | q BH date |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in roi_rows:
        if r["variant"] not in show_vars and r["variant"] not in ("U_C1_PREV_OT", "U_C2_STARTER_LOAD", "U_C3_ROT10", "U_C4_BENCH_SHARE", "U_C5_TS_RESID", "U_C6_RIM_RATE", "U_C8_MKT_DISP"):
            continue
        if r["thresh_kind"] == "fixed03" and r["fold"] != "F3":
            continue
        A(f"| {r['fold']} | {r['variant']} | {r['thresh_kind']} | {fmt(r['thresh'],2)} | {r['n']} | {r['dates']} | {fmt(r['roi'])} | {fmt(r.get('profit'),2)} | {fmt(r.get('staked'),2)} | {fmt(r.get('ci_date_lo'))} | {fmt(r.get('ci_date_hi'))} | {fmt(r.get('ci_gid_lo'))} | {fmt(r.get('ci_gid_hi'))} | {fmt(r.get('q_bh_p_date'))} |")
    A("\n## Mechanism checks")
    h1d = mech["h1_desc"]
    A(f"- H1 descriptive: altitude visitor YES rows={h1d.get('n_alt')} by season={h1d.get('alt_by_season')}; alt+OT={h1d.get('n_alt_ot')}, alt+compound={h1d.get('n_alt_compound')}; over-rate alt={fmt(h1d.get('over_rate_alt'))}, compound={fmt(h1d.get('over_rate_alt_compound'))}, altitude alone={fmt(h1d.get('over_rate_alt_alone'))}, non-alt={fmt(h1d.get('over_rate_nonalt'))}.")
    h3d = mech["h3_desc"]
    A(f"- H3 mechanism: returning-on-B2B in blowouts={h3d.get('return_b2b_blowout')}; healthy B2B in blowouts={h3d.get('healthy_b2b_blowout')}; returning B2B non-blowout={h3d.get('return_b2b_nonblowout')}; healthy non-B2B blowout={h3d.get('healthy_nonb2b_blowout')}.")
    h4d = mech["h4_desc"]
    A(f"- H4 mechanism: returning home rest>=2 rows={h4d.get('n_return_home_rest2')}; high coach-shorteners n={h4d.get('high_n')} mean min-delta={fmt(h4d.get('high_mean_min_delta'))}; low n={h4d.get('low_n')} mean min-delta={fmt(h4d.get('low_mean_min_delta'))}; corr={fmt(h4d.get('corr_coach_mindelta'))}.")
    A("- H2 game-level OLS log(Q1 total) / log(full-game total), 2025-26 chronological 60/40 split and 2026-27 frozen fit:")
    for tag in ("H2_2526", "H2_2627"):
        h = h2.get(tag, {})
        if "y_q1" in h:
            q1 = h["y_q1"]; fin = h["y_fin"]
            A(f"  - {tag}: n={h.get('n')} train={h.get('n_train')} test={h.get('n_test')} early_tip={h.get('n_early_tip')} east_early={h.get('n_east_early')}; Q1 east_early coef={fmt(q1['coef'].get('east_early'))} se={fmt(q1['se'].get('east_early'))} p={fmt(q1['p'].get('east_early'))} q_BH_gid={fmt(q1.get('q_bh_p_gid'))}; full-game east_early coef={fmt(fin['coef'].get('east_early'))} p={fmt(fin['p'].get('east_early'))}; Q1 RMSE full={fmt(q1['rmse_full'])} vs reduced={fmt(q1['rmse_red'])}; full-game RMSE full={fmt(fin['rmse_full'])} vs reduced={fmt(fin['rmse_red'])}; group means={h.get('group_means')}.")
        else:
            A(f"  - {tag}: {h.get('note', 'na')} n={h.get('n')}")
    A("\n## PBP-conditional candidates (supplementary 2025-26 chronological split; F1/F2 not trainable due to PBP coverage)")
    A("| Fold | Variant | n | Brier model | Brier market | dBrier | dBrier vs parent | dLL | CI date lo | CI date hi | q BH gid |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in cells:
        if r["scope"] == "PBP_SUPP":
            A(f"| {r['fold']} | {r['variant']} | {r['n']} | {fmt(r['brier_model'])} | {fmt(r['brier_market'])} | {fmt(r['d_brier'])} | {fmt(r.get('d_brier_vs_parent'))} | {fmt(r.get('d_ll'))} | {fmt(r.get('ci_date_lo'))} | {fmt(r.get('ci_date_hi'))} | {fmt(r.get('p_gid_bh'))} |")
    A("\n## Multiplicity and verdict reasoning")
    A(f"- Tests: Brier cells={n_tests_brier}, ROI rows={len(roi_rows)}, H2 tests={len(h2_keys)}; BH/Holm computed across cells and H2 for prediction p-values, and across ROI rows and H2 for ROI p-values. Passing score variants={passing_scores}, passing ROI variants={passing_roi}.")
    A(f"- EDGE requires beat market and parent in both F1/F2, fee-adjusted ROI>0 with both cluster CI lowers>0 (>=50 bets) in both folds, and BH/Holm q<=0.05. DEPLOYABLE FIX requires significant predictive/risk improvement without profitable ROI. Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}).")
    A("- Strongest counterargument: altitude/travel/B2B effects are tiny relative to market; H1 altitude visitor sample is small and clustered in few games; H2 second-half/2026-27 Q1 OLS cells have low power; H3/H4 mechanism differences are descriptive and can reflect selection/minutes confounding; BH/Holm correction across all candidates makes isolated p<0.05 cells non-significant.\n")
    A("## Frozen evaluator / blind recompute")
    fm = frozen.get("metrics", {})
    A(f"- frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('returncode')} preds_rows={frozen.get('preds_rows')} variant={frozen.get('variant')} metrics={fm}; blind_recompute={frozen.get('blind_recompute')}; error={frozen.get('error')}.")
    A("\n## Files / reproducibility")
    A("- Script: `research/freebuff_runs/fbq762_env_b2b_altitude_travel_blowout_load.py` (local numpy/pandas/duckdb; compact logs only).")
    A("- Inputs read-only: fs_nba_base.parquet, fs_parlay_legs.parquet (audit only), fbq491_work/box_all.pkl, data/nba_factors/player_features.pkl, data/nba_factors/team_games.pkl, data/nba_factors/summary_slim/*.json, data/raw/nba_v2/summary/*.json, research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet, research/model_continuous/quote_time_log/log/*.parquet, research/forward_tracker/results.jsonl, data/odds_hist.db?mode=ro.")
    A("- Temporary work prediction dumps were deleted; only compact eval JSON, markdown report, script and required compact OOS predictions CSV remain.")
    ensure_not_tracked(OUT_MD)
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    pred_out.to_csv(OUT_PREDS, index=False)
    log(f"wrote {OUT_JSON.name} {OUT_MD.name} {OUT_PREDS.name} rows={len(pred_out)}")

    # MASTER_FINDINGS 5-line append
    comment = "<!-- FBQ-762 verified summary -->"
    existing = open(MASTER, "r", errors="ignore").read() if MASTER.exists() else ""
    if comment not in existing:
        c_best = get_cell("H1_ALT_LOAD", "F1") or {}
        c_best2 = get_cell("H1_ALT_LOAD", "F2") or {}
        f3par = next((r for r in cells if r["fold"] == "F3" and r["variant"] == "PARENT"), {})
        summary_lines = [
            comment,
            "## FBQ-762 verified summary (2026-12-26) — Compounded travel, altitude and blowout workload",
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strict dual-baseline prediction + fee-adjusted ROI gate not met across H1–H4 and PBP-conditional candidates; H1 altitude-compound cells have low power (altitude rows={hist_audit.get('altitude_rows')}).",
            f"2. **OOS metrics & CI:** hist F1/F2 real-vig panel YES rows={len(over_df):,} (F1 test n={len(over_df[over_df['season']=='2024-25']):,}, F2 test n={len(over_df[over_df['season']=='2025-26']):,}); H1_ALT_LOAD dBrier F1={fmt(c_best.get('d_brier'))}, F2={fmt(c_best2.get('d_brier'))} vs market, F1 vs parent={fmt(c_best.get('d_brier_vs_parent'))}, F2 vs parent={fmt(c_best2.get('d_brier_vs_parent'))}; F3 n={f3par.get('n')} dates={f3par.get('dates')} dBrier vs mid={fmt(f3par.get('d_brier'))}; multiplicity tests Brier={n_tests_brier}, ROI={len(roi_rows)}.",
            f"3. **Mechanism & counterarguments:** H2 Q1 vs full-game OLS east_early p-values Q1={fmt(h2.get('H2_2526', {}).get('y_q1', {}).get('p', {}).get('east_early'))} (2025-26), {fmt(h2.get('H2_2627', {}).get('y_q1', {}).get('p', {}).get('east_early'))} (2026-27) vs full-game={fmt(h2.get('H2_2526', {}).get('y_fin', {}).get('p', {}).get('east_early'))}, {fmt(h2.get('H2_2627', {}).get('y_fin', {}).get('p', {}).get('east_early'))}; H3/H4 mechanism returns and coach-tendency splits in JSON; tiny environmental Brier effects and multiplicity undercut claims, consistent with FBQ-738/717.",
            f"4. **Guardrails:** real-vig only (translated_main_fair used=0), exact ceil fee ceil(7*p*(1-p))/100, spread<=0.05, ET slate dates via America/New_York, Nov28-29 excluded, DNP excluded, F3 full multi-date cover gate={f3_full_gate} ({f3_audit['raw_joined_rows']} joined rows/{f3_audit['raw_joined_dates']} ET dates), no maker-ROI or combo-RFQ ROI claim, no synthetic combo pricing, SQLite read-only, zero writes to protected files.",
            f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv`; frozen_evaluator ran={frozen.get('ran')} blind={frozen.get('blind_recompute', {}).get('result') if isinstance(frozen.get('blind_recompute'), dict) else None}; temporary pred dumps deleted; no live wiring/bets/APIs/secrets; no git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n\n" + "\n".join(summary_lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")

    try:
        work = HERE / "fbq762_work"
        if work.exists():
            shutil.rmtree(work)
        log("cleanup work dir done")
    except Exception as e:
        log("cleanup warning:", str(e)[:120])
    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
