#!/usr/bin/env python3
"""FBQ-782 Agent37 Tier 2 worker: sharp alt-ladder shape vs Kalshi alt rungs.

Runs heavy joins/fits/walk-forward/bootstrap sweeps off the shared control-plane box.
Reads AGENT37_INPUT_DIR/agent_input, writes compact JSON/CSV to AGENT37_OUTPUT_DIR.
"""
import json
import math
import os
import re
import time
import unicodedata
import warnings
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

T0 = time.time()
IN = Path(os.environ["AGENT37_INPUT_DIR"]) / "agent_input"
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"])
OUT.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo("America/New_York")
B_BOOT = 1000
SEED = 782001
BAND_LO, BAND_HI = 0.35, 0.70
THRESH_GRID = [0.02, 0.04, 0.06, 0.08, 0.10]
BAD_MMDD = {"11-28", "11-29"}
SPORTS = ["nba", "nfl", "nhl", "ncaab"]
SPORT_UPPER = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "ncaab": "NCAAB"}
STOP = {"university", "univ", "state", "college", "of", "at", "the", "st", "saint", "a", "and"}
NFL_FULL = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers",
    "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)


def norm_txt(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()


def toks(s):
    return set(norm_txt(s).split()) - STOP


def sigmoid(x):
    x = np.clip(np.asarray(x, float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_arr(contracts, price):
    c = np.asarray(contracts, float)
    p = np.clip(np.asarray(price, float), 0, 1)
    z = 0.07 * c * p * (1.0 - p)
    return np.ceil(np.round(z * 100.0, 6) - 1e-9) / 100.0


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))


def boot_cluster_delta(values, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    v = v[ok]
    c = np.asarray(clusters)[ok]
    n = len(v)
    if n == 0:
        return None, None, None
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(c)
    C = len(uniq)
    if C < 2:
        stats = np.full(B, float(v.mean()))
    else:
        sums = np.bincount(codes, weights=v, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        idx = rng.integers(0, C, size=(B, C))
        stats = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    lo = float(np.quantile(stats, 0.025))
    hi = float(np.quantile(stats, 0.975))
    p_improve = float((1 + np.sum(stats >= 0.0)) / (B + 1))
    return lo, hi, p_improve


def boot_cluster_ratio(profit, capital, clusters, B=B_BOOT, seed=SEED):
    pr = np.asarray(profit, float)
    cap = np.asarray(capital, float)
    c = np.asarray(clusters)
    ok = np.isfinite(pr) & np.isfinite(cap) & (cap > 0)
    pr, cap, c = pr[ok], cap[ok], c[ok]
    if len(pr) == 0:
        return None
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(c)
    C = len(uniq)
    roi = float(pr.sum() / cap.sum())
    if C < 2:
        stats = np.full(B, roi)
    else:
        psum = np.bincount(codes, weights=pr, minlength=C)
        csum = np.bincount(codes, weights=cap, minlength=C)
        idx = rng.integers(0, C, size=(B, C))
        stats = psum[idx].sum(axis=1) / np.maximum(csum[idx].sum(axis=1), 1e-12)
    return {"roi": roi, "lo": float(np.quantile(stats, 0.025)),
            "hi": float(np.quantile(stats, 0.975)),
            "p_le0": float((1 + np.sum(stats <= 0.0)) / (B + 1)),
            "profit": float(pr.sum()), "capital": float(cap.sum()),
            "n_clusters": int(C)}


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m, float)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    inv = np.empty(m, int)
    inv[order] = np.arange(m)
    idx = np.where(ok)[0]
    out[idx] = np.clip(q[inv], 0, 1)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m, float)
    prev = 0.0
    for i in range(m):
        val = max(prev, min(1.0, ranked[i] * (m - i)))
        q[i] = val
        prev = val
    inv = np.empty(m, int)
    inv[order] = np.arange(m)
    idx = np.where(ok)[0]
    out[idx] = np.clip(q[inv], 0, 1)
    return out


def fresh_con(mem="2GB"):
    tmp = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/tmp")) / "duck_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{mem}'; SET threads=2; SET enable_progress_bar=false; SET preserve_insertion_order=false; SET temp_directory='{tmp}'")
    return con


def season_from_date(d):
    y = int(str(d)[:4]); m = int(str(d)[5:7])
    yy = y if m >= 7 else y - 1
    return f"{yy}-{(yy+1) % 100:02d}"


def sharp_consensus_sport(con, sport):
    p_cl = str(IN / "odds" / f"close_alts_{sport}.parquet")
    p_ck = str(IN / "odds" / "close_alt_*.parquet")
    sql = f"""
    WITH raw AS (
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             market, outcome, point, price
      FROM read_parquet('{p_cl}')
      WHERE market IN ('alternate_spreads','alternate_totals')
      UNION ALL
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             market, outcome, point, price
      FROM read_parquet('{p_ck}')
      WHERE sport = '{sport}' AND market IN ('alternate_spreads','alternate_totals')
    ),
    base AS (
      SELECT *,
        CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
      FROM raw
      WHERE price IS NOT NULL AND point IS NOT NULL AND bookmaker IS NOT NULL
        AND ABS(price) >= 100 AND snapshot_ts <= commence_time
      QUALIFY ROW_NUMBER() OVER (
        PARTITION BY event_id, bookmaker, market, outcome, point
        ORDER BY snapshot_ts DESC, price) = 1
    ),
    sp AS (
      SELECT h.event_id, h.home_team, h.away_team, h.commence_time, h.snapshot_ts, h.bookmaker,
             h.point AS p_home, a.point AS p_away,
             h.imp/(h.imp+a.imp) AS p_home_fair,
             (h.imp+a.imp-1.0) AS overround, h.imp AS imp_h, a.imp AS imp_a
      FROM base h JOIN base a
        ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker AND h.snapshot_ts=a.snapshot_ts
       AND h.market='alternate_spreads' AND a.market='alternate_spreads'
       AND h.outcome=h.home_team AND a.outcome=h.away_team
       AND ABS(h.point + a.point) < 1e-6
    ),
    tot AS (
      SELECT o.event_id, o.home_team, o.away_team, o.commence_time, o.snapshot_ts, o.bookmaker,
             o.point AS p_line, o.imp/(o.imp+u.imp) AS p_over_fair,
             (o.imp+u.imp-1.0) AS overround, o.imp AS imp_o
      FROM base o JOIN base u
        ON o.event_id=u.event_id AND o.bookmaker=u.bookmaker AND o.snapshot_ts=u.snapshot_ts
       AND o.market='alternate_totals' AND u.market='alternate_totals'
       AND o.outcome='Over' AND u.outcome='Under' AND ABS(o.point-u.point) < 1e-6
    ),
    rungs AS (
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             'spread' AS market, 'home' AS side, home_team AS team, -p_home AS k,
             p_home_fair AS fair, imp_h AS raw_imp, overround FROM sp
      UNION ALL
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             'spread', 'away', away_team, -p_away, 1.0-p_home_fair, imp_a, overround FROM sp
      UNION ALL
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             'total', 'over', 'OVER', p_line, p_over_fair, imp_o, overround FROM tot
    ),
    agg AS (
      SELECT event_id, home_team, away_team, commence_time, market, side, team, k,
             COUNT(DISTINCT bookmaker) AS n_books,
             median(fair) AS p_cons, AVG(fair) AS p_mean,
             STDDEV_SAMP(fair) AS p_std, MIN(fair) AS p_min, MAX(fair) AS p_max,
             median(raw_imp) AS p_raw_med,
             AVG(ABS(raw_imp - fair)) AS vig_half,
             AVG(overround) AS overround_avg,
             MIN(epoch(CAST(commence_time AS TIMESTAMPTZ)) - epoch(CAST(snapshot_ts AS TIMESTAMPTZ)))/60.0 AS book_lead_min,
             COUNT(*) AS n_book_rungs
      FROM rungs
      GROUP BY event_id, home_team, away_team, commence_time, market, side, team, k
      HAVING COUNT(DISTINCT bookmaker) >= 3
    )
    SELECT '{sport}' AS sport, event_id, home_team, away_team, commence_time,
      strftime(CAST(commence_time AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') AS slate_date,
      market, side, team, CAST(k AS DOUBLE) AS k, n_books,
      CAST(p_cons AS DOUBLE) AS p_cons, CAST(p_mean AS DOUBLE) AS p_mean,
      CAST(p_std AS DOUBLE) AS p_std, CAST(p_min AS DOUBLE) AS p_min, CAST(p_max AS DOUBLE) AS p_max,
      CAST(p_raw_med AS DOUBLE) AS p_raw_med, CAST(vig_half AS DOUBLE) AS vig_half,
      CAST(overround_avg AS DOUBLE) AS overround_avg,
      CAST(book_lead_min AS DOUBLE) AS book_lead_min, n_book_rungs
    FROM agg
    """
    return con.execute(sql).fetchdf()


def fit_ladders(df):
    df = df.sort_values(["event_id", "market", "team", "k"]).reset_index(drop=True)
    for c in ["p_cons", "p_std", "p_raw_med", "vig_half", "overround_avg", "book_lead_min", "k"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    cols = ["slope_full", "slope_med", "curv_full", "a_full", "b_full", "c_full",
            "p_smooth", "p_smooth_loo", "fit_ok", "loo_ok", "n_rungs_ladder",
            "main_k", "main_p", "is_main", "k_frac", "k_abs_rel", "min_k", "max_k"]
    df["slope_full"] = np.nan; df["slope_med"] = np.nan; df["curv_full"] = np.nan
    df["a_full"] = np.nan; df["b_full"] = np.nan; df["c_full"] = np.nan
    df["p_smooth"] = np.nan; df["p_smooth_loo"] = np.nan
    df["fit_ok"] = False; df["loo_ok"] = False
    df["n_rungs_ladder"] = 0
    df["main_k"] = np.nan; df["main_p"] = np.nan; df["is_main"] = False
    df["k_frac"] = np.nan; df["k_abs_rel"] = np.nan
    df["min_k"] = np.nan; df["max_k"] = np.nan
    arrs = {c: df[c].to_numpy(copy=True) for c in cols}
    p_cons_a = df["p_cons"].to_numpy(float)
    k_a = df["k"].to_numpy(float)
    w_a = df["n_books"].to_numpy(float)
    ev_a = df["event_id"].to_numpy()
    mk_a = df["market"].to_numpy()
    tm_a = df["team"].to_numpy()
    order = np.lexsort((tm_a, mk_a, ev_a))
    n = len(df)
    gs = 0
    n_fit = 0
    while gs < n:
        i0 = order[gs]
        j = gs + 1
        while j < n:
            ij = order[j]
            if ev_a[ij] != ev_a[i0] or mk_a[ij] != mk_a[i0] or tm_a[ij] != tm_a[i0]:
                break
            j += 1
        idx = order[gs:j]
        gs = j
        nr = len(idx)
        k = k_a[idx]
        arrs["n_rungs_ladder"][idx] = nr
        arrs["min_k"][idx] = float(np.min(k)); arrs["max_k"][idx] = float(np.max(k))
        if nr < 4 or np.std(k) < 1e-9:
            continue
        u = logit(np.clip(p_cons_a[idx], 1e-6, 1 - 1e-6))
        w = np.maximum(w_a[idx], 1.0)
        X = np.column_stack([np.ones(nr), k, k * k])
        XtWX = X.T @ (X * w[:, None])
        XtWU = X.T @ (u * w)
        try:
            Xinv = np.linalg.pinv(XtWX)
            beta = Xinv @ XtWU
        except Exception:
            continue
        a, b, c = beta
        arrs["fit_ok"][idx] = True
        arrs["a_full"][idx] = a; arrs["b_full"][idx] = b; arrs["c_full"][idx] = c
        arrs["slope_full"][idx] = b; arrs["curv_full"][idx] = c
        km = float(np.median(k))
        arrs["slope_med"][idx] = b + 2 * c * km
        arrs["p_smooth"][idx] = sigmoid(a + b * k + c * k * k)
        p = np.clip(p_cons_a[idx], 1e-6, 1 - 1e-6)
        im = int(np.argmin(np.abs(p - 0.5)))
        arrs["main_k"][idx] = k[im]; arrs["main_p"][idx] = p[im]
        arrs["is_main"][idx] = (np.arange(nr) == im)
        kr = float(k.max() - k.min())
        arrs["k_frac"][idx] = (k - k.min()) / kr if kr > 1e-9 else 0.5
        arrs["k_abs_rel"][idx] = (k - k[im]) / max(abs(k[im]), 1.0)
        n_fit += 1
        # closed-form leave-one-out prediction (weighted LS leverage)
        Xw = X * np.sqrt(w)[:, None]
        XtX = X.T @ (X * w[:, None])
        try:
            XtX_inv = np.linalg.pinv(XtX)
        except Exception:
            continue
        e = u - X @ beta
        lev = w * np.einsum("ij,jk,ik->i", X, XtX_inv, X)
        oklev = (1.0 - lev) > 1e-4
        if nr >= 5:
            u_loo = u.copy()
            u_loo[oklev] = u[oklev] - e[oklev] / (1.0 - lev[oklev])
            arrs["p_smooth_loo"][idx] = sigmoid(np.clip(u_loo, -40, 40))
            arrs["loo_ok"][idx] = oklev
    for c in cols:
        df[c] = arrs[c]
    med_vig = df.groupby(["event_id", "market", "team"], sort=False)["vig_half"].transform("median")
    df["vig_alloc"] = df["vig_half"] - med_vig
    df["season"] = df["slate_date"].map(season_from_date)
    df["mmdd"] = df["slate_date"].astype(str).str.slice(5, 10)
    df = df[~df["mmdd"].isin(BAD_MMDD)].copy()
    log(f"fit ladders: {n_fit:,} ladders, {len(df):,} rungs")
    return df


def match_nfl_events(events, nfl):
    nfl_by_key = defaultdict(list)
    for r in nfl.itertuples(index=False):
        if pd.isna(r.away_score) or pd.isna(r.home_score):
            continue
        nfl_by_key[(str(r.gameday), str(r.gametime))].append(r)
    nfl_by_day = defaultdict(list)
    for r in nfl.itertuples(index=False):
        if pd.isna(r.away_score) or pd.isna(r.home_score):
            continue
        nfl_by_day[str(r.gameday)].append(r)
    out = {}
    for r in events.itertuples(index=False):
        try:
            dt = datetime.fromisoformat(str(r.commence_time).replace("Z", "+00:00")).astimezone(ET)
        except Exception:
            continue
        d, tm = dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
        cands = nfl_by_key.get((d, tm), [])
        if not cands:
            # fallback date + team tokens
            tt = toks(r.home_team) | toks(r.away_team)
            best = []
            for g in nfl_by_day.get(d, []):
                gt = toks(NFL_FULL.get(str(g.home_team), "")) | toks(NFL_FULL.get(str(g.away_team), ""))
                best.append((len(tt & gt), g))
            best.sort(key=lambda x: x[0], reverse=True)
            if best and best[0][0] >= 2 and (len(best) == 1 or best[0][0] > best[1][0]):
                cands = [best[0][1]]
        if not cands:
            continue
        g = cands[0]
        hm = float(g.home_score - g.away_score)
        tp = float(g.home_score + g.away_score)
        rd = float(g.home_rest - g.away_rest) if pd.notna(g.home_rest) and pd.notna(g.away_rest) else np.nan
        out[r.event_id] = (hm, tp, rd)
    return out


def add_historical_outcomes(df, nba_out, nfl_compact, ncaab_out):
    df = df.copy()
    df["home_margin"] = np.nan
    df["total_points"] = np.nan
    df["rest_diff_ev"] = np.nan
    # NBA
    m = df["sport"] == "nba"
    nb = nba_out.set_index("event_id")[["home_margin", "rest_diff"]]
    idx = df.loc[m, "event_id"]
    df.loc[m, "home_margin"] = idx.map(nb["home_margin"]).to_numpy()
    df.loc[m, "rest_diff_ev"] = idx.map(nb["rest_diff"]).to_numpy()
    # NCAAB
    m = df["sport"] == "ncaab"
    nc = ncaab_out.set_index("event_id")[["home_score", "away_score"]]
    idx = df.loc[m, "event_id"]
    hs = pd.to_numeric(idx.map(nc["home_score"]), errors="coerce").to_numpy(float)
    as_ = pd.to_numeric(idx.map(nc["away_score"]), errors="coerce").to_numpy(float)
    df.loc[m, "home_margin"] = hs - as_
    df.loc[m, "total_points"] = hs + as_
    # NFL
    m = df["sport"] == "nfl"
    if m.any():
        ev = df.loc[m, ["event_id", "home_team", "away_team", "commence_time"]].drop_duplicates("event_id")
        mp = match_nfl_events(ev, nfl_compact)
        hm = ev["event_id"].map(lambda e: mp.get(e, (np.nan, np.nan, np.nan))[0])
        tp = ev["event_id"].map(lambda e: mp.get(e, (np.nan, np.nan, np.nan))[1])
        rd = ev["event_id"].map(lambda e: mp.get(e, (np.nan, np.nan, np.nan))[2])
        e2hm = pd.Series(hm.to_numpy(), index=ev["event_id"])
        e2tp = pd.Series(tp.to_numpy(), index=ev["event_id"])
        e2rd = pd.Series(rd.to_numpy(), index=ev["event_id"])
        idx = df.loc[m, "event_id"]
        df.loc[m, "home_margin"] = idx.map(e2hm).to_numpy()
        df.loc[m, "total_points"] = idx.map(e2tp).to_numpy()
        df.loc[m, "rest_diff_ev"] = idx.map(e2rd).to_numpy()
        log(f"NFL events matched to score table: {len(mp):,}/{len(ev):,}")
    k = df["k"].to_numpy(float)
    side = df["side"].to_numpy()
    market = df["market"].to_numpy()
    y = np.full(len(df), np.nan)
    push = np.zeros(len(df), bool)
    hm = df["home_margin"].to_numpy(float)
    team_margin = np.where(side == "home", hm, -hm)
    # NaN-safe: leave outcome NaN when the game score is unavailable (never coerce to 0)
    ms = (market == "spread") & np.isfinite(team_margin)
    y[ms] = (team_margin[ms] > k[ms]).astype(float)
    push[ms] = (np.abs(team_margin[ms] - k[ms]) < 1e-9) & (np.abs(k[ms] - np.round(k[ms])) < 1e-9)
    tp = df["total_points"].to_numpy(float)
    mt = (market == "total") & np.isfinite(tp)
    y[mt] = (tp[mt] > k[mt]).astype(float)
    push[mt] = (np.abs(tp[mt] - k[mt]) < 1e-9) & (np.abs(k[mt] - np.round(k[mt])) < 1e-9)
    y[push] = np.nan
    y[~np.isfinite(y)] = np.nan
    df["y"] = y
    rd = df["rest_diff_ev"].to_numpy(float)
    sign = np.where(side == "home", 1.0, -1.0)
    df["cand_rest_diff"] = np.where(ms, rd * sign, np.nan)
    return df


def eval_prob_cell(df, fold, sport, market, cand_col, base_col, family, level="sport_market"):
    sub = df[(df["season_fold"] == fold) if "season_fold" in df.columns else (df["season"] == fold)]
    if level == "sport_market":
        sub = sub[(sub["sport"] == sport) & (sub["market"] == market)]
    sub = sub[np.isfinite(sub["y"]) & np.isfinite(sub[cand_col]) & np.isfinite(sub[base_col])]
    n = len(sub)
    if n == 0:
        return None
    p_c = sub[cand_col].to_numpy(float)
    p_b = sub[base_col].to_numpy(float)
    y = sub["y"].to_numpy(float)
    dbr = (p_c - y) ** 2 - (p_b - y) ** 2
    dll = -(y * np.log(np.clip(p_c, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p_c, 1e-6, 1 - 1e-6))) - \
          -(y * np.log(np.clip(p_b, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p_b, 1e-6, 1 - 1e-6)))
    gid = sub["event_id"].astype(str).to_numpy()
    dt = (sub["slate_date"] if "slate_date" in sub.columns else sub["date"]).astype(str).to_numpy()
    out = {"level": level, "sport": sport, "market": market, "n": int(n),
           "n_games": int(len(set(gid))), "n_dates": int(len(set(dt))),
           "brier_cand": brier(p_c, y), "brier_base": brier(p_b, y),
           "logloss_cand": logloss(p_c, y), "logloss_base": logloss(p_b, y),
           "mean_p_cand": float(np.mean(p_c)), "mean_p_base": float(np.mean(p_b)),
           "hit_rate": float(np.mean(y))}
    for metric, arr in [("brier", dbr), ("logloss", dll)]:
        lo, hi, p = boot_cluster_delta(arr, gid)
        lo_d, hi_d, _ = boot_cluster_delta(arr, dt, seed=SEED + 17)
        out[f"{metric}_delta"] = float(np.mean(arr))
        out[f"{metric}_ci_gid"] = [lo, hi]
        out[f"{metric}_ci_date"] = [lo_d, hi_d]
        out[f"{metric}_p_gid"] = p
        out["family"] = family
        out["test_metric"] = metric
        out["effect"] = float(np.mean(arr))
        out["ci_low"] = lo; out["ci_high"] = hi
        out["p_value"] = p
        out["formal_ok"] = bool(n >= 50)
    return out


def make_prob_tests(df, folds, cand_col, base_col, family_prefix, level="sport_market"):
    rows = []
    for fold in folds:
        sub = df[df["season"] == fold]
        if sub.empty:
            continue
        if level == "all":
            r = eval_prob_cell(df, fold, "ALL", "ALL", cand_col, base_col, f"{family_prefix}_brier", level="all")
            if r:
                rows.append(r)
                # split metric fields into two tests later
            continue
        for sport in sorted(sub["sport"].unique()):
            for market in sorted(sub["market"].unique()):
                s2 = sub[(sub["sport"] == sport) & (sub["market"] == market)]
                if len(s2) == 0:
                    continue
                r = eval_prob_cell(df, fold, sport, market, cand_col, base_col, family_prefix, level=level)
                if r:
                    rows.append(r)
    return rows


def split_metric_tests(cell_rows, family_prefix, fold):
    out = []
    for r in cell_rows:
        if r is None:
            continue
        base = dict(r)
        base["fold"] = fold
        for metric in ["brier", "logloss"]:
            t = {
                "test_id": f"{family_prefix}_{fold}_{r.get('sport')}_{r.get('market')}_{metric}",
                "family": f"{family_prefix}_{metric}",
                "fold": fold,
                "sport": r.get("sport"), "market": r.get("market"), "metric": metric,
                "n": r["n"], "n_games": r["n_games"], "n_dates": r["n_dates"],
                "effect": r.get(f"{metric}_delta"),
                "ci_low": r.get(f"{metric}_ci_gid", [None, None])[0],
                "ci_high": r.get(f"{metric}_ci_gid", [None, None])[1],
                "ci_low_date": r.get(f"{metric}_ci_date", [None, None])[0],
                "ci_high_date": r.get(f"{metric}_ci_date", [None, None])[1],
                "p_value": r.get(f"{metric}_p_gid"),
                "formal_ok": bool(r["n"] >= 50 and r.get("n_games", r["n"]) >= 2),
                "extra": {k: v for k, v in r.items() if k not in (
                    "n", "n_games", "n_dates", "family", "test_metric", "effect",
                    "ci_low", "ci_high", "p_value", "formal_ok")},
            }
            out.append(t)
    return out


def main():
    log(f"worker start; input={IN}, output={OUT}")
    con = fresh_con("4GB")
    sharp_list = []
    for sp in SPORTS:
        log(f"sharp consensus {sp}")
        cdf = sharp_consensus_sport(con, sp)
        log(f"sharp rungs {sp}: {len(cdf):,}")
        fdf = fit_ladders(cdf)
        sharp_list.append(fdf)
        con.execute("DROP TABLE IF EXISTS raw")
    con.close()
    sharp = pd.concat(sharp_list, ignore_index=True)
    log(f"total sharp rungs: {len(sharp):,}")

    nba_out = pd.read_parquet(IN / "nba_outcomes_rest.parquet")
    nfl_compact = pd.read_parquet(IN / "nfl_games_compact.parquet")
    ncaab_out = pd.read_parquet(IN / "ncaab_event_outcomes.parquet")
    hist = add_historical_outcomes(sharp, nba_out, nfl_compact, ncaab_out)
    hist["season_fold"] = hist["season"]

    # sharp shape summary
    shape = {}
    for (sp, mk), g in hist[hist["fit_ok"]].groupby(["sport", "market"]):
        ladders = g[["event_id", "team"]].drop_duplicates().shape[0]
        def qs(col):
            x = pd.to_numeric(g[col], errors="coerce").dropna()
            if len(x) == 0:
                return None
            return {"n": int(len(x)), "q10": float(x.quantile(0.1)), "q25": float(x.quantile(0.25)),
                    "median": float(x.median()), "q75": float(x.quantile(0.75)), "q90": float(x.quantile(0.9))}
        shape[f"{SPORT_UPPER[sp]}_{mk}"] = {
            "n_rungs": int(len(g)), "n_ladders": int(ladders),
            "slope_full": qs("slope_full"), "curv_full": qs("curv_full"),
            "p_std": qs("p_std"), "vig_half": qs("vig_half"),
            "book_lead_min": qs("book_lead_min"),
            "n_books_mean": float(pd.to_numeric(g["n_books"], errors="coerce").mean()),
        }
    timing = {}
    for sp, g in hist.groupby("sport"):
        x = pd.to_numeric(g["book_lead_min"], errors="coerce").dropna()
        timing[SPORT_UPPER[sp]] = float(x.median()) if len(x) else None

    tests = []
    hist_cells = []
    # Historical probability cells: 35-70c p_cons band, p_smooth_loo vs p_cons
    hb = hist[np.isfinite(hist["y"]) & hist["fit_ok"] & hist["loo_ok"] &
              hist["p_cons"].between(BAND_LO, BAND_HI)].copy()
    log(f"historical 35-70c eval rows with outcomes/LOO: {len(hb):,}")
    for fold in ["2024-25", "2025-26"]:
        sub = hb[hb["season"] == fold]
        if sub.empty:
            continue
        # cells
        cells = []
        for sport in sorted(sub["sport"].unique()):
            for market in sorted(sub["market"].unique()):
                s2 = sub[(sub["sport"] == sport) & (sub["market"] == market)]
                if len(s2) == 0:
                    continue
                r = eval_prob_cell(sub, fold, sport, market, "p_smooth_loo", "p_cons", "hist_prob")
                if r:
                    cells.append(r)
        r = eval_prob_cell(sub, fold, "ALL", "ALL", "p_smooth_loo", "p_cons", "hist_prob", level="all")
        if r:
            cells.append(r)
        hist_cells.extend(cells)
        tests.extend(split_metric_tests(cells, "hist_prob", fold))

    # Threshold selection on F1 diagnostic ROI (book consensus raw implied, no fee)
    f1 = hist[np.isfinite(hist["y"]) & hist["fit_ok"] & hist["loo_ok"] &
              hist["p_raw_med"].between(BAND_LO, BAND_HI) & hist["p_cons"].between(BAND_LO, BAND_HI)].copy()
    f1 = f1[f1["season"] == "2024-25"]
    f1["gap_sig"] = f1["p_smooth_loo"] - f1["p_cons"]
    f1["entry"] = f1["p_raw_med"]
    f1["profit"] = (f1["y"] - f1["entry"]) / f1["entry"]
    thresh_table = []
    best_t, best_roi = 0.05, -9.9
    for t in THRESH_GRID:
        s = f1[f1["gap_sig"] >= t]
        if len(s) > 0:
            roi = float(s["profit"].mean())
            n = len(s)
            thresh_table.append({"threshold": t, "n": int(n), "roi_diag_pre_fee": roi,
                                 "hit_rate": float(s["y"].mean()), "mean_entry": float(s["entry"].mean())})
            if n >= 50 and roi > best_roi:
                best_roi, best_t = roi, t
        else:
            thresh_table.append({"threshold": t, "n": 0, "roi_diag_pre_fee": None,
                                 "hit_rate": None, "mean_entry": None})
    log(f"threshold selected on F1 sharp-ladder diagnostic: t={best_t} roi={best_roi:.4f}")
    # F2 diagnostic ROI for selected threshold
    f2r = hist[np.isfinite(hist["y"]) & hist["fit_ok"] & hist["loo_ok"] &
               hist["p_raw_med"].between(BAND_LO, BAND_HI) & hist["p_cons"].between(BAND_LO, BAND_HI) &
               (hist["season"] == "2025-26")].copy()
    f2r["gap_sig"] = f2r["p_smooth_loo"] - f2r["p_cons"]
    f2r["entry"] = f2r["p_raw_med"]
    f2r["profit"] = (f2r["y"] - f2r["entry"]) / f2r["entry"]
    s2 = f2r[f2r["gap_sig"] >= best_t]
    hist_roi_diag = []
    if len(s2) > 0:
        cap = np.ones(len(s2))
        rboot = boot_cluster_ratio(s2["profit"].to_numpy(), cap, s2["event_id"].astype(str).to_numpy())
        hist_roi_diag.append({"fold": "2025-26", "rule": f"gap_ge_{best_t}", "n": int(len(s2)),
                              "roi_diag_pre_fee": rboot["roi"], "ci_low": rboot["lo"], "ci_high": rboot["hi"],
                              "p_value": rboot["p_le0"], "hit_rate": float(s2["y"].mean()),
                              "mean_entry": float(s2["entry"].mean()), "profit": rboot["profit"],
                              "capital": rboot["capital"]})
        tests.append({"test_id": "hist_roi_diag_F2_selected", "family": "hist_roi_diag_pre_fee",
                      "fold": "2025-26", "sport": "ALL", "market": "ALL", "metric": "roi_pre_fee",
                      "n": int(len(s2)), "n_games": int(s2["event_id"].nunique()), "n_dates": int(s2["slate_date"].nunique()),
                      "effect": rboot["roi"], "ci_low": rboot["lo"], "ci_high": rboot["hi"],
                      "p_value": rboot["p_le0"], "formal_ok": bool(len(s2) >= 50)})

    # Feature discovery: 2+ new candidate variables, walk-forward F1 train -> F2 test
    feature_rows = []
    feat_tests = []
    cands = [("cand_book_disp", "p_std"), ("cand_vig_alloc", "vig_alloc"), ("cand_rest_diff", "cand_rest_diff")]
    base_train = hist[np.isfinite(hist["y"]) & hist["fit_ok"] & hist["loo_ok"] &
                      hist["p_cons"].between(BAND_LO, BAND_HI)]
    for name, col in cands:
        tr = base_train[(base_train["season"] == "2024-25") & np.isfinite(pd.to_numeric(base_train[col], errors="coerce"))].copy()
        te = base_train[(base_train["season"] == "2025-26") & np.isfinite(pd.to_numeric(base_train[col], errors="coerce"))].copy()
        if len(tr) < 50 or len(te) < 50 or tr["y"].nunique() < 2 or te["y"].nunique() < 2:
            feature_rows.append({"candidate": name, "n_train": int(len(tr)), "n_test": int(len(te)),
                                 "status": "INSUFFICIENT_DATA"})
            continue
        x_tr = logit(tr["p_cons"].to_numpy(float)).reshape(-1, 1)
        x_te = logit(te["p_cons"].to_numpy(float)).reshape(-1, 1)
        f_tr = pd.to_numeric(tr[col], errors="coerce").to_numpy(float)
        f_te = pd.to_numeric(te[col], errors="coerce").to_numpy(float)
        mu, sd = float(np.nanmean(f_tr)), float(np.nanstd(f_tr))
        if sd < 1e-9:
            sd = 1.0
        z_tr = ((f_tr - mu) / sd).reshape(-1, 1)
        z_te = ((f_te - mu) / sd).reshape(-1, 1)
        y_tr = tr["y"].to_numpy(float); y_te = te["y"].to_numpy(float)
        lr0 = LogisticRegression(max_iter=500, solver="lbfgs")
        lr0.fit(x_tr, y_tr)
        p0_te = lr0.predict_proba(x_te)[:, 1]
        lr1 = LogisticRegression(max_iter=500, solver="lbfgs")
        lr1.fit(np.hstack([x_tr, z_tr]), y_tr)
        p1_te = lr1.predict_proba(np.hstack([x_te, z_te]))[:, 1]
        dbr = (p1_te - y_te) ** 2 - (p0_te - y_te) ** 2
        ll = lambda p: -(y_te * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y_te) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6)))
        dll = ll(p1_te) - ll(p0_te)
        gid = te["event_id"].astype(str).to_numpy()
        lo_b, hi_b, p_b = boot_cluster_delta(dbr, gid)
        lo_l, hi_l, p_l = boot_cluster_delta(dll, gid)
        feature_rows.append({
            "candidate": name, "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_test_games": int(te["event_id"].nunique()), "n_test_dates": int(te["slate_date"].nunique()),
            "feature_mean": mu, "feature_sd": sd,
            "coef_u_cons": float(lr1.coef_[0][0]), "coef_candidate": float(lr1.coef_[0][1]),
            "brier_base": brier(p0_te, y_te), "brier_cand": brier(p1_te, y_te),
            "logloss_base": logloss(p0_te, y_te), "logloss_cand": logloss(p1_te, y_te),
            "brier_delta": float(np.mean(dbr)), "brier_ci_gid": [lo_b, hi_b], "brier_p_gid": p_b,
            "logloss_delta": float(np.mean(dll)), "logloss_ci_gid": [lo_l, hi_l], "logloss_p_gid": p_l,
            "status": "OK"})
        for metric, eff, lo, hi, p, basev, candv in [
            ("brier", float(np.mean(dbr)), lo_b, hi_b, p_b, brier(p0_te, y_te), brier(p1_te, y_te)),
            ("logloss", float(np.mean(dll)), lo_l, hi_l, p_l, logloss(p0_te, y_te), logloss(p1_te, y_te))]:
            feat_tests.append({
                "test_id": f"feature_F2_{name}_{metric}", "family": f"feature_{metric}",
                "fold": "2025-26", "sport": "ALL", "market": "ALL", "metric": metric,
                "candidate": name, "n": int(len(te)), "n_games": int(te["event_id"].nunique()),
                "n_dates": int(te["slate_date"].nunique()),
                "effect": eff, "ci_low": lo, "ci_high": hi, "p_value": p,
                "formal_ok": bool(len(te) >= 50), "base_metric": basev, "cand_metric": candv,
                "n_train": int(len(tr))})
    tests.extend(feat_tests)
    log(f"feature discovery rows: {len(feature_rows)}; tests: {len(feat_tests)}")

    # ---------------- F3 matched panel: Kalshi rungs vs sharp smooth ladder ----------------
    kp = pd.read_parquet(IN / "kalshi_gt_panel.parquet")
    evt = pd.read_parquet(IN / "kalshi_event_teams.parquet")
    kp = kp[kp["mmdd"].notna() & ~kp["mmdd"].isin(BAD_MMDD)].copy()
    log(f"Kalshi panel rows: {len(kp):,}; with outcome: {kp['y_outcome'].notna().sum():,}")
    # sharp events
    sev = sharp[sharp["fit_ok"]].groupby(["sport", "event_id"], as_index=False).agg(
        slate_date=("slate_date", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first"), commence_time=("commence_time", "first"))
    sev_by = defaultdict(list)
    for r in sev.itertuples(index=False):
        sev_by[(r.sport, str(r.slate_date))].append(r)
    # ladder coefficient lookup
    lad = sharp[sharp["fit_ok"]].groupby(["sport", "event_id", "market", "team"], as_index=False).agg(
        a=("a_full", "first"), b=("b_full", "first"), c=("c_full", "first"),
        kmin=("min_k", "first"), kmax=("max_k", "first"), n_rungs=("n_rungs_ladder", "first"))
    lad_idx = {(str(r.sport), str(r.event_id), str(r.market), str(r.team)): r for r in lad.itertuples(index=False)}
    # exact rung consensus lookup
    cs = sharp[sharp["fit_ok"]][["sport", "event_id", "market", "team", "k", "p_cons", "n_books"]].copy()
    cs["kr"] = pd.to_numeric(cs["k"], errors="coerce").round(4)
    cons_idx = {(r.sport, r.event_id, r.market, r.team, r.kr): (float(r.p_cons), int(r.n_books))
                for r in cs.itertuples(index=False)}

    # event team names per sport/core
    ev_teams = defaultdict(list)
    for r in evt.itertuples(index=False):
        try:
            teams = json.loads(r.team_names)
        except Exception:
            teams = []
        ev_teams[(r.sport_name, r.event_core)] = teams
    # kalshi event meta
    kmeta = kp.groupby(["sport_name", "event_core"], as_index=False).agg(
        game_date_pt=("game_date_pt", "first"), game_start_utc=("game_start_utc", "first"),
        game_id=("game_id", "first"))
    emap = {}
    match_log = defaultdict(lambda: {"events_total": 0, "events_matched": 0})
    for r in kmeta.itertuples(index=False):
        match_log[r.sport_name]["events_total"] += 1
        sp_low = r.sport_name.lower()
        cands = sev_by.get((sp_low, str(r.game_date_pt)), [])
        if not cands:
            continue
        teams = ev_teams.get((r.sport_name, r.event_core), [])
        if not teams:
            sub = kp[(kp["sport_name"] == r.sport_name) & (kp["event_core"] == r.event_core) &
                     (kp["k_market"] == "spread") & kp["team_name"].notna()]
            teams = sub["team_name"].unique().tolist()
        k_toks = [toks(t) for t in teams if t]
        if len(k_toks) == 0:
            continue
        try:
            kt = datetime.fromisoformat(str(r.game_start_utc).replace("Z", "+00:00"))
        except Exception:
            kt = None
        best = None
        scored = []
        for g in cands:
            ht, at = toks(g.home_team), toks(g.away_team)
            if len(k_toks) >= 2:
                a, b = k_toks[0], k_toks[1]
                s1 = len(a & ht) + len(b & at)
                s2 = len(a & at) + len(b & ht)
                score = max(s1, s2)
                # both teams should contribute
                if min(len(a & ht) + len(b & at), len(a & at) + len(b & ht)) == 0 and score < 2:
                    continue
            else:
                a = k_toks[0]
                score = max(len(a & ht), len(a & at))
            if score < 1:
                continue
            tdiff = 9999.0
            if kt is not None:
                try:
                    st = datetime.fromisoformat(str(g.commence_time).replace("Z", "+00:00"))
                    tdiff = abs((kt - st).total_seconds()) / 60.0
                except Exception:
                    pass
            scored.append((score, -tdiff, g.event_id, g.home_team, g.away_team, tdiff))
        if not scored:
            continue
        scored.sort(reverse=True)
        best = scored[0]
        if best[0] < 1:
            continue
        if len(scored) > 1 and scored[0][0] == scored[1][0] and abs(scored[0][5] - scored[1][5]) < 1.0:
            continue
        emap[(r.sport_name, r.event_core)] = {
            "event_id": best[2], "home_team": best[3], "away_team": best[4],
            "time_diff_min": best[5], "score": best[0]}
        match_log[r.sport_name]["events_matched"] += 1
    log("Kalshi->sharp event match: " + json.dumps(dict(match_log)))

    rows = []
    for r in kp.itertuples(index=False):
        if not (isinstance(r.y_outcome, (int, float, np.floating)) and np.isfinite(r.y_outcome)):
            continue
        if not (np.isfinite(r.mid) and np.isfinite(r.yes_ask) and np.isfinite(r.line)):
            continue
        key = (r.sport_name, r.event_core)
        mp = emap.get(key)
        if mp is None:
            continue
        ev_id = str(mp["event_id"])
        sp_low = r.sport_name.lower()
        if r.k_market == "spread":
            tn = str(r.team_name or "")
            ht, at = toks(mp["home_team"]), toks(mp["away_team"])
            sh, sa = len(toks(tn) & ht), len(toks(tn) & at)
            if sh == sa:
                continue
            if sh > sa:
                side, team_key = "home", str(mp["home_team"])
            else:
                side, team_key = "away", str(mp["away_team"])
        else:
            side, team_key = "over", "OVER"
        lk = lad_idx.get((sp_low, ev_id, r.k_market, team_key))
        if lk is None:
            continue
        k = float(r.line)
        if not np.isfinite(lk.a) or not np.isfinite(lk.b) or not np.isfinite(lk.c):
            continue
        if k < float(lk.kmin) - 1.0 or k > float(lk.kmax) + 1.0:
            continue
        p_sharp = float(sigmoid(lk.a + lk.b * k + lk.c * k * k))
        cons = cons_idx.get((sp_low, ev_id, r.k_market, team_key, round(k, 4)))
        rows.append({
            "sport": r.sport_name, "market": r.k_market, "event_core": r.event_core,
            "event_id": ev_id, "event_ticker": r.event_ticker, "ticker": r.ticker,
            "game_id": str(r.game_id) if pd.notna(r.game_id) else r.event_core,
            "date": str(r.game_date_pt), "line": k, "side": side, "team_key": team_key,
            "p_sharp": p_sharp, "sharp_slope": float(lk.b + 2 * lk.c * k), "sharp_curv": float(lk.c),
            "sharp_n_rungs": int(lk.n_rungs), "sharp_p_cons_exact": cons[0] if cons else np.nan,
            "sharp_n_books_exact": cons[1] if cons else np.nan,
            "mid": float(r.mid), "ask": float(r.yes_ask), "bid": float(r.yes_bid),
            "y": float(r.y_outcome), "outcome_source": r.outcome_source,
            "minutes_to_tip": float(r.minutes_to_tip), "match_score": mp["score"],
            "time_diff_min": mp["time_diff_min"],
        })
    f3 = pd.DataFrame(rows)
    log(f"F3 matched Kalshi rungs (before band): {len(f3):,}")
    if len(f3) > 0:
        f3["gap"] = f3["p_sharp"] - f3["mid"]
        f3["slate_date"] = f3["date"]
        f3["season"] = "2026-27"
        f3["season_fold"] = "F3"
        fb = f3[f3["ask"].between(BAND_LO, BAND_HI)].copy()
        log(f"F3 matched in 35-70c ask band: {len(fb):,}")
    else:
        fb = f3.copy()

    f3_cells = []
    f3_tests = []
    if len(fb) > 0:
        for sport in sorted(fb["sport"].unique()):
            for market in sorted(fb["market"].unique()):
                s2 = fb[(fb["sport"] == sport) & (fb["market"] == market)]
                if len(s2) == 0:
                    continue
                r = eval_prob_cell(s2, "F3", sport, market, "p_sharp", "mid", "f3_prob")
                if r:
                    f3_cells.append(r)
        r = eval_prob_cell(fb, "F3", "ALL", "ALL", "p_sharp", "mid", "f3_prob", level="all")
        if r:
            f3_cells.append(r)
        f3_tests.extend(split_metric_tests(f3_cells, "f3_prob", "F3"))

    # ROI: fee-adjusted taker YES at real Kalshi ask, cheap-side gap >= threshold
    roi_cells = []
    roi_tests = []
    def eval_roi(sub, label, sport="ALL", market="ALL"):
        if len(sub) == 0:
            return None
        ask = sub["ask"].to_numpy(float)
        y = sub["y"].to_numpy(float)
        contracts = 1.0 / np.clip(ask, 1e-6, 1 - 1e-6)
        fees = fee_arr(contracts, ask)
        profit = contracts * (y - ask) - fees
        capital = contracts * ask + fees
        gid = sub["game_id"].astype(str).to_numpy()
        dt = sub["date"].astype(str).to_numpy()
        rb = boot_cluster_ratio(profit, capital, gid)
        rb_d = boot_cluster_ratio(profit, capital, dt, seed=SEED + 31)
        n = len(sub)
        return {
            "label": label, "sport": sport, "market": market, "n": int(n),
            "n_games": int(len(set(gid))), "n_dates": int(len(set(dt))),
            "hit_rate": float(np.mean(y)), "mean_ask": float(np.mean(ask)),
            "mean_gap": float(np.mean(sub["gap"])) if "gap" in sub.columns else None,
            "roi_post_fee": rb["roi"], "ci_low_gid": rb["lo"], "ci_high_gid": rb["hi"],
            "p_le0_gid": rb["p_le0"],
            "ci_low_date": rb_d["lo"], "ci_high_date": rb_d["hi"], "p_le0_date": rb_d["p_le0"],
            "profit_usd": rb["profit"], "capital_usd": rb["capital"],
            "fees_usd": float(fees.sum()),
            "formal_ok": bool(n >= 50),
        }
    if len(fb) > 0:
        for t in sorted(set(THRESH_GRID + [best_t])):
            s = fb[fb["gap"] >= t]
            if len(s) == 0:
                continue
            r = eval_roi(s, f"gap_ge_{t}")
            if r:
                roi_cells.append(r)
                roi_tests.append({
                    "test_id": f"f3_roi_yes_thr_{t}", "family": "f3_roi_yes",
                    "fold": "F3", "sport": "ALL", "market": "ALL", "metric": "roi_post_fee",
                    "threshold": t, "n": r["n"], "n_games": r["n_games"], "n_dates": r["n_dates"],
                    "effect": r["roi_post_fee"], "ci_low": r["ci_low_gid"], "ci_high": r["ci_high_gid"],
                    "ci_low_date": r["ci_low_date"], "ci_high_date": r["ci_high_date"],
                    "p_value": r["p_le0_gid"], "formal_ok": r["formal_ok"],
                    "hit_rate": r["hit_rate"], "mean_ask": r["mean_ask"],
                    "profit_usd": r["profit_usd"], "capital_usd": r["capital_usd"]})
        # selected threshold per cell
        sel = fb[fb["gap"] >= best_t]
        for sport in sorted(fb["sport"].unique()):
            for market in sorted(fb["market"].unique()):
                s2 = sel[(sel["sport"] == sport) & (sel["market"] == market)]
                if len(s2) == 0:
                    continue
                r = eval_roi(s2, f"gap_ge_{best_t}", sport=sport, market=market)
                if r:
                    roi_cells.append(r)
                    roi_tests.append({
                        "test_id": f"f3_roi_yes_sel_{sport}_{market}", "family": "f3_roi_yes",
                        "fold": "F3", "sport": sport, "market": market, "metric": "roi_post_fee",
                        "threshold": best_t, "n": r["n"], "n_games": r["n_games"], "n_dates": r["n_dates"],
                        "effect": r["roi_post_fee"], "ci_low": r["ci_low_gid"], "ci_high": r["ci_high_gid"],
                        "ci_low_date": r["ci_low_date"], "ci_high_date": r["ci_high_date"],
                        "p_value": r["p_le0_gid"], "formal_ok": r["formal_ok"],
                        "hit_rate": r["hit_rate"], "mean_ask": r["mean_ask"],
                        "profit_usd": r["profit_usd"], "capital_usd": r["capital_usd"]})
    tests.extend(f3_tests)
    tests.extend(roi_tests)

    # multiplicity across every formal test
    for i, t in enumerate(tests):
        if "test_id" not in t:
            t["test_id"] = f"test_{i}"
    pv = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in tests], float)
    # for tests with multiple metrics keep each split already; ensure unique ids
    seen = set()
    for i, t in enumerate(tests):
        tid = t["test_id"]
        if tid in seen:
            tid = f"{tid}_{i}"
            t["test_id"] = tid
        seen.add(tid)
    qbh = bh_adjust(pv)
    qholm = holm_adjust(pv)
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["q_holm"] = float(qholm[i]) if np.isfinite(qholm[i]) else None
        t["pass_bh"] = bool(np.isfinite(qbh[i]) and qbh[i] <= 0.05)
        t["pass_holm"] = bool(np.isfinite(qholm[i]) and qholm[i] <= 0.05)
    pass_bh = sum(1 for t in tests if t.get("pass_bh"))
    pass_holm = sum(1 for t in tests if t.get("pass_holm"))
    log(f"tests={len(tests)} BH<=0.05={pass_bh} Holm<=0.05={pass_holm}")

    # F3 summaries / timing
    f3_summary = {}
    if len(f3) > 0:
        f3_summary = {
            "matched_rungs_all": int(len(f3)),
            "matched_rungs_band": int(len(fb)),
            "by_sport_market": {f"{sp}_{mk}": {"n_all": int(len(g)),
                                                "n_band": int(g["ask"].between(BAND_LO, BAND_HI).sum()),
                                                "n_results_outcome": int((g["outcome_source"] == "results").sum()),
                                                "n_box_outcome": int((g["outcome_source"] == "box").sum())}
                                 for (sp, mk), g in f3.groupby(["sport", "market"])},
            "gap_summary": {"mean": float(f3["gap"].mean()), "median": float(f3["gap"].median()),
                            "sd": float(f3["gap"].std()), "frac_positive": float((f3["gap"] > 0).mean())},
            "timing": {"kalshi_minutes_to_tip_median": float(f3["minutes_to_tip"].median()),
                       "kalshi_minutes_to_tip_q10": float(f3["minutes_to_tip"].quantile(0.1)),
                       "kalshi_minutes_to_tip_q90": float(f3["minutes_to_tip"].quantile(0.9)),
                       "event_match_time_diff_min_median": float(f3["time_diff_min"].median())},
            "event_match_log": dict(match_log),
            "sharp_book_lead_min_median": timing,
            "delta_brier_overall": float(np.mean((fb["p_sharp"] - fb["y"]) ** 2 - (fb["mid"] - fb["y"]) ** 2)) if len(fb) else None,
        }
    else:
        f3_summary = {"matched_rungs_all": 0, "matched_rungs_band": 0}

    # coverage of Kalshi panel (panel-level)
    kp_cov = {
        "n_latest_valid_tickers": int(len(kp)),
        "n_outcome_known": int(kp["y_outcome"].notna().sum()),
        "n_et_dates": int(kp["game_date_pt"].nunique()),
        "by_source": kp.groupby("outcome_source").size().to_dict(),
        "by_sport_market": {f"{sp}_{mk}": int(len(g)) for (sp, mk), g in kp.groupby(["sport_name", "k_market"])},
    }

    # write compact OOS preds CSV (primary F3 slice for frozen evaluator/blind)
    preds = fb.copy() if len(fb) >= 50 else f3.copy()
    if len(preds) > 0:
        preds_out = pd.DataFrame({
            "outcome": preds["y"].astype(int).to_numpy(),
            "p_market": preds["mid"].astype(float).to_numpy(),
            "p_model": preds["p_sharp"].astype(float).to_numpy(),
            "kalshi_mid": preds["mid"].astype(float).to_numpy(),
            "ask": preds["ask"].astype(float).to_numpy(),
            "date": preds["date"].astype(str).to_numpy(),
            "gid": preds["game_id"].astype(str).to_numpy(),
            "fold": "F3",
            "sport": preds["sport"].astype(str).to_numpy(),
            "market": preds["market"].astype(str).to_numpy(),
            "event_id": preds["event_id"].astype(str).to_numpy(),
            "event_ticker": preds["event_ticker"].astype(str).to_numpy(),
            "line": preds["line"].astype(float).to_numpy(),
            "gap": preds["gap"].astype(float).to_numpy(),
            "side": preds["side"].astype(str).to_numpy(),
            "outcome_source": preds["outcome_source"].astype(str).to_numpy(),
        })
        preds_out.to_csv(OUT / "f3_oos_preds.csv", index=False)
        log(f"wrote f3_oos_preds.csv rows={len(preds_out):,}")

    if len(hb) > 0:
        hb_out = pd.DataFrame({
            "outcome": hb["y"].astype(int).to_numpy(),
            "p_market": hb["p_cons"].astype(float).to_numpy(),
            "p_model": hb["p_smooth_loo"].astype(float).to_numpy(),
            "kalshi_mid": np.nan,
            "ask": np.nan,
            "date": hb["slate_date"].astype(str).to_numpy(),
            "gid": hb["event_id"].astype(str).to_numpy(),
            "fold": hb["season"].astype(str).to_numpy(),
            "sport": hb["sport"].astype(str).to_numpy(),
            "market": hb["market"].astype(str).to_numpy(),
            "event_id": hb["event_id"].astype(str).to_numpy(),
            "line": hb["k"].astype(float).to_numpy(),
            "side": hb["side"].astype(str).to_numpy(),
            "p_raw_med": hb["p_raw_med"].astype(float).to_numpy(),
        })
        hb_out.to_csv(OUT / "hist_oos_preds.csv", index=False)
        log(f"wrote hist_oos_preds.csv rows={len(hb_out):,}")

    result = {
        "study_id": "FBQ-782",
        "sharp_shape_summary": shape,
        "sharp_timing_book_lead_min_median": timing,
        "historical_coverage": {
            "rungs_total": int(len(hist)),
            "fit_ladders": int(hist[hist["fit_ok"]][["event_id", "market", "team"]].drop_duplicates().shape[0]),
            "with_outcomes_by_sport_market": {
                f"{SPORT_UPPER[sp]}_{mk}": int(len(g))
                for (sp, mk), g in hist[np.isfinite(hist["y"])].groupby(["sport", "market"])
            },
            "inconclusive_notes": [
                "F1 (2024-25) has no 2023-24 Odds API close_alts training season (data starts 2024-10); within-ladder fit uses no outcome training.",
                "NBA historical game totals outcomes unavailable (fs_nba_base player-point sums undercount bench: mean 200.7 vs ~220); NBA total cells excluded rather than substituted.",
                "NHL historical F1/F2 game outcomes unavailable (no consolidated local NHL score table for 2024-25/2025-26); excluded rather than substituted.",
                "NCAAB F2 close_alts absent (close_alts only 2024-11/12); NCAAB F2 INCONCLUSIVE.",
            ],
        },
        "hist_band_rows": int(len(hb)),
        "hist_cells": hist_cells,
        "threshold_selection": {
            "selected_threshold": best_t, "selected_f1_roi_diag_pre_fee": best_roi,
            "grid": thresh_table, "f2_diag_roi": hist_roi_diag,
        },
        "feature_discovery": feature_rows,
        "f3_panel_coverage": kp_cov,
        "f3_summary": f3_summary,
        "f3_cells": f3_cells,
        "f3_roi_cells": roi_cells,
        "tests": tests,
        "multiplicity": {
            "n_tests": int(len(tests)),
            "pass_bh_0.05": int(pass_bh),
            "pass_holm_0.05": int(pass_holm),
            "n_formal_ok": int(sum(1 for t in tests if t.get("formal_ok"))),
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "maker_roi_claim": False,
            "et_slate_date_joins": True,
            "kalshi_fee_formula": "ceil(7 * contracts * p * (1-p) * 100)/100",
            "ask_spread_filter_max": 0.05,
            "target_band": [BAND_LO, BAND_HI],
        },
    }
    with open(OUT / "result.json", "w") as f:
        json.dump(sanitize(result), f, indent=1)
    log("worker done")


if __name__ == "__main__":
    main()
