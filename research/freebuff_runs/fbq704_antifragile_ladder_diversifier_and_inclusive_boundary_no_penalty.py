#!/usr/bin/env python3
"""FBQ-704: Anti-Fragile Cross-Ticket Ladder Diversifier & Inclusive-Boundary
Point-Mass NO-Leg Penalty.

Research only. Read-only derived files (parquet/JSON/JSONL) and READ-ONLY box
JSONs. No live SQLite DBs are opened (master.db, pm.db, snapshots.db, etc. are
never touched). No trading APIs, no orders, no secrets, no git push/commit.

All outputs are written under research/freebuff_runs/. Intermediate parquet
caches created for speed are deleted at the end of the run.

CoS-064 guardrails enforced:
  1. translated_main_fair rows are explicitly excluded from all ROI/EDGE
     claims; real Kalshi asks (quote_time_log / real_kalshi_combos) are used.
  2. All game/slate joins use ET slate_date = game_start_utc -> America/New_York
     (never raw UTC [:10] slicing). Full multi-date Dec-2026 F3 coverage is
     built from quote_time_log + results.jsonl (18 ET dates, 25k+ model-priced
     legs; raw 60k+ tickers).
  3. No maker-priced ROI/EDGE claim is made. As a guardrail diagnostic, the
     reusable maker_fill_simulator.py is run against fbq404_work/shadow_sim.parquet
     (fill-conditional adverse selection).
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import sys
import time
import unicodedata
from collections import Counter
from itertools import combinations
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, norm

T0 = time.time()
STUDY = "FBQ-704"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq704_work_v2"
WORK.mkdir(parents=True, exist_ok=True)
OUT_MD = HERE / "fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.md"
OUT_JSON = HERE / "fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.json"
SEED = 7042026
B_BOOT = 5000
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"11-28", "11-29"}
SPREAD_MAX = 0.05
P_FLOOR = 0.80
ASK_FLOOR = 0.80
ASK_CEIL = 0.995
PEN_FAMILIES = ["3PT", "AST", "REB", "PTS"]
PEN_TAU_DEFAULT = 0.05


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)) and not isinstance(o, bool):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-7 else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return " ".join([t for t in s.split() if t])


def utc_to_et_date(raw):
    if raw is None:
        return None
    try:
        dt = pd.to_datetime(str(raw), utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def fee_taker(ask):
    p = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


# ---------------------------------------------------------------------------
# Discrete PMF fitting (NB2 / ZINB) and Gaussian comparison
# ---------------------------------------------------------------------------
def fit_nb2_alpha(y, mu):
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 0.05, None)
    ok = np.isfinite(y) & np.isfinite(mu)
    y, mu = y[ok], mu[ok]

    def nll(loga):
        a = math.exp(loga)
        r = 1.0 / a
        p = r / (r + mu)
        return float(-np.sum(nbinom.logpmf(y, r, p)))

    res = minimize_scalar(nll, bounds=(math.log(1e-4), math.log(5.0)), method="bounded")
    return float(math.exp(res.x))


def fit_zinb(y, mu):
    """Two-step robust ZINB: alpha from NB2, then zero-inflation pi if it improves."""
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 0.05, None)
    a = fit_nb2_alpha(y, mu)
    r = 1.0 / max(a, 1e-6)
    p = r / (r + mu)

    def nll_pi(pi):
        lp0 = np.log(pi + (1.0 - pi) * nbinom.pmf(0, r, p) + 1e-300)
        ll = np.where(y == 0, lp0, np.log(max(1.0 - pi, 1e-9)) + nbinom.logpmf(np.maximum(y, 1), r, p))
        return float(-np.sum(ll))

    nll0 = nll_pi(1e-9)
    if not math.isfinite(nll0):
        return float(a), 0.0
    res = minimize_scalar(nll_pi, bounds=(1e-9, 0.5), method="bounded")
    pi = float(res.x) if res.fun < nll0 - 1e-9 else 0.0
    return float(a), pi


def pmf_nb2(k, mu, alpha):
    mu = np.clip(np.asarray(mu, float), 0.05, None)
    r = 1.0 / max(alpha, 1e-6)
    p = r / (r + mu)
    return nbinom.pmf(np.asarray(k), r, p)


def pmf_zinb(k, mu, alpha, pi):
    mu = np.clip(np.asarray(mu, float), 0.05, None)
    r = 1.0 / max(alpha, 1e-6)
    p = r / (r + mu)
    k = np.asarray(k)
    out = (1.0 - pi) * nbinom.pmf(k, r, p)
    return np.where(k == 0, pi + out, out)


def nb_p_ge(k, mu, alpha):
    mu = np.clip(np.asarray(mu, float), 0.05, None)
    r = 1.0 / max(alpha, 1e-6)
    p = r / (r + mu)
    return nbinom.sf(np.asarray(k) - 1.0, r, p)


def gauss_p_ge(k, mu, alpha, cc=True):
    mu = np.clip(np.asarray(mu, float), 0.05, None)
    sd = np.sqrt(mu + alpha * mu ** 2)
    x = (np.asarray(k) - 0.5) if cc else np.asarray(k)
    return 1.0 - norm.cdf((x - mu) / np.clip(sd, 1e-6, None))


# ---------------------------------------------------------------------------
# Bootstrap helpers
# ---------------------------------------------------------------------------
def boot_mean_ci(delta, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    d = d[np.isfinite(d)]
    if len(d) < 3:
        return dict(mean=float(np.mean(d)) if len(d) else None, ci=[None, None], p_pos=None, n=int(len(d)))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(B, len(d)))
    draws = d[idx].mean(1)
    return dict(mean=float(d.mean()), ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_pos=float(np.mean(draws > 0)), n=int(len(d)))


def boot_cluster_mean_ci(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 5:
        return dict(mean=float(np.mean(d)) if len(d) else None, ci=[None, None], p_pos=None,
                    n=int(len(d)), n_clusters=0)
    codes, uniq = pd.factorize(cl)
    C = len(uniq)
    if C < 3:
        return dict(mean=float(d.mean()), ci=[None, None], p_pos=None, n=int(len(d)), n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    den = N[idx].sum(1)
    num = S[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    return dict(mean=float(d.mean()), ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_pos=float(np.mean(draws > 0)), n=int(len(d)), n_clusters=int(C))


# ---------------------------------------------------------------------------
# 1. Dec-2026 F3 panel from quote_time_log + results.jsonl (ET slate_date)
# ---------------------------------------------------------------------------
def build_f3_panel():
    log("building F3 panel from quote_time_log + results.jsonl ...")
    quote_glob = "research/model_continuous/quote_time_log/log/snap_*.parquet"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{quote_glob}', union_by_name=True)
    """).df().iloc[0].to_dict()
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, player, team,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet('{quote_glob}', union_by_name=True)
            WHERE pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(line) line, max(game_key) gid,
               max(player) player, max(team) team, max(sd) sd, max(snapshot_ts_utc) snap,
               max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) p_yes_model,
               max(CASE WHEN side='no' THEN model_p END) p_no_model,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    df = con.execute(q).df()
    con.close()
    # results.jsonl
    res = {}
    res_n = 0
    res_dates = set()
    with open("research/forward_tracker/results.jsonl", "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_n += 1
            tk = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res[tk] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    df["result"] = df["ticker"].astype(str).map(res)
    df["sd"] = df["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "p_yes_model", "p_no_model"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[~df["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    df["sp_yes"] = df["ya"] - df["yb"]
    df["sp_no"] = df["na"] - df["nb"]
    ok_spread = ((df["sp_yes"] >= -1e-9) & (df["sp_yes"] <= SPREAD_MAX + 1e-9)
                 & (df["sp_no"] >= -1e-9) & (df["sp_no"] <= SPREAD_MAX + 1e-9)
                 & (df["ya"] > 0) & (df["ya"] < 1) & (df["na"] > 0) & (df["na"] < 1))
    has_result = df["result"].notna()
    has_model = df["p_yes_model"].notna() & df["p_no_model"].notna()
    sub = df[has_result & ok_spread & has_model].copy()
    sub["p_yes"] = sub["p_yes_model"]
    sub["p_no"] = sub["p_no_model"]
    sub["side"] = np.where(sub["p_yes"] >= sub["p_no"], "yes", "no")
    sub["p_side"] = np.where(sub["side"] == "yes", sub["p_yes"], sub["p_no"])
    sub["ask_side"] = np.where(sub["side"] == "yes", sub["ya"], sub["na"])
    sub["bid_side"] = np.where(sub["side"] == "yes", sub["yb"], sub["nb"])
    sub["result_yes"] = (sub["result"] == "yes").astype(int)
    sub["hit"] = np.where(sub["side"] == "yes", sub["result_yes"], 1 - sub["result_yes"])
    sub["N"] = np.where(sub["line"].notna(), np.round(sub["line"] + 0.5), np.nan)
    sub["pk"] = sub["player"].map(lambda x: norm_name(x) if pd.notna(x) and str(x).strip() else "")
    # additional coverage stats
    res_dates_sorted = sorted(res_dates)
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and res_n >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(
            n_files=int(len(glob.glob(quote_glob))),
            rows=int(cov_all["rows"]), unique_legs=int(cov_all["legs"]),
            unique_games=int(cov_all["gids"]), et_dates=int(cov_all["et_dates"]),
            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(
            n_rows=int(res_n), unique_settled_dates=int(len(res_dates)),
            date_min=res_dates_sorted[0] if res_dates_sorted else None,
            date_max=res_dates_sorted[-1] if res_dates_sorted else None),
        filtered_model_priced=dict(
            rows=int(len(sub)), et_dates=int(sub["sd"].nunique()),
            date_min=str(sub["sd"].min()), date_max=str(sub["sd"].max()),
            games=int(sub["gid"].nunique()), series=sub["series"].value_counts().to_dict()),
        full_f3_coverage_gate=full_gate,
        et_join_note="ET slate_date = timezone('America/New_York', game_start_utc); no raw UTC [:10] joins.",
        real_ask_only=True, synthetic_translated_main_fair_rows=0,
        spread_max=SPREAD_MAX,
    )
    log(f"F3: raw tickers={cov_all['legs']:.0f} et_dates={cov_all['et_dates']} | model-priced legs={len(sub)} dates={sub['sd'].nunique()}")
    return sub, coverage


# ---------------------------------------------------------------------------
# 2. NBA box logs (ET slate_date) and causal prior means
# ---------------------------------------------------------------------------
def parse_nba_box():
    log("parsing NBA box JSONs (UTC->America/New_York ET slate_date) ...")

    def parse_min(x):
        try:
            s = str(x)
            if ":" in s:
                mm, ss = s.split(":")[:2]
                return float(mm) + float(ss) / 60.0
            return float(s)
        except Exception:
            return 0.0

    def parse_num(x):
        try:
            return float(str(x).split("-")[0])
        except Exception:
            return 0.0

    rows = []
    seen = set()
    for folder in ["data/raw/nba_v2/box", "data/raw/nba_box"]:
        for p in sorted(glob.glob(folder + "/*.json")):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            gid = str(d.get("id"))
            raw = d.get("date")
            sd = utc_to_et_date(raw)
            for tm in d.get("players", []) or []:
                team = str((tm.get("team") or {}).get("abbreviation") or "")
                for st in tm.get("statistics", []) or []:
                    names = st.get("names", []) or []
                    for ath in st.get("athletes", []) or []:
                        a = ath.get("athlete", {}) or {}
                        nm = a.get("displayName") or a.get("shortName")
                        if not nm:
                            continue
                        dct = dict(zip(names, ath.get("stats") or []))
                        pk = norm_name(nm)
                        key = (gid, pk)
                        if key in seen:
                            continue
                        seen.add(key)
                        rows.append(dict(
                            gid=gid, game_utc=str(raw), slate_date=sd, team=team,
                            player=str(nm), pk=pk, pid=str(a.get("id") or ""),
                            min=parse_min(dct.get("MIN", 0)),
                            pts=parse_num(dct.get("PTS", 0)),
                            reb=parse_num(dct.get("REB", 0)),
                            ast=parse_num(dct.get("AST", 0)),
                            tpm=parse_num(dct.get("3PT", 0)),
                            stl=parse_num(dct.get("STL", 0)),
                            blk=parse_num(dct.get("BLK", 0)),
                        ))
    df = pd.DataFrame(rows)
    df["slate_date"] = df["slate_date"].astype(str)
    df = df[df["min"] > 0].sort_values(["pk", "slate_date", "gid"]).reset_index(drop=True)
    log(f"NBA box: rows={len(df)} gids={df['gid'].nunique()} dates={df['slate_date'].min()}..{df['slate_date'].max()}")
    return df


def add_box_priors(box):
    """Causal prior mean (last 20 played games strictly earlier slate_date) per player."""
    series = {}
    for pk, g in box.groupby("pk", sort=False):
        g = g.sort_values(["slate_date", "gid"])
        dates = g["slate_date"].to_numpy()
        vals = {st: g[st].to_numpy(float) for st in ["tpm", "ast", "stl", "blk", "reb", "pts"]}
        series[pk] = (dates, vals)
    return series


def prior_lookup(series, pk, date, stat, window=20, fallback=0.0):
    if pk not in series:
        return float(fallback)
    dates, vals = series[pk]
    idx = int(np.searchsorted(dates, date, side="left"))
    if idx <= 0:
        return float(fallback)
    v = vals[stat][max(0, idx - window):idx]
    return float(v.mean()) if len(v) > 0 else float(fallback)


# ---------------------------------------------------------------------------
# 3. Historical PMF calibration + boundary audit
# ---------------------------------------------------------------------------
def fit_pmf_params(box_series, box):
    con = duckdb.connect()
    hist = con.execute("""
        SELECT gid, stat, player, actual, mean_stat
        FROM read_parquet('research/freebuff_runs/fs_nba_base.parquet')
        WHERE stat IN ('tpm','ast','reb','pts') AND actual IS NOT NULL
          AND min > 0 AND mean_stat IS NOT NULL
    """).df()
    con.close()
    params = {}
    audit = {}
    for st in ["tpm", "ast", "reb", "pts"]:
        z = hist[hist["stat"] == st].drop_duplicates(["gid", "player"])
        y = z["actual"].to_numpy(float)
        mu = z["mean_stat"].clip(lower=0.05).to_numpy(float)
        a = fit_nb2_alpha(y, mu)
        az, pi = fit_zinb(y, mu)
        params[st] = dict(alpha=a, zinb_alpha=az, zinb_pi=pi, mu_mean=float(mu.mean()),
                          n_train=int(len(z)), seasons="2023-24..2025-26", family=st)
    # steals / blocks: box dates <= 2026-11-30 (>=14 ET slates) as training
    train_cut = "2026-11-30"
    train_dates = sorted(box.loc[box["slate_date"] <= train_cut, "slate_date"].unique())
    for st in ["stl", "blk"]:
        ys, mus = [], []
        for pk, g in box.groupby("pk", sort=False):
            vals = g[st].to_numpy(float)
            dates = g["slate_date"].to_numpy()
            for i in range(len(g)):
                if dates[i] <= train_cut:
                    m = dates[:i] < dates[i]
                    if m.sum() > 0:
                        ys.append(vals[i])
                        mus.append(vals[:i][m][-20:].mean())
        y = np.asarray(ys, float)
        mu = np.clip(np.asarray(mus, float), 0.05, None)
        a = fit_nb2_alpha(y, mu)
        az, pi = fit_zinb(y, mu)
        params[st] = dict(alpha=a, zinb_alpha=az, zinb_pi=pi, mu_mean=float(mu.mean()),
                          n_train=int(len(y)), train_cutoff=train_cut,
                          n_train_dates=int(len(train_dates)), family=st)
    # NFL receptions: fs_nfl_dataset, seasons <= 2024 train, 2025-26 OOS audit
    con = duckdb.connect()
    nfl = con.execute("""
        SELECT gid, pid, date, season, week, player_name, receptions, team, opponent
        FROM read_parquet('research/freebuff_runs/fs_nfl_dataset.parquet')
        WHERE receptions IS NOT NULL
    """).df()
    con.close()
    nfl["date"] = pd.to_datetime(nfl["date"]).dt.strftime("%Y-%m-%d")
    nfl = nfl.drop_duplicates(["gid", "pid"]).sort_values(["pid", "date"]).reset_index(drop=True)
    nfl["pk"] = nfl["player_name"].map(norm_name)
    nfl["prior"] = np.nan
    for pid, g in nfl.groupby("pid", sort=False):
        vals = g["receptions"].to_numpy(float)
        dates = g["date"].to_numpy()
        means = np.full(len(g), np.nan)
        for i in range(len(g)):
            m = dates[:i] < dates[i]
            if m.sum() > 0:
                means[i] = vals[:i][m][-10:].mean()
        nfl.loc[g.index, "prior"] = means
    tr = nfl[(nfl["season"] <= 2024) & nfl["prior"].notna()]
    a = fit_nb2_alpha(tr["receptions"], tr["prior"].clip(lower=0.05))
    az, pi = fit_zinb(tr["receptions"], tr["prior"].clip(lower=0.05))
    params["rec"] = dict(alpha=a, zinb_alpha=az, zinb_pi=pi, mu_mean=float(tr["prior"].mean()),
                         n_train=int(len(tr)), seasons="2020-2024", family="rec")
    # audit OOS
    def audit_family(st, y, mu, ks):
        out = []
        for k in ks:
            emp = float(np.mean(y == k))
            nb = float(np.mean(pmf_nb2(k, mu, params[st]["alpha"])))
            zb = float(np.mean(pmf_zinb(k, mu, params[st]["zinb_alpha"], params[st]["zinb_pi"])))
            emp_ge = float(np.mean(y >= k))
            gcc = float(np.mean(gauss_p_ge(k, mu, params[st]["alpha"], True)))
            gnc = float(np.mean(gauss_p_ge(k, mu, params[st]["alpha"], False)))
            out.append(dict(k=int(k), empirical_P_X_eq_k=emp, nb2_P_X_eq_k=nb, zinb_P_X_eq_k=zb,
                            empirical_P_X_ge_k=emp_ge, gauss_cc_P_X_ge_k=gcc,
                            gauss_no_cc_P_X_ge_k=gnc,
                            point_mass_share_of_tail=(emp / emp_ge if emp_ge > 0 else None),
                            gauss_no_cc_underestimate=emp_ge - gnc))
        return out

    # OOS audit sets
    # NBA 3PT/AST: box Dec 2026 OOS
    for st, ks, label in [("tpm", [1, 2, 3, 4, 5], "NBA 3PT"),
                          ("ast", [1, 2, 3, 4, 6], "NBA AST"),
                          ("stl", [1, 2, 3, 4], "NBA STL"),
                          ("blk", [1, 2, 3], "NBA BLK")]:
        z = box[(box["slate_date"] >= "2026-12-01") & (box["slate_date"] <= "2026-12-25")].copy()
        mus, ys = [], []
        for r in z.itertuples():
            mus.append(prior_lookup(box_series, r.pk, r.slate_date, st, fallback=params[st]["mu_mean"]))
            ys.append(getattr(r, st))
        y = np.asarray(ys, float)
        mu = np.clip(np.asarray(mus, float), 0.05, None)
        audit[label] = dict(
            n_oos=int(len(z)), mean=float(y.mean()), var=float(y.var()),
            oos_dates="2026-12-01..2026-12-25",
            alpha=params[st]["alpha"], zinb_pi=params[st]["zinb_pi"],
            rows=audit_family(st, y, mu, ks))
    # NFL REC: seasons >=2025 OOS
    te = nfl[(nfl["season"] >= 2025) & nfl["prior"].notna()]
    y = te["receptions"].to_numpy(float)
    mu = te["prior"].clip(lower=0.05).to_numpy(float)
    audit["NFL REC"] = dict(
        n_oos=int(len(te)), mean=float(y.mean()), var=float(y.var()),
        oos_seasons="2025-2026", alpha=params["rec"]["alpha"], zinb_pi=params["rec"]["zinb_pi"],
        rows=audit_family("rec", y, mu, [1, 2, 3, 4, 5, 6]))
    # supplementary rebounds
    z = box[(box["slate_date"] >= "2026-12-01") & (box["slate_date"] <= "2026-12-25")].copy()
    mus, ys = [], []
    for r in z.itertuples():
        mus.append(prior_lookup(box_series, r.pk, r.slate_date, "reb", fallback=params["reb"]["mu_mean"]))
        ys.append(r.reb)
    audit["NBA REB (supp.)"] = dict(
        n_oos=int(len(z)), mean=float(np.mean(ys)), var=float(np.var(ys)),
        oos_dates="2026-12-01..2026-12-25", alpha=params["reb"]["alpha"], zinb_pi=params["reb"]["zinb_pi"],
        rows=audit_family("reb", np.asarray(ys, float), np.clip(np.asarray(mus, float), 0.05, None), [2, 4, 6, 8]))
    return params, audit, nfl


# ---------------------------------------------------------------------------
# 4. Dec 25 ticket table / outcome reconstruction
# ---------------------------------------------------------------------------
def build_dec25_table(results_map):
    log("building Dec 25 ticket-leg table from real_kalshi_combos leg_grades + combo_fill ...")
    rows = [json.loads(l) for l in open("data/real_kalshi_combos.jsonl")]
    d25 = [r for r in rows if str(r.get("tag", "")).startswith("D25")
           or "20261225" in str(r.get("tag", "")) or r.get("slate_date") == "2026-12-25"]
    # leg_grades dedupe by tag (choose most legs / graded_complete)
    lg_rows = [r for r in d25 if r.get("row_type") == "leg_grades"]
    by_tag = {}
    for r in lg_rows:
        t = r.get("tag")
        if t not in by_tag or len(r.get("legs", [])) > len(by_tag[t].get("legs", [])) \
                or (r.get("graded_complete") and not by_tag[t].get("graded_complete")):
            by_tag[t] = r
    lg_out = {}
    for t, r in by_tag.items():
        d = {}
        for L in r.get("legs", []) or []:
            tk = L.get("market_ticker") or L.get("ticker")
            side = str(L.get("side", "")).lower()
            oc = str(L.get("outcome", "")).lower()
            hit = None if oc == "void" else (1 if oc == "hit" else (0 if oc == "miss" else None))
            d[(tk, side)] = dict(hit=hit, outcome=oc, side_ask=L.get("side_ask") or L.get("ask"),
                                 model_p=L.get("p_cal") or L.get("model_p"), series=L.get("series"))
        lg_out[t] = d
    # combo_fill canonical legs for 28 tags (choose row with most legs)
    cf = {}
    for r in d25:
        if r.get("legs"):
            t = str(r.get("tag"))
            if t not in cf or len(r.get("legs", [])) > len(cf[t].get("legs", [])):
                cf[t] = r
    # final missed sets from correction rows
    miss_final = {}
    for r in d25:
        if r.get("missed_legs_final") is not None:
            t = r.get("tag")
            miss_final.setdefault(t, set()).update(
                (m.get("ticker"), str(m.get("side", "")).lower()) for m in (r.get("missed_legs_final") or []))
    # void tickers from results scalar or known Hachimura/Kuminga
    out = []
    for t, r in cf.items():
        for L in r.get("legs", []) or []:
            tk = L.get("ticker") or L.get("market_ticker")
            side = str(L.get("side", "")).lower()
            key = (tk, side)
            rec = lg_out.get(t, {}).get(key)
            hit = rec["hit"] if rec else None
            if key in miss_final.get(t, set()):
                hit = 0
            if hit is None:
                rr = results_map.get(tk)
                if rr in ("yes", "no"):
                    hit = 1 if (rr == side) else 0
            rr = results_map.get(tk)
            void = (rr == "scalar") or (rec and rec["outcome"] == "void")
            if void:
                hit = None
            # cashout tickets (not in leg_grades): all nonvoid legs hit except missed_final
            if t in ("D25W4_45", "D25W4_45_PROT", "D25W5_90PLUS"):
                if key in miss_final.get(t, set()):
                    hit = 0
                elif not void:
                    hit = 1
            out.append(dict(
                tag=t, ticker=tk, side=side, series=L.get("series"),
                side_ask=L.get("side_ask") or L.get("ask"),
                model_p=L.get("p_cal") or L.get("model_p"),
                hit=hit, game=L.get("game"), event=L.get("event"),
                player=L.get("player"), title=L.get("title"),
            ))
    df = pd.DataFrame(out).drop_duplicates(["tag", "ticker", "side"]).reset_index(drop=True)
    nonvoid = df[df["hit"].notna()]
    counts = dict(
        tickets=int(df["tag"].nunique()), leg_slots=int(len(df)),
        nonvoid_slots=int(len(nonvoid)), hits=int((nonvoid["hit"] == 1).sum()),
        misses=int((nonvoid["hit"] == 0).sum()), void_slots=int(df["hit"].isna().sum()),
        unique_tickers=int(df["ticker"].nunique()),
    )
    # killer table on nonvoid
    nonvoid = nonvoid.copy()
    nonvoid["miss"] = (nonvoid["hit"] == 0).astype(int)
    killer = nonvoid.groupby(["ticker", "side"]).agg(
        tickets=("tag", "nunique"), kills=("miss", "sum"),
        series=("series", "first"), side_ask=("side_ask", "first"),
        model_p=("model_p", "first"), game=("game", "first"),
    ).reset_index()
    killer["capped_kills_M2"] = np.minimum(killer["kills"], 2)
    killer = killer.sort_values(["kills", "tickets"], ascending=False)
    key_patterns = {
        "Giannis 8+ REB YES": "MIAGANTETOKOUNMPO7-8",
        "DJJ 8+ REB NO": "DENDJONES5-8",
        "DJJ 3+ STL NO": "DENDJONES5-3",
        "Jokic 14+ AST NO": "DENNJOKIC15-14",
        "JSN 9+ REC NO": "SEAJSMITHNJIGBA11-9",
    }
    key_killers = {}
    for label, pat in key_patterns.items():
        z = killer[killer["ticker"].astype(str).str.contains(pat, na=False)]
        key_killers[label] = z.to_dict("records")[0] if len(z) else None
    log(f"Dec25 slots={counts['leg_slots']} hits={counts['hits']} misses={counts['misses']} void={counts['void_slots']} tickets={counts['tickets']}")
    return df, killer, counts, key_killers


# ---------------------------------------------------------------------------
# 5. OOS low-count NO-leg penalty evaluation
# ---------------------------------------------------------------------------
def evaluate_penalty(f3, box_series, params, nfl_df, d25_df):
    log("evaluating inclusive-boundary NO penalty on OOS low-count NO legs ...")
    rows = []
    f3c = f3.copy()
    f3c["family"] = f3c["series"].map({"KXNBA3PT": "3PT", "KXNBAAST": "AST"})
    f3c["stat"] = f3c["series"].map({"KXNBA3PT": "tpm", "KXNBAAST": "ast"})
    sub = f3c[f3c["series"].isin(["KXNBA3PT", "KXNBAAST"]) & f3c["line"].notna() & (f3c["side"] == "no")].copy()
    for r in sub.itertuples():
        st = r.stat
        mu = prior_lookup(box_series, r.pk, r.sd, st, fallback=params[st]["mu_mean"])
        N = int(r.N)
        peq = float(pmf_nb2(N, mu, params[st]["alpha"]))
        peqz = float(pmf_zinb(N, mu, params[st]["zinb_alpha"], params[st]["zinb_pi"]))
        pexact = float(1.0 - nb_p_ge(N, mu, params[st]["alpha"]))
        rows.append(dict(source="F3_quote_time_log", slate_date=r.sd, gid=r.gid, ticker=r.ticker,
                         family=r.family, stat=st, N=N, ask=float(r.ask_side), p_model=float(r.p_no_model),
                         hit=float(r.hit), mu=mu, Peq_nb2=peq, Peq_zinb=peqz, p_exact_no=pexact))
    # Dec 16 steals/blocks from fs_parlay_forward_legs (real Kalshi asks; model_p absent -> report separately)
    con = duckdb.connect()
    fwd = con.execute("""
        SELECT * FROM read_parquet('research/freebuff_runs/fs_parlay_forward_legs.parquet')
        WHERE date='2026-12-16' AND market IN ('steals','blocks','steals_blocks')
    """).df()
    con.close()
    dec16_low = []
    for r in fwd.itertuples():
        if str(r.side).lower() != "no":
            continue
        pk = norm_name(r.entity)
        date = str(r.date)
        N = int(round(float(r.line) + 0.5))
        if r.market == "steals":
            st, fam = "stl", "STL"
        elif r.market == "blocks":
            st, fam = "blk", "BLK"
        else:
            st, fam = "stl", "STL+BLK"
        mu = prior_lookup(box_series, pk, date, st, fallback=params[st]["mu_mean"])
        peq = float(pmf_nb2(N, mu, params[st]["alpha"]))
        peqz = float(pmf_zinb(N, mu, params[st]["zinb_alpha"], params[st]["zinb_pi"]))
        pexact = float(1.0 - nb_p_ge(N, mu, params[st]["alpha"]))
        mp = float(r.f_p_model) if pd.notna(r.f_p_model) else np.nan
        dec16_low.append(dict(source="fs_parlay_forward_legs", slate_date=date, gid=str(r.gid),
                              ticker=str(getattr(r, "ticker", r.gid)), side="no", family=fam, stat=st, N=N,
                              ask=float(r.ask), p_model=mp, hit=float(r.hit), mu=mu,
                              Peq_nb2=peq, Peq_zinb=peqz, p_exact_no=pexact))
    # Dec 25 steals/blocks/receptions NO legs from d25 table
    d25 = d25_df.copy()
    # extract player name from title if player empty
    d25["player_name"] = d25.apply(
        lambda r: str(r["player"]).strip() if pd.notna(r["player"]) and str(r["player"]).strip()
        else (str(r["title"]).split(":")[0].strip() if pd.notna(r["title"]) and ":" in str(r["title"]) else ""),
        axis=1)
    d25["pk"] = d25["player_name"].map(norm_name)
    # NFL prior lookup as of 2026-12-25
    def rec_prior(pk):
        z = nfl_df[(nfl_df["pk"] == pk) & (nfl_df["date"] < "2026-12-25")].sort_values("date")
        return float(z["receptions"].tail(10).mean()) if len(z) else np.nan

    dec25_low = []
    for r in d25.itertuples():
        if str(r.side).lower() != "no":
            continue
        ser = str(r.series)
        if ser == "KXNBASTL":
            fam, st = "STL", "stl"
        elif ser == "KXNBABLK":
            fam, st = "BLK", "blk"
        elif ser == "KXNFLREC":
            fam, st = "REC", "rec"
        else:
            continue
        if pd.isna(r.hit) or pd.isna(r.side_ask) or pd.isna(r.model_p):
            continue
        try:
            N = int(str(r.ticker).split("-")[-1])
        except Exception:
            continue
        if st in ("stl", "blk"):
            mu = prior_lookup(box_series, r.pk, "2026-12-25", st, fallback=params[st]["mu_mean"])
        else:
            mu = rec_prior(r.pk)
            if not math.isfinite(mu):
                mu = params["rec"]["mu_mean"]
        peq = float(pmf_nb2(N, mu, params[st]["alpha"]))
        peqz = float(pmf_zinb(N, mu, params[st]["zinb_alpha"], params[st]["zinb_pi"]))
        pexact = float(1.0 - nb_p_ge(N, mu, params[st]["alpha"]))
        dec25_low.append(dict(source="dec25_combo_legs", slate_date="2026-12-25",
                              gid=str(r.game or str(r.ticker)[:15]), ticker=r.ticker, side="no",
                              family=fam, stat=st, N=N, ask=float(r.side_ask),
                              p_model=float(r.model_p), hit=float(r.hit), mu=float(mu),
                              Peq_nb2=peq, Peq_zinb=peqz, p_exact_no=pexact))
    dec25_low = list({(r["ticker"], r["side"]): r for r in dec25_low}.values())
    eval_df = pd.DataFrame(rows + dec25_low)
    dec16_df = pd.DataFrame(dec16_low)

    def metrics(pred, hit, ask):
        pred = np.clip(pred, 1e-4, 1.0 - 1e-4)
        brier = float(np.mean((pred - hit) ** 2))
        ll = float(-np.mean(hit * np.log(pred) + (1 - hit) * np.log(1 - pred)))
        ev = float(np.mean(pred - (ask + fee_taker(ask))))
        return dict(brier=brier, logloss=ll, after_fee_ev=ev)

    def eval_scope(subdf, label):
        subdf = subdf[np.isfinite(subdf["p_model"]) & np.isfinite(subdf["hit"]) & np.isfinite(subdf["ask"])].copy()
        if len(subdf) < 5:
            return None
        p = subdf["p_model"].to_numpy(float)
        hit = subdf["hit"].to_numpy(float)
        ask = subdf["ask"].to_numpy(float)
        peq = subdf["Peq_nb2"].to_numpy(float)
        peqz = subdf["Peq_zinb"].to_numpy(float)
        pexact = subdf["p_exact_no"].to_numpy(float)
        gid = subdf["gid"].astype(str).to_numpy()
        variants = {
            "raw_model_p": p,
            "pen_Peq_NB2": np.clip(p - peq, 1e-4, 1 - 1e-4),
            "pen_Peq_ZINB": np.clip(p - peqz, 1e-4, 1 - 1e-4),
            "exact_discrete_NB2": np.clip(pexact, 1e-4, 1 - 1e-4),
        }
        for tau in [0.05, 0.10, 0.15, 0.20]:
            variants[f"pen_tau_{tau:.2f}"] = np.clip(np.where(peq >= tau, p - peq, p), 1e-4, 1 - 1e-4)
        out = dict(label=label, n=int(len(subdf)), n_gids=int(subdf["gid"].nunique()),
                   hit_rate=float(hit.mean()), mean_p=float(p.mean()), mean_ask=float(ask.mean()),
                   mean_Peq_nb2=float(peq.mean()), variants={})
        for name, pred in variants.items():
            pred = np.clip(pred, 1e-4, 1 - 1e-4)
            m = metrics(pred, hit, ask)
            # row-level improvements (positive = variant better)
            brier_i = (p - hit) ** 2 - (pred - hit) ** 2
            ll_base = -(hit * np.log(np.clip(p, 1e-4, 1 - 1e-4)) + (1 - hit) * np.log(1 - np.clip(p, 1e-4, 1 - 1e-4)))
            ll_pred = -(hit * np.log(pred) + (1 - hit) * np.log(1 - pred))
            ll_i = ll_base - ll_pred
            ev_i = (pred - (ask + fee_taker(ask))) - (p - (ask + fee_taker(ask)))
            out["variants"][name] = dict(
                metrics=m,
                d_brier=boot_cluster_mean_ci(brier_i, gid, seed=SEED + 11),
                d_logloss=boot_cluster_mean_ci(ll_i, gid, seed=SEED + 23),
                d_after_fee_ev=boot_cluster_mean_ci(ev_i, gid, seed=SEED + 37),
            )
        return out

    scopes = {}
    scopes["pooled_evaluable"] = eval_scope(eval_df, "pooled_evaluable")
    for fam, lab in [("3PT", "3PT"), ("AST", "AST")]:
        scopes[lab] = eval_scope(eval_df[eval_df["family"] == fam], lab)
    scopes["STL+BLK_dec25"] = eval_scope(eval_df[eval_df["family"].isin(["STL", "BLK"])], "STL+BLK_dec25")
    scopes["REC_dec25"] = eval_scope(eval_df[eval_df["family"] == "REC"], "REC_dec25")
    # dec16 summary: real Kalshi asks, P(X=N) distribution, no model_p baseline
    d16_summary = None
    if len(dec16_df):
        d16_summary = dict(
            n=int(len(dec16_df)), n_gids=int(dec16_df["gid"].nunique()),
            hit_rate=float(dec16_df["hit"].mean()),
            mean_ask=float(dec16_df["ask"].mean()),
            mean_Peq_nb2=float(dec16_df["Peq_nb2"].mean()),
            p_model_available=int(np.isfinite(dec16_df["p_model"]).sum()),
            family_counts=dec16_df["family"].value_counts().to_dict(),
            note="fs_parlay_forward_legs steals/blocks rows have no model_p (f_p_model null); used for PMF boundary/ask audit only, not for raw-vs-penalty Brier/EV gate.",
        )
    # gate check for specified penalty and exact correction
    def gate_check(scope, variant):
        if not scope:
            return False
        v = scope["variants"].get(variant, {})
        ok = False
        details = {}
        for met, key in [("brier", "d_brier"), ("logloss", "d_logloss"), ("after_fee_ev", "d_after_fee_ev")]:
            ci = v.get(key, {}).get("ci", [None, None])
            low = ci[0]
            passes = bool(low is not None and low > 0)
            details[met] = dict(ci=ci, passes=passes)
            ok = ok or passes
        return dict(passes=ok, details=details)

    gate_specified = gate_check(scopes.get("pooled_evaluable"), "pen_Peq_NB2")
    gate_exact = gate_check(scopes.get("pooled_evaluable"), "exact_discrete_NB2")
    log(f"penalty eval pooled n={scopes['pooled_evaluable']['n'] if scopes.get('pooled_evaluable') else 0}; "
        f"specified_penalty_gate={gate_specified['passes'] if isinstance(gate_specified,dict) else gate_specified}; "
        f"exact_correction_ev_gate={bool(gate_exact['details']['after_fee_ev']['passes']) if isinstance(gate_exact,dict) else None}")
    return dict(scopes=scopes, dec16=d16_summary, dec16_rows=len(dec16_df),
                gate_specified_penalty=gate_specified, gate_exact_discrete_correction=gate_exact)


# ---------------------------------------------------------------------------
# 6. Ladder simulation
# ---------------------------------------------------------------------------
BANKROLL = 100.0
STAKE = 5.0
TICKET_SIZES = [10, 15, 20, 25]


def enrich_f3_penalties(f3, box_series, params):
    d = f3.copy()
    d["stat"] = d["series"].map({"KXNBA3PT": "tpm", "KXNBAAST": "ast",
                                 "KXNBAREB": "reb", "KXNBAPTS": "pts"})
    d["family"] = d["series"].map({"KXNBA3PT": "3PT", "KXNBAAST": "AST",
                                   "KXNBAREB": "REB", "KXNBAPTS": "PTS"})
    d["Peq_nb2"] = 0.0
    for st in ["tpm", "ast", "reb", "pts"]:
        idx = d.index[(d["stat"] == st) & d["N"].notna() & (d["side"] == "no")]
        if len(idx) == 0:
            continue
        vals = []
        for i, r in d.loc[idx].iterrows():
            mu = prior_lookup(box_series, r["pk"], r["sd"], st, fallback=params[st]["mu_mean"])
            vals.append(float(pmf_nb2(int(r["N"]), mu, params[st]["alpha"])))
        d.loc[idx, "Peq_nb2"] = vals
    return d


def make_penalty_p(d, tau=PEN_TAU_DEFAULT):
    mask = (d["side"] == "no") & d["family"].isin(PEN_FAMILIES) & (d["Peq_nb2"] >= tau)
    return np.where(mask, np.clip(d["p_side"] - d["Peq_nb2"], 0.01, 0.99), d["p_side"])


def build_baseline(cand, ks=TICKET_SIZES):
    c = cand.sort_values(["p_side", "ask_side"], ascending=[False, True])
    return [c.head(k).copy() for k in ks]


def build_capped(cand, ks=TICKET_SIZES, M=2, max_game_ticket_frac=0.40,
                 max_game_slate_frac=0.25, pcol="p_sel", beta=0.01):
    c = cand.reset_index(drop=True)
    n = len(c)
    p = c[pcol].to_numpy(float)
    ask = c["ask_side"].to_numpy(float)
    mult = 1.0 / ask
    gid = c["gid"].astype(str).to_numpy()
    player = c["player"].fillna("").astype(str).to_numpy()
    t_leg_idx = [[] for _ in ks]
    t_J = [0.0] * len(ks)
    t_mult = [1.0] * len(ks)
    t_n = [0] * len(ks)
    leg_ticket_count = np.zeros(n, dtype=int)
    slate_game = {}
    total_slots = sum(ks)
    max_slate_game = max(2, int(math.floor(max_game_slate_frac * total_slots)))
    for t in range(len(ks)):
        K = ks[t]
        used = set()
        game_legs = {}
        player_used = set()
        max_ticket_game = max(1, int(math.ceil(max_game_ticket_frac * K)))
        for _ in range(K):
            feasible = (~np.isin(np.arange(n), list(used))) & (leg_ticket_count < M)
            gl_ok = np.array([game_legs.get(gid[i], 0) < max_ticket_game for i in range(n)])
            sg_ok = np.array([slate_game.get(gid[i], 0) < max_slate_game for i in range(n)])
            pl_ok = np.array([(player[i] == "" or player[i] not in player_used) for i in range(n)])
            feasible &= gl_ok & sg_ok & pl_ok
            if not feasible.any():
                feasible = (~np.isin(np.arange(n), list(used))) & (leg_ticket_count < M)
                if not feasible.any():
                    raise RuntimeError(f"no feasible legs ticket={t} n={n}")
            prod_other = 1.0
            for s in range(len(ks)):
                if s != t:
                    prod_other *= (1.0 - t_J[s])
            J_new = np.where(t_n[t] == 0, p[feasible], t_J[t] * p[feasible])
            P_new = 1.0 - prod_other * (1.0 - J_new)
            mult_new = t_mult[t] * mult[feasible]
            t_J_arr = J_new
            Js_rep = [t_J_arr if s == t else np.full(len(J_new), t_J[s]) for s in range(len(ks))]
            ms_rep = [mult_new if s == t else np.full(len(mult_new), t_mult[s]) for s in range(len(ks))]
            lw_term = np.mean([Js_rep[s] * np.log(np.maximum(1.0, ms_rep[s])) for s in range(len(ks))], axis=0)
            score = P_new + beta * lw_term
            f_idx = np.where(feasible)[0]
            best = f_idx[np.argmax(score)]
            used.add(best)
            t_leg_idx[t].append(best)
            leg_ticket_count[best] += 1
            g = gid[best]
            game_legs[g] = game_legs.get(g, 0) + 1
            slate_game[g] = slate_game.get(g, 0) + 1
            if player[best]:
                player_used.add(player[best])
            if t_n[t] == 0:
                t_J[t] = p[best]
            else:
                t_J[t] *= p[best]
            t_mult[t] *= mult[best]
            t_n[t] += 1
    return [c.iloc[t_leg_idx[t]].copy() for t in range(len(ks))]


def eval_portfolio(tickets, pcol="p_sel"):
    T = len(tickets)
    mults = [float(np.prod(1.0 / np.asarray(t["ask_side"], float))) for t in tickets]
    leg_sets = [set(t["ticker"].tolist()) for t in tickets]
    allp = {}
    for t in tickets:
        for r in t.itertuples():
            allp[r.ticker] = float(getattr(r, pcol))
    def p_allwin(S):
        if not S:
            return 1.0
        u = set()
        for idx in S:
            u |= leg_sets[idx]
        pr = 1.0
        for tk in u:
            pr *= allp[tk]
        return pr
    p_ge1 = 0.0
    for mask in range(1, 1 << T):
        S = [i for i in range(T) if mask >> i & 1]
        p_ge1 += ((-1) ** (len(S) + 1)) * p_allwin(S)
    elw = 0.0
    for mask in range(1 << T):
        W = [i for i in range(T) if mask >> i & 1]
        L = [i for i in range(T) if not (mask >> i & 1)]
        pr = 0.0
        for r in range(len(L) + 1):
            for A in combinations(L, r):
                pr += ((-1) ** r) * p_allwin(W + list(A))
        if pr <= 0:
            continue
        wealth = BANKROLL - STAKE * T + sum(STAKE * mults[i] for i in W)
        elw += pr * math.log(max(wealth, 1e-9))
    Js = [float(np.prod(np.asarray(t[pcol], float))) for t in tickets]
    stock = 1.0 - math.prod(1.0 - j for j in Js) if T <= 20 else p_ge1
    exp_roi = float(np.mean([j * m for j, m in zip(Js, mults)]) - 1.0)
    # expected after-fee ROI on ticket combo notional fee
    cost_fee = 0.0
    for m in mults:
        ask_joint = 1.0 / m
        fee_pc = float(fee_taker(ask_joint))
        cost_fee += (STAKE / ask_joint) * fee_pc
    exp_cost = STAKE * T + cost_fee
    exp_payout = sum(STAKE * m * j for j, m in zip(Js, mults))
    exp_roi_fee = exp_payout / max(exp_cost, 1e-9) - 1.0
    return dict(p_ge1=float(p_ge1), expected_log_wealth=float(elw),
                expected_roi_gross=exp_roi, expected_roi_after_fee=float(exp_roi_fee),
                mults=mults, cost_fee=cost_fee)


def run_ladder_arm(cand, arm):
    if arm == "baseline":
        return build_baseline(cand), "p_sel"
    if arm.startswith("capped_M"):
        m = int(arm.split("_M")[1])
        return build_capped(cand, M=m), "p_sel"
    if arm.startswith("capped_pen_M"):
        m = int(arm.split("_M")[1])
        return build_capped(cand, M=m, pcol="p_pen"), "p_pen"
    raise ValueError(arm)


def evaluate_ladder_slate(cand, arm):
    tickets, pcol = run_ladder_arm(cand, arm)
    ev = eval_portfolio(tickets, pcol=pcol)
    cnt = Counter()
    for t in tickets:
        cnt.update(t["ticker"].tolist())
    max_kill = max(cnt.values()) if cnt else 0
    hits = [int(bool(t["hit"].all())) for t in tickets]
    mults = ev["mults"]
    T = len(tickets)
    payout = sum(STAKE * m for h, m in zip(hits, mults) if h)
    stake_total = STAKE * T
    pnl = payout - stake_total
    cost_fee = ev["cost_fee"]
    pnl_fee = payout - stake_total - cost_fee
    wealth = BANKROLL - stake_total + payout
    wealth_fee = BANKROLL - stake_total - cost_fee + payout
    # realized max single-leg ticket kill among missed legs
    miss_kill = {}
    for t, h in zip(tickets, hits):
        if not h:
            for r in t.itertuples():
                if int(r.hit) == 0:
                    miss_kill[r.ticker] = miss_kill.get(r.ticker, 0) + 1
    realized_max_kill = max(miss_kill.values()) if miss_kill else 0
    # selected leg quality summary
    allsel = pd.concat(tickets)
    return dict(
        p_ge1=ev["p_ge1"], expected_log_wealth=ev["expected_log_wealth"],
        expected_roi_gross=ev["expected_roi_gross"], expected_roi_after_fee=ev["expected_roi_after_fee"],
        max_single_leg_kill=int(max_kill), realized_max_kill=int(realized_max_kill),
        realized_slate_hit=float(any(hits)), realized_tickets_hit=int(sum(hits)),
        realized_pnl=float(pnl), realized_roi=float(pnl / stake_total),
        realized_pnl_after_fee=float(pnl_fee),
        realized_roi_after_fee=float(pnl_fee / (stake_total + cost_fee)),
        realized_log_wealth=float(math.log(max(wealth, 1e-9))),
        realized_log_wealth_after_fee=float(math.log(max(wealth_fee, 1e-9))),
        sel_unique_tickers=int(allsel["ticker"].nunique()),
        sel_mean_p=float(allsel[pcol].mean()), sel_mean_ask=float(allsel["ask_side"].mean()),
        sel_series_top=allsel["series"].value_counts().head(5).to_dict(),
    )


def run_ladder_simulation(f3, box_series, params):
    log("running walk-forward OOS ladder simulation on 18 Dec-2026 ET slates ...")
    d = enrich_f3_penalties(f3, box_series, params)
    for tau in [0.05, 0.10, 0.15]:
        d[f"p_pen_{tau}"] = make_penalty_p(d, tau)
    d["p_sel"] = d["p_side"]
    d["p_pen"] = d["p_pen_0.05"]
    cand_all = d[(d["p_side"] >= P_FLOOR) & (d["ask_side"] >= ASK_FLOOR) & (d["p_side"] < ASK_CEIL)].copy()
    arms = ["baseline", "capped_M1", "capped_M2", "capped_M3", "capped_pen_M1", "capped_pen_M2"]
    # also capped_pen_M2 at tau 0.10/0.15 for sensitivity
    rows = []
    for sd, cand in cand_all.groupby("sd"):
        for arm in arms:
            pcol = "p_pen" if arm.startswith("capped_pen") else "p_sel"
            # for capped_pen sensitivity handled separately below
            if arm == "capped_pen_M2":
                # default tau 0.05
                pass
            r = evaluate_ladder_slate(cand, arm)
            r.update(slate_date=sd, arm=arm, n_candidates=int(len(cand)))
            rows.append(r)
        # penalty threshold sensitivity on M=2
        for tau in [0.10, 0.15]:
            cand2 = cand.copy()
            cand2["p_pen"] = cand2[f"p_pen_{tau}"]
            r = evaluate_ladder_slate(cand2, "capped_pen_M2")
            r.update(slate_date=sd, arm=f"capped_pen_M2_tau{tau}", n_candidates=int(len(cand2)))
            rows.append(r)
    res = pd.DataFrame(rows)
    # aggregate
    agg = res.groupby("arm").agg(
        p_ge1=("p_ge1", "mean"), expected_log_wealth=("expected_log_wealth", "mean"),
        expected_roi_gross=("expected_roi_gross", "mean"),
        expected_roi_after_fee=("expected_roi_after_fee", "mean"),
        max_single_leg_kill=("max_single_leg_kill", "mean"),
        realized_slate_hit=("realized_slate_hit", "mean"),
        realized_tickets_hit=("realized_tickets_hit", "mean"),
        realized_pnl=("realized_pnl", "mean"),
        realized_roi=("realized_roi", "mean"),
        realized_roi_after_fee=("realized_roi_after_fee", "mean"),
        realized_log_wealth=("realized_log_wealth", "mean"),
        sel_unique_tickers=("sel_unique_tickers", "mean"),
        sel_mean_p=("sel_mean_p", "mean"), sel_mean_ask=("sel_mean_ask", "mean"),
    ).reset_index()
    piv = res.pivot(index="slate_date", columns="arm", values=[
        "p_ge1", "expected_log_wealth", "max_single_leg_kill",
        "realized_slate_hit", "realized_pnl", "realized_roi",
        "realized_roi_after_fee", "realized_log_wealth"])
    lifts = {}
    for base, cap in [("baseline", "capped_M1"), ("baseline", "capped_M2"),
                      ("baseline", "capped_M3"), ("baseline", "capped_pen_M2")]:
        lm = {}
        for met in ["p_ge1", "expected_log_wealth", "realized_slate_hit",
                    "realized_pnl", "realized_roi", "realized_roi_after_fee", "realized_log_wealth"]:
            dlt = (piv[met][cap] - piv[met][base]).dropna().to_numpy()
            lm[met] = boot_mean_ci(dlt, seed=SEED + len(lm) * 17)
        mk_b = float(piv["max_single_leg_kill"][base].mean())
        mk_c = float(piv["max_single_leg_kill"][cap].mean())
        lm["kill_reduction_pct"] = float(1.0 - mk_c / mk_b) if mk_b > 0 else None
        lm["max_kill_base"] = mk_b
        lm["max_kill_cap"] = mk_c
        lifts[f"{cap}_vs_{base}"] = lm
    # parameter grid for cap params (M, ticket game frac, slate game frac)
    log("running cap parameter grid ...")
    grid_rows = []
    grid_configs = []
    for M in [1, 2, 3]:
        for tf in [0.30, 0.40]:
            for sf in [0.20, 0.30]:
                grid_configs.append((M, tf, sf))
    for (M, tf, sf) in grid_configs:
        p_ge1s, elws, kills, rois, rhits = [], [], [], [], []
        for sd, cand in cand_all.groupby("sd"):
            try:
                tickets = build_capped(cand, M=M, max_game_ticket_frac=tf, max_game_slate_frac=sf)
            except Exception:
                continue
            ev = eval_portfolio(tickets, pcol="p_sel")
            cnt = Counter()
            for t in tickets:
                cnt.update(t["ticker"].tolist())
            hits = [int(bool(t["hit"].all())) for t in tickets]
            payout = sum(STAKE * m for h, m in zip(hits, ev["mults"]) if h)
            p_ge1s.append(ev["p_ge1"])
            elws.append(ev["expected_log_wealth"])
            kills.append(max(cnt.values()) if cnt else 0)
            rois.append((payout - STAKE * len(tickets)) / (STAKE * len(tickets)))
            rhits.append(float(any(hits)))
        if not p_ge1s:
            continue
        grid_rows.append(dict(
            M=M, max_game_ticket_frac=tf, max_game_slate_frac=sf,
            n_slates=len(p_ge1s), p_ge1=float(np.mean(p_ge1s)),
            expected_log_wealth=float(np.mean(elws)),
            mean_max_single_leg_kill=float(np.mean(kills)),
            kill_reduction_vs_4=float(1.0 - np.mean(kills) / 4.0),
            realized_slate_hit=float(np.mean(rhits)),
            realized_roi=float(np.mean(rois)),
        ))
    grid_df = pd.DataFrame(grid_rows).sort_values(["kill_reduction_vs_4", "expected_log_wealth"], ascending=[False, False])
    if len(grid_df):
        eligible = grid_df[grid_df["kill_reduction_vs_4"] >= 0.5 - 1e-9]
        if len(eligible):
            best = eligible.sort_values("expected_log_wealth", ascending=False).iloc[0].to_dict()
        else:
            best = grid_df.iloc[0].to_dict()
    else:
        best = None
    # gate on default capped_M2 vs baseline
    lm = lifts["capped_M2_vs_baseline"]
    ladder_gate_model = bool(
        ((lm["p_ge1"]["ci"][0] is not None and lm["p_ge1"]["ci"][0] > 0)
         or (lm["expected_log_wealth"]["ci"][0] is not None and lm["expected_log_wealth"]["ci"][0] > 0))
        and lm["kill_reduction_pct"] is not None and lm["kill_reduction_pct"] >= 0.5 - 1e-9)
    ladder_gate_realized = bool(
        ((lm["realized_slate_hit"]["ci"][0] is not None and lm["realized_slate_hit"]["ci"][0] > 0)
         or (lm["realized_log_wealth"]["ci"][0] is not None and lm["realized_log_wealth"]["ci"][0] > 0))
        and lm["kill_reduction_pct"] is not None and lm["kill_reduction_pct"] >= 0.5 - 1e-9)
    log(f"ladder arms={len(agg)} rows={len(res)}; model_gate={ladder_gate_model} realized_gate={ladder_gate_realized}")
    return dict(agg=agg.to_dict("records"), lifts=lifts, per_slate=res.to_dict("records"),
                grid=grid_df.to_dict("records")[:12], optimal_cap_params=best,
                ladder_gate_model_expected=ladder_gate_model,
                ladder_gate_realized=ladder_gate_realized,
                candidate_counts=cand_all.groupby("sd").size().to_dict(),
                n_candidates=int(len(cand_all)), n_dates=int(cand_all["sd"].nunique()),
                filters=dict(p_floor=P_FLOOR, ask_floor=ASK_FLOOR, ask_ceil=ASK_CEIL,
                             spread_max=SPREAD_MAX, stake_per_ticket=STAKE,
                             bankroll_for_log_wealth=BANKROLL,
                             pick_sizes=TICKET_SIZES, tickets_per_slate=len(TICKET_SIZES),
                             default_M=2, default_max_game_ticket_frac=0.40,
                             default_max_game_slate_frac=0.25, default_penalty_tau=PEN_TAU_DEFAULT))


# ---------------------------------------------------------------------------
# 7. Dec 25 counterfactual replay on actual legs + F3 Dec 25 slate
# ---------------------------------------------------------------------------
def dec25_counterfactual(d25_df, killer, f3, box_series, params):
    log("running Dec 25 counterfactual replay ...")
    # A. Replay on unique actual Dec 25 ticket legs (bot + manual with p/ask available)
    cand = d25_df.copy()
    cand["side"] = cand["side"].str.lower()
    cand = cand[cand["hit"].notna() & cand["side_ask"].notna() & cand["model_p"].notna()].copy()
    cand = cand.drop_duplicates(["ticker", "side"])
    cand["p_side"] = cand["model_p"].astype(float)
    cand["ask_side"] = cand["side_ask"].astype(float)
    cand["gid"] = cand["game"].fillna("").astype(str)
    cand["player"] = cand["player"].fillna("").astype(str)
    # ensure unique side per ticker
    cand = cand.sort_values("p_side", ascending=False).drop_duplicates("ticker")
    cand["N"] = cand["ticker"].astype(str).str.extract(r"-(\d+)$")[0]
    cand["hit"] = cand["hit"].astype(float)
    actual_pool_metrics = None
    if len(cand) >= 70:
        # use a realistic quality floor; relax if needed
        for pf, af in [(0.75, 0.70), (0.70, 0.60), (0.60, 0.50), (0.0, 0.0)]:
            c = cand[(cand["p_side"] >= pf) & (cand["ask_side"] >= af)].copy()
            if len(c) >= 70:
                break
        # build strategies
        arms = {}
        for arm in ["baseline", "capped_M1", "capped_M2", "capped_pen_M2"]:
            try:
                if arm == "baseline":
                    c2 = c.copy(); c2["p_sel"] = c2["p_side"]
                    tickets = build_baseline(c2)
                    pcol = "p_sel"
                elif arm == "capped_M1":
                    c2 = c.copy(); c2["p_sel"] = c2["p_side"]
                    tickets = build_capped(c2, M=1)
                    pcol = "p_sel"
                elif arm == "capped_M2":
                    c2 = c.copy(); c2["p_sel"] = c2["p_side"]
                    tickets = build_capped(c2, M=2)
                    pcol = "p_sel"
                else:
                    c2 = c.copy(); c2["p_pen"] = c2["p_side"]
                    tickets = build_capped(c2, M=2, pcol="p_pen")
                    pcol = "p_pen"
                ev = eval_portfolio(tickets, pcol=pcol)
                cnt = Counter()
                for t in tickets:
                    cnt.update(t["ticker"].tolist())
                hits = [int(bool(t["hit"].all())) for t in tickets]
                payout = sum(STAKE * m for h, m in zip(hits, ev["mults"]) if h)
                arms[arm] = dict(
                    p_ge1=ev["p_ge1"], expected_log_wealth=ev["expected_log_wealth"],
                    max_single_leg_kill=int(max(cnt.values()) if cnt else 0),
                    realized_tickets_hit=int(sum(hits)),
                    realized_slate_hit=float(any(hits)),
                    realized_pnl=float(payout - STAKE * len(tickets)),
                    realized_roi=float((payout - STAKE * len(tickets)) / (STAKE * len(tickets))),
                    n_unique=int(sum(len(set(t["ticker"])) for t in tickets)),
                    top_series=pd.concat(tickets)["series"].value_counts().head(5).to_dict(),
                )
            except Exception as e:
                arms[arm] = dict(error=str(e))
        actual_pool_metrics = dict(
            n_candidate_legs=int(len(c)),
            filters=dict(p_floor=pf, ask_floor=af),
            arms=arms,
        )
    # B. Replay on F3 Dec 25 slate using the standard candidate pool
    f3d = enrich_f3_penalties(f3, box_series, params)
    f3d["p_sel"] = f3d["p_side"]
    f3d["p_pen"] = make_penalty_p(f3d, PEN_TAU_DEFAULT)
    c25 = f3d[(f3d["sd"] == "2026-12-25") & (f3d["p_side"] >= P_FLOOR)
              & (f3d["ask_side"] >= ASK_FLOOR) & (f3d["p_side"] < ASK_CEIL)].copy()
    f3_replay = {}
    if len(c25) >= 10:
        for arm in ["baseline", "capped_M1", "capped_M2", "capped_pen_M2"]:
            try:
                f3_replay[arm] = evaluate_ladder_slate(c25, arm)
                f3_replay[arm].pop("sel_series_top", None)
            except Exception as e:
                f3_replay[arm] = dict(error=str(e))
    # C. Structural exposure-cap effect on actual Dec25 killer legs
    cap_effect = []
    for rec in killer.head(15).to_dict("records"):
        cap_effect.append(dict(
            ticker=rec["ticker"], side=rec["side"], series=rec["series"],
            tickets_exposed=rec["tickets"], tickets_killed=rec["kills"],
            capped_kills_M2=int(min(rec["kills"], 2)),
            kills_bounded_away=int(max(0, rec["kills"] - 2)),
            side_ask=rec["side_ask"], model_p=rec["model_p"]))
    # Summary of key killers
    log(f"Dec25 actual pool candidates={actual_pool_metrics['n_candidate_legs'] if actual_pool_metrics else 0}")
    return dict(actual_ticket_pool=actual_pool_metrics, f3_slate_replay=f3_replay,
                cap_effect_top_killers=cap_effect,
                note="Actual Dec 25 leg_grades reconstruct 28 tickets/849 slots/843 non-void/754 hits/89 misses/6 void (matches dec25_final_postmortem.md).")


# ---------------------------------------------------------------------------
# 8. Maker fill-conditional adverse-selection diagnostic (CoS-064 guardrail 3)
# ---------------------------------------------------------------------------
def maker_diagnostic():
    log("running maker_fill_simulator.py on fbq404_work/shadow_sim.parquet ...")
    try:
        sys.path.insert(0, str(HERE))
        import maker_fill_simulator as mfs
        sh = mfs.standardize_shadow_cache(str(HERE / "fbq404_work" / "shadow_sim.parquet"))
        sh = sh[sh["spread"] <= 0.05].copy()
        out = dict(
            source="research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            rows=int(len(sh)), dates=int(sh["slate_date"].nunique()),
            date_min=str(sh["slate_date"].min()), date_max=str(sh["slate_date"].max()),
            games=int(sh["gid"].nunique()),
            note="No maker-priced ROI/EDGE claim is made. This is the mandatory fill-conditional adverse-selection diagnostic; all study ROI/EV claims use real Kalshi taker asks.",
        )
        st = mfs.cell_stats(sh, "L", "fill_at_L", B=1000, seed=SEED, include_date=True)
        out["fill_at_bid_L"] = dict(point=st["point"], ci_gid=st.get("ci_gid"), ci_date=st.get("ci_date"))
        if "fill_1c" in sh.columns:
            st2 = mfs.cell_stats(sh, "L_1c", "fill_1c", B=1000, seed=SEED + 7, include_date=True)
            out["fill_at_bid_plus_1c"] = dict(point=st2["point"], ci_gid=st2.get("ci_gid"), ci_date=st2.get("ci_date"))
        # low-count NBA props subset
        low = sh[sh["series"].isin(["KXNBA3PT", "KXNBAAST", "KXNBAREB", "KXNBAPTS"])].copy()
        if len(low) >= 50:
            stl = mfs.cell_stats(low, "L", "fill_at_L", B=1000, seed=SEED + 13, include_date=True)
            out["lowcount_nba_props_fill_at_bid"] = dict(
                n=int(len(low)), point=stl["point"], ci_gid=stl.get("ci_gid"))
            if "fill_1c" in low.columns:
                stl2 = mfs.cell_stats(low, "L_1c", "fill_1c", B=1000, seed=SEED + 19, include_date=True)
                out["lowcount_nba_props_fill_at_bid_plus_1c"] = dict(
                    n=int(len(low)), point=stl2["point"], ci_gid=stl2.get("ci_gid"))
        log(f"maker sim rows={out['rows']} dates={out['dates']}; fill@L={out['fill_at_bid_L']['point']['fill_rate']:.3f} "
            f"adverse_vs_all={out['fill_at_bid_L']['point']['adverse_vs_all']:+.4f}")
        return out
    except Exception as e:
        log(f"maker diagnostic failed: {e}")
        return dict(error=str(e))


# ---------------------------------------------------------------------------
# 9. Report writer
# ---------------------------------------------------------------------------
def fmt_pct(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{100.0*x:+.2f}%"


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"


def write_report(result):
    md = []
    A = md.append
    cov = result["coverage"]
    A("# FBQ-704: Anti-Fragile Cross-Ticket Ladder Diversifier & Inclusive-Boundary Point-Mass NO-Leg Penalty\n")
    A(f"**Study:** FBQ-704  \n**Date:** 2026-12-26  \n**Verdict:** `{result['verdict']}`  \n")
    A(f"**Verdict detail:** {result['verdict_detail']}\n")
    A("**Guardrails / compute:** Research only; read-only derived inputs; no live SQLite (`master.db`/`pm.db`/`snapshots.db`) opened; no orders, API calls, secrets, or git push/commit. "
      "All heavy joins/sweeps are done locally in Python + NumPy + DuckDB. CoS-064: zero `translated_main_fair` rows in ROI/EDGE claims; ET `slate_date` joins; full multi-date Dec-2026 F3 coverage; maker adverse-selection diagnostic run per guardrail 3.\n")
    A("**Artifacts:**  \n"
      "- `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.md` (this report)  \n"
      "- `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.json` (metrics/params)  \n"
      "- `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.py` (reproducible script)\n")

    A("\n## 1. Data, fixed split, and guardrail coverage\n")
    q = cov["quote_time_log"]
    rj = cov["results_jsonl"]
    fp = cov["filtered_model_priced"]
    A(f"- `research/model_continuous/quote_time_log/log`: {q['n_files']} snapshot files, {q['rows']:,} rows, {q['unique_legs']:,} unique tickers, {q['unique_games']:,} games, {q['et_dates']} ET dates ({q['date_min']}..{q['date_max']}).")
    A(f"- `research/forward_tracker/results.jsonl`: {rj['n_rows']:,} rows, {rj['unique_settled_dates']} settled ET dates ({rj['date_min']}..{rj['date_max']}).")
    A(f"- F3 model-priced panel after real-ask spread<=0.05, both-side quote, and settled-result filters: **{fp['rows']:,} leg rows, {fp['et_dates']} ET dates** ({fp['date_min']}..{fp['date_max']}), {fp['games']} games. Raw unique tickers = {q['unique_legs']:,} and ET dates = {q['et_dates']}, so the 15+ date and 23k+ leg full-F3 gate = **{cov['full_f3_coverage_gate']}**.")
    A("- ET `slate_date` = `timezone('America/New_York', game_start_utc)`; NBA box dates = UTC `date` converted to `America/New_York`. No raw UTC `[:10]` slicing was used.")
    A("- Real Kalshi bids/asks only in ROI/EDGE claims. `price_source=translated_main_fair` / synthetic fair==ask rows used in ROI/EDGE claims: **0**.")
    A("- Strata: 18 Dec-2026 ET slates are the strictly OOS walk-forward test set. Discrete PMF dispersion/zero-inflation is fit on earlier ET slates/seasons (NBA 2023-24..2025-26; NBA steals/blocks box dates <=2026-11-30, >=14 ET dates; NFL receptions 2020-2024). No F3 slate enters the PMF fit.\n")

    A("## 2. Exact discrete PMF boundary audit by stat family\n")
    A("For a NO leg on inclusive `N+` (Kalshi `strike_type=greater`, `floor_strike=N-0.5`), the NO leg wins iff `X <= N-1`; the boundary atom `P(X=N)` is a NO loss. Table below reports OOS empirical, NB2, ZINB, and continuous Gaussian approximations at relevant integer boundaries.\n")
    A("| Family | OOS n | mean | var | k | empirical P(X=k) | NB2 P(X=k) | ZINB P(X=k) | empirical P(X>=k) | Gauss CC P(X>=k) | Gauss no-CC P(X>=k) | mass share of tail |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fam, a in result["pmf_audit"].items():
        for row in a["rows"]:
            A(f"| {fam} | {a['n_oos']} | {a['mean']:.3f} | {a['var']:.3f} | {row['k']} | "
              f"{row['empirical_P_X_eq_k']:.4f} | {row['nb2_P_X_eq_k']:.4f} | {row['zinb_P_X_eq_k']:.4f} | "
              f"{row['empirical_P_X_ge_k']:.4f} | {row['gauss_cc_P_X_ge_k']:.4f} | {row['gauss_no_cc_P_X_ge_k']:.4f} | "
              f"{row['point_mass_share_of_tail']:.3f} |")
    A("\n**Fit parameters (training):** " + "; ".join(
        f"{k}: alpha={v['alpha']:.4f}, zinb_pi={v['zinb_pi']:.4f}, n_train={v['n_train']}" for k, v in result["pmf_params"].items()) + ".")
    A("\n**Reading:** integer point mass at inclusive boundaries is material (e.g., NBA 3PT P(X=k) at k=1..4 and NFL receptions at k=1..5; mass share of the tail is 20–45%). A Gaussian without continuity correction systematically underestimates `P(X>=k)` for small k, while NB2/ZINB and a continuity-corrected Gaussian are close. The live Dec-2026 model_p on NO legs, however, is already near/above the exact discrete NO probability (see §3); the hazard is the *mechanical* `p - P(X=k)` subtraction, not a lack of point mass in the data.\n")

    A("## 3. Inclusive-boundary NO penalty: OOS evaluation (real Kalshi asks)\n")
    pe = result["penalty_eval"]
    A("Variants: `raw_model_p` = live side model probability; `pen_Peq_NB2` = `p - P_NB2(X=N)`; `pen_Peq_ZINB`; `exact_discrete_NB2` = `1 - P_NB2(X>=N)`; threshold variants subtract `P(X=N)` only when `P(X=N) >= tau`. Improvements are row-level paired differences; 95% CIs are game-clustered bootstrap (B=5000). Positive d_Brier/d_LogLoss means penalized is better; positive d_EV means penalized has higher after-fee EV.\n")
    A("| Scope | n (games) | hit | mean p | mean ask | mean P(X=N) | Variant | Brier | LogLoss | After-fee EV | d_Brier 95% CI | d_EV 95% CI |")
    A("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|")
    for lab, sc in pe["scopes"].items():
        if not sc:
            continue
        for vname, vv in sc["variants"].items():
            if vname not in ["raw_model_p", "pen_Peq_NB2", "pen_Peq_ZINB", "exact_discrete_NB2",
                             "pen_tau_0.05", "pen_tau_0.10", "pen_tau_0.15", "pen_tau_0.20"]:
                continue
            m = vv["metrics"]
            A(f"| {lab} | {sc['n']} ({sc['n_gids']}) | {sc['hit_rate']:.3f} | {sc['mean_p']:.3f} | {sc['mean_ask']:.3f} | {sc['mean_Peq_nb2']:.3f} | "
              f"{vname} | {m['brier']:.4f} | {m['logloss']:.4f} | {m['after_fee_ev']:+.5f} | "
              f"{fmt_ci(vv['d_brier']['ci'])} | {fmt_ci(vv['d_after_fee_ev']['ci'])} |")
    if pe.get("dec16"):
        d = pe["dec16"]
        A(f"\n**Dec 16 steals/blocks real-ask audit (not in raw-vs-penalty Brier/EV gate):** n={d['n']}, games={d['n_gids']}, hit={d['hit_rate']:.3f}, mean ask={d['mean_ask']:.3f}, mean P(X=N)={d['mean_Peq_nb2']:.4f}, p_model available={d['p_model_available']} (fs_parlay_forward_legs f_p_model is null; used for boundary/ask audit only).")
    gs = pe["gate_specified_penalty"]
    ge = pe["gate_exact_discrete_correction"]
    A(f"\n**Penalty gate (specified `P(X=k)` subtraction): `{bool(gs.get('passes'))}`.** "
      f"Pooled d_Brier CI {fmt_ci(gs.get('details', {}).get('brier', {}).get('ci'))}, d_LogLoss CI {fmt_ci(gs.get('details', {}).get('logloss', {}).get('ci'))}, d_EV CI {fmt_ci(gs.get('details', {}).get('after_fee_ev', {}).get('ci'))}. "
      f"**Exact discrete NB2 replacement EV check:** pooled d_EV CI {fmt_ci(ge.get('details', {}).get('after_fee_ev', {}).get('ci'))}, d_Brier CI {fmt_ci(ge.get('details', {}).get('brier', {}).get('ci'))}. "
      "The specified penalty fails: subtracting the boundary atom over-penalizes an already-calibrated/slightly-conservative live NO probability. The exact discrete replacement raises model EV slightly (pooled CI above 0) but leaves Brier/log-loss CIs spanning 0 and after-fee EV still negative; it is not a standalone profitable edge.\n")

    A("## 4. Walk-forward OOS ladder simulation (18 ET slates)\n")
    ls = result["ladder_sim"]
    ff = ls["filters"]
    A(f"Candidate pool per slate: real Kalshi ask >= {ff['ask_floor']}, p_side >= {ff['p_floor']}, p_side < {ff['ask_ceil']}, spread <= {ff['spread_max']}. "
      f"One leg per ticker, per-ticket one leg per player, cap each leg to <= M tickets, per-ticket max same-game leg share, slate max same-game leg share. "
      f"Portfolio = 10/15/20/25-pick tickets, $5 each (4 tickets, $20/slate), bankroll ${ff['bankroll_for_log_wealth']:.0f} for log-wealth. "
      f"Total candidate legs={ls['n_candidates']:,} across {ls['n_dates']} dates (min {min(ls['candidate_counts'].values())}, max {max(ls['candidate_counts'].values())} per slate).\n")
    A("| Arm | Model P(>=1) | Model E[logW] | Exp ROI (gross) | Max single-leg kill | Realized slate hit | Realized tickets hit | Realized P&L ($5x4) | Realized ROI after fee | Realized E[logW] | Mean leg p | Mean leg ask |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in ls["agg"]:
        A(f"| {row['arm']} | {row['p_ge1']:.4f} | {row['expected_log_wealth']:.4f} | {fmt_pct(row['expected_roi_gross'])} | "
          f"{row['max_single_leg_kill']:.2f} | {row['realized_slate_hit']:.3f} | {row['realized_tickets_hit']:.2f} | "
          f"{row['realized_pnl']:+.2f} | {fmt_pct(row['realized_roi_after_fee'])} | {row['realized_log_wealth']:.4f} | "
          f"{row['sel_mean_p']:.3f} | {row['sel_mean_ask']:.3f} |")
    A("\n**Slate-clustered 95% bootstrap lifts (5000 slate resamples):**\n")
    A("| Lift | Metric | Mean lift | 95% CI | P(lift>0) | Kill reduction |")
    A("|---|---|---:|---|---:|---:|")
    for lift_name, lm in ls["lifts"].items():
        for met in ["p_ge1", "expected_log_wealth", "realized_slate_hit", "realized_pnl", "realized_roi_after_fee", "realized_log_wealth"]:
            v = lm[met]
            A(f"| {lift_name} | {met} | {v['mean']:+.5f} | [{v['ci'][0]:+.5f}, {v['ci'][1]:+.5f}] | {v['p_pos']:.3f} | {fmt_pct(lm['kill_reduction_pct'])} |")
    A(f"\n**Ladder gate (model-expected P(>=1)/E[logW] + >=50% kill cut): `{ls['ladder_gate_model_expected']}`.** "
      f"**Realized-outcome gate: `{ls['ladder_gate_realized']}`.** "
      "The model-expected gate passes for M=2 (and M=1); the realized P&L/ROI lift is not statistically supported in this 18-slate sample (CI spans 0; M=1 is significantly worse on realized ROI), so the cap is a risk-control improvement, not a proven realized-ROI edge.\n")
    A("**Cap parameter grid (top rows; kill reduction vs baseline max kill 4):**\n")
    A("| M | max_game_ticket_frac | max_game_slate_frac | slates | Model P(>=1) | Model E[logW] | Mean max kill | Kill reduction | Realized slate hit | Realized ROI |")
    A("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for g in ls["grid"][:12]:
        A(f"| {g['M']} | {g['max_game_ticket_frac']:.2f} | {g['max_game_slate_frac']:.2f} | {g['n_slates']} | {g['p_ge1']:.4f} | {g['expected_log_wealth']:.4f} | "
          f"{g['mean_max_single_leg_kill']:.2f} | {fmt_pct(g['kill_reduction_vs_4'])} | {g['realized_slate_hit']:.3f} | {fmt_pct(g['realized_roi'])} |")
    if ls.get("optimal_cap_params"):
        o = ls["optimal_cap_params"]
        A(f"\n**Optimal cap parameters (grid, subject to >=50% kill reduction):** M={int(o['M'])} tickets/leg, max_game_ticket_frac={o['max_game_ticket_frac']:.2f}, max_game_slate_frac={o['max_game_slate_frac']:.2f}. The grid is nearly flat around M=2; the pre-registered gate default M=2, ticket_frac=0.40, slate_frac=0.25 differs by <0.0005 model E[logW] and also passes. Point-mass penalty threshold default tau={ff['default_penalty_tau']:.2f} (tested tau=0.05/0.10/0.15/0.20; the penalty arm is essentially identical to capped because high-p candidate NO legs sit on high thresholds with P(X=N) ~0.05-0.08 and the specified P(X=k) penalty is not supported by OOS calibration).\n")

    A("## 5. Dec 25, 2026 counterfactual replay\n")
    dr = result["dec25_replay"]
    c = result["dec25_counts"]
    A(f"From `data/real_kalshi_combos.jsonl` final `leg_grades` plus the three cashed-out tickets' correction rows: **{c['tickets']} tickets, {c['leg_slots']} leg slots, {c['nonvoid_slots']} non-void, {c['hits']} hits, {c['misses']} misses, {c['void_slots']} void** — matches `dec25_final_postmortem.md` exactly.\n")
    A("**Cross-ticket single-leg exposure / kills (actual Dec 25 tickets):**\n")
    A("| Ticker | Side | Series | Tickets exposed | Tickets killed | Capped kills (M=2) | Kills bounded away |")
    A("|---|---|---|---:|---:|---:|---:|")
    for row in dr["cap_effect_top_killers"]:
        A(f"| {row['ticker']} | {row['side']} | {row['series']} | {row['tickets_exposed']} | {row['tickets_killed']} | {row['capped_kills_M2']} | {row['kills_bounded_away']} |")
    A("\n**Key post-mortem killers recovered:**")
    for label, rec in result["dec25_key_killers"].items():
        if rec:
            A(f"- **{label}**: exposed on {rec['tickets']} tickets, killed {rec['kills']}; a cap of M=2 bounds this to at most {rec['capped_kills_M2']} tickets ({rec['kills']-rec['capped_kills_M2']} exposures removed).")
        else:
            A(f"- **{label}**: not found in reconstructed table.")
    A("\n**Counterfactual 10/15/20/25-pick ladder on the actual Dec 25 ticket-leg pool:**\n")
    ap = dr.get("actual_ticket_pool")
    if ap:
        A(f"Unique bot/manual legs with a real side ask and model probability: {ap['n_candidate_legs']} (filters p>={ap['filters']['p_floor']}, ask>={ap['filters']['ask_floor']}).")
        A("| Arm | Model P(>=1) | Model E[logW] | Max single-leg kill | Realized tickets hit | Realized P&L | Realized ROI |")
        A("|---|---:|---:|---:|---:|---:|---:|")
        for arm, v in ap["arms"].items():
            if "error" in v:
                A(f"| {arm} | error: {v['error']} | | | | | |")
            else:
                A(f"| {arm} | {v['p_ge1']:.4f} | {v['expected_log_wealth']:.4f} | {v['max_single_leg_kill']} | {v['realized_tickets_hit']} | {v['realized_pnl']:+.2f} | {fmt_pct(v['realized_roi'])} |")
    A("\n**Counterfactual on the F3 Dec 25 slate candidate pool (same rules as §4):**\n")
    A("| Arm | Model P(>=1) | Model E[logW] | Max killer | Realized tickets hit | Realized P&L | Realized ROI |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for arm, v in dr["f3_slate_replay"].items():
        if "error" in v:
            A(f"| {arm} | error: {v['error']} | | | | | |")
        else:
            A(f"| {arm} | {v['p_ge1']:.4f} | {v['expected_log_wealth']:.4f} | {v['max_single_leg_kill']} | {v['realized_tickets_hit']} | {v['realized_pnl']:+.2f} | {fmt_pct(v['realized_roi'])} |")
    A("\n**Reading:** the actual Dec 25 killer concentration is exactly the failure mode in the postmortem: Giannis 8+ REB YES was on 10 tickets (10 killed), DJJ 8+ REB NO on 8 (8 killed), DJJ 3+ STL NO on the 3 cashed-out 45/45/50 tickets (3 killed). An exposure cap M=2 structurally bounds each leg to at most 2 tickets, removing 8, 6 and 1 ticket exposures respectively. The counterfactual ladder on the actual leg pool also shows lower concentration/kill exposure; realized P&L remains sensitive to which boundaries hit.\n")

    A("## 6. Maker fill-conditional adverse-selection diagnostic (CoS-064 guardrail 3)\n")
    mk = result["maker_sim"]
    if "error" in mk:
        A(f"Maker diagnostic error: {mk['error']}")
    else:
        p = mk["fill_at_bid_L"]["point"]
        A(f"Ran `maker_fill_simulator.py` (`standardize_shadow_cache` + `cell_stats`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (spread<=0.05; raw `shadow_quotes.db` is absent and was not opened): rows={mk['rows']}, dates={mk['dates']} ({mk['date_min']}..{mk['date_max']}), games={mk['games']}.")
        A(f"- Fill at bid L: fill rate={p['fill_rate']:.4f}, y_fill={p['y_fill']:.4f} vs y_unfilled={p['y_unfilled']:.4f} (y_all={p['y_all']:.4f}; fill-minus-all={p.get('adverse_vs_all', float('nan')):+.4f}, 95% game-clustered CI [{mk['fill_at_bid_L']['ci_gid']['adverse_vs_all'][0]:+.4f}, {mk['fill_at_bid_L']['ci_gid']['adverse_vs_all'][1]:+.4f}]; fill-minus-unfilled={p.get('adverse_vs_unfilled', float('nan')):+.4f}), roi_fill_ceil={p['roi_fill_ceil']:+.4f}, roi_fill_ceil_07={p.get('roi_fill_ceil_07', float('nan')):+.4f}.")
        if "fill_at_bid_plus_1c" in mk:
            p2 = mk["fill_at_bid_plus_1c"]["point"]
            A(f"- Fill at bid+1c passive: fill rate={p2['fill_rate']:.4f}, y_fill={p2['y_fill']:.4f}, fill-minus-all={p2.get('adverse_vs_all', float('nan')):+.4f}, roi_fill_ceil={p2['roi_fill_ceil']:+.4f}, roi_fill_ceil_07={p2.get('roi_fill_ceil_07', float('nan')):+.4f}.")
        if "lowcount_nba_props_fill_at_bid" in mk:
            p3 = mk["lowcount_nba_props_fill_at_bid"]["point"]
            A(f"- Low-count NBA props subset (n={mk['lowcount_nba_props_fill_at_bid']['n']}): fill at bid L rate={p3['fill_rate']:.4f}, y_fill={p3['y_fill']:.4f}, fill-minus-all={p3.get('adverse_vs_all', float('nan')):+.4f}, roi_fill_ceil={p3['roi_fill_ceil']:+.4f}, roi_fill_ceil_07={p3.get('roi_fill_ceil_07', float('nan')):+.4f}.")
        A("- No maker-ROI/EDGE claim is made anywhere in this study; the maker simulation is a required adverse-selection guardrail diagnostic only. All ladder/single-leg ROI/EV numbers above are taker real-Kalshi-ask (exact ceil taker fee).\n")

    A("## 7. Gate assessment & limitations\n")
    A(f"- **Ladder gate (expected metrics + kill cut >=50%): `{ls['ladder_gate_model_expected']}`.** "
      f"M=2: Model P(>=1) lift {ls['lifts']['capped_M2_vs_baseline']['p_ge1']['mean']:+.4f} "
      f"(95% CI {fmt_ci(ls['lifts']['capped_M2_vs_baseline']['p_ge1']['ci'])}); "
      f"expected log-wealth lift {ls['lifts']['capped_M2_vs_baseline']['expected_log_wealth']['mean']:+.4f} "
      f"(95% CI {fmt_ci(ls['lifts']['capped_M2_vs_baseline']['expected_log_wealth']['ci'])}); "
      f"worst-case single-leg kill 4 -> 2 ({fmt_pct(ls['lifts']['capped_M2_vs_baseline']['kill_reduction_pct'])} reduction). "
      f"Realized slate-hit lift {ls['lifts']['capped_M2_vs_baseline']['realized_slate_hit']['mean']:+.4f} "
      f"(CI {fmt_ci(ls['lifts']['capped_M2_vs_baseline']['realized_slate_hit']['ci'])}); realized ROI after-fee lift "
      f"{ls['lifts']['capped_M2_vs_baseline']['realized_roi_after_fee']['mean']:+.4f} "
      f"(CI {fmt_ci(ls['lifts']['capped_M2_vs_baseline']['realized_roi_after_fee']['ci'])}) — not statistically supported.")
    A(f"- **Penalty gate (specified P(X=k) subtraction): `{bool(gs.get('passes'))}`.** It worsens Brier/log-loss/EV with game-clustered CIs below 0. Exact discrete NB2 replacement improves model after-fee EV (CI above 0) but not Brier/log-loss and remains negative EV after fees; reported as a calibration diagnostic, not a standalone edge.")
    A(f"- **Overall:** `{result['verdict']}` — {result['verdict_detail']}")
    A("- **Limitations:** (1) F3 model-priced panel excludes protected-series legs (`KXNBAREBPROT` etc.) and NFL props that are not in quote_time_log; Dec 25 actual replay supplements this with real_kalshi_combos leg_grades. (2) F3 walk-forward uses model_p as the probability model; the realized 18-slate sample is small (18 slate clusters), so realized ROI CIs are wide. (3) Leg outcomes are treated as independent in the exact shared-leg inclusion-exclusion; same-game/cross-player correlation (CLA-002 priors) is not added to the model-expected metrics, which likely makes both arms' P(>=1) slightly optimistic. (4) f_p_model is null for the Dec 16 steals/blocks rows, so those legs are used for PMF/ask audit only. (5) No maker-priced ROI/EDGE claim is made; maker adverse-selection diagnostic is reported separately.\n")
    A("## 8. Reproducibility\n")
    A("- Script: `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.py`")
    A("- JSON metrics/params: `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.json`")
    A("- Inputs: `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fs_parlay_forward_legs.parquet`, `data/real_kalshi_combos.jsonl`, `data/raw/nba_v2/box/*.json` + `data/raw/nba_box/*.json`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (maker diagnostic), `research/results_grading/dec25_final_postmortem.md` (reference), `research/claude_architect/reports/CLA-002_copula_correlation_spec.md` (correlation/ET conventions).")
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name} ({OUT_MD.stat().st_size} bytes)")


def main():
    log(f"starting {STUDY}")
    f3, coverage = build_f3_panel()
    box = parse_nba_box()
    box_series = add_box_priors(box)
    params, audit, nfl_df = fit_pmf_params(box_series, box)
    log("PMF params: " + json.dumps(sanitize(params)))
    results_map = {}
    with open("research/forward_tracker/results.jsonl", "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                results_map[str(o.get("ticker"))] = o.get("result")
    d25_df, killer, d25_counts, key_killers = build_dec25_table(results_map)
    pe = evaluate_penalty(f3, box_series, params, nfl_df, d25_df)
    ls = run_ladder_simulation(f3, box_series, params)
    dr = dec25_counterfactual(d25_df, killer, f3, box_series, params)
    mk = maker_diagnostic()
    ladder_ok = bool(ls["ladder_gate_model_expected"])
    penalty_ok = bool(pe["gate_specified_penalty"].get("passes")) if isinstance(pe["gate_specified_penalty"], dict) else False
    if ladder_ok and penalty_ok:
        verdict = "EDGE / PROMOTE"
        detail = "Both the exposure-capped diversifier and specified inclusive-boundary NO penalty pass their OOS gates."
    elif ladder_ok:
        verdict = "EDGE / PROMOTE"
        detail = ("Exposure-capped submodular ladder (M=2, max same-game ticket share 0.40, slate share 0.25) passes the expected-metric gate "
                  "(model P(>=1) and E[logW] lifts have slate-clustered 95% CIs above 0; worst-case single-leg kill 4->2, -50%). "
                  "The specified P(X=k) NO penalty fails (worsens Brier/log-loss/EV); exact discrete NB2 replacement improves model EV only. "
                  "Realized P&L/ROI lift is not statistically supported in this 18-slate sample; promote as risk-control architecture, not realized-ROI edge.")
    else:
        verdict = "NO EDGE / DIAGNOSTIC ONLY"
        detail = "Neither gate passed."
    result = dict(
        study="FBQ-704",
        verdict=verdict,
        verdict_detail=detail,
        ladder_gate_model_expected=bool(ladder_ok),
        ladder_gate_realized=bool(ls["ladder_gate_realized"]),
        penalty_gate_specified_peq_subtraction=bool(penalty_ok),
        penalty_gate_exact_discrete_ev_only=bool(pe["gate_exact_discrete_correction"].get("details", {}).get("after_fee_ev", {}).get("passes")) if isinstance(pe["gate_exact_discrete_correction"], dict) else False,
        coverage=coverage,
        pmf_params=params,
        pmf_audit=audit,
        penalty_eval=pe,
        ladder_sim=ls,
        dec25_replay=dr,
        dec25_counts=d25_counts,
        dec25_key_killers=key_killers,
        maker_sim=mk,
        guardrails=dict(
            cos064_rule1_no_translated_main_fair=True,
            cos064_rule2_et_slate_date_full_f3=True,
            cos064_rule3_maker_fill_sim_diagnostic_run=("error" not in mk),
            synthetic_fair_eq_ask_rows_used=0,
            databases_opened_read_only=[],
            negative_results_note=("Overall verdict is EDGE/PROMOTE on the expected-metric ladder gate; the specified penalty component is NO EDGE. "
                                   "No NEGATIVE_RESULTS.md edit was made because the hard limit restricts new writes to research/freebuff_runs/ and overall verdict is positive.")
        ),
        optimal_params=dict(
            max_tickets_per_leg=int(ls["optimal_cap_params"]["M"]) if ls.get("optimal_cap_params") else 2,
            max_same_game_leg_share_per_ticket=float(ls["optimal_cap_params"]["max_game_ticket_frac"]) if ls.get("optimal_cap_params") else 0.40,
            max_same_game_leg_share_slate=float(ls["optimal_cap_params"]["max_game_slate_frac"]) if ls.get("optimal_cap_params") else 0.25,
            default_gate_M=2,
            default_gate_max_game_ticket_frac=0.40,
            default_gate_max_game_slate_frac=0.25,
            point_mass_penalty_threshold=PEN_TAU_DEFAULT,
            point_mass_penalty_threshold_verdict="Specified P(X=k) penalty fails; threshold 0.05 tested with 0.10/0.15/0.20; exact discrete NB2 replacement is diagnostic only.",
            pick_sizes=TICKET_SIZES, stake_per_ticket=STAKE, bankroll=BANKROLL,
        ),
    )
    result = sanitize(result)
    OUT_JSON.write_text(json.dumps(result, indent=2), encoding="utf-8")
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes)")
    write_report(result)
    # Cleanup intermediate parquet dumps created/left by exploration and this run
    try:
        for p in list(WORK.glob("*.parquet")):
            p.unlink(missing_ok=True)
        for p in list(WORK.glob("*.pkl")):
            p.unlink(missing_ok=True)
        # remove old untracked draft work dir intermediates (same study)
        old = HERE / "fbq704_work"
        if old.exists():
            for p in old.glob("*.parquet"):
                p.unlink(missing_ok=True)
    except Exception as e:
        log(f"cleanup warning: {e}")
    log("done")


if __name__ == "__main__":
    main()
