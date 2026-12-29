#!/usr/bin/env python3
"""FBQ-504: Multi-Quantile Alt-Rung Curve Predictor (CatBoost + Monotone Quantile Neural Net)
Across NBA, NCAAB, NHL & NFL.
Research-only study. Zero live wiring, zero betting/API calls, all outputs inside
research/freebuff_runs/. All SQLite DBs opened strictly read-only (mode=ro).
"""
import os, sys, json, sqlite3, math, time, hashlib, subprocess, glob, shutil, re, unicodedata, bisect
from pathlib import Path
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd
import duckdb
from scipy import stats as sps

T0 = time.time()
SEED = 504504
rng_global = np.random.default_rng(SEED)
FB = Path(__file__).resolve().parent
ROOT = FB.parent.parent
DATA = ROOT / "data"
OUT_STEM = "fbq504_ml_multi_quantile_alt_rung_curve_predictor"
OUT_SCRIPT = FB / f"{OUT_STEM}.py"
OUT_JSON = FB / f"{OUT_STEM}.json"
OUT_MD = FB / f"{OUT_STEM}.md"
MASTER = FB / "MASTER_FINDINGS.md"
WORK = FB / "_fbq504_work"
SHADOW_SIM = FB / "fbq404_work" / "shadow_sim.parquet"
FROZEN_EVAL = FB / "frozen_evaluator.py"
BLIND_RECOMP = FB / "blind_recompute.py"
VERIFIER = FB / "verify_study_evidence.py"
MAKER_SIM = FB / "maker_fill_simulator.py"
ODDS_DB = DATA / "odds_hist.db"
FS_NBA = FB / "fs_nba_base.parquet"
FS_PARLAY = FB / "fs_parlay_legs.parquet"
FS_NFL = FB / "fs_nfl_dataset.parquet"
FS_NHL = FB / "fs_nhl_dataset.parquet"
FS_CBB = FB / "fs_ncaab_features.parquet"
CBB_GAMES = DATA / "cbb" / "games.parquet"
QUOTE_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RESULTS_JL = ROOT / "research" / "forward_tracker" / "results.jsonl"

SEED_LIST = [504001 + i for i in range(100000)]
SEED_IDX = [0]
def next_seed():
    SEED_IDX[0] += 1
    return SEED_LIST[SEED_IDX[0] % len(SEED_LIST)]

QGRID = np.round(np.arange(0.05, 0.951, 0.05), 2)  # 19 quantiles 0.05..0.95
KQ = len(QGRID)
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 20
MIN_DATES_EDGE = 15
NOV_EXCL = ("2026-11-28", "2026-11-29")
DEC_START, DEC_END = "2026-12-01", "2026-12-31"

F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS",
             "KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"]
SERIES_TO_TASK = {
    "KXNBAPTS": ("NBA", "pts"), "KXNBAREB": ("NBA", "reb"), "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"), "KXNHLPTS": ("NHL", "player_points"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"), "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
}
TASK_LIST = [
    ("NBA", "pts"), ("NBA", "reb"), ("NBA", "ast"), ("NBA", "tpm"),
    ("NFL", "player_reception_yds"), ("NFL", "player_receptions"), ("NFL", "player_rush_yds"),
    ("NHL", "player_points"), ("NHL", "player_shots_on_goal"),
    ("NCAAB", "total"), ("NCAAB", "spread"), ("NCAAB", "moneyline"),
]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]

def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)

def fnum(x):
    try:
        if x is None: return None
        v = float(x)
        if not np.isfinite(v): return None
        return v
    except Exception:
        return None

def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(float(o)) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    return o

def write_json(path, obj):
    with open(path, "w") as f:
        json.dump(sanitize(obj), f, indent=1, allow_nan=False)

def kalshi_fee(p):
    p = np.asarray(p, dtype=float)
    p = np.clip(p, 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def et_date_from_utc(series):
    dt = pd.to_datetime(series, utc=True, errors="coerce")
    return dt.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")

def norm_text(s):
    if s is None or (isinstance(s, float) and not np.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace(".", " ").replace("'", " ").replace(",", " ")
    return " ".join(s.split())

def name_key(s):
    t = norm_text(s).split()
    if not t:
        return ("", "")
    return (t[0][0], t[-1])

def team_key(s):
    return norm_text(s).replace(" ", "")

def norm_person(s):
    # unify Kalshi full player names and abbreviated box names
    return name_key(s)

# ---------------- multiplicity ----------------
def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(n, dtype=float)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return np.clip(q, 0.0, 1.0)

def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(n, dtype=float)
    prev = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        val = max(prev, p[idx] * (n - rank + 1))
        q[idx] = val
        prev = val
    return np.clip(q, 0.0, 1.0)

# ---------------- bootstrap ----------------
def boot_mean_delta(y, base_loss, model_loss, cluster, B=B_BOOT, seed=SEED):
    """Paired loss delta = model_loss - base_loss, cluster bootstrap. Returns dict."""
    d = np.asarray(model_loss - base_loss, dtype=float)
    cl = pd.factorize(pd.Series(cluster))[0]
    C = int(cl.max()) + 1 if len(cl) else 0
    n = len(d)
    if n == 0 or C < 2:
        return {"n": int(n), "n_clusters": int(C), "delta": fnum(np.mean(d)) if n else None,
                "ci_lo": None, "ci_hi": None, "p_two": 1.0}
    sums = np.bincount(cl, weights=d, minlength=C)
    cnts = np.bincount(cl, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draw = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(draw, [2.5, 97.5])
    delta = float(np.mean(d))
    p_lo = float(np.mean(draw <= 0.0))
    p_hi = float(np.mean(draw >= 0.0))
    p_two = min(1.0, 2.0 * min(p_lo, p_hi))
    return {"n": int(n), "n_clusters": int(C), "delta": fnum(delta), "ci_lo": fnum(lo),
            "ci_hi": fnum(hi), "p_two": float(p_two)}

def boot_roi(pnl, cluster, B=B_BOOT, seed=SEED):
    """Cluster bootstrap mean pnl (net-of-fee) with 95% CI and one/two-sided p."""
    pnl = np.asarray(pnl, dtype=float)
    cl = pd.factorize(pd.Series(cluster))[0]
    C = int(cl.max()) + 1 if len(cl) else 0
    n = len(pnl)
    if n == 0 or C < 2:
        return {"n": int(n), "n_clusters": int(C), "roi": fnum(np.mean(pnl)) if n else None,
                "ci_lo": None, "ci_hi": None, "p_two": 1.0, "p_pos": 1.0}
    sums = np.bincount(cl, weights=pnl, minlength=C)
    cnts = np.bincount(cl, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draw = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(draw, [2.5, 97.5])
    roi = float(np.mean(pnl))
    p_pos = float(np.mean(draw <= 0.0))
    p_neg = float(np.mean(draw >= 0.0))
    p_two = min(1.0, 2.0 * min(p_pos, p_neg))
    return {"n": int(n), "n_dates": int(len(set(cluster))) if n else 0,
            "n_clusters": int(C), "roi": fnum(roi), "ci_lo": fnum(lo), "ci_hi": fnum(hi),
            "p_two": float(p_two), "p_pos": float(p_pos)}

# ---------------- quantile curve helpers ----------------
def curve_mean(Q):
    """Expected value of piecewise-linear quantile curve with linear tail extrapolation."""
    q = QGRID
    q0, q1 = q[0], q[1]
    ql, ql2 = q[-1], q[-2]
    slope_lo = (Q[:, 1] - Q[:, 0]) / (q1 - q0)
    ext0 = Q[:, 0] - slope_lo * q0
    slope_hi = (Q[:, -1] - Q[:, -2]) / (ql - ql2)
    ext1 = Q[:, -1] + slope_hi * (1.0 - ql)
    mean = q0 * (ext0 + Q[:, 0]) / 2.0 + (1.0 - ql) * (Q[:, -1] + ext1) / 2.0
    for i in range(KQ - 1):
        mean = mean + (q[i + 1] - q[i]) * (Q[:, i] + Q[:, i + 1]) / 2.0
    return mean

def anchor_curve(Q, mu):
    Q = np.sort(np.asarray(Q, dtype=float), axis=1)
    m = curve_mean(Q)
    return Q + (np.asarray(mu, dtype=float) - m)[:, None]

def curve_cdf(Q, thr):
    """F(thr) = P(Y <= thr) from anchored sorted quantile curve, linear interp + normal tail extrapolation."""
    thr = np.asarray(thr, dtype=float)
    lo_v = Q[:, 0] - (Q[:, 1] - Q[:, 0]) / (QGRID[1] - QGRID[0]) * QGRID[0]
    hi_v = Q[:, -1] + (Q[:, -1] - Q[:, -2]) / (QGRID[-1] - QGRID[-2]) * (1.0 - QGRID[-1])
    s_lo = (Q[:, 1] - Q[:, 0]) / (QGRID[1] - QGRID[0])
    s_hi = (Q[:, -1] - Q[:, -2]) / (QGRID[-1] - QGRID[-2])
    s_lo = np.maximum(s_lo, 1e-6)
    s_hi = np.maximum(s_hi, 1e-6)
    F = np.empty(len(thr), dtype=float)
    for i in range(len(thr)):
        t = thr[i]
        if t <= lo_v[i]:
            z = (t - lo_v[i]) / (s_lo[i] * sps.norm.ppf(QGRID[0]))
            F[i] = QGRID[0] * float(sps.norm.cdf(z))
        elif t >= hi_v[i]:
            z = (t - hi_v[i]) / (s_hi[i] * (1.0 - sps.norm.ppf(QGRID[-1])))
            F[i] = 1.0 - (1.0 - QGRID[-1]) * float(sps.norm.cdf(-z))
        else:
            F[i] = float(np.interp(t, Q[i, :], QGRID))
    return np.clip(F, 0.0, 1.0)

def curve_prob_yes(Q, thr, orient_gt):
    F = curve_cdf(Q, thr)
    og = np.asarray(orient_gt, dtype=bool)
    return np.where(og, 1.0 - F, F)

# ---------------- F3 coverage / results ----------------
def load_results():
    mp = {}
    n_lines = 0
    n_fin = 0
    settled_dates = set()
    bad = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            n_lines += 1
            try:
                o = json.loads(line)
            except Exception:
                bad += 1
                continue
            t = o.get("ticker")
            r = str(o.get("result", "")).lower()
            st = str(o.get("status", "")).lower()
            if not t or r not in ("yes", "no"):
                continue
            if st and st != "finalized":
                continue
            n_fin += 1
            mp[t] = 1 if r == "yes" else 0
            s = o.get("settled")
            if s:
                try:
                    dt = pd.to_datetime(s, utc=True)
                    settled_dates.add(dt.tz_convert("America/New_York").strftime("%Y-%m-%d"))
                except Exception:
                    pass
    return {"tickers": mp, "n_lines": n_lines, "n_finalized": n_fin, "n_bad_json": bad,
            "n_unique_tickers": len(mp), "settled_et_dates": sorted(settled_dates)}

def f3_coverage():
    files = sorted(glob.glob(str(QUOTE_DIR / "*.parquet")))
    files_sql = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    con = duckdb.connect()
    base = f"""
      SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers,
             COUNT(DISTINCT game_key) AS n_games,
             COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_et_dates,
             MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS min_et,
             MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS max_et
      FROM read_parquet({files_sql})
    """
    q = con.execute(base).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
      SELECT sport, COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers,
             COUNT(DISTINCT game_key) AS n_games,
             COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_et_dates
      FROM read_parquet({files_sql}) GROUP BY sport ORDER BY n_tickers DESC
    """).df().to_dict("records")
    dates = con.execute(f"""
      SELECT DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
      FROM read_parquet({files_sql}) ORDER BY et_date
    """).df()["et_date"].astype(str).tolist()
    res = load_results()
    # join settled results to quote tickers
    res_tickers_sql = "[" + ",".join("'" + t.replace("'", "''") + "'" for t in list(res["tickers"].keys())[:0]) + "]"
    joined = None
    tmp = WORK / "_res_tickers.csv"
    WORK.mkdir(exist_ok=True)
    pd.DataFrame({"ticker": list(res["tickers"].keys())}).to_csv(tmp, index=False)
    joined = con.execute(f"""
      WITH r AS (SELECT ticker FROM read_csv_auto('{str(tmp).replace(chr(92),'/')}')),
           q AS (SELECT ticker, game_key, game_start_utc FROM read_parquet({files_sql}))
      SELECT COUNT(DISTINCT q.ticker) AS n_joined_tickers,
             COUNT(DISTINCT q.game_key) AS n_joined_games,
             COUNT(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_joined_et_dates,
             MIN(CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS min_joined_et,
             MAX(CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS max_joined_et
      FROM q JOIN r ON q.ticker = r.ticker
    """).df().iloc[0].to_dict()
    try:
        tmp.unlink()
    except Exception:
        pass
    nov_present = [d for d in dates if d in NOV_EXCL]
    cov = {
        "quote_log_files": len(files), "quote_log": q, "quote_log_et_dates": dates,
        "quote_log_by_sport": by_sport, "results_jsonl": {
            "n_lines": res["n_lines"], "n_finalized": res["n_finalized"],
            "n_unique_tickers": res["n_unique_tickers"], "n_bad_json": res["n_bad_json"],
            "settled_et_dates": res["settled_et_dates"],
            "n_settled_et_dates": len(res["settled_et_dates"]),
        },
        "results_joined_quote": joined,
        "nov28_29_present_in_quote_log": nov_present,
        "full_f3_coverage_gate": bool(
            int(q["n_et_dates"]) >= 15 and int(q["n_tickers"]) >= 23000 and
            int(res["n_finalized"]) >= 23000 and int(joined["n_joined_et_dates"]) >= 15 and
            int(joined["n_joined_tickers"]) >= 23000 and len(nov_present) == 0
        ),
    }
    return cov, res

# ---------------- box parsers ----------------
def _to_float(x):
    try:
        return float(str(x).strip())
    except Exception:
        return np.nan

def _min_from_clock(s):
    try:
        parts = str(s).strip().split(":")
        return float(parts[0]) + float(parts[1]) / 60.0
    except Exception:
        return np.nan

def parse_nba_boxes():
    rows = []
    seen = set()
    files = sorted(glob.glob(str(DATA / "raw" / "nba_v2" / "box" / "*.json"))) + \
            sorted(glob.glob(str(DATA / "raw" / "nba_box" / "*.json")))
    for f in files:
        try:
            o = json.load(open(f))
        except Exception:
            continue
        gid = str(o.get("id", ""))
        date_et = et_date_from_utc(pd.Series([o.get("date")])).iloc[0]
        if not gid or not date_et:
            continue
        home_abbr = None
        for t in o.get("teams", []) or []:
            if isinstance(t, dict) and t.get("homeAway") == "home":
                home_abbr = (t.get("team") or {}).get("abbreviation")
        for tm in o.get("players", []) or []:
            team = (tm.get("team") or {}).get("abbreviation") or ""
            stats_list = tm.get("statistics") or []
            if not stats_list:
                continue
            st = stats_list[0]
            names = st.get("names") or []
            keys = st.get("keys") or []
            def col_idx(*cands):
                for c in cands:
                    if c in names:
                        return names.index(c)
                return None
            i_min = col_idx("MIN", "minutes")
            i_pts = col_idx("PTS", "points")
            i_reb = col_idx("REB", "rebounds")
            i_ast = col_idx("AST", "assists")
            i_3pt = col_idx("3PT", "threePointFieldGoalsMade-threePointFieldGoalsAttempted")
            i_stl = col_idx("STL", "steals")
            i_blk = col_idx("BLK", "blocks")
            i_tov = col_idx("TO", "turnovers")
            for a in st.get("athletes") or []:
                p = a.get("athlete") or {}
                name = p.get("displayName") or p.get("shortName") or ""
                if not name:
                    continue
                key = norm_text(name)
                dk = (gid, key)
                if dk in seen:
                    continue
                seen.add(dk)
                vals = a.get("stats") or []
                def gv(i):
                    if i is None or i >= len(vals):
                        return np.nan
                    v = str(vals[i])
                    if "-" in v:
                        v = v.split("-")[0]
                    if v in ("", "-", "None"):
                        return np.nan
                    return _to_float(v)
                mn = gv(i_min)
                dnp = bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or mn <= 0
                rows.append({
                    "gid": gid, "date_et": date_et, "team": team, "team_key": team_key(team),
                    "player": name, "player_key": key, "min": mn, "dnp": dnp,
                    "pts": gv(i_pts), "reb": gv(i_reb), "ast": gv(i_ast), "tpm": gv(i_3pt),
                    "stl": gv(i_stl), "blk": gv(i_blk), "tov": gv(i_tov),
                    "is_home": int(team == home_abbr) if home_abbr else 0,
                })
    df = pd.DataFrame(rows)
    return df

def parse_nhl_boxes():
    rows = []
    for f in sorted(glob.glob(str(DATA / "raw" / "nhl_box" / "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        gid = str(o.get("id", ""))
        date_et = et_date_from_utc(pd.Series([o.get("startTimeUTC") or o.get("gameDate")])).iloc[0]
        if not gid or not date_et:
            continue
        pb = o.get("playerByGameStats") or {}
        for side, tkey in (("awayTeam", "awayTeam"), ("homeTeam", "homeTeam")):
            team_obj = o.get(tkey) or {}
            team = team_obj.get("abbrev") or ""
            grp = pb.get(side) or {}
            for pos in ("forwards", "defense", "goalies"):
                for pl in grp.get(pos) or []:
                    nm = pl.get("name") or {}
                    if isinstance(nm, dict):
                        nm = nm.get("default") or ""
                    if not nm:
                        continue
                    toi = _min_from_clock(pl.get("toi"))
                    rows.append({
                        "gid": gid, "date_et": date_et, "team": team, "team_key": team_key(team),
                        "player": nm, "player_key": name_key(nm), "pos": pos,
                        "toi_min": toi, "points": _to_float(pl.get("points")),
                        "sog": _to_float(pl.get("sog")), "shifts": _to_float(pl.get("shifts")),
                        "goals": _to_float(pl.get("goals")), "assists": _to_float(pl.get("assists")),
                        "is_home": int(side == "homeTeam"),
                    })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates(["gid", "team_key", "player_key"], keep="first")
    return df

# ---------------- rolling prior features ----------------
def build_prop_prior_features(all_out):
    """all_out: date_et, pkey, y, minutes. Returns per-row strictly-prior features."""
    recs = []
    for pkey, g in all_out.groupby("pkey", sort=False):
        g = g.sort_values("date_et", kind="mergesort")
        vals = []
        mins = []
        dates = []
        ewm5 = np.nan
        ewm10 = np.nan
        min_ewm5 = np.nan
        for row in g.itertuples(index=False):
            d = row.date_et
            y = row.y
            m = row.minutes
            n = len(vals)
            if n > 0:
                arr = np.asarray(vals, dtype=float)
                mean = float(np.mean(arr))
                sd = float(np.std(arr, ddof=1)) if n > 1 else 0.0
                last = float(arr[-1])
                min_arr = np.asarray(mins, dtype=float)
                min_mean = float(np.mean(min_arr)) if len(min_arr) else np.nan
                rest = 7.0
                try:
                    rest = float((pd.Timestamp(d) - pd.Timestamp(dates[-1])).days)
                except Exception:
                    pass
                rest = max(0.0, min(30.0, rest))
                b2b = 1.0 if rest <= 1.0 else 0.0
                last7 = 0
                for x in dates:
                    try:
                        dd = (pd.Timestamp(d) - pd.Timestamp(x)).days
                        if 0 <= dd <= 7:
                            last7 += 1
                    except Exception:
                        pass
            else:
                mean = sd = last = min_mean = np.nan
                rest = 7.0
                b2b = 0.0
                last7 = 0
            recs.append({
                "pkey": pkey, "date_et": d, "prior_n": n, "prior_mean": mean,
                "prior_sd": sd, "ewm5": float(ewm5) if np.isfinite(ewm5) else np.nan,
                "ewm10": float(ewm10) if np.isfinite(ewm10) else np.nan,
                "last": last, "prior_min_mean": min_mean,
                "min_ewm5": float(min_ewm5) if np.isfinite(min_ewm5) else np.nan,
                "min_trend": (float(min_ewm5) - min_mean) if (np.isfinite(min_ewm5) and np.isfinite(min_mean)) else np.nan,
                "rest_days": rest, "b2b": b2b, "games_last7": last7,
            })
            if y is not None and np.isfinite(y):
                vals.append(float(y))
                dates.append(d)
                ewm5 = float(y) if not np.isfinite(ewm5) else 0.35 * float(y) + 0.65 * ewm5
                ewm10 = float(y) if not np.isfinite(ewm10) else 0.20 * float(y) + 0.80 * ewm10
                if m is not None and np.isfinite(m):
                    mins.append(float(m))
                    min_ewm5 = float(m) if not np.isfinite(min_ewm5) else 0.35 * float(m) + 0.65 * min_ewm5
    return pd.DataFrame(recs)

# ---------------- CBB team causal features ----------------
CBB_FEATS = [
    "f_h_off", "f_h_def", "f_a_off", "f_a_def", "f_h_margin", "f_a_margin",
    "f_h_margin_sd", "f_a_margin_sd", "f_h_total", "f_a_total", "f_h_total_sd", "f_a_total_sd",
    "f_h_pace", "f_a_pace", "f_pace_sum", "f_off_sum", "f_def_sum",
    "f_h_win_pct", "f_a_win_pct", "f_h_ot_rate", "f_a_ot_rate",
    "f_h_rest", "f_a_rest", "f_rest_diff", "f_h_b2b", "f_a_b2b",
    "f_h_3pa_rate", "f_a_3pa_rate", "f_h_tov_rate", "f_a_tov_rate",
    "f_h_oreb", "f_a_oreb", "f_h_fg3_pct", "f_a_fg3_pct",
    "f_h_games", "f_a_games", "f_neutral",
]

def build_cbb_team_features():
    g = pd.read_parquet(CBB_GAMES)
    g["game_id"] = g["game_id"].astype(str)
    g["start_dt"] = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    g["date_et"] = et_date_from_utc(g["start_utc"])
    cols = ["game_id", "season", "date_et", "start_utc", "start_dt", "home_id", "away_id",
            "home_abbr", "away_abbr", "home_name", "away_name", "home_score", "away_score",
            "home_h1", "away_h1", "periods", "final", "possessions", "neutral"]
    g = g[cols].copy()
    # team_box extras
    tb_files = [str(DATA / "cbb" / f"team_box_{y}.parquet") for y in range(2023, 2028)]
    tb_files = [f for f in tb_files if Path(f).exists()]
    tb = None
    if tb_files:
        con = duckdb.connect()
        fl = "[" + ",".join("'" + f + "'" for f in tb_files) + "]"
        tb = con.execute(f"""
          SELECT CAST(game_id AS VARCHAR) AS game_id, CAST(team_id AS VARCHAR) AS team_id,
                 three_point_field_goals_attempted AS fg3a, field_goals_attempted AS fga,
                 team_turnovers AS tov, offensive_rebounds AS oreb, three_point_field_goal_pct AS fg3pct,
                 team_score AS tb_score
          FROM read_parquet({fl})
        """).df()
        tb = tb.drop_duplicates(["game_id", "team_id"], keep="first")
    tg_rows = []
    for r in g.itertuples(index=False):
        if pd.isna(r.start_dt):
            continue
        for side, opp in (("home", "away"), ("away", "home")):
            tg_rows.append({
                "game_id": r.game_id, "season": r.season, "date_et": r.date_et, "start_dt": r.start_dt,
                "team_id": str(getattr(r, f"{side}_id")), "opp_id": str(getattr(r, f"{opp}_id")),
                "pts_for": getattr(r, f"{side}_score"), "pts_ag": getattr(r, f"{opp}_score"),
                "h1_for": getattr(r, f"{side}_h1"), "h1_ag": getattr(r, f"{opp}_h1"),
                "periods": r.periods, "final": bool(r.final), "poss": r.possessions,
                "neutral": int(bool(r.neutral)),
            })
    tg = pd.DataFrame(tg_rows)
    if tb is not None:
        tg = tg.merge(tb, on=["game_id", "team_id"], how="left")
        tg["pts_for"] = tg["pts_for"].where(tg["pts_for"].notna(), tg["tb_score"])
    else:
        for c in ["fg3a", "fga", "tov", "oreb", "fg3pct", "tb_score"]:
            tg[c] = np.nan
    tg["pace"] = tg["poss"]
    tg["fg3_rate"] = np.where((tg["fga"].fillna(0) > 0), tg["fg3a"] / tg["fga"], np.nan)
    tg["tov_rate"] = np.where((tg["poss"].fillna(0) > 0), tg["tov"] / tg["poss"], np.nan)
    out = []
    for team_id, grp in tg.groupby("team_id", sort=False):
        grp = grp.sort_values(["start_dt", "game_id"], kind="mergesort")
        hist = []
        for r in grp.itertuples(index=False):
            d = r.start_dt
            prior = [h for h in hist if h["start_dt"] < d]
            n = len(prior)
            if n > 0:
                pf = np.array([h["pts_for"] for h in prior], dtype=float)
                pa = np.array([h["pts_ag"] for h in prior], dtype=float)
                marg = pf - pa
                tot = pf + pa
                pace = np.array([h["pace"] for h in prior], dtype=float)
                h1f = np.array([h["h1_for"] for h in prior], dtype=float)
                h1a = np.array([h["h1_ag"] for h in prior], dtype=float)
                fg3r = np.array([h["fg3_rate"] for h in prior], dtype=float)
                tovr = np.array([h["tov_rate"] for h in prior], dtype=float)
                oreb = np.array([h["oreb"] for h in prior], dtype=float)
                fg3p = np.array([h["fg3pct"] for h in prior], dtype=float)
                periods = np.array([h["periods"] for h in prior], dtype=float)
                def nmean(a):
                    a = a[np.isfinite(a)]
                    return float(np.mean(a)) if len(a) else np.nan
                def nsd(a):
                    a = a[np.isfinite(a)]
                    return float(np.std(a, ddof=1)) if len(a) > 1 else np.nan
                last_dt = max(h["start_dt"] for h in prior)
                rest = float((d - last_dt).total_seconds() / 86400.0)
                rest = max(0.0, min(30.0, rest))
                b2b = 1.0 if rest <= 1.2 else 0.0
                rec = {
                    "game_id": r.game_id, "team_id": team_id, "prior_games": n,
                    "off": nmean(pf), "def": nmean(pa), "margin": nmean(marg), "margin_sd": nsd(marg),
                    "total": nmean(tot), "total_sd": nsd(tot), "pace": nmean(pace),
                    "h1_off": nmean(h1f), "h1_def": nmean(h1a),
                    "win_pct": float(np.mean(marg > 0)),
                    "ot_rate": nmean((periods > 2).astype(float)) if len(periods) else np.nan,
                    "close_rate": float(np.mean(np.abs(marg) <= 5)) if n else np.nan,
                    "fg3_rate": nmean(fg3r), "tov_rate": nmean(tovr), "oreb": nmean(oreb), "fg3pct": nmean(fg3p),
                    "rest": rest, "b2b": b2b,
                }
            else:
                rec = {"game_id": r.game_id, "team_id": team_id, "prior_games": 0,
                       "off": np.nan, "def": np.nan, "margin": np.nan, "margin_sd": np.nan,
                       "total": np.nan, "total_sd": np.nan, "pace": np.nan,
                       "h1_off": np.nan, "h1_def": np.nan, "win_pct": np.nan, "ot_rate": np.nan,
                       "close_rate": np.nan, "fg3_rate": np.nan, "tov_rate": np.nan, "oreb": np.nan,
                       "fg3pct": np.nan, "rest": 7.0, "b2b": 0.0}
            out.append(rec)
            if bool(r.final) and np.isfinite(r.pts_for) and np.isfinite(r.pts_ag):
                hist.append({"start_dt": d, "pts_for": float(r.pts_for), "pts_ag": float(r.pts_ag),
                             "pace": r.pace, "h1_for": r.h1_for, "h1_ag": r.h1_ag,
                             "fg3_rate": r.fg3_rate, "tov_rate": r.tov_rate,
                             "oreb": r.oreb, "fg3pct": r.fg3pct, "periods": r.periods})
    tf = pd.DataFrame(out)
    # join home and away prior features to game level
    h = tf.rename(columns={c: "h_" + c for c in tf.columns if c not in ("game_id", "team_id")})
    a = tf.rename(columns={c: "a_" + c for c in tf.columns if c not in ("game_id", "team_id")})
    h["team_id"] = h["team_id"].astype(str)
    a["team_id"] = a["team_id"].astype(str)
    g2 = g.copy()
    g2["home_id"] = g2["home_id"].astype(str)
    g2["away_id"] = g2["away_id"].astype(str)
    g2 = g2.merge(h, left_on=["game_id", "home_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"])
    g2 = g2.merge(a, left_on=["game_id", "away_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"])
    feat = pd.DataFrame({"game_id": g2["game_id"].values})
    for c in CBB_FEATS:
        if c.startswith("f_h_") and ("h_" + c[4:]) in g2.columns:
            feat[c] = g2["h_" + c[4:]].values
        elif c.startswith("f_a_") and ("a_" + c[4:]) in g2.columns:
            feat[c] = g2["a_" + c[4:]].values
    feat["f_pace_sum"] = g2["h_pace"] + g2["a_pace"]
    feat["f_off_sum"] = g2["h_off"] + g2["a_off"]
    feat["f_def_sum"] = g2["h_def"] + g2["a_def"]
    feat["f_rest_diff"] = g2["h_rest"] - g2["a_rest"]
    feat["f_neutral"] = g2["neutral"].astype(float)
    base_cols = ["game_id", "season", "date_et", "start_utc", "home_id", "away_id", "home_abbr", "away_abbr",
                 "home_name", "away_name", "home_score", "away_score", "periods", "final", "neutral",
                 "home_h1", "away_h1", "date_et"]
    base_cols = list(dict.fromkeys(base_cols))
    gf = g2[base_cols].merge(feat, on="game_id", how="left")
    return gf

# ---------------- historical panels ----------------
NBA_MKT_MAP = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
NBA_FEATS = ["f_prior_mean", "f_prior_sd", "f_ewm5", "f_ewm10", "f_last", "f_min_mean",
             "f_min_ewm5", "f_min_trend", "f_rest_days", "f_b2b", "f_games_last7", "f_prior_n", "f_is_home"]
NFL_FEATS = ["f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr", "f_route", "f_snap",
             "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp",
             "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_line_vs_modal", "f_prior_over",
             "f_mean", "f_sd", "f_prior_miss", "f_n_prior", "f_min_mean"]
NHL_FEATS = ["f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3",
             "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10",
             "f_opp_team_gf10", "f_opp_team_ga10", "f_rest", "f_b2b", "f_spread", "f_total",
             "f_implied", "f_line_vs_modal", "f_prior_over", "f_mean", "f_sd", "f_n_prior"]
COMMON_MKT_FEATS = ["f_main_line", "f_p_main", "f_mu_mkt", "f_z_main", "f_mkt_disp",
                    "f_n_rungs", "f_ladder_sigma", "f_hit_rate_line"]
TASK_FEATS = {}
for _m in ("pts", "reb", "ast", "tpm"):
    TASK_FEATS[("NBA", _m)] = NBA_FEATS + COMMON_MKT_FEATS
for _m in ("player_reception_yds", "player_receptions", "player_rush_yds"):
    TASK_FEATS[("NFL", _m)] = NFL_FEATS + COMMON_MKT_FEATS
for _m in ("player_points", "player_shots_on_goal"):
    TASK_FEATS[("NHL", _m)] = NHL_FEATS + COMMON_MKT_FEATS
for _m in ("total", "spread", "moneyline"):
    TASK_FEATS[("NCAAB", _m)] = CBB_FEATS + COMMON_MKT_FEATS

def compute_hit_rate(rows, all_out):
    hist = {}
    for pkey, g in all_out.groupby("pkey", sort=False):
        g = g.sort_values("date_et", kind="mergesort")
        hist[pkey] = (g["date_et"].to_numpy(), g["y"].to_numpy(dtype=float))
    vals = []
    for r in rows.itertuples(index=False):
        h = hist.get(r.pkey)
        if h is None or not np.isfinite(r.main_line):
            vals.append(np.nan)
            continue
        dates, ys = h
        idx = np.searchsorted(dates, r.date_et, side="left")
        pref = ys[:idx]
        vals.append(float(np.mean(pref > r.main_line)) if len(pref) else np.nan)
    return np.asarray(vals, dtype=float)

def nba_odds_hist_consensus(base):
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    q = """
      SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price
      FROM prop_lines
      WHERE sport = 'basketball_nba' AND market IN ('player_points','player_rebounds','player_assists','player_threes')
        AND over_price IS NOT NULL AND under_price IS NOT NULL AND line IS NOT NULL
    """
    df = pd.read_sql_query(q, con)
    con.close()
    df["mkt"] = df["market"].map(NBA_MKT_MAP)
    df["pkey"] = df["player"].map(norm_text)
    df["commence_dt"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["snap_dt"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df["date_et"] = et_date_from_utc(df["commence_time"])
    df = df[(df["snap_dt"] <= df["commence_dt"]) & df["pkey"].astype(bool)]
    df = df.sort_values("snap_dt").drop_duplicates(["event_id", "book", "market", "pkey", "line"], keep="last")
    # American odds -> no-vig over prob
    def am_imp(o):
        o = np.asarray(o, dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(o > 0, 100.0 / (o + 100.0), np.where(o < 0, -o / (-o + 100.0), 0.5))
    p_over = am_imp(df["over_price"].values)
    p_under = am_imp(df["under_price"].values)
    s = p_over + p_under
    df["p_over_nv"] = np.where(s > 0, p_over / s, np.nan)
    df = df[np.isfinite(df["p_over_nv"])]
    grp = df.groupby(["event_id", "pkey", "mkt", "line"], as_index=False).agg(
        fair=("p_over_nv", "mean"), n_books=("book", "nunique"), date_et=("date_et", "first"))
    grp = grp[grp["n_books"] >= 2]
    # match to base player-game rows
    b = base[["uid", "gid", "date_et", "season", "player_key", "mkt", "actual", "line", "nv_over"]].copy()
    b = b.rename(columns={"line": "base_line", "nv_over": "base_nv"})
    m = grp.rename(columns={"pkey": "player_key"}).merge(
        b, on=["player_key", "date_et", "mkt"], how="inner", suffixes=("", "_b"))
    m["pkey"] = m["player_key"]
    return m

def build_hist_panels(nba_boxes, cbb_gf, diag):
    hist_pg = {}
    hist_rungs = {}
    # ----- NBA -----
    base = pd.read_parquet(FS_NBA)
    base["mkt"] = base["market"].map(NBA_MKT_MAP)
    base = base[base["mkt"].notna()].copy()
    base["gid"] = base["gid"].astype(str)
    base["date_et"] = base["date_et"].astype(str)
    base["player_key"] = base["player"].map(norm_text)
    base["actual"] = pd.to_numeric(base["actual"], errors="coerce")
    base["line"] = pd.to_numeric(base["line"], errors="coerce")
    base["nv_over"] = pd.to_numeric(base["nv_over"], errors="coerce")
    base["min_val"] = pd.to_numeric(base[["min"]].iloc[:, 0], errors="coerce") if "min" in base.columns else np.nan
    base = base[base["season"].isin(["2023-24", "2024-25", "2025-26"])]
    base = base[base["actual"].notna() & base["line"].notna() & base["nv_over"].between(0.01, 0.99)]
    base["uid"] = base["gid"] + "|" + base["player_key"] + "|" + base["mkt"]
    base = base.drop_duplicates("uid", keep="first")
    diag["nba_base_rows"] = int(len(base))
    # boxes outcome rows
    box_rows = nba_boxes[nba_boxes["gid"].notna()].copy()
    nba_prior = {}
    nba_allout = {}
    for m in ("pts", "reb", "ast", "tpm"):
        bo = base[base["mkt"] == m]
        ao = pd.concat([
            pd.DataFrame({"date_et": bo["date_et"].values, "pkey": bo["player_key"].values,
                          "y": bo["actual"].values, "minutes": bo["min_val"].values}),
            pd.DataFrame({"date_et": box_rows["date_et"].values, "pkey": box_rows["player_key"].values,
                          "y": box_rows[m].values, "minutes": box_rows["min"].values}),
        ], ignore_index=True)
        ao = ao[np.isfinite(pd.to_numeric(ao["y"], errors="coerce"))]
        ao["y"] = pd.to_numeric(ao["y"], errors="coerce")
        ao["minutes"] = pd.to_numeric(ao["minutes"], errors="coerce")
        ao = ao.drop_duplicates(["pkey", "date_et"], keep="first").sort_values(["pkey", "date_et"], kind="mergesort")
        pf = build_prop_prior_features(ao)
        pf = pf.rename(columns={"pkey": "player_key", "date_et": "date_et"})
        nba_prior[m] = pf
        nba_allout[m] = ao
        bo2 = bo.copy()
        bo2 = bo2.merge(pf.drop_duplicates(["player_key", "date_et"], keep="last"),
                        on=["player_key", "date_et"], how="left", suffixes=("", "_pf"))
        feat_map = {
            "f_prior_mean": bo2["prior_mean"], "f_prior_sd": bo2["prior_sd"],
            "f_ewm5": bo2["ewm5"], "f_ewm10": bo2["ewm10"], "f_last": bo2["last"],
            "f_min_mean": bo2["prior_min_mean"], "f_min_ewm5": bo2["min_ewm5"],
            "f_min_trend": bo2["min_trend"], "f_rest_days": bo2["rest_days"],
            "f_b2b": bo2["b2b"], "f_games_last7": bo2["games_last7"],
            "f_prior_n": bo2["prior_n"], "f_is_home": pd.to_numeric(bo2["home"], errors="coerce"),
        }
        pg = pd.DataFrame({
            "uid": bo2["uid"].values, "sport": "NBA", "market": m,
            "gid": bo2["gid"].values, "date": bo2["date_et"].values, "season": bo2["season"].values,
            "pkey": bo2["player_key"].values, "y": bo2["actual"].values,
            "main_line": bo2["line"].values, "p_main": bo2["nv_over"].values,
            "orient_gt": True, "thr_main": bo2["line"].values,
        })
        for c, v in feat_map.items():
            pg[c] = np.asarray(v, dtype=float)
        pg["f_hit_rate_line"] = compute_hit_rate(pg.rename(columns={"date": "date_et"}), ao)
        hist_pg[("NBA", m)] = pg.reset_index(drop=True)
    # NBA alt-rung consensus from odds_hist (read-only)
    cons = nba_odds_hist_consensus(base)
    diag["nba_odds_hist_consensus_rungs"] = int(len(cons))
    diag["nba_odds_hist_consensus_player_games"] = int(cons["uid"].nunique()) if len(cons) else 0
    if len(cons):
        # verify consensus vs nv_over on main line
        mm = cons[np.abs(cons["line"] - cons["base_line"]) < 1e-9]
        diag["nba_consensus_main_match_n"] = int(len(mm))
        if len(mm):
            diag["nba_consensus_main_corr"] = fnum(np.corrcoef(mm["fair"], mm["base_nv"])[0, 1])
            diag["nba_consensus_main_mae"] = fnum(np.mean(np.abs(mm["fair"] - mm["base_nv"])))
    for m in ("pts", "reb", "ast", "tpm"):
        pg = hist_pg[("NBA", m)]
        pg_by_uid = pg.set_index("uid")
        rows = []
        if len(cons):
            cm = cons[cons["mkt"] == m].copy()
            cm["uid"] = cm["uid"].astype(str)
            cm = cm[cm["uid"].isin(pg_by_uid.index)]
            for r in cm.itertuples(index=False):
                pr = pg_by_uid.loc[r.uid]
                rows.append({
                    "uid": r.uid, "sport": "NBA", "market": m, "pkey": r.pkey,
                    "gid": pr["gid"], "date": pr["date"], "season": pr["season"],
                    "line": float(r.line), "thr_Y": float(r.line), "orient_gt": True,
                    "y_yes": int(float(pr["y"]) > float(r.line)),
                    "p_market": float(r.fair), "is_main": bool(abs(float(r.line) - float(r.base_line)) < 1e-9),
                    "n_books": int(r.n_books), "source": "consensus_main",
                })
        rdf = pd.DataFrame(rows)
        # add base main rows missing from consensus
        if len(rdf):
            have = set(zip(rdf["uid"], np.round(rdf["line"].astype(float), 3)))
        else:
            have = set()
        extra = []
        for r in pg.itertuples(index=False):
            k = (r.uid, round(float(r.main_line), 3))
            if k in have:
                continue
            extra.append({
                "uid": r.uid, "sport": "NBA", "market": m, "pkey": r.pkey, "gid": r.gid,
                "date": r.date, "season": r.season, "line": float(r.main_line),
                "thr_Y": float(r.main_line), "orient_gt": True,
                "y_yes": int(float(r.y) > float(r.main_line)),
                "p_market": float(r.p_main), "is_main": True, "n_books": 0, "source": "consensus_main",
            })
        if extra:
            rdf = pd.concat([rdf, pd.DataFrame(extra)], ignore_index=True)
        if len(rdf):
            rdf = rdf[rdf["p_market"].between(0.01, 0.99) & np.isfinite(rdf["thr_Y"])]
        hist_rungs[("NBA", m)] = rdf.reset_index(drop=True)
        diag[f"nba_rungs_{m}"] = int(len(rdf))
    # ----- NFL / NHL -----
    pl = pd.read_parquet(FS_PARLAY)
    diag["parlay_banned_fair_eq_ask_used"] = 0
    def _prep_prop(sport, markets, feat_cols):
        d = pl[(pl["sport"] == sport) & (pl["price_source"] == "book_contract") & (pl["side"] == "YES") & (pl["market"].isin(markets))].copy()
        if len(d) == 0:
            return
        d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
        d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
        diag[f"{sport}_fair_eq_ask_rows"] = int((np.abs(d["fair"] - d["ask"]) < 1e-9).sum())
        d = d[d["fair"].between(0.01, 0.99) & d["hit"].notna() & pd.to_numeric(d["line"], errors="coerce").notna()]
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        d["actual"] = pd.to_numeric(d["actual"], errors="coerce")
        d["alt_dist"] = pd.to_numeric(d["alt_dist"], errors="coerce").fillna(999.0)
        d["gid"] = d["gid"].astype(str)
        d["date"] = d["date"].astype(str)
        d["pkey"] = d["player_key"].astype(str) if "player_key" in d.columns else d["entity"].astype(str)
        for m in markets:
            dm = d[d["market"] == m].copy()
            if len(dm) == 0:
                continue
            dm = dm.drop_duplicates(["gid", "entity", "line"], keep="first")
            dm["uid"] = dm["gid" + ""] + "|" + dm["entity"].astype(str) + "|" + m
            dm = dm.sort_values(["uid", "alt_dist", "line"], kind="mergesort")
            main = dm.groupby("uid", as_index=False).first()
            # outcome actual consistency across rungs
            pg = pd.DataFrame({
                "uid": main["uid"].values, "sport": sport, "market": m,
                "gid": main["gid"].values, "date": main["date"].values, "season": main["season"].values,
                "pkey": main["pkey"].values, "y": main["actual"].values,
                "main_line": main["line"].values, "p_main": main["fair"].values,
                "orient_gt": True, "thr_main": main["line"].values,
            })
            for c in feat_cols:
                pg[c] = pd.to_numeric(main[c], errors="coerce").values if c in main.columns else np.nan
            hist_pg[(sport, m)] = pg.reset_index(drop=True)
            rr = pd.DataFrame({
                "uid": dm["uid"].values, "sport": sport, "market": m, "pkey": dm["pkey"].values,
                "gid": dm["gid"].values, "date": dm["date"].values, "season": dm["season"].values,
                "line": dm["line"].values, "thr_Y": dm["line"].values, "orient_gt": True,
                "y_yes": pd.to_numeric(dm["hit"], errors="coerce").astype(float).values,
                "p_market": dm["fair"].values, "is_main": (dm["alt_dist"] == 0).values,
                "n_books": 1, "source": "consensus_main",
            })
            hist_rungs[(sport, m)] = rr.reset_index(drop=True)
            diag[f"{sport}_{m}_pg"] = int(len(pg))
            diag[f"{sport}_{m}_rungs"] = int(len(rr))
    _prep_prop("NFL", ["player_reception_yds", "player_receptions", "player_rush_yds"], NFL_FEATS)
    _prep_prop("NHL", ["player_points", "player_shots_on_goal"], NHL_FEATS)
    # ----- NCAAB -----
    games_map = cbb_gf[["game_id", "season", "date_et", "home_name", "away_name", "home_abbr", "away_abbr",
                         "home_score", "away_score", "periods", "final"]].copy()
    games_map["gid"] = games_map["game_id"].astype(str)
    d = pl[(pl["sport"] == "NCAAB") & (pl["price_source"] == "book_game_contract") & (pl["side"] == "YES") &
           (pl["market"].isin(["total", "spread", "moneyline"]))].copy()
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    diag["NCAAB_fair_eq_ask_rows"] = int((np.abs(d["fair"] - d["ask"]) < 1e-9).sum())
    d = d[d["fair"].between(0.01, 0.99)].copy()
    d["gid"] = d["gid"].astype(str)
    d = d.merge(games_map[["gid", "date_et", "home_name", "away_name", "home_score", "away_score", "periods", "final", "season"]],
                on="gid", how="left", suffixes=("", "_g"))
    # use fs_parlay season if present else cbb season mapping
    if "season" not in d.columns:
        d["season"] = np.nan
    season_map = {2025: "2024-25", 2026: "2025-26", 2024: "2024-25", 2027: "2026-27"}
    d["season"] = d["season"].where(d["season"].isin(["2023-24", "2024-25", "2025-26"]),
                                     d["season_g"].map(season_map))
    d = d[d["season"].isin(["2024-25", "2025-26"])]
    d["line"] = pd.to_numeric(d["line"], errors="coerce").fillna(0.0)
    d["date"] = d["date_et"].astype(str)
    d = d[d["home_score"].notna() & d["away_score"].notna() & (d["final"] == True)].copy()
    d["total_pts"] = d["home_score"] + d["away_score"]
    d["margin"] = d["home_score"] - d["away_score"]
    d["ordinal"] = d["entity"].astype(str).str.split("|").str[-1]
    d["suffix_home"] = d["ordinal"].eq("home_or_over")
    d = d[d["ordinal"].isin(["home_or_over", "away_or_under"])].copy()
    d["orient_gt"] = d["suffix_home"]
    d["thr_Y"] = np.where(d["market"] == "moneyline", 0.0, d["line"])
    d["y_yes"] = pd.to_numeric(d["hit"], errors="coerce")
    ok = 0
    tot = 0
    for r in d.itertuples(index=False):
        if r.market == "total":
            pred = int(r.total_pts > r.line) if r.suffix_home else int(r.total_pts < r.line)
        elif r.market == "spread":
            pred = int(r.margin > r.line) if r.suffix_home else int(r.margin < r.line)
        else:
            pred = int(r.margin > 0) if r.suffix_home else int(r.margin < 0)
        if np.isfinite(r.y_yes):
            tot += 1
            ok += int(int(r.y_yes) == pred)
    diag["ncaab_hist_orientation_agreement"] = fnum(ok / tot) if tot else None
    diag["ncaab_hist_orientation_n"] = tot
    # body: build features for each market (game-level rows)
    for m in ("total", "spread", "moneyline"):
        dm = d[d["market"] == m].copy()
        if len(dm) == 0:
            continue
        dm = dm.sort_values(["gid", "line"]).drop_duplicates(["gid"], keep="first")
        gf_idx = cbb_gf.set_index("game_id")
        rows = []
        rr = []
        for r in dm.itertuples(index=False):
            gm = gf_idx.loc[r.gid] if r.gid in gf_idx.index else None
            if r.market == "total":
                Y = float(r.total_pts)
                thrY = float(r.line)
                og_flag = bool(r.suffix_home)
            elif r.market == "spread":
                Y = float(r.margin)
                thrY = float(r.line)
                og_flag = bool(r.suffix_home)
            else:
                Y = float(r.margin)
                thrY = 0.0
                og_flag = bool(r.suffix_home)
            thr_yes = thrY
            uid = f"{r.gid}|{m}"
            row_pg = {"uid": uid, "sport": "NCAAB", "market": m, "gid": r.gid, "date": r.date,
                      "season": r.season, "pkey": r.gid, "y": Y, "main_line": thrY if r.market != "moneyline" else 0.0,
                      "p_main": float(r.fair), "orient_gt": og_flag, "thr_main": thrY}
            if gm is not None:
                for c in CBB_FEATS:
                    row_pg[c] = float(gm[c]) if c in gm.index else np.nan
            else:
                for c in CBB_FEATS:
                    row_pg[c] = np.nan
            rows.append(row_pg)
            rr.append({"uid": uid, "sport": "NCAAB", "market": m, "pkey": r.gid, "gid": r.gid,
                       "date": r.date, "season": r.season, "line": float(r.line) if r.market != "moneyline" else 0.0,
                       "thr_Y": thrY, "orient_gt": og_flag, "y_yes": float(r.y_yes),
                       "p_market": float(r.fair), "is_main": True, "n_books": 1, "source": "consensus_main"})
        if rows:
            hist_pg[("NCAAB", m)] = pd.DataFrame(rows).reset_index(drop=True)
            hist_rungs[("NCAAB", m)] = pd.DataFrame(rr).reset_index(drop=True)
            diag[f"NCAAB_{m}_pg"] = int(len(rows))
            diag[f"NCAAB_{m}_rungs"] = int(len(rr))
    return hist_pg, hist_rungs, nba_prior, nba_allout

# ---------------- F3 real Kalshi quote panel ----------------
def load_f3_quotes(res_map, diag):
    files = sorted(glob.glob(str(QUOTE_DIR / "*.parquet")))
    files_sql = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    con = duckdb.connect()
    df = con.execute(f"""
      WITH q AS (
        SELECT CAST(ticker AS VARCHAR) AS ticker, CAST(series AS VARCHAR) AS series,
               CAST(sport AS VARCHAR) AS sport, CAST(event_ticker AS VARCHAR) AS event_ticker,
               CAST(game_key AS VARCHAR) AS game_key, CAST(game_id AS VARCHAR) AS game_id,
               CAST(line AS DOUBLE) AS line, CAST(game_start_utc AS VARCHAR) AS game_start_utc,
               CAST(snapshot_ts_utc AS VARCHAR) AS snapshot_ts_utc,
               CAST(minutes_to_tip AS DOUBLE) AS minutes_to_tip,
               CAST(yes_bid AS DOUBLE) AS yes_bid, CAST(yes_ask AS DOUBLE) AS yes_ask,
               CAST(player AS VARCHAR) AS player, CAST(team AS VARCHAR) AS team,
               CAST(yes_sub_title AS VARCHAR) AS yes_sub_title, CAST(kalshi_title AS VARCHAR) AS kalshi_title,
               CAST(market_type AS VARCHAR) AS market_type,
               ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) AS rn
        FROM read_parquet({files_sql}, union_by_name = true)
        WHERE series IN ({series_sql}) AND side = 'yes' AND pregame = TRUE AND ask_valid = TRUE
          AND minutes_to_tip >= 0 AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
      )
      SELECT * FROM q WHERE rn = 1
    """).df()
    con.close()
    diag["f3_quotes_last_snapshot_rows"] = int(len(df))
    # fill missing game_id from event_ticker mode
    gid_non = df[df["game_id"].notna() & (df["game_id"].astype(str).str.len() > 0)]
    if len(gid_non):
        mode_map = gid_non.groupby("event_ticker")["game_id"].agg(lambda s: s.mode().iloc[0])
        miss = df["game_id"].isna() | (df["game_id"].astype(str).str.len() == 0)
        df.loc[miss, "game_id"] = df.loc[miss, "event_ticker"].map(mode_map)
    diag["f3_missing_game_id_after_fill"] = int((df["game_id"].isna() | (df["game_id"].astype(str).str.len() == 0)).sum())
    df["slate_date"] = et_date_from_utc(df["game_start_utc"])
    df["mid"] = (df["yes_bid"] + df["yes_ask"]) / 2.0
    df["no_ask"] = 1.0 - df["yes_bid"]
    df["spread"] = df["yes_ask"] - df["yes_bid"]
    df["y"] = df["ticker"].map(res_map)
    df["task_sport"] = df["series"].map(lambda s: SERIES_TO_TASK.get(s, (None, None))[0])
    df["task_market"] = df["series"].map(lambda s: SERIES_TO_TASK.get(s, (None, None))[1])
    diag["f3_rows_series_mapped"] = int(len(df))
    diag["f3_rows_with_result"] = int(df["y"].notna().sum())
    df = df[df["y"].notna()].copy()
    df["y"] = df["y"].astype(int)
    df = df[(df["slate_date"] >= DEC_START) & (df["slate_date"] <= DEC_END)]
    df = df[~df["slate_date"].isin(NOV_EXCL)]
    df = df[df["series"].isin(F3_SERIES)]
    df = df[(df["spread"] <= SPREAD_MAX + 1e-9) & (df["spread"] >= -1e-9) &
            (df["yes_bid"] > 0.0) & (df["yes_ask"] < 1.0)]
    df = df[df["slate_date"].notna()]
    df["player_key"] = df["player"].fillna("").map(norm_text)
    diag["f3_rows_after_price_date_filter"] = int(len(df))
    diag["f3_series_counts"] = df.groupby("series").size().to_dict()
    return df

def _fit_ladder_sigma(x, p):
    x = np.asarray(x, dtype=float)
    p = np.asarray(p, dtype=float)
    m = np.isfinite(x) & np.isfinite(p) & (p > 0.01) & (p < 0.99)
    x = x[m]
    p = p[m]
    if len(x) < 2 or len(np.unique(np.round(x, 4))) < 2:
        return np.nan
    z = sps.norm.ppf(np.clip(p, 0.02, 0.98))
    if np.std(x) <= 1e-9:
        return np.nan
    slope = float(np.cov(x, z, ddof=0)[0, 1] / np.var(x))
    if not np.isfinite(slope) or slope >= -1e-6:
        return np.nan
    sig = -1.0 / slope
    return sig if np.isfinite(sig) and sig > 0 and sig < 1e5 else np.nan

def _group_ladder(df_g, mode):
    """mode: 'line_gt' (props/total), 'home_margin' (spread/game). df_g has mid, line, thr_Y, orient_gt, p_home_gt col if home_margin."""
    mids = df_g["mid"].to_numpy(dtype=float)
    if mode == "line_gt":
        x = df_g["line"].to_numpy(dtype=float)
        p = mids
    else:
        x = df_g["thr_Y"].to_numpy(dtype=float)
        p = df_g["p_home_gt"].to_numpy(dtype=float)
    sig = _fit_ladder_sigma(x, p)
    # main rung: closest to 0.5; deterministic tie by ticker
    order = np.argsort(np.abs(mids - 0.5), kind="mergesort")
    mi = int(order[0])
    main_row = df_g.iloc[mi]
    return {
        "f_main_line": float(main_row["thr_Y"]),
        "f_p_main": float(main_row["mid"]),
        "f_z_main": float(sps.norm.ppf(np.clip(float(main_row["mid"]), 0.02, 0.98))),
        "f_mkt_disp": float(np.ptp(mids)) if len(mids) > 1 else 0.0,
        "f_n_rungs": int(len(df_g)),
        "f_ladder_sigma": float(sig) if np.isfinite(sig) else np.nan,
        "f_line_range": float(np.ptp(x)) if len(x) > 1 and np.isfinite(np.ptp(x)) else 0.0,
        "main_orient_gt": bool(main_row["orient_gt"]),
        "main_line_raw": float(main_row["line"]) if np.isfinite(main_row["line"]) else np.nan,
    }

def _attach_group_feats(df, group_cols, mode):
    dfs = []
    for _, g in df.groupby(group_cols, sort=False):
        st = _group_ladder(g, mode)
        g = g.copy()
        for k, v in st.items():
            g[k] = v
        dfs.append(g)
    if not dfs:
        return df.copy()
    return pd.concat(dfs, ignore_index=True)

def nhl_f3_prior_features(nhl_boxes):
    b = nhl_boxes.copy()
    b = b[np.isfinite(b["points"].astype(float)) & np.isfinite(b["toi_min"].astype(float))]
    b = b[b["toi_min"] > 0]
    b["pk2"] = b["player_key"].map(lambda t: f"{t[0]}_{t[1]}" if isinstance(t, tuple) else str(t))
    b["pkey"] = b["team_key"].astype(str) + "|" + b["pk2"].astype(str)
    b = b.drop_duplicates(["pkey", "date_et"], keep="first").sort_values(["pkey", "date_et"], kind="mergesort")
    ao = pd.DataFrame({"pkey": b["pkey"].values, "date_et": b["date_et"].values,
                       "y": b["points"].values, "minutes": b["toi_min"].values})
    pf = build_prop_prior_features(ao)
    return pf, ao

def build_f3_props_panels(quotes, boxes_nba, boxes_nhl, prior_map, allout_map, diag):
    """Generic player-prop F3 builder for NBA/NHL. Returns rungs/pg dict keyed by task."""
    rungs_out = {}
    pg_out = {}
    q = quotes[quotes["task_sport"].isin(["NBA", "NHL"])].copy()
    for series, g in q.groupby("series", sort=False):
        sport, market = SERIES_TO_TASK[series]
        bx_src = boxes_nba if sport == "NBA" else boxes_nhl
        g = g.copy()
        g["date_et"] = g["slate_date"]
        g = g[g["player_key"].astype(str).str.len() > 0]
        g["thr_Y"] = pd.to_numeric(g["line"], errors="coerce")
        g["orient_gt"] = True
        g["p_home_gt"] = g["mid"]
        g = g[g["thr_Y"].notna()]
        if len(g) == 0:
            continue
        g["uid"] = g["game_key"].astype(str) + "|" + g["player_key"].astype(str) + "|" + market
        g = _attach_group_feats(g, ["uid"], "line_gt")
        if sport == "NBA":
            # match NBA boxes (ET date + player_key), validate game_id where possible
            bx = bx_src[["gid", "date_et", "player_key", "team", "team_key", "min", "dnp", "pts", "reb", "ast", "tpm"]].copy()
            bx = bx.drop_duplicates(["date_et", "player_key"], keep="first")
            bx = bx.rename(columns={"gid": "box_gid", "team": "box_team", "min": "box_min", "dnp": "box_dnp"})
            g = g.merge(bx, on=["date_et", "player_key"], how="left")
            g["box_actual"] = pd.to_numeric(g[market], errors="coerce")
            matched = g["box_gid"].notna()
            dnp = (~matched) | (pd.to_numeric(g["box_min"], errors="coerce").fillna(0) <= 0) | (g["box_dnp"].fillna(True).astype(bool))
            diag[f"f3_{sport}_{market}_box_matched_rows"] = int(matched.sum())
            diag[f"f3_{sport}_{market}_dnp_unmatched_excluded"] = int(dnp.sum())
            g = g[~dnp].copy()
            if len(g):
                pred = (g["box_actual"].astype(float) > g["thr_Y"].astype(float)).astype(int)
                diag[f"f3_{sport}_{market}_outcome_agreement"] = fnum(float(np.mean(pred == g["y"].astype(int))))
                diag[f"f3_{sport}_{market}_outcome_mismatch_n"] = int((pred != g["y"]).sum())
                if "box_gid" in g.columns:
                    diag[f"f3_{sport}_{market}_box_gid_mismatch"] = int((g["box_gid"].astype(str) != g["game_id"].astype(str)).sum())
            pf = prior_map.get((sport, market))
            if pf is not None and len(g):
                pfc = pf.drop_duplicates(["player_key", "date_et"], keep="last").copy()
                g = g.merge(pfc, on=["player_key", "date_et"], how="left")
                g["f_prior_mean"] = g["prior_mean"]
                g["f_prior_sd"] = g["prior_sd"]
                g["f_ewm5"] = g["ewm5"]
                g["f_ewm10"] = g["ewm10"]
                g["f_last"] = g["last"]
                g["f_min_mean"] = g["prior_min_mean"]
                g["f_min_ewm5"] = g["min_ewm5"]
                g["f_min_trend"] = g["min_trend"]
                g["f_rest_days"] = g["rest_days"]
                g["f_b2b"] = g["b2b"]
                g["f_games_last7"] = g["games_last7"]
                g["f_prior_n"] = g["prior_n"]
                g["f_is_home"] = np.where(g["box_team"].astype(str) == g["team"].astype(str), 1.0, 0.0)
                # hit rate line via all_out
                ao = allout_map.get((sport, market))
                if ao is not None and len(g):
                    u = g[["player_key", "date_et", "f_main_line"]].drop_duplicates().rename(columns={"f_main_line": "main_line"})
                    u["pkey"] = u["player_key"]
                    hr = compute_hit_rate(u, ao)
                    u["f_hit_rate_line"] = hr
                    g = g.merge(u[["player_key", "date_et", "main_line", "f_hit_rate_line"]],
                                left_on=["player_key", "date_et", "f_main_line"],
                                right_on=["player_key", "date_et", "main_line"], how="left")
            if "f_hit_rate_line" not in g.columns:
                g["f_hit_rate_line"] = np.nan
        else:
            # NHL PTS via box match on (date_et, team_key, player_key), fallback (date_et, player_key) if unique
            bx = bx_src[["gid", "date_et", "team_key", "player_key", "toi_min", "points"]].copy()
            bx = bx[bx["player_key"].notna()]
            bx["team_key"] = bx["team_key"].astype(str)
            bx["pk2"] = bx["player_key"].map(lambda t: f"{t[0]}_{t[1]}" if isinstance(t, tuple) else str(t))
            bx = bx.rename(columns={"gid": "box_gid", "toi_min": "box_toi", "points": "box_actual"})
            g["team_key_q"] = g["team"].fillna("").map(team_key)
            g["pk2"] = g["player"].fillna("").map(lambda nm: f"{name_key(nm)[0]}_{name_key(nm)[1]}")
            bx_d = bx.drop_duplicates(["date_et", "team_key", "pk2"], keep="first")
            g = g.merge(bx_d, left_on=["date_et", "team_key_q", "pk2"],
                        right_on=["date_et", "team_key", "pk2"], how="left", suffixes=("", "_bx"))
            # fallback: unique player on date ignoring team
            miss = g["box_gid"].isna()
            if miss.any():
                cnt = bx.groupby(["date_et", "pk2"])["box_gid"].transform("size")
                bx_u = bx.assign(_n=cnt)[cnt == 1].drop_duplicates(["date_et", "pk2"], keep="first")
                fb = bx_u[["date_et", "pk2", "box_gid", "box_toi", "box_actual"]].rename(
                    columns={"box_gid": "fb_gid", "box_toi": "fb_toi", "box_actual": "fb_actual"})
                g = g.merge(fb, on=["date_et", "pk2"], how="left")
                fill = miss & g["fb_gid"].notna()
                g.loc[fill, "box_gid"] = g.loc[fill, "fb_gid"]
                g.loc[fill, "box_toi"] = g.loc[fill, "fb_toi"]
                g.loc[fill, "box_actual"] = g.loc[fill, "fb_actual"]
                g = g.drop(columns=["fb_gid", "fb_toi", "fb_actual"], errors="ignore")
            matched = g["box_gid"].notna()
            dnp = (~matched) | (pd.to_numeric(g["box_toi"], errors="coerce").fillna(0) <= 0)
            diag[f"f3_{sport}_{market}_box_matched_rows"] = int(matched.sum())
            diag[f"f3_{sport}_{market}_box_match_rate"] = fnum(float(matched.mean())) if len(g) else None
            diag[f"f3_{sport}_{market}_dnp_unmatched_excluded"] = int(dnp.sum())
            g = g[~dnp].copy()
            if len(g):
                pred = (pd.to_numeric(g["box_actual"], errors="coerce").astype(float) > g["thr_Y"].astype(float)).astype(int)
                diag[f"f3_{sport}_{market}_outcome_agreement"] = fnum(float(np.mean(pred == g["y"].astype(int))))
                diag[f"f3_{sport}_{market}_outcome_mismatch_n"] = int((pred != g["y"]).sum())
            nhl_pf = prior_map.get("NHL_PF")
            if (nhl_pf is not None) and len(g):
                g["pkey_nhl"] = g["team_key_q"] + "|" + g["pk2"].astype(str)
                pfc = nhl_pf.drop_duplicates(["pkey", "date_et"], keep="last").rename(columns={"pkey": "pkey_nhl"}).copy()
                g = g.merge(pfc, on=["pkey_nhl", "date_et"], how="left")
                g["f_toi"] = g["prior_min_mean"]
                g["f_pp_toi"] = np.nan
                g["f_pp_share"] = np.nan
                g["f_shifts"] = np.nan
                g["f_rate_prior"] = np.where(g["prior_min_mean"] > 0, g["prior_mean"] / g["prior_min_mean"] * 60.0, np.nan)
                g["f_rate_prior3"] = np.where(g["min_ewm5"] > 0, g["ewm5"] / g["min_ewm5"] * 60.0, np.nan)
                g["f_toi_trend"] = g["min_ewm5"] - g["prior_min_mean"]
                g["f_backup"] = np.nan
                g["f_close_ml"] = np.nan
                g["f_close_tot"] = np.nan
                g["f_team_gf10"] = np.nan
                g["f_team_ga10"] = np.nan
                g["f_opp_team_gf10"] = np.nan
                g["f_opp_team_ga10"] = np.nan
                g["f_rest"] = g["rest_days"]
                g["f_b2b"] = g["b2b"]
                g["f_spread"] = np.nan
                g["f_total"] = np.nan
                g["f_implied"] = np.nan
                g["f_line_vs_modal"] = g["line"] - g["f_main_line"]
                g["f_mean"] = g["prior_mean"]
                g["f_sd"] = g["prior_sd"]
                g["f_n_prior"] = g["prior_n"]
                ao = prior_map.get("NHL_AO")
                if ao is not None and len(g):
                    u = g[["pkey_nhl", "date_et", "f_main_line"]].drop_duplicates().rename(columns={"pkey_nhl": "pkey", "f_main_line": "main_line"})
                    u["f_hit_rate_line"] = compute_hit_rate(u, ao)
                    g = g.merge(u[["pkey", "date_et", "main_line", "f_hit_rate_line"]],
                                left_on=["pkey_nhl", "date_et", "f_main_line"],
                                right_on=["pkey", "date_et", "main_line"], how="left")
            if "f_hit_rate_line" not in g.columns:
                g["f_hit_rate_line"] = np.nan
        if len(g) == 0:
            continue
        # keep one pg row per uid
        task = (sport, market)
        keep_feats = TASK_FEATS[task] + ["f_line_range", "main_orient_gt"]
        for c in keep_feats:
            if c not in g.columns:
                g[c] = np.nan
        # rungs df
        rdf = pd.DataFrame({
            "uid": g["uid"].values, "sport": sport, "market": market, "series": series,
            "ticker": g["ticker"].values, "gid": g["game_key"].astype(str).values,
            "date": g["slate_date"].values, "pkey": g["player_key"].values,
            "line": pd.to_numeric(g["line"], errors="coerce").values,
            "thr_Y": g["thr_Y"].astype(float).values, "orient_gt": g["orient_gt"].astype(bool).values,
            "y_yes": g["y"].astype(int).values, "p_market": g["mid"].astype(float).values,
            "yes_bid": g["yes_bid"].astype(float).values, "yes_ask": g["yes_ask"].astype(float).values,
            "no_ask": g["no_ask"].astype(float).values, "spread": g["spread"].astype(float).values,
            "is_main": (np.abs(g["line"].astype(float) - g["main_line_raw"].astype(float)) < 1e-9).values,
        })
        for c in keep_feats:
            rdf[c] = np.asarray(g[c], dtype=float)
        rungs_out[task] = rdf.reset_index(drop=True)
        pgc = g.drop_duplicates("uid", keep="first").copy()
        pg = pd.DataFrame({
            "uid": pgc["uid"].values, "sport": sport, "market": market,
            "gid": pgc["game_key"].astype(str).values, "date": pgc["slate_date"].values,
            "season": "F3", "pkey": pgc["player_key"].values,
            "main_line": pgc["f_main_line"].astype(float).values,
            "thr_main": pgc["f_main_line"].astype(float).values,
            "p_main": pgc["f_p_main"].astype(float).values,
            "orient_gt": pgc["main_orient_gt"].astype(bool).values,
        })
        for c in keep_feats:
            pg[c] = np.asarray(pgc[c], dtype=float)
        pg_out[task] = pg.reset_index(drop=True)
    return rungs_out, pg_out

def _match_team(title, hname, habbr, aname, aabr):
    t = norm_text(title)
    if not t:
        return None
    def sc(name, abbr):
        n = norm_text(name)
        a = norm_text(abbr)
        if a and t == a:
            return 4
        if n and t == n:
            return 3
        if n and (t in n or n in t):
            return 2
        if n:
            ts, ns = set(t.split()), set(n.split())
            if ts and ns and len(ts & ns) / min(len(ts), len(ns)) >= 0.5:
                return 1
        return 0
    sh = sc(hname, habbr)
    sa = sc(aname, aabr)
    if sh == 0 and sa == 0:
        return None
    if sh >= sa:
        return "home"
    return "away"

def build_f3_ncaab_panels(quotes, cbb_gf, diag):
    rungs_out = {}
    pg_out = {}
    q = quotes[quotes["task_sport"] == "NCAAB"].copy()
    gmap = cbb_gf.drop_duplicates("game_id", keep="first").copy()
    gmap["game_id"] = gmap["game_id"].astype(str)
    cbb_cols = ["game_id", "home_id", "away_id", "home_abbr", "away_abbr", "home_name", "away_name",
                "home_score", "away_score", "periods", "final", "neutral"] + CBB_FEATS
    gmap = gmap[[c for c in cbb_cols if c in gmap.columns]]
    q["gid_str"] = q["game_id"].astype(str)
    q = q.merge(gmap, left_on="gid_str", right_on="game_id", how="left", suffixes=("", "_g"))
    diag["f3_NCAAB_quote_rows"] = int(len(q))
    diag["f3_NCAAB_missing_cbb_game_rows"] = int(q["home_name"].isna().sum()) if "home_name" in q.columns else 0
    q = q[q["home_name"].notna()].copy()
    for series, g in q.groupby("series", sort=False):
        sport, market = SERIES_TO_TASK[series]
        g = g.copy()
        g["thr_Y"] = pd.to_numeric(g["line"], errors="coerce")
        g = g[g["thr_Y"].notna() | (market == "moneyline")]
        if market == "moneyline":
            g["thr_Y"] = 0.0
        if len(g) == 0:
            continue
        g["uid"] = g["gid_str"].astype(str) + "|" + market
        if market == "total":
            g["orient_gt"] = True
            g["p_home_gt"] = g["mid"]
            mode = "line_gt"
        else:
            sides = []
            for r in g.itertuples(index=False):
                sides.append(_match_team(r.yes_sub_title, r.home_name, r.home_abbr, r.away_name, r.away_abbr))
            g["team_side"] = sides
            diag[f"f3_NCAAB_{market}_unmatched_team_rows"] = int(g["team_side"].isna().sum())
            g = g[g["team_side"].notna()].copy()
            if len(g) == 0:
                continue
            is_home = g["team_side"].eq("home")
            g["orient_gt"] = is_home.astype(bool)
            if market == "spread":
                g["thr_Y"] = np.where(is_home, g["line"].astype(float), -g["line"].astype(float))
                g["p_home_gt"] = np.where(is_home, g["mid"].astype(float), 1.0 - g["mid"].astype(float))
            else:
                g["thr_Y"] = 0.0
                g["p_home_gt"] = np.where(is_home, g["mid"].astype(float), 1.0 - g["mid"].astype(float))
            mode = "home_margin"
        g = _attach_group_feats(g, ["uid"], mode)
        g["f_hit_rate_line"] = np.nan
        if len(g):
            margin = pd.to_numeric(g["home_score"], errors="coerce") - pd.to_numeric(g["away_score"], errors="coerce")
            total_pts = pd.to_numeric(g["home_score"], errors="coerce") + pd.to_numeric(g["away_score"], errors="coerce")
            okm = margin.notna()
            if market == "total":
                pred = (total_pts > g["thr_Y"].astype(float)).astype(int)
            elif market == "spread":
                pred = np.where(g["orient_gt"].astype(bool), margin > g["thr_Y"].astype(float), margin < g["thr_Y"].astype(float)).astype(int)
            else:
                pred = np.where(g["orient_gt"].astype(bool), margin > 0.0, margin < 0.0).astype(int)
            if okm.any():
                diag[f"f3_NCAAB_{market}_outcome_agreement"] = fnum(float(np.mean(pred[okm] == g.loc[okm, "y"].astype(int))))
                diag[f"f3_NCAAB_{market}_outcome_mismatch_n"] = int((pred[okm] != g.loc[okm, "y"].astype(int)).sum())
        task = (sport, market)
        keep_feats = TASK_FEATS[task] + ["f_line_range", "main_orient_gt"]
        for c in keep_feats:
            if c not in g.columns:
                g[c] = np.nan
        rdf = pd.DataFrame({
            "uid": g["uid"].values, "sport": sport, "market": market, "series": series,
            "ticker": g["ticker"].values, "gid": g["gid_str"].astype(str).values,
            "date": g["slate_date"].values, "pkey": g["gid_str"].astype(str).values,
            "line": pd.to_numeric(g["line"], errors="coerce").values,
            "thr_Y": g["thr_Y"].astype(float).values, "orient_gt": g["orient_gt"].astype(bool).values,
            "y_yes": g["y"].astype(int).values, "p_market": g["mid"].astype(float).values,
            "yes_bid": g["yes_bid"].astype(float).values, "yes_ask": g["yes_ask"].astype(float).values,
            "no_ask": g["no_ask"].astype(float).values, "spread": g["spread"].astype(float).values,
            "is_main": (np.abs(g["line"].astype(float) - g["main_line_raw"].astype(float)) < 1e-9).values,
        })
        for c in keep_feats:
            rdf[c] = np.asarray(g[c], dtype=float)
        rungs_out[task] = rdf.reset_index(drop=True)
        pgc = g.drop_duplicates("uid", keep="first").copy()
        pg = pd.DataFrame({
            "uid": pgc["uid"].values, "sport": sport, "market": market,
            "gid": pgc["gid_str"].astype(str).values, "date": pgc["slate_date"].values,
            "season": "F3", "pkey": pgc["gid_str"].astype(str).values,
            "main_line": pgc["f_main_line"].astype(float).values,
            "thr_main": pgc["f_main_line"].astype(float).values,
            "p_main": pgc["f_p_main"].astype(float).values,
            "orient_gt": pgc["main_orient_gt"].astype(bool).values,
        })
        for c in keep_feats:
            pg[c] = np.asarray(pgc[c], dtype=float)
        pg_out[task] = pg.reset_index(drop=True)
    return rungs_out, pg_out

# ---------------- modeling: multi-quantile curves ----------------
BANDS = [("all", 0.0, 1.0), ("35-65", 0.35, 0.65), ("70-92", 0.70, 0.92), ("tail_lo_5_35", 0.05, 0.35)]

def boot_roi_cluster(pnl, cost, cluster, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = pd.factorize(pd.Series(cluster))[0]
    C = int(cl.max()) + 1 if len(cl) else 0
    n = len(pnl)
    if n == 0 or C < 2 or cost.sum() <= 0:
        return {"n": int(n), "n_dates": int(len(set(cluster))) if n else 0, "n_clusters": int(C),
                "roi": fnum(pnl.sum() / cost.sum()) if n and cost.sum() > 0 else None,
                "ci_lo": None, "ci_hi": None, "p_two": 1.0, "p_pos": 1.0}
    sp = np.bincount(cl, weights=pnl, minlength=C)
    sc = np.bincount(cl, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = sp[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draw = np.where(den > 0, num / den, np.nan)
    draw = draw[np.isfinite(draw)]
    lo, hi = np.percentile(draw, [2.5, 97.5]) if len(draw) > 1 else (np.nan, np.nan)
    roi = float(pnl.sum() / cost.sum())
    p_pos = float(np.mean(draw <= 0.0)) if len(draw) else 1.0
    p_neg = float(np.mean(draw >= 0.0)) if len(draw) else 1.0
    p_two = min(1.0, 2.0 * min(p_pos, p_neg)) if len(draw) else 1.0
    return {"n": int(n), "n_dates": int(len(set(cluster))) if n else 0, "n_clusters": int(C),
            "roi": fnum(roi), "ci_lo": fnum(lo), "ci_hi": fnum(hi), "p_two": float(p_two),
            "p_pos": float(p_pos)}

def fit_calibration(pg):
    y = pd.to_numeric(pg["y"], errors="coerce").to_numpy(float)
    L = pd.to_numeric(pg["main_line"], errors="coerce").to_numpy(float)
    p = np.clip(pd.to_numeric(pg["p_main"], errors="coerce").to_numpy(float), 0.01, 0.99)
    og = pg["orient_gt"].astype(bool).to_numpy()
    ok = np.isfinite(y) & np.isfinite(L) & np.isfinite(p)
    y, L, p, og = y[ok], L[ok], p[ok], og[ok]
    z = sps.norm.ppf(p)
    sign = np.where(og, 1.0, -1.0)
    res0 = y - L
    sigma0 = float(np.nanstd(res0, ddof=1)) if len(res0) > 1 else float(np.nanstd(y))
    if not np.isfinite(sigma0) or sigma0 < 1e-3:
        sigma0 = max(float(np.nanstd(y)), 1.0)
    mu_raw = L + sign * sigma0 * z
    c = float(np.nanmean(y - mu_raw))
    return float(sigma0), float(c)

def prepare_features(df, sigma0, c):
    d = df.copy()
    L = pd.to_numeric(d["main_line"], errors="coerce").to_numpy(float)
    p = np.clip(pd.to_numeric(d["p_main"], errors="coerce").to_numpy(float), 0.01, 0.99)
    og = d["orient_gt"].astype(bool).to_numpy()
    z = sps.norm.ppf(p)
    sign = np.where(og, 1.0, -1.0)
    mu = L + sign * sigma0 * z + c
    d["f_mu_mkt"] = mu
    d["f_main_line"] = L
    d["f_p_main"] = p
    d["f_z_main"] = sign * z
    if "f_n_rungs" not in d.columns:
        d["f_n_rungs"] = 1.0
    d["f_n_rungs"] = pd.to_numeric(d["f_n_rungs"], errors="coerce").fillna(1.0)
    if "f_mkt_disp" not in d.columns:
        d["f_mkt_disp"] = np.nan
    d["f_mkt_disp"] = pd.to_numeric(d["f_mkt_disp"], errors="coerce")
    if "f_prior_sd" in d.columns:
        d["f_mkt_disp"] = d["f_mkt_disp"].where(d["f_mkt_disp"].notna(), pd.to_numeric(d["f_prior_sd"], errors="coerce"))
    if "f_ladder_sigma" not in d.columns:
        d["f_ladder_sigma"] = np.nan
    if "f_hit_rate_line" not in d.columns:
        d["f_hit_rate_line"] = np.nan
    return d

def _make_qnn(d):
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    class MonotoneQNN(nn.Module):
        def __init__(self):
            super().__init__()
            self.fc1 = nn.Linear(d, 64)
            self.fc2 = nn.Linear(64, 64)
            self.out = nn.Linear(64, KQ)
        def forward(self, x):
            h = torch.relu(self.fc1(x))
            h = torch.relu(self.fc2(h))
            o = self.out(h)
            base = o[:, :1]
            inc = F.softplus(o[:, 1:])
            return torch.cat([base, base + torch.cumsum(inc, dim=1)], dim=1)
    return MonotoneQNN()

def fit_task_bundle(train_pg, task):
    import torch
    from catboost import CatBoostRegressor
    sigma0, c = fit_calibration(train_pg)
    df = prepare_features(train_pg, sigma0, c)
    feat_cols = TASK_FEATS[task]
    for f in feat_cols:
        if f not in df.columns:
            df[f] = np.nan
    X = df[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    mu = df["f_mu_mkt"].to_numpy(float)
    r = y - mu
    ok = np.isfinite(r) & np.isfinite(mu)
    X, r = X[ok], r[ok]
    sigma_scale = float(np.nanstd(r))
    if not np.isfinite(sigma_scale) or sigma_scale < 1e-3:
        sigma_scale = max(float(np.nanstd(y)), 1.0)
    r_std = r / sigma_scale
    alpha_str = ",".join(f"{q:.2f}" for q in QGRID)
    cb = CatBoostRegressor(
        loss_function=f"MultiQuantile:alpha={alpha_str}", iterations=160, depth=4,
        learning_rate=0.05, l2_leaf_reg=4.0, random_seed=next_seed(), thread_count=4,
        verbose=False, allow_writing_files=False,
    )
    cb.fit(X, r_std)
    # QNN preprocess
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med)
    mean = Xf.mean(axis=0)
    std = Xf.std(axis=0)
    std = np.where(std > 1e-6, std, 1.0)
    Xs = ((Xf - mean) / std).astype(np.float32)
    torch.set_num_threads(4)
    torch.manual_seed(next_seed())
    qnn = _make_qnn(Xs.shape[1])
    opt = torch.optim.Adam(qnn.parameters(), lr=1e-3, weight_decay=1e-4)
    Xt = torch.from_numpy(Xs)
    yt = torch.from_numpy(r_std.astype(np.float32))
    qt = torch.from_numpy(QGRID.astype(np.float32))
    n = len(Xs)
    bs = min(256, max(32, n // 10))
    epochs = 120
    for ep in range(epochs):
        perm = torch.randperm(n)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            xb = Xt[idx]
            yb = yt[idx]
            qhat = qnn(xb)
            diff = yb[:, None] - qhat
            loss = torch.maximum(qt * diff, (qt - 1.0) * diff).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    qnn.eval()
    return {"task": task, "sigma0": sigma0, "c": c, "feat_cols": feat_cols, "sigma_scale": sigma_scale,
            "cb": cb, "qnn": qnn, "med": med, "mean": mean, "std": std, "train_n": int(len(r))}

def predict_bundle(bundle, df_in):
    import torch
    df = prepare_features(df_in, bundle["sigma0"], bundle["c"])
    feat_cols = bundle["feat_cols"]
    for f in feat_cols:
        if f not in df.columns:
            df[f] = np.nan
    X = df[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    mu = df["f_mu_mkt"].to_numpy(float)
    sig = bundle["sigma_scale"]
    Qs = {}
    # CatBoost
    qc = bundle["cb"].predict(X)
    qc = np.asarray(qc, dtype=float)
    if qc.ndim == 1:
        qc = qc.reshape(len(X), KQ) if len(X) != KQ else qc.reshape(1, KQ)
    qc = qc.reshape(len(X), KQ)
    Qc = mu[:, None] + qc * sig
    Qs["CAT_MQ_ANCHORED"] = anchor_curve(Qc, mu)
    # QNN
    med, mean, std = bundle["med"], bundle["mean"], bundle["std"]
    Xf = np.where(np.isfinite(X), X, med)
    Xs = ((Xf - mean) / std).astype(np.float32)
    with torch.no_grad():
        qn = bundle["qnn"](torch.from_numpy(Xs)).cpu().numpy()
    Qn = mu[:, None] + qn * sig
    Qs["QNN_MONO_ANCHORED"] = anchor_curve(Qn, mu)
    return df, Qs

def score_rungs(rungs, pred_uid, Q_by_spec, spec, part, tests_out, baseline_name="B1_market_close", pred_name=None):
    uid_index = {u: i for i, u in enumerate(pred_uid)}
    idx = np.array([uid_index.get(u, -1) for u in rungs["uid"].astype(str).values], dtype=int)
    keep = idx >= 0
    r = rungs[keep].reset_index(drop=True)
    idx = idx[keep]
    if len(r) == 0:
        return pd.DataFrame()
    Q = Q_by_spec[idx]
    p_model = curve_prob_yes(Q, pd.to_numeric(r["thr_Y"], errors="coerce").to_numpy(float),
                             r["orient_gt"].astype(bool).to_numpy())
    p_model = np.clip(p_model, 0.005, 0.995)
    p_mkt = pd.to_numeric(r["p_market"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(r["y_yes"], errors="coerce").to_numpy(float)
    out = pd.DataFrame({
        "uid": r["uid"].astype(str).values, "ticker": r["ticker"].values if "ticker" in r.columns else None,
        "gid": r["gid"].astype(str).values, "date": r["date"].astype(str).values,
        "sport": r["sport"].values, "market": r["market"].values, "series": r["series"].values if "series" in r.columns else None,
        "p_market": p_mkt, "p_model": p_model, "y": y.astype(int),
        "yes_bid": pd.to_numeric(r["yes_bid"], errors="coerce").values if "yes_bid" in r.columns else np.nan,
        "yes_ask": pd.to_numeric(r["yes_ask"], errors="coerce").values if "yes_ask" in r.columns else np.nan,
        "no_ask": pd.to_numeric(r["no_ask"], errors="coerce").values if "no_ask" in r.columns else np.nan,
        "spread": pd.to_numeric(r["spread"], errors="coerce").values if "spread" in r.columns else np.nan,
    })
    for metric in ("brier", "log_loss"):
        if metric == "brier":
            lm = (p_model - y) ** 2
            lb = (p_mkt - y) ** 2
        else:
            eps = 1e-6
            pc = np.clip(p_model, eps, 1 - eps)
            pb = np.clip(p_mkt, eps, 1 - eps)
            lm = -(y * np.log(pc) + (1 - y) * np.log(1 - pc))
            lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
        for band, lo, hi in BANDS:
            m = np.isfinite(p_mkt) & (p_mkt >= lo) & (p_mkt <= hi)
            if int(m.sum()) < MIN_CELL_N:
                continue
            clusters = [("gid", r.loc[m, "gid"].astype(str).values)]
            if band == "all":
                clusters.append(("date", r.loc[m, "date"].astype(str).values))
            for cname, cl in clusters:
                res = boot_mean_delta(y[m], lb[m], lm[m], cl, B=B_BOOT, seed=next_seed())
                tests_out.append({
                    "part": part, "test_kind": "score", "task": f"{r.loc[m,'sport'].iloc[0]}|{r.loc[m,'market'].iloc[0]}" if len(r) else None,
                    "sport": r.loc[m, "sport"].iloc[0], "market": r.loc[m, "market"].iloc[0],
                    "spec": spec, "metric": metric, "band": band, "cluster": cname,
                    "baseline": baseline_name, "n": int(m.sum()), "n_clusters": res["n_clusters"],
                    "model_loss": fnum(float(lm[m].mean())), "base_loss": fnum(float(lb[m].mean())),
                    "delta": res["delta"], "ci_lo": res["ci_lo"], "ci_hi": res["ci_hi"], "p": res["p_two"],
                })
    return out

def build_trades(rungs_pm, spec=None):
    """rungs_pm: DataFrame with p_market,p_model,y_yes,yes_ask,no_ask,spread,date,gid,sport,market,series."""
    d = rungs_pm.copy()
    y = d["y"].to_numpy(float)
    p = d["p_model"].to_numpy(float)
    pm = d["p_market"].to_numpy(float)
    ya = pd.to_numeric(d["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(d["no_ask"], errors="coerce").to_numpy(float)
    fee_y = kalshi_fee(ya)
    fee_n = kalshi_fee(na)
    cost_y = ya + fee_y
    cost_n = na + fee_n
    pnl_y = y - cost_y
    pnl_n = (1.0 - y) - cost_n
    base = d[["ticker", "gid", "date", "sport", "market", "series", "p_market", "p_model", "y", "yes_bid", "yes_ask", "no_ask", "spread"]].copy()
    yes = base.copy()
    yes["side"] = "yes"; yes["entry"] = ya; yes["fee"] = fee_y; yes["cost"] = cost_y; yes["pnl"] = pnl_y
    no = base.copy()
    no["side"] = "no"; no["entry"] = na; no["fee"] = fee_n; no["cost"] = cost_n; no["pnl"] = pnl_n
    yes["task"] = yes["sport"] + "|" + yes["market"]
    no["task"] = no["sport"] + "|" + no["market"]
    yes["spec"] = spec if spec is not None else "CAT_MQ_ANCHORED"
    no["spec"] = spec if spec is not None else "CAT_MQ_ANCHORED"
    edge = np.where(p - pm >= 0.02, 1, np.where(pm - p >= 0.02, -1, 0))
    edge_trades = []
    ey = yes.copy(); ey["edge_side"] = edge
    en = no.copy(); en["edge_side"] = edge
    ey = ey[ey["edge_side"] == 1].drop(columns=["edge_side"])
    en = en[en["edge_side"] == -1].drop(columns=["edge_side"])
    edge_trades = pd.concat([ey, en], ignore_index=True)
    return yes, no, edge_trades

def run_f3_roi(trade_sets, tests_out, arms_out):
    for policy, trades in trade_sets.items():
        if len(trades) == 0:
            continue
        spec_val = trades["spec"].iloc[0] if "spec" in trades.columns else None
        pm = trades["p_market"].to_numpy(float)
        groups = [("ALL", "ALL", trades)]
        for sport, g in trades.groupby("sport", sort=False):
            groups.append((sport, sport + "|*", g))
        for task, g in trades.groupby("task", sort=False):
            groups.append((task, task, g))
        for glabel, tlabel, gt in groups:
            gpm = gt["p_market"].to_numpy(float)
            for band, lo, hi in BANDS:
                m = (gpm >= lo) & (gpm <= hi)
                sub = gt[m]
                if len(sub) < MIN_CELL_N:
                    continue
                for cname, col in (("gid", "gid"), ("date", "date")):
                    res = boot_roi_cluster(sub["pnl"].to_numpy(float), sub["cost"].to_numpy(float),
                                           sub[col].astype(str).values, B=B_BOOT, seed=next_seed())
                    rec = {
                        "part": "F3", "test_kind": "roi", "group": glabel, "task": tlabel, "spec": spec_val,
                        "policy": policy, "band": band, "cluster": cname, "n": int(len(sub)),
                        "n_dates": res["n_dates"], "n_clusters": res["n_clusters"],
                        "roi": res["roi"], "mean_pnl": fnum(float(sub["pnl"].mean())),
                        "ci_lo": res["ci_lo"], "ci_hi": res["ci_hi"], "p": res["p_two"],
                        "p_pos": res["p_pos"], "baseline": "real_kalshi_ask",
                        "fees": "ceil_0.07_exact", "fee_mean": fnum(float(sub["fee"].mean())),
                    }
                    tests_out.append(rec)
                arms_out.append({
                    "spec": spec_val, "policy": policy, "group": glabel, "task": tlabel, "band": band, "n": int(len(sub)),
                    "n_dates": int(sub["date"].nunique()) if len(sub) else 0,
                    "roi_point": fnum(float(sub["pnl"].sum() / sub["cost"].sum())) if sub["cost"].sum() > 0 else None,
                    "mean_entry": fnum(float(sub["entry"].mean())) if len(sub) else None,
                    "hit_rate": fnum(float((1 - sub["y"]).mean())) if False else None,
                })

# ---------------- maker fill-conditional simulation ----------------
def run_maker_arms(rungs_pm_primary, diag, tests_out, arms_out):
    import maker_fill_simulator as ms
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    diag["maker_shadow_rows"] = int(len(sh))
    diag["maker_shadow_dates"] = int(sh["slate_date"].nunique())
    diag["maker_shadow_gids"] = int(sh["gid"].nunique())
    diag["maker_shadow_min_date"] = str(sh["slate_date"].min())
    diag["maker_shadow_max_date"] = str(sh["slate_date"].max())
    r = rungs_pm_primary.drop_duplicates("ticker", keep="first").copy()
    r["series"] = r["series"].astype(str)
    sh2 = sh.merge(r[["ticker", "p_model", "p_market", "y", "series"]], on="ticker", how="inner", suffixes=("", "_f3"))
    diag["maker_shadow_matched_rows"] = int(len(sh2))
    diag["maker_shadow_matched_tickers"] = int(sh2["ticker"].nunique()) if len(sh2) else 0
    if len(sh2) == 0:
        return []
    side = sh2["side"].astype(str).str.lower().to_numpy()
    p504 = pd.to_numeric(sh2["p_model"], errors="coerce").to_numpy(float)
    pm504 = pd.to_numeric(sh2["p_market"], errors="coerce").to_numpy(float)
    p_side = np.where(side == "yes", p504, 1.0 - p504)
    pm_side = np.where(side == "yes", pm504, 1.0 - pm504)
    sh2["p_model_504"] = p_side
    sh2["p_market_504"] = pm_side
    sh2["edge_504"] = p_side - pm_side
    sh2["model_p"] = p_side
    # validate hit agreement for matched YES rows
    my = sh2[side == "yes"]
    if len(my):
        diag["maker_yes_hit_mismatch"] = int((pd.to_numeric(my["hit"], errors="coerce").astype(int) != pd.to_numeric(my["y_f3"], errors="coerce").astype(int)).sum())
    sh2["task"] = sh2["series"].map(lambda s: f"{SERIES_TO_TASK[s][0]}|{SERIES_TO_TASK[s][1]}" if s in SERIES_TO_TASK else str(s))
    baseline = {}
    for lc, fc in (("L_bid", "fill_bid"), ("L_1c", "fill_1c")):
        cell = ms.cell_stats(sh2, lc, fc, B=B_BOOT, seed=next_seed(), include_date=True)
        if cell is not None:
            baseline[lc] = cell
    diag["maker_baseline"] = {
        k: {"n": v["point"]["n"], "n_fill": v["point"]["n_fill"],
            "fill_rate": v["point"]["fill_rate"], "y_fill": v["point"]["y_fill"],
            "y_all": v["point"]["y_all"], "adverse_vs_all": v["point"]["adverse_vs_all"],
            "roi_fill_ceil": v["point"]["roi_fill_ceil"], "n_dates": v["point"]["n_dates"],
            "ci_gid_adverse_vs_all": v.get("ci_gid", {}).get("adverse_vs_all"),
            "ci_date_adverse_vs_all": v.get("ci_date", {}).get("adverse_vs_all"),
            "ci_gid_roi_fill_ceil": v.get("ci_gid", {}).get("roi_fill_ceil"),
            "ci_date_roi_fill_ceil": v.get("ci_date", {}).get("roi_fill_ceil")}
        for k, v in baseline.items()
    }
    groups = [("ALL", sh2)]
    for sport, gg in sh2.groupby("sport", sort=False):
        groups.append((str(sport), gg))
    for task, gg in sh2.groupby("task", sort=False):
        groups.append((task, gg))
    for policy in ("edge", "yes", "no"):
        for glabel, gt in groups:
            gpm = pd.to_numeric(gt["p_market"], errors="coerce").to_numpy(float)  # YES mid
            side_g = gt["side"].astype(str).str.lower().to_numpy()
            edge_g = gt["edge_504"].to_numpy(float)
            for band, lo, hi in BANDS:
                bm = (gpm >= lo) & (gpm <= hi)
                if policy == "yes":
                    sel = bm & (side_g == "yes")
                elif policy == "no":
                    sel = bm & (side_g == "no")
                else:
                    sel = bm & (np.abs(edge_g) >= 0.02)
                sub = gt[sel]
                if len(sub) < MIN_CELL_N:
                    continue
                for lc, fc in (("L_bid", "fill_bid"), ("L_1c", "fill_1c")):
                    cell = ms.cell_stats(sub, lc, fc, B=B_BOOT, seed=next_seed(), include_date=True)
                    if cell is None:
                        continue
                    pt = cell["point"]
                    cg = cell.get("ci_gid", {}) or {}
                    cd = cell.get("ci_date", {}) or {}
                    base_adv = baseline.get(lc, {}).get("point", {}).get("adverse_vs_all")
                    arm_rec = {
                        "spec": "CAT_MQ_ANCHORED", "policy": policy, "group": glabel, "band": band,
                        "fill_variant": lc, "n": pt["n"], "n_fill": pt["n_fill"], "n_dates": pt["n_dates"],
                        "n_games": pt["n_games"], "fill_rate": pt["fill_rate"], "y_all": pt["y_all"],
                        "y_fill": pt["y_fill"], "adverse_vs_all": pt["adverse_vs_all"],
                        "delta_as_vs_baseline": (pt["adverse_vs_all"] - base_adv) if (pt["adverse_vs_all"] is not None and base_adv is not None) else None,
                        "roi_fill_ceil": pt["roi_fill_ceil"], "roi_fill_exact": pt["roi_fill_exact"],
                        "ci_gid_roi": cg.get("roi_fill_ceil"), "ci_date_roi": cd.get("roi_fill_ceil"),
                        "ci_gid_as": cg.get("adverse_vs_all"), "ci_date_as": cd.get("adverse_vs_all"),
                        "p_pos_gid": cg.get("p_roi_fill_pos"), "p_pos_date": cd.get("p_roi_fill_pos"),
                    }
                    arms_out.append(arm_rec)
                    for cname, ci in (("gid", cg), ("date", cd)):
                        if not ci or "roi_fill_ceil" not in ci or ci["roi_fill_ceil"][0] is None:
                            continue
                        lo_, hi_ = ci["roi_fill_ceil"]
                        p_pos = ci.get("p_roi_fill_pos") or 1.0
                        p_two = min(1.0, 2.0 * float(p_pos))
                        tests_out.append({
                            "part": "F3", "test_kind": "maker_roi", "spec": "CAT_MQ_ANCHORED",
                            "policy": policy, "group": glabel, "task": glabel, "band": band,
                            "fill_variant": lc, "cluster": cname, "n": int(pt["n"]),
                            "n_fill": int(pt["n_fill"]), "n_dates": int(pt["n_dates"]),
                            "roi": fnum(pt["roi_fill_ceil"]), "ci_lo": fnum(lo_), "ci_hi": fnum(hi_),
                            "p": float(p_two), "p_pos": float(p_pos), "fill_rate": fnum(pt["fill_rate"]),
                            "adverse_vs_all": fnum(pt["adverse_vs_all"]),
                            "baseline": "maker_fill_conditional_shadow_sim",
                            "fee_rate": 0.0175, "dates_ok_for_edge": bool(int(pt["n_dates"]) >= MIN_DATES_EDGE),
                        })
    return arms_out

# ---------------- frozen evaluator / blind recompute ----------------
def run_frozen_primary(primary_rungs, diag):
    WORK.mkdir(exist_ok=True)
    pred_path = WORK / "fbq504_f3_primary_preds.csv"
    out_path = WORK / "fbq504_frozen_metrics.json"
    claims_path = WORK / "fbq504_claims.json"
    df = primary_rungs.copy()
    df = df[np.isfinite(df["p_model"]) & np.isfinite(df["yes_ask"].astype(float))]
    out_df = pd.DataFrame({
        "outcome": df["y"].astype(int).values,
        "p_market": pd.to_numeric(df["yes_ask"], errors="coerce").astype(float).values,
        "p_model": pd.to_numeric(df["p_model"], errors="coerce").astype(float).values,
        "date": df["date"].astype(str).values,
        "gid": df["gid"].astype(str).values,
        "split": "test",
        "ticker": df["ticker"].astype(str).values,
        "series": df["series"].astype(str).values,
    })
    out_df = out_df.drop_duplicates("ticker", keep="first")
    out_df.to_csv(pred_path, index=False)
    res = {"n_rows": int(len(out_df)), "variant": "F3_CAT_MQ_ANCHORED_YES_ASK"}
    try:
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", "FBQ-504", "--variant-id", "F3_CAT_MQ_ANCHORED_YES_ASK",
               "--status", "keep", "--no-log", "--out", str(out_path),
               "--note", "FBQ-504 primary F3 real Kalshi yes-ask CAT_MQ_ANCHORED" ]
        p1 = subprocess.run(cmd, capture_output=True, text=True)
        res["frozen_returncode"] = p1.returncode
        res["frozen_stdout_tail"] = p1.stdout[-2000:]
        res["frozen_stderr_tail"] = p1.stderr[-1000:]
        metrics = None
        if out_path.exists():
            try:
                metrics = json.load(open(out_path))
            except Exception:
                metrics = None
        if metrics is None:
            # try to parse stdout JSON
            try:
                metrics = json.loads(p1.stdout[p1.stdout.find("{"):])
            except Exception:
                metrics = None
        res["metrics"] = metrics
        claims = {}
        if isinstance(metrics, dict):
            for k in ("n", "brier", "log_loss", "roi_post_fee"):
                if k in metrics and metrics[k] is not None:
                    claims[k] = metrics[k]
        res["claims"] = claims
        if claims:
            write_json(claims_path, claims)
            cmd2 = [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path),
                    "--claimed", str(claims_path), "--tol", "0.01", "--min-n", "100", "--json"]
            p2 = subprocess.run(cmd2, capture_output=True, text=True)
            res["blind_returncode"] = p2.returncode
            res["blind_stdout_tail"] = p2.stdout[-2500:]
            res["blind_stderr_tail"] = p2.stderr[-800:]
            try:
                res["blind_result"] = json.loads(p2.stdout)
            except Exception:
                res["blind_result"] = None
    finally:
        for p in (pred_path, out_path, claims_path):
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
    blind_res = res.get("blind_result") if isinstance(res.get("blind_result"), dict) else {}
    clean = {
        "n_rows": res.get("n_rows"), "variant": res.get("variant"),
        "frozen_returncode": res.get("frozen_returncode"),
        "blind_returncode": res.get("blind_returncode"),
        "blind_result": blind_res.get("result") if isinstance(blind_res, dict) else None,
        "n_recomputed": blind_res.get("n_recomputed") if isinstance(blind_res, dict) else None,
        "metrics": res.get("metrics") if isinstance(res.get("metrics"), dict) else None,
        "claims": res.get("claims") if isinstance(res.get("claims"), dict) else None,
    }
    diag["frozen_eval_summary"] = {k: clean.get(k) for k in ("n_rows", "frozen_returncode", "blind_returncode", "blind_result")}
    return clean

# ---------------- hist ladder features ----------------
def attach_hist_ladder_feats(hist_pg, hist_rungs, diag):
    for task, pg in list(hist_pg.items()):
        rr = hist_rungs.get(task)
        if rr is None or len(rr) == 0 or len(pg) == 0:
            continue
        recs = []
        for uid, g in rr.groupby("uid", sort=False):
            mids = pd.to_numeric(g["p_market"], errors="coerce").to_numpy(float)
            thr = pd.to_numeric(g["thr_Y"], errors="coerce").to_numpy(float)
            og = g["orient_gt"].astype(bool).to_numpy()
            p_home = np.where(og, mids, 1.0 - mids)
            sig = _fit_ladder_sigma(thr, p_home)
            recs.append({
                "uid": uid, "f_n_rungs": float(len(g)),
                "f_mkt_disp": float(np.ptp(mids)) if len(mids) > 1 else 0.0,
                "f_ladder_sigma": float(sig) if np.isfinite(sig) else np.nan,
                "f_line_range": float(np.ptp(thr)) if len(thr) > 1 else 0.0,
            })
        lf = pd.DataFrame(recs).drop_duplicates("uid", keep="first")
        pg2 = pg.drop(columns=[c for c in lf.columns if c != "uid" and c in pg.columns], errors="ignore")
        pg2 = pg2.merge(lf, on="uid", how="left")
        hist_pg[task] = pg2
    return hist_pg

# ---------------- gates / multiplicity ----------------
def apply_multiplicity(tests):
    ps = np.array([min(1.0, max(0.0, float(t.get("p") if t.get("p") is not None else 1.0))) for t in tests], dtype=float)
    q_bh = bh_adjust(ps)
    q_h = holm_adjust(ps)
    for t, qb, qh in zip(tests, q_bh, q_h):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
    return {
        "n_tests": int(len(tests)),
        "family": "all formal cells (F1/F2/F3 score + F3 taker ROI + maker fill-conditional ROI); one global BH/Holm family",
        "n_bh_sig_05": int((q_bh <= 0.05).sum()) if len(q_bh) else 0,
        "n_holm_sig_05": int((q_h <= 0.05).sum()) if len(q_h) else 0,
        "n_p_le_05_raw": int((ps <= 0.05).sum()) if len(ps) else 0,
    }

def _pass_neg(t):
    return bool(t and t.get("delta") is not None and t["delta"] < 0 and t.get("ci_hi") is not None and t["ci_hi"] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05)

def _pass_pos(t):
    return bool(t and t.get("roi") is not None and t["roi"] > 0 and t.get("ci_lo") is not None and t["ci_lo"] > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05)

def compute_gates(tests, diag, cov):
    hist = {}
    for t in tests:
        if t.get("test_kind") == "score" and t.get("part") in ("F1", "F2") and t.get("baseline") == "B1_market_close":
            key = (t.get("task"), t.get("spec"), t.get("metric"), t.get("band"), t.get("cluster"))
            hist.setdefault(key, {})[t["part"]] = t
    hist_pass = []
    for key, dct in hist.items():
        f1, f2 = dct.get("F1"), dct.get("F2")
        if _pass_neg(f1) and _pass_neg(f2):
            hist_pass.append({
                "task": key[0], "spec": key[1], "metric": key[2], "band": key[3], "cluster": key[4],
                "F1_delta": f1["delta"], "F1_ci": [f1["ci_lo"], f1["ci_hi"]], "F1_q_bh": f1["q_bh"],
                "F2_delta": f2["delta"], "F2_ci": [f2["ci_lo"], f2["ci_hi"]], "F2_q_bh": f2["q_bh"],
                "F1_n": f1["n"], "F2_n": f2["n"],
            })
    hist_pass.sort(key=lambda x: max(x["F1_q_bh"], x["F2_q_bh"]))
    hist_specs = set(x["spec"] for x in hist_pass)
    # ROI taker pass: require both gid and date cluster cells for same arm
    roi_groups = {}
    for t in tests:
        if t.get("test_kind") == "roi":
            key = (t.get("spec"), t.get("group"), t.get("task"), t.get("policy"), t.get("band"))
            roi_groups.setdefault(key, {})[t.get("cluster")] = t
    roi_pass = []
    for key, dct in roi_groups.items():
        gcell, dcell = dct.get("gid"), dct.get("date")
        if gcell and dcell and int(dcell.get("n_dates") or 0) >= MIN_DATES_EDGE and _pass_pos(gcell) and _pass_pos(dcell):
            roi_pass.append({
                "spec": key[0], "group": key[1], "task": key[2], "policy": key[3], "band": key[4],
                "n": dcell["n"], "n_dates": dcell["n_dates"],
                "roi": dcell["roi"], "ci_gid": [gcell["ci_lo"], gcell["ci_hi"]],
                "ci_date": [dcell["ci_lo"], dcell["ci_hi"]],
                "q_bh_gid": gcell["q_bh"], "q_bh_date": dcell["q_bh"],
            })
    roi_pass.sort(key=lambda x: max(x["q_bh_gid"], x["q_bh_date"]))
    roi_pass_spec = [x for x in roi_pass if x["spec"] in hist_specs]
    maker_groups = {}
    for t in tests:
        if t.get("test_kind") == "maker_roi":
            key = (t.get("spec"), t.get("group"), t.get("policy"), t.get("band"), t.get("fill_variant"))
            maker_groups.setdefault(key, {})[t.get("cluster")] = t
    maker_pass = []
    for key, dct in maker_groups.items():
        gcell, dcell = dct.get("gid"), dct.get("date")
        if gcell and dcell and int(dcell.get("n_dates") or 0) >= MIN_DATES_EDGE and _pass_pos(gcell) and _pass_pos(dcell):
            maker_pass.append({
                "spec": key[0], "group": key[1], "policy": key[2], "band": key[3], "fill_variant": key[4],
                "n_fill": dcell.get("n_fill"), "n_dates": dcell["n_dates"],
                "roi": dcell["roi"], "ci_gid": [gcell["ci_lo"], gcell["ci_hi"]],
                "ci_date": [dcell["ci_lo"], dcell["ci_hi"]],
                "q_bh_gid": gcell["q_bh"], "q_bh_date": dcell["q_bh"],
            })
    # F3 score wins vs real Kalshi mid (context only)
    f3_score_wins = [t for t in tests if t.get("test_kind") == "score" and t.get("part") == "F3" and t.get("baseline") == "B1_REAL_KALSHI_MID" and _pass_neg(t)]
    f3_score_wins.sort(key=lambda x: x["q_bh"])
    coverage_ok = bool(cov.get("full_f3_coverage_gate"))
    fix_pass = bool(hist_pass)
    edge_pass = bool(fix_pass and (bool(roi_pass_spec) or bool(maker_pass)))
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if fix_pass else "NO EDGE")
    gates = {
        "verdict": verdict,
        "historical_beats_B1_market_close_F1_and_F2": bool(hist_pass),
        "n_matched_hist_pass_cells": len(hist_pass),
        "hist_pass_specs": sorted(hist_specs),
        "f3_taker_roi_positive_15dates_both_clusters": bool(roi_pass),
        "f3_taker_roi_pass_same_spec": bool(roi_pass_spec),
        "f3_maker_roi_positive_15dates_both_clusters": bool(maker_pass),
        "maker_sim_dates": int(diag.get("maker_shadow_dates") or 0),
        "maker_dates_requirement_met": bool(int(diag.get("maker_shadow_dates") or 0) >= MIN_DATES_EDGE),
        "f3_score_beats_real_mid_cells": len(f3_score_wins),
        "f3_full_coverage_gate": coverage_ok,
        "EDGE": edge_pass,
        "DEPLOYABLE_FIX": fix_pass if not edge_pass else False,
        "banned_translated_main_fair_used": False,
        "basis": "B1_market_close (real-vig consensus_main); F3 real Kalshi asks/mid; one global BH/Holm family; clustered gid/date bootstrap B=2000",
    }
    return gates, {"hist_pass": hist_pass, "roi_pass": roi_pass, "roi_pass_same_spec": roi_pass_spec,
                   "maker_pass": maker_pass, "f3_score_wins": f3_score_wins}

# ---------------- report ----------------
def _f(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)

def _ci(lo, hi, nd=4):
    if lo is None or hi is None:
        return "NA"
    return f"[{_f(lo, nd)}, {_f(hi, nd)}]"

def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if c is None else str(c) for c in r) + " |")
    return "\n".join(out)

def write_report(result, tests, arms, maker_arms, diag, cov, gates, gate_lists, frozen):
    L = []
    L.append("# FBQ-504: Multi-Quantile Alt-Rung Curve Predictor (CatBoost + Monotone Quantile Neural Net)")
    L.append("")
    L.append(f"**Verdict: {gates['verdict']}** (research only; zero live wiring; OOS evaluation strictly vs B1_market_close / real Kalshi asks/mid).")
    L.append("")
    L.append("## Summary")
    L.append(f"- Models: `CAT_MQ_ANCHORED` (CatBoost MultiQuantile q=0.05..0.95) and `QNN_MONO_ANCHORED` (monotone MLP with softplus increments); both predict the CDF of residual Y - mu_mkt and are mean-anchored to market consensus mu_mkt.")
    L.append(f"- Formal cells: n={diag.get('multiplicity', {}).get('n_tests', len(tests))} tested under one global BH/Holm family; BH q<=0.05 cells: {diag.get('multiplicity', {}).get('n_bh_sig_05', 'NA')}; raw p<=0.05: {diag.get('multiplicity', {}).get('n_p_le_05_raw', 'NA')}.")
    L.append(f"- F1 & F2 OOS matched cells beating B1_market_close on Brier/log-loss (CI<0, BH q<=0.05): {gates['n_matched_hist_pass_cells']}.")
    L.append(f"- F3 taker ROI arms passing both gid/date clustered CIs >0 on >=15 ET dates (BH q<=0.05): {len(gate_lists['roi_pass'])}; same-spec as historical wins: {len(gate_lists['roi_pass_same_spec'])}.")
    L.append(f"- Maker fill-conditional simulation: shadow cache has {diag.get('maker_shadow_dates', 0)} ET dates (<15), so maker arms cannot certify EDGE or DEPLOYABLE FIX under CoS-064; all maker results are diagnostic only.")
    L.append("")
    L.append("## Data & Coverage")
    ql = cov.get("quote_log", {})
    jq = cov.get("results_joined_quote", {})
    rj = cov.get("results_jsonl", {})
    rows = [
        ["quote_time_log full", ql.get("n_rows"), ql.get("n_tickers"), ql.get("n_games"), ql.get("n_et_dates"), f"{ql.get('min_et')}..{ql.get('max_et')}"],
        ["results finalized rows", rj.get("n_finalized"), rj.get("n_unique_tickers"), "", rj.get("n_settled_et_dates"), "settled ET dates"],
        ["quote tickers joined to results", "", jq.get("n_joined_tickers"), jq.get("n_joined_games"), jq.get("n_joined_et_dates"), f"{jq.get('min_joined_et')}..{jq.get('max_joined_et')}"],
    ]
    L.append(md_table(["source", "rows", "tickers/legs", "games", "ET dates", "range"], rows))
    L.append("")
    L.append(f"- Full F3 coverage gate (15+ ET dates, 23k+ legs/tickers, Nov 28-29 absent): **{cov.get('full_f3_coverage_gate')}**.")
    L.append(f"- Historical panel rows: NBA base rows n={diag.get('nba_base_rows', 'NA')}; odds_hist NBA real-vig consensus rungs n={diag.get('nba_odds_hist_consensus_rungs', 'NA')} (player-games {diag.get('nba_odds_hist_consensus_player_games', 'NA')}); consensus main-line vs nv_over corr={_f(diag.get('nba_consensus_main_corr'), 5)}, MAE={_f(diag.get('nba_consensus_main_mae'), 6)}.")
    L.append(f"- BANNED `translated_main_fair` (fair == ask) rows used: **0**; all NFL/NHL/NCAAB historical baselines use real-vig consensus_main (fair != ask; fair==ask counts: NFL {diag.get('NFL_fair_eq_ask_rows', 'NA')}, NHL {diag.get('NHL_fair_eq_ask_rows', 'NA')}, NCAAB {diag.get('NCAAB_fair_eq_ask_rows', 'NA')}).")
    L.append(f"- NCAAB historical orientation agreement (hit vs ET game score margin/total): {_f(diag.get('ncaab_hist_orientation_agreement'), 4)} (n={diag.get('ncaab_hist_orientation_n', 'NA')}).")
    L.append(f"- F3 DNP/unmatched exclusions: NBA pts {diag.get('f3_NBA_pts_dnp_unmatched_excluded', 'NA')}, reb {diag.get('f3_NBA_reb_dnp_unmatched_excluded', 'NA')}, ast {diag.get('f3_NBA_ast_dnp_unmatched_excluded', 'NA')}, tpm {diag.get('f3_NBA_tpm_dnp_unmatched_excluded', 'NA')}; NHL points {diag.get('f3_NHL_player_points_dnp_unmatched_excluded', 'NA')} (box match rate {_f(diag.get('f3_NHL_player_points_box_match_rate'), 4)}); NCAAB missing cbb games rows {diag.get('f3_NCAAB_missing_cbb_game_rows', 'NA')}.")
    L.append(f"- F3 outcome agreement vs box/cbb: NBA pts {_f(diag.get('f3_NBA_pts_outcome_agreement'), 4)} (mismatch n={diag.get('f3_NBA_pts_outcome_mismatch_n', 'NA')}), NHL points {_f(diag.get('f3_NHL_player_points_outcome_agreement'), 4)} (mismatch n={diag.get('f3_NHL_player_points_outcome_mismatch_n', 'NA')}); NCAAB total {_f(diag.get('f3_NCAAB_total_outcome_agreement'), 4)}, spread {_f(diag.get('f3_NCAAB_spread_outcome_agreement'), 4)}, moneyline {_f(diag.get('f3_NCAAB_moneyline_outcome_agreement'), 4)}.")
    L.append(f"- F3 rung counts: {json.dumps(diag.get('f3_rungs_counts', {}), sort_keys=True)}.")
    L.append("")
    L.append("## F1 / F2 OOS Results vs B1_market_close")
    def find_t(part, task, spec, metric, band, cluster):
        for t in tests:
            if (t.get("part") == part and t.get("task") == task and t.get("spec") == spec and
                t.get("metric") == metric and t.get("band") == band and t.get("cluster") == cluster and
                t.get("test_kind") == "score" and t.get("baseline") == "B1_market_close"):
                return t
        return None
    tasks_present = sorted(set(t.get("task") for t in tests if t.get("test_kind") == "score" and t.get("part") in ("F1", "F2")))
    rows = []
    for task in tasks_present:
        for spec in ("CAT_MQ_ANCHORED", "QNN_MONO_ANCHORED"):
            f1 = find_t("F1", task, spec, "brier", "all", "date")
            f2 = find_t("F2", task, spec, "brier", "all", "date")
            if f1 is None and f2 is None:
                continue
            rows.append([task, spec,
                         f"{_f(f1['delta'])} {_ci(f1['ci_lo'], f1['ci_hi'])} q={_f(f1['q_bh'],3)} n={f1['n']}" if f1 else "not estimable",
                         f"{_f(f2['delta'])} {_ci(f2['ci_lo'], f2['ci_hi'])} q={_f(f2['q_bh'],3)} n={f2['n']}" if f2 else "not estimable",
                         "yes" if (f1 and f2 and _pass_neg(f1) and _pass_neg(f2)) else "no"])
    L.append(md_table(["task", "spec", "F1 brier OOS delta [CI95] q n", "F2 brier OOS delta [CI95] q n", "beats B1 both"], rows))
    L.append("")
    L.append("Matched cells passing Brier/log-loss OOS in both F1 and F2 (delta = model loss - B1 loss; negative = beats B1; clustered gid/date; BH q<=0.05):")
    if gate_lists["hist_pass"]:
        rows = [[x["task"], x["spec"], x["metric"], x["band"], x["cluster"],
                 f"{_f(x['F1_delta'])} {_ci(*x['F1_ci'])} q={_f(x['F1_q_bh'],3)} n={x['F1_n']}",
                 f"{_f(x['F2_delta'])} {_ci(*x['F2_ci'])} q={_f(x['F2_q_bh'],3)} n={x['F2_n']}"] for x in gate_lists["hist_pass"][:20]]
        L.append(md_table(["task", "spec", "metric", "band", "cluster", "F1 OOS", "F2 OOS"], rows))
    else:
        L.append("No matched F1 & F2 Brier/log-loss cells passed the clustered CI and BH q<=0.05 gate against B1_market_close.")
    L.append("")
    L.append("Not-estimable task/folds: " + (", ".join(diag.get("not_estimable", [])[:10]) if diag.get("not_estimable") else "none") + ".")
    L.append("")
    L.append("## F3 Real Kalshi Ask/Mid Results")
    f3s = [t for t in tests if t.get("test_kind") == "score" and t.get("part") == "F3" and t.get("metric") == "brier" and t.get("band") == "all" and t.get("cluster") == "date"]
    f3s.sort(key=lambda x: (x.get("task") or "", x.get("spec") or ""))
    rows = [[t.get("task"), t.get("spec"), _f(t.get("model_loss"), 5), _f(t.get("base_loss"), 5),
             _f(t.get("delta"), 5), _ci(t.get("ci_lo"), t.get("ci_hi"), 5), _f(t.get("q_bh"), 3), t.get("n")] for t in f3s[:30]]
    L.append(md_table(["task", "spec", "F3 model brier", "F3 real-mid brier", "delta", "CI95 (date)", "q_bh", "n"], rows))
    L.append("")
    L.append(f"F3 real-ask taker ROI arms passing both gid and ET-date clustered 95% CIs >0 on >=15 ET dates with BH q<=0.05: {len(gate_lists['roi_pass'])}.")
    if gate_lists["roi_pass"]:
        rows = [[x["spec"], x["group"], x["task"], x["policy"], x["band"], x["n"], x["n_dates"],
                 _f(x["roi"], 5), _ci(*x["ci_gid"], 5), _ci(*x["ci_date"], 5),
                 _f(x["q_bh_gid"], 3), _f(x["q_bh_date"], 3)] for x in gate_lists["roi_pass"][:20]]
        L.append(md_table(["spec", "group", "task", "policy", "band", "n", "ET dates", "ROI net fee", "CI gid", "CI date", "q gid", "q date"], rows))
    else:
        roi_cells = [t for t in tests if t.get("test_kind") == "roi" and t.get("policy") == "edge" and t.get("band") == "all" and t.get("group") == "ALL"]
        if roi_cells:
            rows = [[t.get("spec"), t.get("policy"), t.get("band"), t.get("cluster"), t.get("n"), t.get("n_dates"),
                     _f(t.get("roi"), 5), _ci(t.get("ci_lo"), t.get("ci_hi"), 5), _f(t.get("q_bh"), 3)] for t in roi_cells]
            L.append("Largest pooled edge arms (not passing):")
            L.append(md_table(["spec", "policy", "band", "cluster", "n", "ET dates", "ROI net fee", "CI95", "q_bh"], rows))
    L.append("")
    L.append("## Maker Fill-Conditional Simulation (Diagnostic Only)")
    L.append(f"- Shadow cache: n={diag.get('maker_shadow_rows', 'NA')} rows, {diag.get('maker_shadow_dates', 'NA')} ET dates ({diag.get('maker_shadow_min_date', 'NA')}..{diag.get('maker_shadow_max_date', 'NA')}), {diag.get('maker_shadow_gids', 'NA')} games; matched to FBQ-504 F3 tickers: n={diag.get('maker_shadow_matched_rows', 'NA')} rows / {diag.get('maker_shadow_matched_tickers', 'NA')} tickers; YES hit mismatch n={diag.get('maker_yes_hit_mismatch', 'NA')}.")
    mb = diag.get("maker_baseline", {})
    if mb:
        rows = []
        for lc, v in mb.items():
            rows.append([lc, v.get("n"), v.get("n_fill"), _f(v.get("fill_rate"), 4), _f(v.get("y_fill"), 4),
                         _f(v.get("y_all"), 4), _f(v.get("adverse_vs_all"), 5), _f(v.get("roi_fill_ceil"), 4),
                         _ci(*v.get("ci_gid_adverse_vs_all") or [None, None], 5), v.get("n_dates")])
        L.append(md_table(["limit", "n", "n_fill", "fill_rate", "E[y|fill]", "E[y|all]", "adverse_vs_all", "ROI fill ceil", "CI95 AS (gid)", "ET dates"], rows))
    ma = [a for a in maker_arms if a.get("group") == "ALL" and a.get("policy") == "edge" and a.get("band") == "all"]
    if ma:
        rows = [[a.get("fill_variant"), a.get("n"), a.get("n_fill"), a.get("n_dates"), _f(a.get("fill_rate"), 4),
                 _f(a.get("y_fill"), 4), _f(a.get("y_all"), 4), _f(a.get("adverse_vs_all"), 5),
                 _f(a.get("delta_as_vs_baseline"), 5), _f(a.get("roi_fill_ceil"), 4),
                 _ci(*a.get("ci_gid_roi") or [None, None], 4), _ci(*a.get("ci_date_roi") or [None, None], 4),
                 _f(a.get("p_pos_gid"), 4)] for a in ma]
        L.append(md_table(["limit", "n", "n_fill", "ET dates", "fill_rate", "E[y|fill]", "E[y|all]", "adverse_vs_all", "delta_AS vs baseline", "ROI fill ceil", "CI gid", "CI date", "p_pos gid"], rows))
    L.append("")
    L.append("## Frozen Evaluator / Blind Recompute")
    fm = frozen.get("metrics") or {}
    L.append(f"- Primary F3 variant (`F3_CAT_MQ_ANCHORED_YES_ASK`, all valid rungs, outcome YES, p_market YES ask, p_model CAT_MQ_ANCHORED): n={fm.get('n', 'NA')}, brier={_f(fm.get('brier'), 5)}, log_loss={_f(fm.get('log_loss'), 5)}, roi_post_fee={_f(fm.get('roi_post_fee'), 5)}; frozen_evaluator rc={frozen.get('frozen_returncode')}; blind_recompute rc={frozen.get('blind_returncode')} result={frozen.get('blind_result')}.")
    L.append("")
    L.append("## Multiplicity & Gates")
    L.append(f"- One global family across all formal cells (F1/F2/F3 score, F3 taker ROI, maker fill-conditional ROI): n={gates.get('n_tests', len(tests))}; BH q<=0.05={diag.get('multiplicity', {}).get('n_bh_sig_05', 'NA')}; Holm q<=0.05={diag.get('multiplicity', {}).get('n_holm_sig_05', 'NA')}.")
    L.append(f"- Historical branch (F1 & F2 OOS beats B1_market_close Brier/log-loss, clustered CI<0, BH q<=0.05): {gates['historical_beats_B1_market_close_F1_and_F2']} (matched cells {gates['n_matched_hist_pass_cells']}).")
    L.append(f"- F3 branch (real-ask taker ROI clustered CI>0, BH q<=0.05, >=15 ET dates): {gates['f3_taker_roi_positive_15dates_both_clusters']} (same-spec {gates['f3_taker_roi_pass_same_spec']}); maker ROI branch certified: {gates['f3_maker_roi_positive_15dates_both_clusters']} (shadow ET dates={gates['maker_sim_dates']}, requirement met={gates['maker_dates_requirement_met']}).")
    L.append(f"- Final verdict: **{gates['verdict']}**.")
    L.append("")
    L.append("## Limitations")
    L.append("- F3 NFL is omitted because no NFL tickers are settled in the Dec-2026 results coverage, so KXNFL series do not have joined settlement outcomes; only NBA props, NHL points, and NCAAB total/spread/moneyline enter F3.")
    L.append("- NCAAB F1 is not estimable because the historical NCAAB real-vig consensus panel starts in 2024-25 (F2 only). Historical NCAAB real-vig rows are main-line only.")
    L.append("- The maker simulator shadow cache covers only 10 ET dates (<15 required for EDGE/DEPLOYABLE FIX certification); maker arms are diagnostic and cannot certify a gate.")
    L.append("- All SQLite access was strictly read-only (`?mode=ro`) on `data/odds_hist.db`; no live wiring, no bets, no APIs.")
    L.append("")
    L.append("## Artifacts")
    L.append("- Script: `fbq504_ml_multi_quantile_alt_rung_curve_predictor.py`")
    L.append("- Metrics JSON: `fbq504_ml_multi_quantile_alt_rung_curve_predictor.json`")
    L.append("- Report: `fbq504_ml_multi_quantile_alt_rung_curve_predictor.md`")
    L.append("- Evaluators used: `frozen_evaluator.py`, `blind_recompute.py`, `maker_fill_simulator.py`, `verify_study_evidence.py`")
    L.append("- Inputs: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `fs_nfl_dataset.parquet`, `fs_nhl_dataset.parquet`, `fbq404_work/shadow_sim.parquet`")
    return "\n".join(L) + "\n"

# ---------------- main ----------------
def guard_paths():
    for p in (OUT_JSON, OUT_MD):
        rel = str(p.relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel], capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target already git-tracked: {p}")

def main():
    guard_paths()
    diag = {"not_estimable": [], "fold_fits": [], "f3_final_fits": []}
    log("FBQ-504 start")
    cov, res = f3_coverage()
    res_map = res["tickers"]
    diag["coverage_full_f3_gate"] = cov.get("full_f3_coverage_gate")
    log(f"F3 coverage: quote tickers={cov['quote_log']['n_tickers']} dates={cov['quote_log']['n_et_dates']} results_final={cov['results_jsonl']['n_finalized']} joined_tickers={cov['results_joined_quote']['n_joined_tickers']} joined_dates={cov['results_joined_quote']['n_joined_et_dates']} gate={cov.get('full_f3_coverage_gate')}")
    nba_boxes = parse_nba_boxes()
    nhl_boxes = parse_nhl_boxes()
    diag["nba_box_rows"] = int(len(nba_boxes))
    diag["nhl_box_rows"] = int(len(nhl_boxes))
    cbb_gf = build_cbb_team_features()
    diag["cbb_gf_rows"] = int(len(cbb_gf))
    log(f"Boxes: NBA rows={len(nba_boxes)} games={nba_boxes['gid'].nunique()}; NHL rows={len(nhl_boxes)} games={nhl_boxes['gid'].nunique()}; CBB games={len(cbb_gf)}")
    hist_pg, hist_rungs, nba_prior, nba_allout = build_hist_panels(nba_boxes, cbb_gf, diag)
    hist_pg = attach_hist_ladder_feats(hist_pg, hist_rungs, diag)
    log(f"Historical panels built: tasks={len(hist_pg)}; diag keys={len(diag)}")
    quotes = load_f3_quotes(res_map, diag)
    nhl_pf, nhl_ao = nhl_f3_prior_features(nhl_boxes)
    prior_map = {("NBA", m): nba_prior[m] for m in nba_prior}
    prior_map["NHL_PF"] = nhl_pf
    prior_map["NHL_AO"] = nhl_ao
    allout_map = {("NBA", m): nba_allout[m] for m in nba_allout}
    f3_r_props, f3_p_props = build_f3_props_panels(quotes, nba_boxes, nhl_boxes, prior_map, allout_map, diag)
    f3_r_ncaab, f3_p_ncaab = build_f3_ncaab_panels(quotes, cbb_gf, diag)
    f3_rungs = {}
    f3_pg = {}
    f3_rungs.update(f3_r_props); f3_rungs.update(f3_r_ncaab)
    f3_pg.update(f3_p_props); f3_pg.update(f3_p_ncaab)
    diag["f3_rungs_counts"] = {f"{k[0]}|{k[1]}": int(len(v)) for k, v in sorted(f3_rungs.items())}
    diag["f3_pg_counts"] = {f"{k[0]}|{k[1]}": int(len(v)) for k, v in sorted(f3_pg.items())}
    log(f"F3 panels: rungs={diag['f3_rungs_counts']} total={sum(diag['f3_rungs_counts'].values())}")
    tests = []
    arms = []
    maker_arms = []
    f3_pm_cat = []
    f3_pm_qnn = []
    for task in TASK_LIST:
        if task not in hist_pg or len(hist_pg[task]) == 0:
            diag["not_estimable"].append(f"{task[0]}|{task[1]} (no historical pg)")
            continue
        pg_all = hist_pg[task]
        rungs_all = hist_rungs.get(task)
        for fold in FOLDS:
            train = pg_all[pg_all["season"].isin(fold["train"])]
            test_r = rungs_all[rungs_all["season"].isin(fold["test"])] if rungs_all is not None else None
            if len(train) < MIN_CELL_N or test_r is None or len(test_r) < MIN_CELL_N:
                diag["not_estimable"].append(f"{task[0]}|{task[1]} {fold['name']}")
                continue
            tstart = time.time()
            bundle = fit_task_bundle(train, task)
            test_pg = pg_all[pg_all["season"].isin(fold["test"])].copy()
            pred_df, Qs = predict_bundle(bundle, test_pg)
            for spec in ("CAT_MQ_ANCHORED", "QNN_MONO_ANCHORED"):
                score_rungs(test_r, pred_df["uid"].astype(str).values, Qs[spec], spec, fold["name"], tests)
            diag["fold_fits"].append({"task": f"{task[0]}|{task[1]}", "fold": fold["name"],
                                       "n_train_pg": int(len(train)), "n_test_pg": int(len(test_pg)),
                                       "n_test_rungs": int(len(test_r)), "sigma0": fnum(bundle["sigma0"]),
                                       "c": fnum(bundle["c"]), "sigma_scale": fnum(bundle["sigma_scale"]),
                                       "fit_seconds": fnum(time.time() - tstart)})
            log(f"Fit {task[0]}|{task[1]} {fold['name']}: train={len(train)} test_rungs={len(test_r)} {time.time()-tstart:.1f}s")
        if task in f3_pg and len(f3_pg[task]) > 0:
            tstart = time.time()
            bundle = fit_task_bundle(pg_all, task)
            pred_df, Qs = predict_bundle(bundle, f3_pg[task])
            for spec in ("CAT_MQ_ANCHORED", "QNN_MONO_ANCHORED"):
                rpm = score_rungs(f3_rungs[task], pred_df["uid"].astype(str).values, Qs[spec], spec, "F3", tests,
                                  baseline_name="B1_REAL_KALSHI_MID")
                if len(rpm):
                    if spec == "CAT_MQ_ANCHORED":
                        f3_pm_cat.append(rpm)
                    else:
                        f3_pm_qnn.append(rpm)
            diag["f3_final_fits"].append({"task": f"{task[0]}|{task[1]}", "n_train_pg": int(len(pg_all)),
                                           "n_f3_pg": int(len(f3_pg[task])), "n_f3_rungs": int(len(f3_rungs[task])),
                                           "fit_seconds": fnum(time.time() - tstart)})
            log(f"Final fit {task[0]}|{task[1]} -> F3 pg={len(f3_pg[task])} rungs={len(f3_rungs[task])} {time.time()-tstart:.1f}s")
    # F3 taker ROI per spec
    f3_pm_by_spec = {"CAT_MQ_ANCHORED": pd.concat(f3_pm_cat, ignore_index=True) if f3_pm_cat else pd.DataFrame(),
                     "QNN_MONO_ANCHORED": pd.concat(f3_pm_qnn, ignore_index=True) if f3_pm_qnn else pd.DataFrame()}
    for spec, pmdf in f3_pm_by_spec.items():
        if len(pmdf) == 0:
            continue
        pmdf = pmdf.drop_duplicates("ticker", keep="first").reset_index(drop=True)
        yes_tr, no_tr, edge_tr = build_trades(pmdf, spec=spec)
        run_f3_roi({"edge": edge_tr, "yes": yes_tr, "no": no_tr}, tests, arms)
        log(f"F3 ROI {spec}: rungs={len(pmdf)} edge_trades={len(edge_tr)} arms={len(arms)}")
    # Maker simulation on primary CAT spec
    pm_cat_all = f3_pm_by_spec.get("CAT_MQ_ANCHORED")
    if pm_cat_all is not None and len(pm_cat_all):
        pm_cat_all = pm_cat_all.drop_duplicates("ticker", keep="first").reset_index(drop=True)
        run_maker_arms(pm_cat_all, diag, tests, maker_arms)
        log(f"Maker sim: matched shadow rows={diag.get('maker_shadow_matched_rows')} dates={diag.get('maker_shadow_dates')} maker_arms={len(maker_arms)}")
    multi = apply_multiplicity(tests)
    diag["multiplicity"] = multi
    gates, gate_lists = compute_gates(tests, diag, cov)
    # frozen evaluator primary variant
    frozen = {"frozen_returncode": None, "blind_returncode": None, "metrics": None, "blind_result": None}
    if pm_cat_all is not None and len(pm_cat_all):
        frozen = run_frozen_primary(pm_cat_all, diag)
        log(f"Frozen eval: n={frozen.get('n_rows')} rc={frozen.get('frozen_returncode')} blind_rc={frozen.get('blind_returncode')} result={frozen.get('blind_result')} metrics={frozen.get('metrics')}")
    result = {
        "study_id": "FBQ-504",
        "title": "Multi-Quantile Alt-Rung Curve Predictor (CatBoost + Monotone Quantile Neural Net) Across NBA, NCAAB, NHL & NFL",
        "research_only": True,
        "live_wiring": False,
        "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": gates["verdict"],
        "gates": gates,
        "matched_hist_pass_cells": gate_lists["hist_pass"],
        "f3_roi_pass_arms": gate_lists["roi_pass"],
        "f3_roi_pass_same_spec": gate_lists["roi_pass_same_spec"],
        "f3_maker_roi_pass_arms": gate_lists["maker_pass"],
        "f3_score_beats_real_mid_cells": gate_lists["f3_score_wins"][:50],
        "coverage": cov,
        "diagnostics": diag,
        "multiplicity": multi,
        "frozen_eval": frozen,
        "roi_arms": arms,
        "maker_arms": maker_arms,
        "n_formal_tests": len(tests),
        "tests": tests,
        "limitations": [
            "F3 NFL omitted: no settled NFL tickers in the Dec-2026 results coverage joined to quote_time_log.",
            "NCAAB F1 not estimable: historical NCAAB real-vig consensus panel starts 2024-25; historical NCAAB rows are main-line only.",
            "maker shadow cache has only 10 ET dates (<15), so maker arms cannot certify EDGE or DEPLOYABLE FIX.",
            "Banned translated_main_fair rows are not used; historical baselines use real-vig consensus_main (fair != ask) and F3 uses real Kalshi asks/mid.",
        ],
        "artifacts": {
            "script": "fbq504_ml_multi_quantile_alt_rung_curve_predictor.py",
            "report": "fbq504_ml_multi_quantile_alt_rung_curve_predictor.md",
            "metrics": "fbq504_ml_multi_quantile_alt_rung_curve_predictor.json",
        },
    }
    write_json(OUT_JSON, result)
    md = write_report(result, tests, arms, maker_arms, diag, cov, gates, gate_lists, frozen)
    with open(OUT_MD, "w") as f:
        f.write(md)
    log(f"Wrote {OUT_JSON.name} and {OUT_MD.name}; verdict={gates['verdict']}; n_tests={len(tests)}")
    # verify evidence
    vr = subprocess.run([sys.executable, str(VERIFIER), str(OUT_JSON)], capture_output=True, text=True)
    log(f"verify_study_evidence rc={vr.returncode} stdout={vr.stdout.strip()[:2000]} stderr={vr.stderr.strip()[:500]}")
    if vr.returncode == 0:
        marker = "## FBQ-504 verified summary"
        mtxt = open(MASTER).read() if MASTER.exists() else ""
        if marker not in mtxt:
            fm = frozen.get("metrics") or {}
            lines = [
                marker,
                f"- Verdict: {gates['verdict']} | OOS Brier/log-loss vs B1_market_close matched F1&F2 cells={gates['n_matched_hist_pass_cells']} (BH q<=0.05, gid/date clustered B=2000); F3 real-ask taker ROI pass arms={len(gate_lists['roi_pass'])} on >=15 ET dates; full F3 coverage gate={cov.get('full_f3_coverage_gate')}.",
                f"- F3 primary variant frozen/blind: n={fm.get('n', 'NA')}, brier={_f(fm.get('brier'), 5)}, log_loss={_f(fm.get('log_loss'), 5)}, roi_post_fee={_f(fm.get('roi_post_fee'), 5)}; maker shadow dates={diag.get('maker_shadow_dates', 'NA')} (<15, diagnostic only).",
                f"- Scope: NBA/NFL/NHL/NCAAB historical real-vig consensus_main (banned translated_main_fair rows used=0); F3 Dec-2026 real Kalshi asks/mid spread<=0.05, exact ceil taker fees, DNP excluded; F3 NFL omitted (no settled results).",
                f"- Artifacts: research/freebuff_runs/fbq504_ml_multi_quantile_alt_rung_curve_predictor.py, fbq504_ml_multi_quantile_alt_rung_curve_predictor.json, fbq504_ml_multi_quantile_alt_rung_curve_predictor.md; verified via verify_study_evidence rc=0.",
            ]
            with open(MASTER, "a") as f:
                f.write("\n" + "\n".join(lines) + "\n")
            log("Appended FBQ-504 5-line verified summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS.md marker already present; not appended")
    else:
        log("Verifier failed; MASTER_FINDINGS.md NOT appended")
    log(f"Done in {time.time()-T0:.1f}s")
    print(json.dumps(sanitize({"verdict": gates["verdict"], "n_tests": len(tests), "coverage_gate": cov.get("full_f3_coverage_gate"),
                               "hist_pass_cells": gates["n_matched_hist_pass_cells"], "f3_roi_pass": len(gate_lists["roi_pass"]),
                               "f3_roi_pass_same_spec": len(gate_lists["roi_pass_same_spec"]), "maker_pass": len(gate_lists["maker_pass"]),
                               "verify_rc": vr.returncode, "elapsed_s": round(time.time()-T0, 1)}), indent=1))

if __name__ == "__main__":
    main()







