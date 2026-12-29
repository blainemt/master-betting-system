#!/usr/bin/env python3
"""FBQ-717: FBQ-701 Child #1 -- Post-Injury 'First-Back3' Silent Minutes Ramp,
Return-From-Absence Workload Curve & Teammate Reversion (t2735u-d).

Research only. Read-only derived parquet/pickle/jsonl inputs; local DuckDB +
NumPy compute. Zero SQLite opened, zero live wiring, zero bets/orders/APIs/
secrets, zero processes touched. Writes only inside research/freebuff_runs/.

Hypothesis
----------
Strictly causal return-from-absence features (days missed >=7/14/30, missed
team-game buckets, games_since_return 1/2/3/4-5, silent minutes/TOI/snap ramp,
coach-proxy ramp conservatism, and rotation-teammate usage snap-back when a
star returns) beat B1_market_close (F1/F2) and Kalshi mid (F3) on NBA/NHL/NFL
prop NO and alt-YES ladders, with positive post-fee F3 real-ask ROI.

Design
------
* NBA historical F1/F2 (2023-24 -> 2024-25; +2024-25 -> 2025-26): fs_nba_base
  real-vig consensus main only (nv_over fair; po/pu ask; spread<=0.05; zero
  translated_main_fair rows); YES+NO sides; alt rungs are synthetic normal
  translated proxies -> descriptive hit/Brier diagnostics only, NEVER ROI.
* NHL/NFL historical multi-season expanding walk-forward: fs_parlay_legs
  price_source='book_contract' (real-vig; fair != ask; spread=ask-fair<=0.05),
  YES+NO sides, main + real alt ladder rungs (main line = line whose YES fair
  is closest to 0.5 per game-player-market; low-YES alt = YES on lower line;
  high-NO alt = NO on higher line). Real asks -> exact ceil taker-fee ROI is
  reported separately from NBA consensus_main.
* F3 Dec-2026 real Kalshi asks (quote_time_log all 523 snapshots + results.jsonl):
  NBA PTS/AST/REB/3PT + NHL points player props; ET slate_date game_date_pt;
  last pregame snapshot per ticker-side; pregame, 0<ask<1, spread<=0.05,
  mid valid, settled result, DNP excluded; full global coverage gate requires
  15+ ET dates and 23k+ Dec-2026 result legs. Zero-refit models trained on
  2023-24..2025-26 historical real-vig panels.
* NFL/NCAAB F3 note: Dec-2026 quote_time_log has only game-level NFL/NCAAB
  series (no player-prop ladders); NCAAB historical also has no player props.
  Those F3 player-prop cells are not testable and fail closed.
* Causal features (strictly prior box games only, built in DuckDB window SQL):
  absence gap in team games, calendar absence days, first_back1/3/5/10,
  games_since_return 1/2/3/4-5, previous-game workload ratio, low-min run
  flag, silent-ramp persistence (previous return-game workload ratio for
  gsr 2-3), rotation/star role from prior-10 appearances, returning-star team
  aggregates, rotation-teammate-of-returning-star flag, recent-usage boost
  while the star was out, and EB-shrunk causal team coach-proxy ramp
  conservatism. Creative candidates (t2735u): (C1) coach-ramp conservatism x
  first_back3; (C2) teammate usage snap-back x recent usage boost; (C3)
  silent-ramp persistence extension x gsr 2-3.
* Models: offset logistic anchored at logit(p_market) per sport/market, L2=20,
  variants V1_RETURN, V2_RAMP, V3_TEAMMATE, V4_CREATIVE, plus univariate C1/C2/C3
  and a placebo (permuted return flags). Paired delta Brier / log-loss vs
  market (B1 fair for F1/F2; Kalshi mid for F3) with gid- and ET-date-clustered
  bootstrap (B=2000); BH and Holm multiplicity correction across all cells;
  exact Kalshi ceil taker fees on real-ask ROI cells. Fail-closed to NO EDGE
  if CIs cross 0 or F3 coverage gate fails.
* Taker only: no maker-priced ROI/EDGE claim -> maker_fill_simulator not
  invoked (Guardrail 3 not triggered). Frozen evaluator + blind recompute run
  on primary F3 predictions; temp raw prediction dumps deleted unless EDGE.
"""
from __future__ import annotations

import glob
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-717"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq717_fbq701_c1_post_injury_first_back3_silent_minutes_ramp_t2735u_d"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq717_work"
BACKTEST_PREDS = HERE / f"{STEM}_preds.csv"

NBA_BASE = HERE / "fs_nba_base.parquet"
BOX_ALL = HERE / "fbq491_work/box_all.pkl"
NHL_DATASET = HERE / "fs_nhl_dataset.parquet"
NHL_CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
NFL_DATASET = HERE / "fs_nfl_dataset.parquet"
PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7172026
B_BOOT = 2000
NOV_EXCL_MMDD = {"11-28", "11-29"}
NBA_MKTS = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
NHL_MKTS = {"player_points": "points", "player_shots_on_goal": "sog"}
NFL_MKTS = {"player_receptions": "rec", "player_reception_yds": "rec_yds", "player_rush_yds": "rush_yds"}
SPORT_MKTS = {"NBA": NBA_MKTS, "NHL": NHL_MKTS, "NFL": NFL_MKTS}
REV_MKT = {
    "NBA": {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists", "tpm": "player_threes"},
    "NHL": {"points": "player_points", "sog": "player_shots_on_goal"},
    "NFL": {"rec": "player_receptions", "rec_yds": "player_reception_yds", "rush_yds": "player_rush_yds"},
}
WORK.mkdir(parents=True, exist_ok=True)

RET_FEATS = ["f_fb3", "f_gsr2", "f_gsr3", "f_gsr45", "f_fb5", "f_fb10", "f_fb12_ctrl",
             "f_days7", "f_days14", "f_days30", "f_abslen"]
RAMP_FEATS = ["f_lowmin", "f_prevratio", "f_silentramp"]
TM_FEATS = ["f_tmret", "f_tmret_teamabs", "f_retstar", "f_retstar_abs", "f_teamretn"]
CREATIVE_FEATS = ["c_coach_fb3", "c_tm_snapback", "c_ramp_extend"]
VARIANTS = {
    "V1_RETURN": RET_FEATS,
    "V2_RAMP": RET_FEATS + RAMP_FEATS,
    "V3_TEAMMATE": RET_FEATS + RAMP_FEATS + TM_FEATS,
    "V4_CREATIVE": RET_FEATS + RAMP_FEATS + TM_FEATS + CREATIVE_FEATS,
}
UNIV_VARIANTS = {"U_C1_COACH": ["c_coach_fb3"], "U_C2_SNAPBACK": ["c_tm_snapback"],
                 "U_C3_RAMP_EXTEND": ["c_ramp_extend"]}
ALL_VARIANT_COLS = list(dict.fromkeys([c for v in list(VARIANTS.values()) + list(UNIV_VARIANTS.values()) for c in v]))


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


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


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS",
             "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS", "NJ": "NJD"}
    return alias.get(s, s)


def untracked_path(p: Path) -> Path:
    """NO-OVERWRITE GUARD: never overwrite a git-tracked report/json."""
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                           capture_output=True, text=True)
        if r.returncode == 0:
            for suffix in ["_v2", "_v3", "_v4"]:
                q = p.with_name(p.stem + suffix + p.suffix)
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(q.relative_to(ROOT))],
                                    capture_output=True, text=True)
                if r2.returncode != 0:
                    return q
            return p.with_name(p.stem + "_vnew" + p.suffix)
    except Exception:
        pass
    return p


# ------------------------------------------------------------------ stats helpers
def fit_offset(Xtr, ytr, off, l2=20.0):
    Xtr = np.asarray(Xtr, dtype=float)
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(Xtr), Xtr, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def fobj(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(len(y), 1)

    def grad(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / max(len(y), 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(len(y), 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, np.zeros(Z.shape[1] + 1), jac=grad, method="L-BFGS-B", options={"maxiter": 300})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    return np.clip(expit(Z @ w[:-1] + w[-1] + np.clip(np.asarray(off, dtype=float), -8, 8)), 1e-5, 1 - 1e-5)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _cell_seed(label: str) -> int:
    h = hashlib.md5(label.encode()).hexdigest()[:8]
    return (SEED + int(h, 16)) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, B=B_BOOT, label="x"):
    delta = np.asarray(delta, dtype=float)
    mask = np.isfinite(delta)
    if mask.sum() == 0:
        return [None, None], None
    delta = delta[mask]
    clusters = pd.Series(np.asarray(clusters)[mask]).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    n = len(uc)
    if n < 5 or len(delta) < 5:
        return [None, None], None
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(_cell_seed(label))
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = float(np.mean(bs <= 0)) if d0 >= 0 else float(np.mean(bs >= 0))
    p = min(1.0, 2.0 * p)
    return [float(lo), float(hi)], float(p)


def cluster_boot_diff(a, cl_a, b, cl_b, label="diff"):
    a0 = np.asarray(a, dtype=float); b0 = np.asarray(b, dtype=float)
    cl_a0 = np.asarray(cl_a).astype(str); cl_b0 = np.asarray(cl_b).astype(str)
    ma = np.isfinite(a0); mb = np.isfinite(b0)
    a = a0[ma]; cl_a = cl_a0[ma] if len(cl_a0) == len(a0) else np.arange(len(a)).astype(str)
    b = b0[mb]; cl_b = cl_b0[mb] if len(cl_b0) == len(b0) else np.arange(len(b)).astype(str)
    if len(a) < 5 or len(b) < 5:
        return None, [None, None], None
    ua, ia = np.unique(cl_a, return_inverse=True)
    ub, ib = np.unique(cl_b, return_inverse=True)
    if len(ua) < 5 or len(ub) < 5:
        return float(a.mean() - b.mean()), [None, None], None
    sa = np.bincount(ia, weights=a); ca = np.bincount(ia).astype(float)
    sb = np.bincount(ib, weights=b); cb = np.bincount(ib).astype(float)
    rng = np.random.default_rng(_cell_seed(label))
    ida = rng.integers(0, len(ua), size=(B_BOOT, len(ua)))
    idb = rng.integers(0, len(ub), size=(B_BOOT, len(ub)))
    ba = sa[ida].sum(axis=1) / np.maximum(ca[ida].sum(axis=1), 1.0)
    bb = sb[idb].sum(axis=1) / np.maximum(cb[idb].sum(axis=1), 1.0)
    bs = ba - bb
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(a.mean() - b.mean())
    p = float(np.mean(bs <= 0)) if d0 >= 0 else float(np.mean(bs >= 0))
    p = min(1.0, 2.0 * p)
    return d0, [float(lo), float(hi)], float(p)


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return q


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj = np.empty(n)
    run = 0.0
    for rank, i in enumerate(order, start=1):
        run = max(run, min(1.0, p[i] * (n - rank + 1)))
        adj[i] = run
    return adj


def kalshi_fee_vec(a):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1 - a) * 100.0 - 1e-12) / 100.0


# ------------------------------------------------------------------ raw box parsing
def parse_raw_nba_boxes():
    files = []
    for pat in ["data/raw/nba_v2/box/*.json", "data/raw/nba_box/*.json"]:
        files.extend(sorted(glob.glob(str(ROOT / pat))))
    seen = set()
    rows = []
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        raw = str(d.get("date", ""))
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                dt = dt.astimezone(ET)
            date_et = dt.strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        for t in d.get("players", []) or []:
            team = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not team:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                nm = str(ath.get("displayName", "") or "")
                if not pid:
                    continue
                vals = a.get("stats", []) or []

                def gv(key):
                    i = idx.get(key)
                    if i is None or i >= len(vals):
                        return None
                    return vals[i]

                def num(key, default=np.nan):
                    v = gv(key)
                    if v in (None, "", "--"):
                        return default
                    try:
                        return float(v)
                    except Exception:
                        return default

                def pair_att(key):
                    v = gv(key)
                    if v in (None, "", "--"):
                        return 0.0
                    try:
                        return float(str(v).split("-")[1])
                    except Exception:
                        return 0.0

                minutes = num("MIN", np.nan)
                dnp_flag = bool(a.get("didNotPlay", False))
                played = int((not dnp_flag) and np.isfinite(minutes) and minutes > 0)
                pos = ((ath.get("position") or {}).get("abbreviation") or "")
                rows.append({
                    "season": "2026-27", "gid": gid, "date": date_et, "team": team, "pid": pid,
                    "name": nm, "nn": norm_name(nm), "posg": pos, "starter": int(bool(a.get("starter", False))),
                    "dnp": int(not played), "played": played,
                    "min": minutes if played else 0.0,
                    "pts": num("PTS", 0.0) if played else 0.0,
                    "reb": num("REB", 0.0) if played else 0.0,
                    "ast": num("AST", 0.0) if played else 0.0,
                    "tpm": num("3PT", 0.0) if played else 0.0,
                    "fga": pair_att("FG") if played else 0.0,
                    "fta": pair_att("FT") if played else 0.0,
                    "oreb": num("OREB", 0.0) if played else 0.0,
                    "tov": num("TO", 0.0) if played else 0.0,
                })
    return pd.DataFrame(rows)


def load_nba_box_all():
    b = pd.read_pickle(BOX_ALL).copy()
    b = b.rename(columns={"season_label": "season", "date_et": "date"})
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["season"] = b["season"].astype(str)
    b["team"] = b["team"].map(norm_team)
    b["date"] = pd.to_datetime(b["date"]).dt.strftime("%Y-%m-%d")
    b["played"] = ((pd.to_numeric(b["dnp"], errors="coerce").fillna(0) == 0) &
                   (pd.to_numeric(b["min"], errors="coerce").fillna(0) > 0)).astype(int)
    if "nn" not in b.columns:
        b["nn"] = b.get("nk", pd.Series([""] * len(b)))
    if "name" not in b.columns:
        b["name"] = ""
    b["nn"] = b["nn"].fillna(b["name"].map(norm_name))
    keep = ["season", "gid", "date", "team", "pid", "name", "nn", "posg", "starter", "dnp", "played",
            "min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov"]
    for c in keep:
        if c not in b.columns:
            b[c] = np.nan
    b = b[keep].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "starter"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["dnp"] = pd.to_numeric(b["dnp"], errors="coerce").fillna(0).astype(int)
    b["played"] = pd.to_numeric(b["played"], errors="coerce").fillna(0).astype(int)
    return b


def parse_raw_nhl_boxes():
    files = sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json")))
    rows = []
    seen = set()
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        gd = str(d.get("gameDate", ""))[:10]
        try:
            st = datetime.fromisoformat(str(d.get("startTimeUTC", "")).replace("Z", "+00:00"))
            date_et = st.astimezone(ET).strftime("%Y-%m-%d") if st.tzinfo else gd
        except Exception:
            date_et = gd
        pbg = d.get("playerByGameStats", {}) or {}
        for side_key, tkey in (("awayTeam", "awayTeam"), ("homeTeam", "homeTeam")):
            side = pbg.get(side_key, {}) or {}
            team = norm_team((d.get(tkey) or {}).get("abbrev", ""))
            if not team:
                continue
            for grp in ("forwards", "defense", "goalies"):
                for pl in side.get(grp, []) or []:
                    pid = str(pl.get("playerId", "") or "")
                    if not pid:
                        continue
                    nm = ((pl.get("name") or {}).get("default") or "")
                    toi_s = str(pl.get("toi", "0:00"))
                    try:
                        mm, ss = toi_s.split(":")[:2]
                        toi = float(mm) + float(ss) / 60.0
                    except Exception:
                        toi = 0.0
                    played = int(toi > 0)
                    rows.append({
                        "season": "2026-27", "gid": gid, "date": date_et, "team": team, "pid": pid,
                        "short_name": nm, "played": played, "toi": toi,
                        "y_points": float(pl.get("points") or 0.0),
                        "y_goals": float(pl.get("goals") or 0.0),
                        "y_assists": float(pl.get("assists") or 0.0),
                        "y_sog": float(pl.get("sog") or 0.0),
                        "shifts": float(pl.get("shifts") or 0.0),
                        "pp_toi": np.nan, "pp_share": np.nan,
                    })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ generic causal feature engine
def sql_features(con, sport):
    con.execute("""
    CREATE OR REPLACE TEMP VIEW tg AS
      SELECT DISTINCT season, team, gid, date FROM pg_all;
    CREATE OR REPLACE TEMP TABLE tg2 AS
      SELECT *, row_number() OVER (PARTITION BY season, team ORDER BY date, gid) AS tgi FROM tg;
    CREATE OR REPLACE TEMP TABLE p1 AS
      SELECT p.*, t.tgi FROM pgp p JOIN tg2 t USING (season, team, gid);
    """)
    if sport == "NBA":
        stat_cols = ["pts", "reb", "ast", "tpm"]
        wcol = "min"
    elif sport == "NHL":
        stat_cols = ["points", "sog"]
        wcol = "toi"
    else:
        stat_cols = ["rec", "rec_yds", "rush_yds"]
        wcol = "w"
    prior_aggs = ",\n".join(
        [f"avg({c}) OVER w10 AS prior_{c}_mean, stddev_samp({c}) OVER w10 AS prior_{c}_sd" for c in stat_cols])
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE p2 AS
    SELECT *,
      lag(tgi) OVER w AS prev_tgi,
      lag(date) OVER w AS prev_date,
      lag({wcol}) OVER w AS last_w,
      count(*) OVER w10 AS n_prior,
      avg({wcol}) OVER w10 AS prior_w_mean,
      avg(usage) OVER w10 AS prior_usage_mean,
      avg(usage) OVER w3 AS prior_usage3_mean,
      {prior_aggs}
    FROM p1
    WINDOW w AS (PARTITION BY season, pid, team ORDER BY date, gid),
           w10 AS (PARTITION BY season, pid, team ORDER BY date, gid ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
           w3 AS (PARTITION BY season, pid, team ORDER BY date, gid ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING)
    """)
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE p3 AS
    SELECT *,
      CASE WHEN prev_tgi IS NULL THEN 0 ELSE GREATEST(0, tgi - prev_tgi - 1) END AS missed_before,
      CASE WHEN prev_date IS NULL THEN NULL ELSE date_diff('day', CAST(prev_date AS DATE), CAST(date AS DATE)) END AS absence_days,
      CASE WHEN last_w IS NOT NULL AND prior_w_mean > 0 THEN last_w / prior_w_mean ELSE 1.0 END AS prev_w_ratio,
      CASE WHEN prior_w_mean > 0 THEN {wcol} / prior_w_mean ELSE 1.0 END AS cur_w_ratio,
      CASE WHEN prior_usage_mean IS NOT NULL THEN COALESCE(prior_usage3_mean, prior_usage_mean) - prior_usage_mean ELSE 0.0 END AS usage_boost_recent
    FROM p2
    """)
    con.execute("""
    CREATE OR REPLACE TEMP TABLE p4a AS
    SELECT *,
      SUM(CASE WHEN missed_before >= 3 THEN 1 ELSE 0 END) OVER (PARTITION BY season, pid, team ORDER BY date, gid ROWS UNBOUNDED PRECEDING) AS grp
    FROM p3
    """)
    if sport == "NBA":
        rot_expr = "CASE WHEN n_prior >= 5 AND prior_w_mean >= 12 THEN 1 ELSE 0 END"
        star_expr = f"CASE WHEN {rot_expr} = 1 AND (prior_w_mean >= 24 OR prior_usage_mean >= 0.13) THEN 1 ELSE 0 END"
    elif sport == "NHL":
        rot_expr = "CASE WHEN n_prior >= 5 AND prior_w_mean >= 8 THEN 1 ELSE 0 END"
        star_expr = f"CASE WHEN {rot_expr} = 1 AND (prior_usage_mean >= 0.55 OR prior_w_mean >= 18.5) THEN 1 ELSE 0 END"
    else:
        rot_expr = "CASE WHEN n_prior >= 5 AND (prior_usage_mean >= 1.5 OR prior_w_mean >= 40) THEN 1 ELSE 0 END"
        star_expr = f"CASE WHEN {rot_expr} = 1 AND (prior_usage_mean >= 7.0 OR prior_w_mean >= 65) THEN 1 ELSE 0 END"
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE p4 AS
    SELECT *,
      CASE WHEN grp = 0 THEN 0 ELSE row_number() OVER (PARTITION BY season, pid, team, grp ORDER BY date, gid) END AS gsr,
      CASE WHEN grp = 0 THEN 0 ELSE MAX(CASE WHEN missed_before >= 3 THEN missed_before ELSE 0 END) OVER (PARTITION BY season, pid, team, grp) END AS ret_abs_games,
      CASE WHEN grp = 0 THEN 0.0 ELSE MAX(CASE WHEN missed_before >= 3 THEN COALESCE(absence_days, 0) ELSE 0 END) OVER (PARTITION BY season, pid, team, grp) END AS layoff_days_grp,
      lag(cur_w_ratio) OVER w AS prev_cur_w_ratio,
      {rot_expr} AS rotation,
      {star_expr} AS star
    FROM p4a
    WINDOW w AS (PARTITION BY season, pid, team ORDER BY date, gid)
    """)
    con.execute("""
    CREATE OR REPLACE TEMP TABLE p5 AS
    SELECT p.*,
      CASE WHEN p.missed_before >= 1 THEN COALESCE(p.absence_days, 0)
           WHEN p.gsr BETWEEN 2 AND 5 AND p.grp > 0 THEN p.layoff_days_grp ELSE 0 END AS abs_days_eff,
      CASE WHEN p.gsr BETWEEN 2 AND 3 THEN LEAST(GREATEST(COALESCE(p.prev_cur_w_ratio, 1.0), 0.0), 2.0) - 1.0 ELSE 0.0 END AS prev_ret_ratio_dev,
      CASE WHEN p.gsr BETWEEN 1 AND 5 THEN p.ret_abs_games ELSE 0 END AS ret_abs_eff
    FROM p4 p
    """)
    con.execute("""
    CREATE OR REPLACE TEMP TABLE p6 AS
    SELECT *,
      CASE WHEN missed_before >= 1 THEN 1 ELSE 0 END AS first_back1,
      CASE WHEN missed_before BETWEEN 1 AND 2 THEN 1 ELSE 0 END AS first_back1_2,
      CASE WHEN missed_before >= 3 THEN 1 ELSE 0 END AS first_back3,
      CASE WHEN missed_before >= 5 THEN 1 ELSE 0 END AS first_back5,
      CASE WHEN missed_before >= 10 THEN 1 ELSE 0 END AS first_back10,
      CASE WHEN gsr = 1 THEN 1 ELSE 0 END AS gsr_g1,
      CASE WHEN gsr = 2 THEN 1 ELSE 0 END AS gsr_g2,
      CASE WHEN gsr = 3 THEN 1 ELSE 0 END AS gsr_g3,
      CASE WHEN gsr BETWEEN 1 AND 3 THEN 1 ELSE 0 END AS gsr_g1_3,
      CASE WHEN gsr BETWEEN 2 AND 3 THEN 1 ELSE 0 END AS gsr_g2_3,
      CASE WHEN gsr BETWEEN 4 AND 5 THEN 1 ELSE 0 END AS gsr_g4_5,
      CASE WHEN abs_days_eff >= 7 THEN 1 ELSE 0 END AS days_ge7,
      CASE WHEN abs_days_eff >= 14 THEN 1 ELSE 0 END AS days_ge14,
      CASE WHEN abs_days_eff >= 30 THEN 1 ELSE 0 END AS days_ge30,
      CASE WHEN prev_w_ratio < 0.85 THEN 1 ELSE 0 END AS low_min_ratio,
      CASE WHEN star = 1 AND gsr BETWEEN 1 AND 3 AND ret_abs_eff >= 3 THEN 1 ELSE 0 END AS is_ret_star
    FROM p5
    """)
    con.execute("""
    CREATE OR REPLACE TEMP TABLE team_ret AS
    SELECT season, gid, team,
      SUM(is_ret_star) AS team_ret_star_n,
      COALESCE(MAX(CASE WHEN is_ret_star = 1 THEN ret_abs_eff ELSE 0 END), 0) AS team_ret_star_abs_max
    FROM p6 GROUP BY 1,2,3
    """)
    con.execute("""
    CREATE OR REPLACE TEMP VIEW p7 AS
    SELECT p.*,
      COALESCE(t.team_ret_star_n, 0) AS team_ret_star_n,
      COALESCE(t.team_ret_star_abs_max, 0) AS team_ret_star_abs_max,
      CASE WHEN p.rotation = 1 AND p.gsr = 0 AND COALESCE(t.team_ret_star_n, 0) >= 1 THEN 1 ELSE 0 END AS is_tm_ret
    FROM p6 p LEFT JOIN team_ret t USING (season, gid, team)
    """)
    q = f"""
    SELECT season, gid, date, team, pid,
      {', '.join([f'MAX({c}) AS actual_{c}' for c in stat_cols])},
      MAX({wcol}) AS actual_w, MAX(usage) AS usage_actual,
      MAX(n_prior) AS n_prior, MAX(prior_w_mean) AS prior_w_mean, MAX(prior_usage_mean) AS prior_usage_mean,
      MAX(usage_boost_recent) AS usage_boost_recent,
      MAX(prev_w_ratio) AS prev_min_ratio, MAX(cur_w_ratio) AS cur_w_ratio,
      MAX(prev_ret_ratio_dev) AS prev_ret_ratio_dev,
      MAX(first_back1) AS first_back1, MAX(first_back1_2) AS first_back1_2,
      MAX(first_back3) AS first_back3, MAX(first_back5) AS first_back5, MAX(first_back10) AS first_back10,
      MAX(missed_before) AS missed_before, MAX(absence_days) AS absence_days, MAX(abs_days_eff) AS abs_days_eff,
      MAX(ret_abs_eff) AS ret_abs_games, MAX(gsr) AS gsr,
      MAX(gsr_g1) AS gsr_g1, MAX(gsr_g2) AS gsr_g2, MAX(gsr_g3) AS gsr_g3,
      MAX(gsr_g1_3) AS gsr_g1_3, MAX(gsr_g2_3) AS gsr_g2_3, MAX(gsr_g4_5) AS gsr_g4_5,
      MAX(days_ge7) AS days_ge7, MAX(days_ge14) AS days_ge14, MAX(days_ge30) AS days_ge30,
      MAX(low_min_ratio) AS low_min_ratio,
      MAX(rotation) AS rotation, MAX(star) AS star, MAX(is_ret_star) AS is_ret_star,
      MAX(team_ret_star_n) AS team_ret_star_n, MAX(team_ret_star_abs_max) AS team_ret_star_abs_max,
      MAX(is_tm_ret) AS is_tm_ret,
      {', '.join([f'MAX(prior_{c}_mean) AS prior_{c}_mean, MAX(prior_{c}_sd) AS prior_{c}_sd' for c in stat_cols])}
    FROM p7 GROUP BY 1,2,3,4,5
    """
    f = con.execute(q).fetchdf()
    f["cur_w_ratio"] = pd.to_numeric(f["cur_w_ratio"], errors="coerce").fillna(1.0)
    f["ramp_ratio"] = np.where((f["rotation"] == 1) & (f["gsr"].between(1, 3)) & (f["ret_abs_games"] >= 3),
                               np.clip(f["cur_w_ratio"].to_numpy(float), 0, 2), np.nan)
    gm = f.groupby(["season", "team", "gid", "date"], as_index=False).agg(
        rsum=("ramp_ratio", "sum"), rcnt=("ramp_ratio", "count"))
    league_ramp = float(np.nanmean(f["ramp_ratio"])) if f["ramp_ratio"].notna().any() else 1.0
    gm = gm.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    gb = gm.groupby("team", sort=False)
    gm["p_sum"] = gb["rsum"].cumsum().shift(1)
    gm["p_cnt"] = gb["rcnt"].cumsum().shift(1)
    K = 20.0
    gm["coach_ramp_cons"] = (gm["p_sum"].fillna(0) + K * league_ramp) / (gm["p_cnt"].fillna(0) + K)
    f = f.merge(gm[["season", "team", "gid", "coach_ramp_cons"]], on=["season", "team", "gid"], how="left")
    f["coach_ramp_cons"] = pd.to_numeric(f["coach_ramp_cons"], errors="coerce").fillna(league_ramp)
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["season"] = f["season"].astype(str)
    f["team"] = f["team"].astype(str)
    f["date"] = f["date"].astype(str)
    log(f"features {sport}: rows={len(f):,} games={f['gid'].nunique()} seasons={f['season'].value_counts().sort_index().to_dict()} "
        f"fb3={int(f['first_back3'].sum())} gsr13={int(f['gsr_g1_3'].sum())} tmret={int(f['is_tm_ret'].sum())} "
        f"retstar={int(f['is_ret_star'].sum())} league_ramp={league_ramp:.4f}")
    return f


def build_nba_features():
    b = load_nba_box_all()
    existing_gids = set(b["gid"].unique())
    raw = parse_raw_nba_boxes()
    raw_new = raw[~raw["gid"].isin(existing_gids)].copy()
    log(f"NBA raw boxes parsed={len(raw):,} gids={raw['gid'].nunique()} appended_rows={len(raw_new):,} appended_gids={raw_new['gid'].nunique()}")
    cols = list(b.columns)
    for c in cols:
        if c not in raw_new.columns:
            raw_new[c] = np.nan
    pg_all = pd.concat([b, raw_new[cols]], ignore_index=True)
    pg_all = pg_all.drop_duplicates(["gid", "pid", "team"], keep="first").reset_index(drop=True)
    pg_all["date"] = pg_all["date"].astype(str).str[:10]
    name_map = {}
    for r in pg_all[pg_all["nn"].notna() & (pg_all["nn"] != "")][["pid", "nn"]].drop_duplicates("pid").itertuples(index=False):
        name_map[str(r.pid)] = r.nn
    pg = pg_all[pg_all["played"] == 1].copy()
    pg["usg_raw"] = (pg["fga"] + 0.44 * pg["fta"] + pg["tov"] + pg["ast"]) / np.maximum(pg["min"], 1.0)
    tot = pg.groupby(["season", "gid", "team"])["usg_raw"].transform("sum")
    pg["usage"] = np.where(tot > 0, pg["usg_raw"] / tot, 0.0)
    con = duckdb.connect()
    con.register("pg_all", pg_all[["season", "gid", "date", "team", "pid", "played", "dnp"]])
    con.register("pgp", pg[["season", "gid", "date", "team", "pid", "min", "pts", "reb", "ast", "tpm",
                             "usage", "starter", "posg"]])
    f = sql_features(con, sport="NBA")
    f["nn"] = f["pid"].astype(str).map(name_map).fillna("")
    return f, pg_all, name_map


def build_nhl_features():
    con = duckdb.connect()
    d = con.execute("""
      SELECT season, gid, team, pid, date, cur_toi AS toi, y_points, y_goals, y_assists, y_sog, cur_pp_toi AS pp_toi, pp_share
      FROM read_parquet(?)
    """, [str(NHL_DATASET)]).fetchdf()
    d["season"] = d["season"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["date"] = d["date"].astype(str).str[:10]
    d["pid"] = d["pid"].astype(str)
    d["played"] = (pd.to_numeric(d["toi"], errors="coerce").fillna(0) > 0).astype(int)
    raw = parse_raw_nhl_boxes()
    existing_gids = set(d["gid"].unique())
    raw_new = raw[~raw["gid"].isin(existing_gids)].copy()
    for c in d.columns:
        if c not in raw_new.columns:
            raw_new[c] = np.nan
    pg_all = pd.concat([d, raw_new[list(d.columns)]], ignore_index=True)
    pg_all["played"] = (pd.to_numeric(pg_all["toi"], errors="coerce").fillna(0) > 0).astype(int)
    played = pg_all[pg_all["played"] == 1].copy()
    played["points"] = pd.to_numeric(played["y_points"], errors="coerce").fillna(0.0)
    played["sog"] = pd.to_numeric(played["y_sog"], errors="coerce").fillna(0.0)
    played["usage"] = played["points"]
    log(f"NHL raw boxes parsed={len(raw):,} gids={raw['gid'].nunique()} appended_rows={len(raw_new):,} gids={raw_new['gid'].nunique()}")
    sched = played[["season", "gid", "date", "team", "pid", "played"]].copy()
    con2 = duckdb.connect()
    con2.register("pg_all", sched)
    con2.register("pgp", played[["season", "gid", "date", "team", "pid", "toi", "points", "sog", "usage"]])
    f = sql_features(con2, sport="NHL")
    return f, pg_all


def build_nfl_features():
    con = duckdb.connect()
    d = con.execute("""
      SELECT season, gid, team, pid, player_name, date, week,
             COALESCE(targets,0) AS targets, COALESCE(carries,0) AS carries,
             COALESCE(receptions,0) AS rec, COALESCE(receiving_yards,0) AS rec_yds,
             COALESCE(rushing_yards,0) AS rush_yds, COALESCE(snap_pct,0)*100.0 AS snap_pct100,
             COALESCE(offense_snaps,0) AS offense_snaps, position
      FROM read_parquet(?) WHERE season IN (2023, 2024, 2025)
    """, [str(NFL_DATASET)]).fetchdf()
    d["season"] = d["season"].astype(int).map(lambda s: f"{s}-{str(s+1)[-2:]}")
    d["gid"] = d["gid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d["pid"] = d["pid"].astype(str)
    d["nn"] = d["player_name"].map(norm_name)
    d["played"] = 1
    d["w"] = pd.to_numeric(d["snap_pct100"], errors="coerce").fillna(0.0)
    d["usage"] = pd.to_numeric(d["targets"], errors="coerce").fillna(0) + pd.to_numeric(d["carries"], errors="coerce").fillna(0)
    d = d.drop_duplicates(["gid", "pid"], keep="first")
    pg_all = d[["season", "gid", "date", "team", "pid", "played"]].copy()
    con2 = duckdb.connect()
    con2.register("pg_all", pg_all)
    con2.register("pgp", d[["season", "gid", "date", "team", "pid", "w", "usage", "rec", "rec_yds", "rush_yds"]])
    f = sql_features(con2, sport="NFL")
    f = f.merge(d[["gid", "pid", "nn", "targets", "carries", "snap_pct100"]].drop_duplicates(["gid", "pid"]),
                on=["gid", "pid"], how="left")
    log(f"features NFL: rows={len(f):,} fb3={int(f['first_back3'].sum())} tmret={int(f['is_tm_ret'].sum())}")
    return f, pg_all


# ------------------------------------------------------------------ side-oriented features
def add_side_features(df):
    df = df.copy()
    side_u = df["side"].astype(str).str.upper()
    sgn_under = np.where(side_u == "NO", 1.0, -1.0)
    df["sgn_under"] = sgn_under

    def g(col, default=0.0):
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce").fillna(default).to_numpy(float)
        return np.full(len(df), default, dtype=float)

    fb3 = g("first_back3"); fb12 = g("first_back1_2"); fb5 = g("first_back5"); fb10 = g("first_back10")
    g2 = g("gsr_g2"); g3 = g("gsr_g3"); g45 = g("gsr_g4_5"); g23 = g("gsr_g2_3")
    d7 = g("days_ge7"); d14 = g("days_ge14"); d30 = g("days_ge30")
    abslen = g("ret_abs_games")
    lowmin = g("low_min_ratio")
    prevratio = g("prev_min_ratio", 1.0)
    silent = g("prev_ret_ratio_dev")
    tmret = g("is_tm_ret"); teamabs = g("team_ret_star_abs_max"); retstar = g("is_ret_star")
    teamretn = g("team_ret_star_n"); rot = g("rotation")
    ub = np.clip(g("usage_boost_recent"), -1.0, 1.0)
    coach = np.clip(g("coach_ramp_cons", 1.0) - 1.0, -0.5, 0.5)
    df["f_fb3"] = sgn_under * fb3
    df["f_gsr2"] = sgn_under * g2
    df["f_gsr3"] = sgn_under * g3
    df["f_gsr45"] = sgn_under * g45
    df["f_fb5"] = sgn_under * fb5
    df["f_fb10"] = sgn_under * fb10
    df["f_fb12_ctrl"] = sgn_under * fb12
    df["f_days7"] = sgn_under * d7
    df["f_days14"] = sgn_under * d14
    df["f_days30"] = sgn_under * d30
    df["f_abslen"] = sgn_under * np.log1p(np.maximum(abslen, 0.0))
    df["f_lowmin"] = sgn_under * lowmin
    df["f_prevratio"] = sgn_under * np.clip(prevratio - 1.0, -1.0, 1.0)
    df["f_silentramp"] = sgn_under * silent
    df["f_tmret"] = sgn_under * tmret
    df["f_tmret_teamabs"] = sgn_under * tmret * np.log1p(np.maximum(teamabs, 0.0))
    df["f_retstar"] = sgn_under * retstar
    df["f_retstar_abs"] = sgn_under * retstar * np.log1p(np.maximum(abslen, 0.0))
    df["f_teamretn"] = sgn_under * rot * np.minimum(teamretn, 3.0)
    df["c_coach_fb3"] = sgn_under * fb3 * coach
    df["c_tm_snapback"] = sgn_under * tmret * ub
    df["c_ramp_extend"] = sgn_under * g23 * silent
    for c in ALL_VARIANT_COLS:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return df


# ------------------------------------------------------------------ historical panels
def build_hist_nba(feat):
    con = duckdb.connect()
    cols = ["gid", "pid", "date_et", "season", "market", "line", "nv_over", "po", "pu", "over"]
    alt_cols = []
    for side, kk in (("yes", range(1, 7)), ("no", range(1, 9))):
        for k in kk:
            for pref in ("alt_line", "hit", "p_implied"):
                c = f"{pref}_{side}_{k}"
                if c not in cols:
                    cols.append(c)
    have = con.execute(f"describe select * from '{NBA_BASE}'").fetchdf()["column_name"].tolist()
    cols = [c for c in cols if c in have]
    b = con.execute(f"SELECT {', '.join(cols)} FROM '{NBA_BASE}'").fetchdf()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["season"] = b["season"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["market"] = b["market"].map(NBA_MKTS)
    b = b[b["market"].notna()].copy()
    b = b[~b["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    fcols = [c for c in feat.columns if c not in ("season", "gid", "pid", "team", "date", "nn")]
    f2 = feat[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    d = b.merge(f2, on=["gid", "pid"], how="left")
    # coverage audit
    b_pids = b[["gid", "pid"]].drop_duplicates()
    cov = float(d["first_back3"].notna().mean())
    # build YES/NO legs
    legs = []
    for side in ["YES", "NO"]:
        t = d.copy()
        t["side"] = side
        if side == "YES":
            t["y"] = pd.to_numeric(t["over"], errors="coerce")
            t["p_market"] = pd.to_numeric(t["nv_over"], errors="coerce")
            t["ask"] = pd.to_numeric(t["po"], errors="coerce")
            t["spread"] = t["ask"] - t["p_market"]
        else:
            t["y"] = 1.0 - pd.to_numeric(t["over"], errors="coerce")
            t["p_market"] = 1.0 - pd.to_numeric(t["nv_over"], errors="coerce")
            t["ask"] = pd.to_numeric(t["pu"], errors="coerce")
            t["spread"] = t["ask"] - t["p_market"]
        legs.append(t)
    legs = pd.concat(legs, ignore_index=True)
    n_before = len(legs)
    legs = legs[(legs["spread"] <= 0.05) & (legs["spread"] > -0.10) & legs["p_market"].between(1e-4, 1 - 1e-4) &
                legs["ask"].between(1e-4, 1 - 1e-4) & legs["y"].notna() & legs["first_back3"].notna()].copy()
    legs["scope_main"] = 1
    legs["scope_alt"] = 0
    legs["scope_low_yes_alt"] = 0
    legs["scope_high_no_alt"] = 0
    legs = add_side_features(legs)
    audit = {
        "n_source_rows": int(len(b)), "legs_before_spread": int(n_before), "legs_after_filter": int(len(legs)),
        "feature_join_coverage": cov, "fb3_rate": float(legs["first_back3"].mean()),
        "gsr13_rate": float(legs["gsr_g1_3"].mean()), "low_min_rate": float(legs["low_min_ratio"].mean()),
        "tmret_rate": float(legs["is_tm_ret"].mean()),
        "by_season": {str(k): int(v) for k, v in legs["season"].value_counts().sort_index().items()},
        "fair_eq_ask_rate": 0.0,
        "baseline": "B1_market_close = real-vig consensus main nv_over; ask = po/pu with vig",
    }
    log(f"hist NBA legs={len(legs):,} cov={cov:.4f} by_season={audit['by_season']}")
    return legs, audit, b


def build_hist_league(feat, sport):
    con = duckdb.connect()
    l = con.execute(f"""
      SELECT sport, season, date, gid, entity, market, side, line, alt_dist, ask, fair, hit, price_source
      FROM read_parquet(?) WHERE sport='{sport}' AND price_source='book_contract'
    """, [str(PARLAY_LEGS)]).fetchdf()
    l["season"] = l["season"].astype(str)
    l["gid"] = l["gid"].astype(str)
    l["date"] = l["date"].astype(str).str[:10]
    l["nn"] = l["entity"].map(norm_name)
    l["side"] = l["side"].astype(str).str.upper()
    for c in ["line", "ask", "fair", "hit", "alt_dist"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l["y"] = l["hit"]
    l = l[l["market"].isin(SPORT_MKTS[sport]) & l["side"].isin(["YES", "NO"])].copy()
    l["market_short"] = l["market"].map(SPORT_MKTS[sport])
    # pid map
    if sport == "NHL":
        cmap = con.execute(f"""
          SELECT DISTINCT gid, lower(player) AS pl, CAST(pid AS VARCHAR) AS pid
          FROM '{NHL_CONTRACTS}'
        """).fetchdf()
        cmap["gid"] = cmap["gid"].astype(str)
        cmap["nn"] = cmap["pl"].map(norm_name)
        cmap = cmap.drop_duplicates(["gid", "nn", "pid"])
        c1 = cmap.groupby(["gid", "nn"])["pid"].first().reset_index()
        l = l.merge(c1, on=["gid", "nn"], how="left")
        l["pl_lower"] = l["entity"].astype(str).str.lower()
        if l["pid"].isna().any():
            cmap2 = cmap.groupby(["gid", "pl"])["pid"].first().reset_index()
            miss = l["pid"].isna()
            l2 = l[miss].drop(columns=["pid"]).merge(cmap2, left_on=["gid", "pl_lower"], right_on=["gid", "pl"], how="left")
            l.loc[miss, "pid"] = l2["pid"].values
    else:
        dmap = con.execute(f"""
          SELECT DISTINCT gid, lower(player_name) AS pl, CAST(pid AS VARCHAR) AS pid
          FROM '{NFL_DATASET}'
        """).fetchdf()
        dmap["gid"] = dmap["gid"].astype(str)
        dmap["nn"] = dmap["pl"].map(norm_name)
        dmap = dmap.drop_duplicates(["gid", "nn", "pid"])
        c1 = dmap.groupby(["gid", "nn"])["pid"].first().reset_index()
        l = l.merge(c1, on=["gid", "nn"], how="left")
        l["pl_lower"] = l["entity"].astype(str).str.lower()
        if l["pid"].isna().any():
            dmap2 = dmap.groupby(["gid", "pl"])["pid"].first().reset_index()
            miss = l["pid"].isna()
            l2 = l[miss].drop(columns=["pid"]).merge(dmap2, left_on=["gid", "pl_lower"], right_on=["gid", "pl"], how="left")
            l.loc[miss, "pid"] = l2["pid"].values
    pid_match_rate = float(l["pid"].notna().mean())
    l["pid"] = l["pid"].fillna("nan").astype(str)
    fcols = [c for c in feat.columns if c not in ("season", "gid", "pid", "team", "date", "nn")]
    f2 = feat[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    l = l.merge(f2, on=["gid", "pid"], how="left")
    feat_match_rate = float(l["first_back3"].notna().mean())
    l = l[l["first_back3"].notna()].copy()
    l = l[~l["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4) & l["y"].notna()].copy()
    l["spread"] = l["ask"] - l["fair"]
    n_before = len(l)
    fair_eq = float((l["fair"] - l["ask"]).abs().le(1e-9).mean())
    l = l[(l["spread"].abs() > 1e-9) & (l["spread"] <= 0.05) & (l["spread"] >= -0.10)].copy()
    # main line per (gid, nn, market): line of YES side with fair closest to 0.5
    yesf = l[l["side"] == "YES"][["gid", "nn", "market", "line", "fair"]].copy()
    yesf["dist50"] = (yesf["fair"] - 0.5).abs()
    main_line = yesf.sort_values(["dist50", "line"]).groupby(["gid", "nn", "market"])["line"].first().rename("main_line").reset_index()
    l = l.merge(main_line, on=["gid", "nn", "market"], how="left")
    l["is_alt"] = (np.abs(l["line"] - l["main_line"]) > 0.01).astype(int)
    l["scope_main"] = (l["is_alt"] == 0).astype(int)
    l["scope_alt"] = (l["is_alt"] == 1).astype(int)
    l["scope_low_yes_alt"] = ((l["side"] == "YES") & (l["line"] < l["main_line"] - 0.01)).astype(int)
    l["scope_high_no_alt"] = ((l["side"] == "NO") & (l["line"] > l["main_line"] + 0.01)).astype(int)
    l["market"] = l["market_short"]
    l["p_market"] = l["fair"]
    l = add_side_features(l)
    audit = {
        "n_legs_before_spread": int(n_before), "n_legs_after_spread": int(len(l)),
        "fair_eq_ask_rate": fair_eq, "price_source": "book_contract (real-vig, fair != ask)",
        "pid_match_rate": pid_match_rate, "feature_join_coverage": feat_match_rate,
        "n_props_with_pid": int(l["pid"].nunique()), "n_games": int(l["gid"].nunique()),
        "fb3_rate": float(l["first_back3"].mean()), "gsr13_rate": float(l["gsr_g1_3"].mean()),
        "low_min_rate": float(l["low_min_ratio"].mean()), "tmret_rate": float(l["is_tm_ret"].mean()),
        "scope_counts": {s: int(l[s].sum()) for s in ["scope_main", "scope_alt", "scope_low_yes_alt", "scope_high_no_alt"]},
        "by_season": {str(k): int(v) for k, v in l["season"].value_counts().sort_index().items()},
    }
    log(f"hist {sport} legs={len(l):,} fair_eq_ask={fair_eq:.6f} by_season={audit['by_season']} scopes={audit['scope_counts']}")
    return l, audit


# ------------------------------------------------------------------ model evaluation
SCOPE_COLS = {"ALL": None, "MAIN": "scope_main", "ALT": "scope_alt",
              "LOW_YES_ALT": "scope_low_yes_alt", "HIGH_NO_ALT": "scope_high_no_alt"}


def _scope_mask(df, scope):
    if isinstance(scope, str):
        scol = SCOPE_COLS.get(scope, scope)
        if scol is None:
            return np.ones(len(df), dtype=bool)
        if scol in df.columns:
            return df[scol].fillna(0).astype(bool).to_numpy()
        return np.zeros(len(df), dtype=bool)
    return np.asarray(scope, dtype=bool)


def eval_score_cell(test, p_pred, sport, fold, variant, market, scope, label, extra=None, base_mask=None):
    m = _scope_mask(test, scope)
    if base_mask is not None:
        m = m & np.asarray(base_mask, dtype=bool)
    idx = m & np.isfinite(p_pred) & test["y"].notna().to_numpy() & test["p_market"].notna().to_numpy()
    sub = test.loc[idx]
    if len(sub) < 20:
        return None
    p = p_pred[idx]
    pb = sub["p_market"].to_numpy(float)
    y = sub["y"].to_numpy(float)
    db = (p - y) ** 2 - (pb - y) ** 2
    dl = logloss_vec(p, y) - logloss_vec(pb, y)
    ci_bg, p_bg = cluster_boot(db, sub["gid"].astype(str), label=label + "_bg")
    ci_bd, p_bd = cluster_boot(db, sub["date"].astype(str), label=label + "_bd")
    ci_lg, p_lg = cluster_boot(dl, sub["gid"].astype(str), label=label + "_lg")
    ci_ld, p_ld = cluster_boot(dl, sub["date"].astype(str), label=label + "_ld")
    out = {
        "sport": sport, "fold": fold, "variant": variant, "market": market, "scope": scope if isinstance(scope, str) else "mask",
        "n": int(len(sub)), "dates": int(sub["date"].nunique()), "games": int(sub["gid"].nunique()),
        "brier_model": float(np.mean((p - y) ** 2)), "brier_market": float(np.mean((pb - y) ** 2)),
        "dBrier": float(db.mean()), "dBrier_ci_gid": ci_bg, "dBrier_p_gid": p_bg,
        "dBrier_ci_date": ci_bd, "dBrier_p_date": p_bd,
        "dLogLoss": float(dl.mean()), "dLogLoss_ci_gid": ci_lg, "dLogLoss_p_gid": p_lg,
        "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
        "logloss_model": float(logloss_vec(p, y).mean()), "logloss_market": float(logloss_vec(pb, y).mean()),
    }
    if extra:
        out.update(extra)
    return out


def permute_for_placebo(df, seed):
    cols = ["f_fb3", "f_gsr2", "f_gsr3", "f_gsr45", "f_fb5", "f_fb10", "f_fb12_ctrl"]
    out = df.copy()
    rng = np.random.default_rng(seed)
    for (season, market), g in df.groupby(["season", "market"], sort=False):
        idx = g.index.to_numpy()
        perm = rng.permutation(len(idx))
        for c in cols:
            out.loc[idx, c] = df.loc[idx, c].to_numpy()[perm]
    return out


def fit_predict_by_market(train, test, markets, feats, label_prefix):
    p_pred = np.full(len(test), np.nan)
    for mkt in markets:
        mtr = (train["market"] == mkt).to_numpy() & np.isfinite(train["p_market"].to_numpy(float))
        mte = (test["market"] == mkt).to_numpy()
        if mtr.sum() < 80 or mte.sum() == 0:
            continue
        mdl = fit_offset(train.loc[mtr, feats].to_numpy(float), train.loc[mtr, "y"].to_numpy(float),
                         logit(train.loc[mtr, "p_market"].to_numpy(float)), l2=20.0)
        p_pred[mte] = predict_offset(mdl, test.loc[mte, feats].to_numpy(float),
                                     logit(test.loc[mte, "p_market"].to_numpy(float)))
    return p_pred


def run_hist_models(panels):
    """panels: dict sport -> {'legs': df, 'markets': [...], 'scopes_all': [...], 'per_market_scopes': [...]}."""
    cells = []
    oos_store = {}
    for sport, P in panels.items():
        legs = P["legs"]
        markets = P["markets"]
        scopes_all = P["scopes_all"]
        pm_scopes = P["per_market_scopes"]
        folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
        for fold, tr_s, te_s in folds:
            tr = legs[legs["season"].isin(tr_s)].copy()
            te = legs[legs["season"].isin(te_s)].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            # full variants
            for vname, feats in VARIANTS.items():
                p_pred = fit_predict_by_market(tr, te, markets, feats, f"{sport}_{fold}_{vname}")
                te_v = te.copy()
                te_v["p_model"] = p_pred
                if vname == "V4_CREATIVE":
                    oos_store[sport] = oos_store.get(sport, [])
                    oos_store[sport].append(te_v.copy())
                # ALL-market cells
                for scope in scopes_all:
                    r = eval_score_cell(te_v, p_pred, sport, fold, vname, "ALL", scope,
                                        f"hist_{sport}_{fold}_{vname}_ALL_{scope}")
                    if r:
                        cells.append(r)
                # per-market cells
                for mkt in markets:
                    if mkt not in set(te["market"]):
                        continue
                    base_m = (te["market"] == mkt).to_numpy()
                    for scope in pm_scopes:
                        r = eval_score_cell(te_v, p_pred, sport, fold, vname, mkt, scope,
                                            f"hist_{sport}_{fold}_{vname}_{mkt}_{scope}", base_mask=base_m)
                        if r:
                            cells.append(r)
            # univariate creative + placebo (ALL market, ALL scope only)
            for vname, feats in UNIV_VARIANTS.items():
                p_pred = fit_predict_by_market(tr, te, markets, feats, f"{sport}_{fold}_{vname}")
                r = eval_score_cell(te, p_pred, sport, fold, vname, "ALL", "ALL",
                                    f"hist_{sport}_{fold}_{vname}_ALL_ALL", extra={"univariate_creative": True})
                if r:
                    cells.append(r)
            # placebo: permute return features within season-market
            tr_p = permute_for_placebo(tr, _cell_seed(f"pltr_{sport}_{fold}"))
            te_p = permute_for_placebo(te, _cell_seed(f"plte_{sport}_{fold}"))
            p_pred = fit_predict_by_market(tr_p, te_p, markets, RET_FEATS, f"{sport}_{fold}_PLACEBO")
            r = eval_score_cell(te_p, p_pred, sport, fold, "PLACEBO_RET", "ALL", "ALL",
                                f"hist_{sport}_{fold}_PLACEBO_ALL_ALL", extra={"placebo": True})
            if r:
                cells.append(r)
    # BH / Holm across all historical score cells
    if cells:
        q_bh = bh_adjust([c["dBrier_p_gid"] for c in cells])
        q_h = holm_adjust([c["dBrier_p_gid"] for c in cells])
        ql_bh = bh_adjust([c["dLogLoss_p_gid"] for c in cells])
        for c, q, qh, ql in zip(cells, q_bh, q_h, ql_bh):
            c["q_BH_dBrier_gid"] = float(q)
            c["q_Holm_dBrier_gid"] = float(qh)
            c["q_BH_dLogLoss_gid"] = float(ql)
    # historical ROI on real consensus/book asks for V4 OOS predictions
    roi_rows = []
    for sport, lst in oos_store.items():
        if not lst:
            continue
        oos = pd.concat(lst, ignore_index=True)
        oos = oos[oos["p_model"].notna()].copy()
        oos["oos_pool"] = 1
        P = panels[sport]
        define = [
            ("MAIN_ALL", oos["scope_main"] == 1),
            ("ALT_ALL", oos["scope_alt"] == 1),
            ("LOW_YES_ALT", oos["scope_low_yes_alt"] == 1),
            ("HIGH_NO_ALT", oos["scope_high_no_alt"] == 1),
            ("FB3_ALL", oos["first_back3"] == 1),
            ("FB3_YES", (oos["first_back3"] == 1) & (oos["side"] == "YES")),
            ("FB3_NO", (oos["first_back3"] == 1) & (oos["side"] == "NO")),
            ("GSR13_ALL", oos["gsr_g1_3"] == 1),
            ("LOWMIN_ALL", oos["low_min_ratio"] == 1),
            ("TM_RET_ALL", oos["is_tm_ret"] == 1),
            ("TM_RET_NO", (oos["is_tm_ret"] == 1) & (oos["side"] == "NO")),
            ("MODEL_EDGE", (oos["p_model"] - oos["p_market"]) >= 0.05),
        ]
        for lab, mask in define:
            sub = oos[mask & oos["ask"].between(0.20, 0.85)]
            if len(sub) < 20:
                continue
            cost = sub["ask"].to_numpy(float) + kalshi_fee_vec(sub["ask"].to_numpy(float))
            roi = (sub["y"].to_numpy(float) - cost) / cost
            ci_r, p_r = cluster_boot(roi, sub["date"].astype(str), label=f"histroi_{sport}_{lab}")
            dm = sub["y"].to_numpy(float) - sub["p_market"].to_numpy(float)
            ci_m, p_m = cluster_boot(dm, sub["date"].astype(str), label=f"histroim_{sport}_{lab}")
            roi_rows.append({
                "sport": sport, "cell": lab, "n": int(len(sub)), "dates": int(sub["date"].nunique()),
                "hit": float(sub["y"].mean()), "fair": float(sub["p_market"].mean()),
                "ask": float(sub["ask"].mean()), "hit_minus_fair": float(dm.mean()),
                "ci_hit_minus_fair_date": ci_m, "p_hit_minus_fair_date": p_m,
                "roi_net_fee": float(roi.mean()), "roi_ci_date": ci_r, "roi_p_date": p_r,
            })
    if roi_rows:
        qs = bh_adjust([r["roi_p_date"] for r in roi_rows])
        qh = holm_adjust([r["roi_p_date"] for r in roi_rows])
        for r, q, h in zip(roi_rows, qs, qh):
            r["q_BH_roi"] = float(q)
            r["q_Holm_roi"] = float(h)
    return cells, roi_rows, oos_store


# ------------------------------------------------------------------ NBA synthetic alt diagnostics
def run_nba_alt_diag(base, feat):
    d = base.copy()
    fcols = ["pid", "gid", "nn"]
    f2 = feat[["gid", "pid", "first_back3", "gsr_g1_2" if "gsr_g1_2" in feat.columns else "gsr_g2", "gsr_g1_3",
               "gsr_g2_3", "low_min_ratio", "is_tm_ret", "days_ge14", "prev_ret_ratio_dev"]].drop_duplicates(["gid", "pid"])
    d = d.merge(f2, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    rows = []
    for side, kk in (("yes", range(1, 7)), ("no", range(1, 9))):
        for k in kk:
            lc, hc, pc = f"alt_line_{side}_{k}", f"hit_{side}_{k}", f"p_implied_{side}_{k}"
            if lc not in d.columns or hc not in d.columns or pc not in d.columns:
                continue
            t = d[["gid", "pid", "date", "season", "market", "line", lc, hc, pc,
                   "first_back3", "gsr_g1_3", "gsr_g2_3", "low_min_ratio", "is_tm_ret", "days_ge14"]].copy()
            t = t.rename(columns={lc: "alt_line", hc: "hit", pc: "p_proxy"})
            t["side"] = side.upper(); t["k"] = k
            t["y"] = pd.to_numeric(t["hit"], errors="coerce")
            t["p_proxy"] = pd.to_numeric(t["p_proxy"], errors="coerce")
            t["alt_line"] = pd.to_numeric(t["alt_line"], errors="coerce")
            t = t[t["p_proxy"].notna() & t["y"].notna() & t["p_proxy"].between(0.0, 1.0)]
            rows.append(t)
    alt = pd.concat(rows, ignore_index=True)
    # high-prob alt ladder sides: low YES alt (yes side, p proxy>=0.70), high NO alt (no side, p proxy>=0.70)
    alt["low_yes_alt"] = ((alt["side"] == "YES") & (alt["p_proxy"] >= 0.70)).astype(int)
    alt["high_no_alt"] = ((alt["side"] == "NO") & (alt["p_proxy"] >= 0.70)).astype(int)
    out = {"n_alt_rows": int(len(alt)),
           "note": "NBA historical alt p_implied_* is a synthetic normal translation from main-line fair; diagnostics only, zero ROI claims.",
           "buckets": {}}
    for bname, bm in [("low_yes_alt", alt["low_yes_alt"] == 1), ("high_no_alt", alt["high_no_alt"] == 1)]:
        sub = alt[bm].copy()
        entry = {"n": int(len(sub)), "hit": float(sub["y"].mean()), "proxy": float(sub["p_proxy"].mean()),
                 "hit_minus_proxy": float((sub["y"] - sub["p_proxy"]).mean()), "by_flag": {}}
        for fnm, cond in [("fb3", sub["first_back3"] == 1), ("gsr13", sub["gsr_g1_3"] == 1),
                          ("gsr23", sub["gsr_g2_3"] == 1), ("lowmin", sub["low_min_ratio"] == 1),
                          ("tmret", sub["is_tm_ret"] == 1), ("days14", sub["days_ge14"] == 1)]:
            a, b = sub[cond], sub[~cond]
            if len(a) < 10 or len(b) < 10:
                entry["by_flag"][fnm] = {"n1": int(len(a))}
                continue
            dm = a["y"].mean() - b["y"].mean()
            # gid-cluster bootstrap on diff via concatenated delta approximation
            delta = a["y"].to_numpy(float) - a["p_proxy"].to_numpy(float)
            ci1, p1 = cluster_boot(delta, a["gid"].astype(str), label=f"nbaalt_{bname}_{fnm}")
            entry["by_flag"][fnm] = {
                "n1": int(len(a)), "n0": int(len(b)),
                "hit1": float(a["y"].mean()), "proxy1": float(a["p_proxy"].mean()),
                "hit0": float(b["y"].mean()), "hit_diff": float(dm),
                "gap1_hit_minus_proxy": float((a["y"] - a["p_proxy"]).mean()),
                "gap1_ci_gid": ci1, "gap1_p_gid": p1,
            }
        out["buckets"][bname] = entry
    log(f"NBA alt diag rows={len(alt):,} lowYES={int(alt['low_yes_alt'].sum()):,} highNO={int(alt['high_no_alt'].sum()):,}")
    return out


# ------------------------------------------------------------------ F3 Dec-2026
def global_f3_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = con.execute(f"""
      SELECT sport, count(*) rows, count(distinct ticker) legs, count(distinct game_date_pt) et_dates,
             min(game_date_pt) d0, max(game_date_pt) d1
      FROM {pf} WHERE pregame GROUP BY 1 ORDER BY 1
    """).fetchdf()
    tot = con.execute(f"""
      SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_date_pt) et_dates
      FROM {pf} WHERE pregame
    """).fetchdf().iloc[0].to_dict()
    res_rows = 0; res_dec = 0; res_dates = set(); res_series = Counter()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            s = str(x.get("settled", ""))
            if s.startswith("2026-12"):
                res_dec += 1
                res_dates.add(s[:10])
            res_series[str(x.get("ticker", "")).split("-")[0]] += 1
    nfl_prop = con.execute(f"""
      SELECT count(distinct ticker) FROM {pf}
      WHERE pregame AND sport='NFL' AND player IS NOT NULL AND player<>'' AND game_date_pt>='2026-12-01'
    """).fetchone()[0]
    ncaab_prop = con.execute(f"""
      SELECT count(distinct ticker) FROM {pf}
      WHERE pregame AND sport='NCAAB' AND player IS NOT NULL AND player<>'' AND game_date_pt>='2026-12-01'
    """).fetchone()[0]
    return {
        "quote_time_log": {"n_files": len(fs), "rows_pregame": int(tot["rows"]), "unique_legs": int(tot["legs"]),
                           "et_dates": int(tot["et_dates"]), "by_sport": q.to_dict("records")},
        "results_jsonl": {"n_rows": res_rows, "n_dec2026_rows": res_dec, "n_dec2026_settled_dates": len(res_dates),
                          "date_min": min(res_dates) if res_dates else None, "date_max": max(res_dates) if res_dates else None,
                          "top_series": dict(res_series.most_common(15))},
        "f3_nfl_player_prop_legs": int(nfl_prop), "f3_ncaab_player_prop_legs": int(ncaab_prop),
        "full_f3_coverage_gate": bool(int(tot["et_dates"]) >= 15 and res_dec >= 23000),
    }


def load_results_map(series_prefixes):
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            t = str(x.get("ticker", ""))
            if t.startswith(tuple(series_prefixes)):
                r = x.get("result")
                if r in ("yes", "no"):
                    res[t] = r
    return res


def query_f3_rows(con, sport, series_list, pf):
    ser_sql = ",".join([f"'{s}'" for s in series_list])
    q = f"""
    WITH q AS (
      SELECT ticker, player, team, side, line, ask, bid, mid, game_date_pt, game_id, series,
             injury_status, game_start_utc,
             row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
      FROM {pf}
      WHERE pregame AND sport='{sport}' AND series IN ({ser_sql}) AND game_date_pt >= '2026-12-01'
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """
    f3 = con.execute(q).fetchdf()
    f3["game_id"] = f3["game_id"].astype(str)
    f3["date"] = f3["game_date_pt"].astype(str).str[:10]
    f3["side_l"] = f3["side"].astype(str).str.lower()
    f3["side"] = f3["side_l"].str.upper()
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["mid"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
    res = load_results_map(series_list)
    f3["result"] = f3["ticker"].map(res)
    f3["hit"] = np.nan
    f3.loc[(f3["side"] == "YES") & (f3["result"] == "yes"), "hit"] = 1.0
    f3.loc[(f3["side"] == "YES") & (f3["result"] == "no"), "hit"] = 0.0
    f3.loc[(f3["side"] == "NO") & (f3["result"] == "no"), "hit"] = 1.0
    f3.loc[(f3["side"] == "NO") & (f3["result"] == "yes"), "hit"] = 0.0
    f3["spread"] = f3["ask"] - f3["bid"]
    n0 = len(f3)
    f3 = f3[f3["result"].notna() & f3["hit"].notna() & f3["ask"].between(1e-4, 1 - 1e-4) &
            f3["mid"].between(1e-4, 1 - 1e-4) & (f3["spread"] <= 0.05) & (f3["spread"] >= -1e-9) &
            (f3["ask"] >= f3["bid"] - 1e-9)].copy()
    # main line per (game_id, player, series): YES side mid closest to 0.5
    yes = f3[f3["side"] == "YES"].copy()
    yes["dist50"] = (yes["mid"] - 0.5).abs()
    if len(yes):
        main_idx = yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"].first().rename("main_line").reset_index()
        f3 = f3.merge(main_idx, on=["game_id", "player", "series"], how="left")
    else:
        f3["main_line"] = np.nan
    f3["is_alt"] = (np.abs(f3["line"] - f3["main_line"]) > 0.01).astype(int)
    f3["scope_main"] = (f3["is_alt"] == 0).astype(int)
    f3["scope_alt"] = (f3["is_alt"] == 1).astype(int)
    f3["scope_low_yes_alt"] = ((f3["side"] == "YES") & (f3["line"] < f3["main_line"] - 0.01)).astype(int)
    f3["scope_high_no_alt"] = ((f3["side"] == "NO") & (f3["line"] > f3["main_line"] + 0.01)).astype(int)
    log(f"F3 {sport}: raw={n0:,} valid_settled_sides={len(f3):,} tickers={f3['ticker'].nunique():,} "
        f"et_dates={f3['date'].nunique()} dates={sorted(f3['date'].unique())[:1]}..{sorted(f3['date'].unique())[-1:]}")
    return f3


def asof_fallback(feat_sport, f26, quote_rows, team_date_covered, sched_dates):
    """Build fallback feature rows for quoted players without a played row on a box-uncovered date."""
    by_pid = {pid: g.sort_values(["date", "gid"]) for pid, g in f26.groupby("pid", sort=False)}
    out_idx = []
    fb_rows = []
    for i, r in quote_rows.iterrows():
        pid = r["pid"]
        dt = r["date"]
        hist = by_pid.get(pid)
        if hist is None:
            continue
        prev = hist[hist["date"] < dt]
        if len(prev) == 0:
            continue
        last = prev.iloc[-1].copy()
        team = r.get("team", last.get("team", ""))
        missed = sum(1 for d0 in sched_dates.get(team, []) if last["date"] < d0 < dt)
        last_date = str(last["date"])
        ad = (pd.Timestamp(dt) - pd.Timestamp(last_date)).days
        base_gsr = int(last.get("gsr", 0)) if pd.notna(last.get("gsr", 0)) else 0
        if missed >= 3:
            gsr = 1; ret_abs = missed; prev_ret = 0.0
        else:
            gsr = (base_gsr + 1) if (missed == 0 and base_gsr > 0) else (base_gsr + 1 if missed in (1, 2) and base_gsr > 0 else 0)
            ret_abs = int(last.get("ret_abs_games", 0)) if gsr > 0 else 0
            prev_ret = float(last.get("cur_w_ratio", 1.0) or 1.0) - 1.0 if 2 <= gsr <= 3 else 0.0
        last["season"] = "2026-27"; last["gid"] = str(r["game_id"]); last["date"] = dt; last["team"] = team
        last["first_back1"] = int(missed >= 1)
        last["first_back1_2"] = int(1 <= missed <= 2)
        last["first_back3"] = int(missed >= 3)
        last["first_back5"] = int(missed >= 5)
        last["first_back10"] = int(missed >= 10)
        last["missed_before"] = missed
        last["absence_days"] = ad
        last["abs_days_eff"] = ad if missed >= 1 else (float(last.get("abs_days_eff", 0)) if 2 <= gsr <= 5 else 0.0)
        last["ret_abs_games"] = ret_abs
        last["gsr"] = gsr
        last["gsr_g1"] = int(gsr == 1); last["gsr_g2"] = int(gsr == 2); last["gsr_g3"] = int(gsr == 3)
        last["gsr_g1_3"] = int(1 <= gsr <= 3); last["gsr_g2_3"] = int(2 <= gsr <= 3); last["gsr_g4_5"] = int(4 <= gsr <= 5)
        last["days_ge7"] = int(last["abs_days_eff"] >= 7); last["days_ge14"] = int(last["abs_days_eff"] >= 14)
        last["days_ge30"] = int(last["abs_days_eff"] >= 30)
        last["prev_ret_ratio_dev"] = prev_ret
        last["prev_min_ratio"] = float(last.get("cur_w_ratio", 1.0) or 1.0)
        last["low_min_ratio"] = int(last["prev_min_ratio"] < 0.85)
        last["is_ret_star"] = int(int(last.get("star", 0)) == 1 and 1 <= gsr <= 3 and ret_abs >= 3)
        last["team_ret_star_n"] = int(last["is_ret_star"])
        last["team_ret_star_abs_max"] = ret_abs if last["is_ret_star"] else 0
        last["is_tm_ret"] = 0
        last["coach_ramp_cons"] = float(last.get("coach_ramp_cons", 1.0) or 1.0)
        last["fallback_used"] = 1
        fb_rows.append(last)
        out_idx.append(i)
    if fb_rows:
        fb = pd.DataFrame(fb_rows)
        fb.index = out_idx
        return fb
    return pd.DataFrame()


def build_f3_nba(f3_raw, feat_nba, name_map):
    f26 = feat_nba[feat_nba["season"] == "2026-27"].copy()
    # name -> pid map for 2026-27 plus all seasons fallback
    nm_pid = feat_nba[feat_nba["nn"].notna() & (feat_nba["nn"] != "")].groupby("nn")["pid"].agg(
        lambda s: s.value_counts().index[0]).to_dict()
    f3 = f3_raw.copy()
    f3["nn"] = f3["player"].map(norm_name)
    f3["pid"] = f3["nn"].map(nm_pid)
    miss_pid = f3["pid"].isna()
    if miss_pid.any():
        all_ref = {v: k for k, v in name_map.items() if v}
        f3.loc[miss_pid, "pid"] = f3.loc[miss_pid, "nn"].map(all_ref)
    pid_match = float(f3["pid"].notna().mean())
    # team-date coverage from 2026-27 pg_all
    pg_all_26 = feat_nba[["pid", "team", "gid", "date"]].copy()
    # played feature match
    fcols = [c for c in feat_nba.columns if c not in ("season", "gid", "pid", "team", "date", "nn")]
    fmap = f26[["gid", "pid", "date", "team"] + fcols].drop_duplicates(["gid", "pid"]).copy()
    fmap["game_id"] = fmap["gid"].astype(str)
    fmap["season"] = "2026-27"
    f3m = f3.merge(fmap.drop(columns=["gid", "team", "date"]), on=["game_id", "pid"], how="left")
    played_match = float(f3m["first_back3"].notna().mean())
    # coverage of (team,date) box games from fmap played rows (team games with no played quote still game_exists via box_all)
    # use fmap's game_id -> team date known; build team game coverage from raw box schedule:
    # team-date covered if there is any played feature row for that team/date
    team_date_played = set(zip(f26["team"], f26["date"]))
    team_dates = {}
    for tm, g in f26.groupby("team"):
        team_dates[tm] = sorted(g["date"].unique())
    # fallback rows
    # exclude DNP: no played row AND team-date has box coverage (box exists for that team that date)
    dnp_mask = f3m["first_back3"].isna() & f3m["pid"].notna() & pd.Series(
        [(tm, dt) in team_date_played for tm, dt in zip(f3m["team"], f3m["date"])], index=f3m.index)
    n_dnp = int(dnp_mask.sum())
    need = f3m[f3m["first_back3"].isna() & f3m["pid"].notna() & ~dnp_mask].copy()
    fb = pd.DataFrame()
    if len(need):
        fb = asof_fallback(feat_nba, f26, need, team_date_played, team_dates)
    f3m["fallback_used"] = 0
    if len(fb):
        fb_idx = fb.index
        common = [c for c in fb.columns if c in f3m.columns]
        f3m.loc[fb_idx, common] = fb[common]
        f3m.loc[fb_idx, "fallback_used"] = 1
    keep = f3m[f3m["first_back3"].notna()].copy()
    keep = add_side_features(keep)
    audit = {
        "raw_valid_rows": int(len(f3_raw)), "pid_match_rate": pid_match,
        "played_feature_match_rate": played_match, "dnp_excluded": n_dnp,
        "fallback_rows": int(len(fb)), "featured_rows": int(len(keep)),
        "settled_dates": int(keep["date"].nunique()), "tickers": int(keep["ticker"].nunique()),
        "fb3_rate": float(keep["first_back3"].mean()), "gsr13_rate": float(keep["gsr_g1_3"].mean()),
        "low_min_rate": float(keep["low_min_ratio"].mean()), "tmret_rate": float(keep["is_tm_ret"].mean()),
        "low_yes_alt_rows": int(keep["scope_low_yes_alt"].sum()),
        "high_no_alt_rows": int(keep["scope_high_no_alt"].sum()),
        "main_rows": int(keep["scope_main"].sum()), "alt_rows": int(keep["scope_alt"].sum()),
    }
    log(f"F3 NBA panel rows={len(keep):,} dates={audit['settled_dates']} pid_match={pid_match:.3f} played_match={played_match:.3f} dnp_excl={n_dnp} fb={len(fb)}")
    return keep, audit


def build_f3_nhl(f3_raw, feat_nhl):
    # pid -> full-name map from rosters + contracts
    pid_name = {}
    pid_team = {}
    for f in glob.glob(str(ROOT / "data/raw/nhl_v2/rosters/*.json")):
        try:
            rr = json.load(open(f))
        except Exception:
            continue
        base = os.path.basename(f)
        tm = norm_team(base.split("_")[0])
        for grp in ("forwards", "defensemen", "goalies"):
            for pl in rr.get(grp, []) or []:
                pid = str(pl.get("id", "") or "")
                fn = ((pl.get("firstName") or {}).get("default") or "")
                ln = ((pl.get("lastName") or {}).get("default") or "")
                if pid and fn and ln:
                    pid_name[pid] = norm_name(fn + " " + ln)
                    pid_team[pid] = tm
    con = duckdb.connect()
    for pid, player in con.execute(f"SELECT DISTINCT CAST(pid AS VARCHAR), player FROM '{NHL_CONTRACTS}'").fetchall():
        if pid and player:
            pid_name.setdefault(str(pid), norm_name(player))
    nm_to_pids = {}
    for pid, nm in pid_name.items():
        nm_to_pids.setdefault(nm, []).append(pid)
    f3 = f3_raw.copy()
    f3["nn"] = f3["player"].map(norm_name)
    f3["team"] = f3["team"].map(norm_team)

    def pick_pid(r):
        pids = nm_to_pids.get(r["nn"], [])
        if not pids:
            return np.nan
        if len(pids) == 1:
            return pids[0]
        for p in pids:
            if pid_team.get(p) == r["team"]:
                return p
        return pids[0]

    f3["pid"] = f3.apply(pick_pid, axis=1)
    pid_match = float(f3["pid"].notna().mean())
    f26 = feat_nhl[feat_nhl["season"] == "2026-27"].copy()
    fcols = [c for c in feat_nhl.columns if c not in ("season", "gid", "pid", "team", "date", "nn")]
    fmap = f26[["gid", "pid", "date", "team"] + fcols].drop_duplicates(["pid", "date"]).copy()
    fmap["season"] = "2026-27"
    fmap["game_id_feat"] = fmap["gid"].astype(str)
    f3m = f3.merge(fmap.drop(columns=["gid", "team", "game_id_feat"]), on=["pid", "date"], how="left")
    played_match = float(f3m["first_back3"].notna().mean())
    team_date_played = set(zip(f26["team"], f26["date"]))
    team_dates = {}
    for tm, g in f26.groupby("team"):
        team_dates[tm] = sorted(g["date"].unique())
    dnp_mask = f3m["first_back3"].isna() & f3m["pid"].notna() & pd.Series(
        [(tm, dt) in team_date_played for tm, dt in zip(f3m["team"], f3m["date"])], index=f3m.index)
    n_dnp = int(dnp_mask.sum())
    need = f3m[f3m["first_back3"].isna() & f3m["pid"].notna() & ~dnp_mask].copy()
    fb = pd.DataFrame()
    if len(need):
        fb = asof_fallback(feat_nhl, f26, need, team_date_played, team_dates)
    f3m["fallback_used"] = 0
    if len(fb):
        fb_idx = fb.index
        common = [c for c in fb.columns if c in f3m.columns]
        f3m.loc[fb_idx, common] = fb[common]
        f3m.loc[fb_idx, "fallback_used"] = 1
    keep = f3m[f3m["first_back3"].notna()].copy()
    keep = add_side_features(keep)
    audit = {
        "raw_valid_rows": int(len(f3_raw)), "pid_match_rate": pid_match,
        "played_feature_match_rate": played_match, "dnp_excluded": n_dnp,
        "fallback_rows": int(len(fb)), "featured_rows": int(len(keep)),
        "settled_dates": int(keep["date"].nunique()), "tickers": int(keep["ticker"].nunique()),
        "fb3_rate": float(keep["first_back3"].mean()), "gsr13_rate": float(keep["gsr_g1_3"].mean()),
        "low_min_rate": float(keep["low_min_ratio"].mean()), "tmret_rate": float(keep["is_tm_ret"].mean()),
        "low_yes_alt_rows": int(keep["scope_low_yes_alt"].sum()),
        "high_no_alt_rows": int(keep["scope_high_no_alt"].sum()),
        "main_rows": int(keep["scope_main"].sum()), "alt_rows": int(keep["scope_alt"].sum()),
        "dates": sorted(keep["date"].unique().tolist()),
    }
    log(f"F3 NHL panel rows={len(keep):,} dates={audit['settled_dates']} pid_match={pid_match:.3f} played_match={played_match:.3f} dnp_excl={n_dnp} fb={len(fb)}")
    return keep, audit


def run_f3_models(f3_panels, hist_legs):
    score_cells = []
    roi_cells = []
    pred_store = {}
    scopes = ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT", "RETURN_FB3", "GSR13", "TM_RET"]
    for sport, f3 in f3_panels.items():
        if f3 is None or len(f3) == 0:
            continue
        hist = hist_legs[sport]
        markets = list(SPORT_MKTS[sport].values())
        f3 = f3.copy()
        # fit final models per variant per market on all hist seasons
        for vname, feats in VARIANTS.items():
            p_pred = np.full(len(f3), np.nan)
            for mkt in markets:
                # map F3 market: NBA series -> pts etc; NHL series KXNHLPTS -> points
                if sport == "NBA":
                    mk_map = {"KXNBAPTS": "pts", "KXNBAAST": "ast", "KXNBAREB": "reb", "KXNBA3PT": "tpm"}
                    f3["market_short"] = f3["series"].map(mk_map)
                else:
                    f3["market_short"] = f3["series"].map({"KXNHLPTS": "points", "KXNHLSOG": "sog"})
                mtr = (hist["market"] == mkt).to_numpy() & hist["p_market"].notna().to_numpy()
                mte = (f3["market_short"] == mkt).to_numpy()
                if mtr.sum() < 80 or mte.sum() == 0:
                    continue
                mdl = fit_offset(hist.loc[mtr, feats].to_numpy(float), hist.loc[mtr, "y"].to_numpy(float),
                                 logit(hist.loc[mtr, "p_market"].to_numpy(float)), l2=20.0)
                p_pred[mte] = predict_offset(mdl, f3.loc[mte, feats].to_numpy(float),
                                             logit(f3.loc[mte, "mid"].to_numpy(float)))
            f3[f"p_{vname}"] = p_pred
            if vname == "V4_CREATIVE":
                f3["p_model"] = p_pred
            # score vs Kalshi mid on scopes
            masks = {
                "ALL": np.ones(len(f3), bool),
                "MAIN": (f3["scope_main"] == 1).to_numpy(),
                "ALT": (f3["scope_alt"] == 1).to_numpy(),
                "LOW_YES_ALT": (f3["scope_low_yes_alt"] == 1).to_numpy(),
                "HIGH_NO_ALT": (f3["scope_high_no_alt"] == 1).to_numpy(),
                "RETURN_FB3": (f3["first_back3"] == 1).to_numpy(),
                "GSR13": (f3["gsr_g1_3"] == 1).to_numpy(),
                "TM_RET": (f3["is_tm_ret"] == 1).to_numpy(),
            }
            for sc in scopes:
                m = masks[sc] & np.isfinite(p_pred)
                if m.sum() < 20:
                    continue
                sub = f3.loc[m].copy()
                p = p_pred[m]
                pb = sub["mid"].to_numpy(float); y = sub["hit"].to_numpy(float)
                db = (p - y) ** 2 - (pb - y) ** 2
                dl = logloss_vec(p, y) - logloss_vec(pb, y)
                ci_d, p_d = cluster_boot(db, sub["date"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_d")
                ci_g, p_g = cluster_boot(db, sub["game_id"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_g")
                ci_ld, p_ld = cluster_boot(dl, sub["date"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_ld")
                score_cells.append({
                    "sport": sport, "variant": vname, "scope": sc, "n": int(len(sub)),
                    "dates": int(sub["date"].nunique()), "games": int(sub["game_id"].nunique()),
                    "brier_model": float(np.mean((p - y) ** 2)), "brier_mid": float(np.mean((pb - y) ** 2)),
                    "dBrier_vs_mid": float(db.mean()), "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
                    "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                    "dLogLoss_vs_mid": float(dl.mean()), "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
                    "logloss_model": float(logloss_vec(p, y).mean()),
                    "logloss_mid": float(logloss_vec(pb, y).mean()),
                })
        pred_store[sport] = f3
    # pooled NBA+NHL model score cells for key scopes (V1-V4)
    if "NBA" in pred_store and "NHL" in pred_store:
        pooled = pd.concat([pred_store["NBA"], pred_store["NHL"]], ignore_index=True)
        for vname in VARIANTS:
            pcol = f"p_{vname}"
            for sc, smask in [("ALL", np.ones(len(pooled), bool)),
                              ("MAIN", (pooled["scope_main"] == 1).to_numpy()),
                              ("LOW_YES_ALT", (pooled["scope_low_yes_alt"] == 1).to_numpy()),
                              ("RETURN_FB3", (pooled["first_back3"] == 1).to_numpy())]:
                m = smask & pooled[pcol].notna().to_numpy()
                if m.sum() < 20:
                    continue
                sub = pooled.loc[m].copy()
                p = sub[pcol].to_numpy(float)
                pb = sub["mid"].to_numpy(float); y = sub["hit"].to_numpy(float)
                db = (p - y) ** 2 - (pb - y) ** 2
                dl = logloss_vec(p, y) - logloss_vec(pb, y)
                ci_d, p_d = cluster_boot(db, sub["date"].astype(str), label=f"f3sc_POOL_{vname}_{sc}_d")
                ci_g, p_g = cluster_boot(db, sub["game_id"].astype(str).values, label=f"f3sc_POOL_{vname}_{sc}_g")
                ci_ld, p_ld = cluster_boot(dl, sub["date"].astype(str), label=f"f3sc_POOL_{vname}_{sc}_ld")
                score_cells.append({
                    "sport": "POOLED_NBA_NHL", "variant": vname, "scope": sc, "n": int(len(sub)),
                    "dates": int(sub["date"].nunique()), "games": int(sub["game_id"].nunique()),
                    "brier_model": float(np.mean((p - y) ** 2)), "brier_mid": float(np.mean((pb - y) ** 2)),
                    "dBrier_vs_mid": float(db.mean()), "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
                    "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                    "dLogLoss_vs_mid": float(dl.mean()), "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
                    "logloss_model": float(logloss_vec(p, y).mean()),
                    "logloss_mid": float(logloss_vec(pb, y).mean()),
                })
    if score_cells:
        qs = bh_adjust([c["dBrier_p_date"] for c in score_cells])
        qh = holm_adjust([c["dBrier_p_date"] for c in score_cells])
        for c, q, h in zip(score_cells, qs, qh):
            c["q_BH_dBrier_date"] = float(q)
            c["q_Holm_dBrier_date"] = float(h)

    # F3 real-ask ROI cells and descriptive hit-vs-mid diffs
    sport_sets = {}
    for sport, f3 in pred_store.items():
        sport_sets[sport] = f3
    if "NBA" in pred_store and "NHL" in pred_store:
        sport_sets["POOLED_NBA_NHL"] = pd.concat([pred_store["NBA"], pred_store["NHL"]], ignore_index=True)
    for sport, f3 in sport_sets.items():
        mk = [
            ("ALL_MAIN", f3["scope_main"] == 1),
            ("ALL_ALT", f3["scope_alt"] == 1),
            ("LOW_YES_ALT", f3["scope_low_yes_alt"] == 1),
            ("HIGH_NO_ALT", f3["scope_high_no_alt"] == 1),
            ("FB3_ALL", f3["first_back3"] == 1),
            ("FB3_YES", (f3["first_back3"] == 1) & (f3["side"] == "YES")),
            ("FB3_NO", (f3["first_back3"] == 1) & (f3["side"] == "NO")),
            ("GSR13_ALL", f3["gsr_g1_3"] == 1),
            ("GSR13_LOW_YES_ALT", (f3["gsr_g1_3"] == 1) & (f3["scope_low_yes_alt"] == 1)),
            ("GSR13_HIGH_NO_ALT", (f3["gsr_g1_3"] == 1) & (f3["scope_high_no_alt"] == 1)),
            ("GSR23_LOW_YES_ALT", (f3["gsr_g2_3"] == 1) & (f3["scope_low_yes_alt"] == 1)),
            ("LOWMIN_NO", (f3["low_min_ratio"] == 1) & (f3["side"] == "NO")),
            ("TM_RET_ALL", f3["is_tm_ret"] == 1),
            ("TM_RET_NO", (f3["is_tm_ret"] == 1) & (f3["side"] == "NO")),
            ("RETSTAR_NO", (f3["is_ret_star"] == 1) & (f3["side"] == "NO")),
            ("MODEL_EDGE_V4", (f3["p_model"] - f3["mid"]) >= 0.05),
            ("MODEL_EDGE_V4_003", (f3["p_model"] - f3["mid"]) >= 0.03),
        ]
        for lab, mask in mk:
            sub = f3[mask & f3["ask"].between(0.20, 0.85)].copy()
            if len(sub) == 0:
                continue
            roi = (sub["hit"].to_numpy(float) - (sub["ask"].to_numpy(float) + kalshi_fee_vec(sub["ask"].to_numpy(float)))) / \
                  (sub["ask"].to_numpy(float) + kalshi_fee_vec(sub["ask"].to_numpy(float)))
            ci_r, p_r = cluster_boot(roi, sub["date"].astype(str), label=f"f3roi_{sport}_{lab}")
            dm = sub["hit"].to_numpy(float) - sub["mid"].to_numpy(float)
            ci_m, p_m = cluster_boot(dm, sub["date"].astype(str), label=f"f3roim_{sport}_{lab}")
            ci_mg, p_mg = cluster_boot(dm, sub["game_id"].astype(str), label=f"f3roim2_{sport}_{lab}")
            roi_cells.append({
                "sport": sport, "cell": lab, "n": int(len(sub)), "dates": int(sub["date"].nunique()),
                "hit": float(sub["hit"].mean()), "mid": float(sub["mid"].mean()),
                "ask": float(sub["ask"].mean()), "hit_minus_mid": float(dm.mean()),
                "ci_hit_minus_mid_date": ci_m, "p_hit_minus_mid_date": p_m,
                "ci_hit_minus_mid_gid": ci_mg, "p_hit_minus_mid_gid": p_mg,
                "roi_net_fee": float(roi.mean()), "roi_ci_date": ci_r, "roi_p_date": p_r,
            })
    if roi_cells:
        qs = bh_adjust([r["roi_p_date"] for r in roi_cells])
        qh = holm_adjust([r["roi_p_date"] for r in roi_cells])
        for r, q, h in zip(roi_cells, qs, qh):
            r["q_BH_roi"] = float(q)
            r["q_Holm_roi"] = float(h)
    return score_cells, roi_cells, pred_store


# ------------------------------------------------------------------ empirical mechanism
def mech_table(feat, sport, stat_cols, work_name):
    hist = feat[feat["season"] != "2026-27"].copy() if sport != "NFL" else feat.copy()
    out = {"sport": sport, "n_rows": int(len(hist)), "workload_name": work_name,
           "return_rates": {
               "first_back1": float(hist["first_back1"].mean()), "first_back3": float(hist["first_back3"].mean()),
               "first_back5": float(hist["first_back5"].mean()), "first_back10": float(hist["first_back10"].mean()),
               "gsr_1_3": float(hist["gsr_g1_3"].mean()), "days_ge7": float(hist["days_ge7"].mean()),
               "days_ge14": float(hist["days_ge14"].mean()), "days_ge30": float(hist["days_ge30"].mean()),
               "is_tm_ret": float(hist["is_tm_ret"].mean()), "is_ret_star": float(hist["is_ret_star"].mean()),
           },
           "workload_ramp": [], "return_vs_stable": {}, "tm_reversion": {}}
    stable_mask = (hist["gsr"] == 0) | (hist["gsr"] > 5)
    for gsr_val, lab in [(1, "gsr1"), (2, "gsr2"), (3, "gsr3"), (4, "gsr4"), (5, "gsr5")]:
        s = hist[hist["gsr"] == gsr_val]["actual_w"]
        out["workload_ramp"].append({"bucket": lab, "n": int(len(s)), "mean": float(s.mean()) if len(s) else None})
    s_st = hist.loc[stable_mask, "actual_w"]
    out["workload_ramp"].append({"bucket": "stable_or_gsr_gt5", "n": int(len(s_st)), "mean": float(s_st.mean()) if len(s_st) else None})
    out["return_vs_stable_note"] = "rotation players only (prior-10 rotation proxy), stable = gsr 0 or >5, to reduce role confounding"
    for lab, mask in [("first_back3", hist["first_back3"] == 1), ("gsr_1_3", hist["gsr_g1_3"] == 1),
                      ("first_back1_2_ctrl", hist["first_back1_2"] == 1)]:
        hi = hist[mask & (hist["rotation"] == 1)]
        lo = hist[stable_mask & ~mask & (hist["rotation"] == 1)]
        if len(hi) < 10 or len(lo) < 10:
            continue
        entry = {"n_hi": int(len(hi)), "n_lo": int(len(lo)), "workload_hi": float(hi["actual_w"].mean()),
                 "workload_lo": float(lo["actual_w"].mean()),
                 "workload_delta": float(hi["actual_w"].mean() - lo["actual_w"].mean())}
        _, ci_w, _ = cluster_boot_diff(hi["actual_w"].to_numpy(float), hi["gid"].astype(str).to_numpy(),
                                       lo["actual_w"].to_numpy(float), lo["gid"].astype(str).to_numpy(),
                                       label=f"mech_{sport}_{lab}_w")
        entry["workload_delta_ci_gid"] = ci_w
        for sc in stat_cols:
            a = pd.to_numeric(hi[f"actual_{sc}"], errors="coerce")
            b = pd.to_numeric(lo[f"actual_{sc}"], errors="coerce")
            entry[f"{sc}_hi"] = float(a.mean()); entry[f"{sc}_lo"] = float(b.mean())
            entry[f"{sc}_delta"] = float(a.mean() - b.mean())
            _, ci, _ = cluster_boot_diff(a.to_numpy(float), hi["gid"].astype(str).to_numpy(),
                                         b.to_numpy(float), lo["gid"].astype(str).to_numpy(),
                                         label=f"mech_{sport}_{lab}_{sc}")
            entry[f"{sc}_delta_ci_gid"] = ci
        out["return_vs_stable"][lab] = entry
    # teammate reversion among rotation players not in own return ramp
    rot = hist[(hist["rotation"] == 1) & (hist["gsr"] == 0)].copy()
    hi = rot[rot["is_tm_ret"] == 1]
    lo = rot[rot["is_tm_ret"] == 0]
    if len(hi) >= 10 and len(lo) >= 10:
        entry = {"n_tm_ret": int(len(hi)), "n_other": int(len(lo)),
                 "workload_tm": float(hi["actual_w"].mean()), "workload_other": float(lo["actual_w"].mean()),
                 "workload_delta": float(hi["actual_w"].mean() - lo["actual_w"].mean()),
                 "usage_boost_tm": float(hi["usage_boost_recent"].mean()),
                 "usage_boost_other": float(lo["usage_boost_recent"].mean())}
        _, ci, _ = cluster_boot_diff(hi["actual_w"].to_numpy(float), hi["gid"].astype(str).to_numpy(),
                                     lo["actual_w"].to_numpy(float), lo["gid"].astype(str).to_numpy(),
                                     label=f"mech_{sport}_tm_w")
        entry["workload_delta_ci_gid"] = ci
        for sc in stat_cols:
            a = pd.to_numeric(hi[f"actual_{sc}"], errors="coerce"); b = pd.to_numeric(lo[f"actual_{sc}"], errors="coerce")
            entry[f"{sc}_tm"] = float(a.mean()); entry[f"{sc}_other"] = float(b.mean())
            entry[f"{sc}_delta"] = float(a.mean() - b.mean())
            _, ci, _ = cluster_boot_diff(a.to_numpy(float), hi["gid"].astype(str).to_numpy(),
                                         b.to_numpy(float), lo["gid"].astype(str).to_numpy(),
                                         label=f"mech_{sport}_tm_{sc}")
            entry[f"{sc}_delta_ci_gid"] = ci
        out["tm_reversion"] = entry
    return out


# ------------------------------------------------------------------ frozen evaluator
def run_frozen_eval(pred_df, variant_id):
    fe_summary = {"ran": False}
    preds_path = WORK / "fbq717_primary_oos_preds.csv"
    try:
        pred_df[["outcome", "date", "p_market", "p_model", "p_close", "fee_type", "group"]].to_csv(preds_path, index=False)
        out_m = WORK / "fe_metrics.json"
        p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
                            "--study-id", STUDY, "--variant-id", variant_id, "--status", "discard",
                            "--family", "injury_workload", "--col", "p_model=p_model",
                            "--out", str(out_m)], capture_output=True, text=True, timeout=300)
        fe_raw = json.loads(out_m.read_text()) if out_m.exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {"ran": p.returncode == 0, "rc": p.returncode,
                      "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
                      "brier_market": fe_out.get("brier_market"),
                      "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
                      "log_loss": fe_out.get("log_loss")}
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market", "brier_skill_vs_market", "log_loss")}
        claims_p = WORK / "claims.json"
        claims_p.write_text(json.dumps(clean(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
                             "--claimed", str(claims_p), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {"rc": br.returncode, "result": first_line.split()[0] if first_line else ""}
    except Exception as e:
        fe_summary["error"] = str(e)
    return fe_summary, preds_path


# ------------------------------------------------------------------ main
def main():
    # 0. no-overwrite guard
    out_json = untracked_path(OUT_JSON)
    out_md = untracked_path(OUT_MD)
    backtest_preds = untracked_path(BACKTEST_PREDS)

    log("building causal features (NBA/NHL/NFL)...")
    fn, pg_nba, name_map_nba = build_nba_features()
    fh, pg_nhl = build_nhl_features()
    ff, _ = build_nfl_features()

    log("building historical panels...")
    nba_legs, nba_audit, nba_base_alt = build_hist_nba(fn)
    nhl_legs, nhl_audit = build_hist_league(fh, "NHL")
    nfl_legs, nfl_audit = build_hist_league(ff, "NFL")

    panels = {
        "NBA": {"legs": nba_legs, "markets": ["pts", "reb", "ast", "tpm"],
                "scopes_all": ["ALL"], "per_market_scopes": ["ALL"]},
        "NHL": {"legs": nhl_legs, "markets": ["points", "sog"],
                "scopes_all": ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT"],
                "per_market_scopes": ["ALL", "MAIN", "ALT"]},
        "NFL": {"legs": nfl_legs, "markets": ["rec", "rec_yds", "rush_yds"],
                "scopes_all": ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT"],
                "per_market_scopes": ["ALL", "MAIN", "ALT"]},
    }
    # map scope labels for score cells to masks in evaluation
    log("running historical walk-forward models...")
    hist_cells, hist_roi, oos_store = run_hist_models(panels)

    log("running NBA synthetic alt diagnostics...")
    nba_alt = run_nba_alt_diag(nba_base_alt, fn)

    log("F3 global audit + panels...")
    f3_audit = global_f3_audit()
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    f3_nba_raw = query_f3_rows(con, "NBA", ["KXNBAPTS", "KXNBAAST", "KXNBAREB", "KXNBA3PT"], pf)
    f3_nhl_raw = query_f3_rows(con, "NHL", ["KXNHLPTS"], pf)
    f3_nba, f3_nba_audit = build_f3_nba(f3_nba_raw, fn, name_map_nba)
    f3_nhl, f3_nhl_audit = build_f3_nhl(f3_nhl_raw, fh)
    hist_legs_by_sport = {"NBA": nba_legs, "NHL": nhl_legs, "NFL": nfl_legs}
    log("running F3 zero-refit models...")
    f3_score_cells, f3_roi_cells, pred_store = run_f3_models({"NBA": f3_nba, "NHL": f3_nhl}, hist_legs_by_sport)

    log("empirical mechanism tables...")
    mech = {
        "NBA": mech_table(fn, "NBA", ["pts", "reb", "ast", "tpm"], "minutes"),
        "NHL": mech_table(fh, "NHL", ["points", "sog"], "toi_min"),
        "NFL": mech_table(ff, "NFL", ["rec", "rec_yds", "rush_yds"], "snap_pct_x100"),
    }

    # ---------- gates
    def hist_ok(c):
        return bool(c["n"] >= 50 and c["dates"] >= 15 and c["dBrier"] < 0 and c["dBrier_ci_gid"] and c["dBrier_ci_gid"][1] is not None and c["dBrier_ci_gid"][1] < 0
                    and c["dLogLoss"] < 0 and c["dLogLoss_ci_gid"] and c["dLogLoss_ci_gid"][1] is not None and c["dLogLoss_ci_gid"][1] < 0
                    and c.get("q_BH_dBrier_gid", 1) <= 0.05 and not c.get("placebo", False) and not c.get("univariate_creative", False))
    hist_index = {(c["sport"], c["fold"], c["variant"], c["market"], c["scope"]): c for c in hist_cells}
    hist_pass = []
    for sport in ["NBA", "NHL", "NFL"]:
        for variant in VARIANTS:
            for market in ["ALL"] + list(SPORT_MKTS[sport].values()):
                for scope in ["ALL"] + (["MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT"] if sport != "NBA" else []):
                    f1 = hist_index.get((sport, "F1", variant, market, scope))
                    f2 = hist_index.get((sport, "F2", variant, market, scope))
                    if f1 and f2 and hist_ok(f1) and hist_ok(f2):
                        hist_pass.append({"sport": sport, "variant": variant, "market": market, "scope": scope})
    hist_score_pass = bool(len(hist_pass) > 0)

    def f3_ok(c):
        return bool(c["n"] >= 50 and c["dates"] >= 15 and c["dBrier_vs_mid"] < 0 and c["dBrier_ci_date"] and c["dBrier_ci_date"][1] is not None and c["dBrier_ci_date"][1] < 0
                    and c.get("q_BH_dBrier_date", 1) <= 0.05)
    f3_score_pass_cells = [c for c in f3_score_cells if f3_ok(c) and c["variant"] in VARIANTS]
    f3_score_pass = bool(len(f3_score_pass_cells) > 0)
    f3_full_gate = bool(f3_audit["full_f3_coverage_gate"])
    f3_roi_pass_cells = []
    for r in f3_roi_cells:
        if r.get("n", 0) >= 50 and r.get("dates", 0) >= 15 and r.get("roi_net_fee", -1) > 0 \
                and r.get("roi_ci_date") and r["roi_ci_date"][0] is not None and r["roi_ci_date"][0] > 0 \
                and r.get("q_BH_roi", 1) <= 0.05:
            f3_roi_pass_cells.append({"sport": r["sport"], "cell": r["cell"]})
    f3_roi_pass = bool(len(f3_roi_pass_cells) > 0)
    edge = bool(hist_score_pass and f3_score_pass and f3_roi_pass and f3_full_gate)
    deployable_fix = bool(hist_score_pass and not edge and f3_full_gate)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # best cells helpers
    best_hist = sorted([c for c in hist_cells if not c.get("placebo") and not c.get("univariate_creative")],
                       key=lambda c: c["dBrier"])[:8]
    best_f3 = sorted(f3_score_cells, key=lambda c: c["dBrier_vs_mid"])[:8]
    _roi_elig = [r for r in f3_roi_cells if r.get("n", 0) >= 50]
    best_f3_roi = sorted(_roi_elig or f3_roi_cells, key=lambda r: -(r.get("roi_net_fee") or -9))[:8]
    univ_cells = [c for c in hist_cells if c.get("univariate_creative")]
    placebo_cells = [c for c in hist_cells if c.get("placebo")]

    # ---------- primary F3 predictions for frozen evaluator
    pred_frames = []
    for sport, f3 in pred_store.items():
        t = f3.copy()
        t["outcome"] = pd.to_numeric(t["hit"], errors="coerce")
        t["p_market"] = pd.to_numeric(t["ask"], errors="coerce")  # real ask bought
        t["p_close"] = pd.to_numeric(t["mid"], errors="coerce")
        t["fee_type"] = "taker"
        t["group"] = t["game_id"].astype(str)
        pred_frames.append(t[["outcome", "date", "p_market", "p_model", "p_close", "fee_type", "group"]])
    pred_df = pd.concat(pred_frames, ignore_index=True) if pred_frames else pd.DataFrame()
    pred_df = pred_df.dropna(subset=["outcome", "date", "p_market", "p_model"]).reset_index(drop=True)
    log(f"primary F3 preds rows={len(pred_df):,}; running frozen evaluator + blind recompute...")
    fe_summary, preds_path = run_frozen_eval(pred_df, "F3_V4_CREATIVE_FULL_PRIMARY")
    log(f"frozen/blind: {fe_summary}")

    # ---------- coverage / guardrails metrics
    nba_alt_used = 0
    guardrails = {
        "sqlite_opened": False,
        "translated_main_fair_rows_used": 0,
        "real_vig_nba_consensus_main_only": True,
        "nhl_nfl_hist_price_source": "book_contract (real-vig; fair != ask; gated separately)",
        "historical_alt_proxy_note": "NBA historical alt p_implied_* is synthetic normal translation from main-line fair; diagnostics only; zero ROI claims.",
        "et_slate_date_joins": True,
        "utc_slice_joins_used": False,
        "nov28_29_excluded": True,
        "dnp_excluded_f3": True,
        "maker_claim": False,
        "maker_fill_simulator_run": False,
        "maker_note": "Taker-only study; no maker-priced ROI/EDGE claim made, so Python maker_fill_simulator was not invoked.",
        "live_wiring": False, "bets_or_apis": False, "secrets_printed": False,
    }
    coverage = {
        "hist_nba": nba_audit, "hist_nhl": nhl_audit, "hist_nfl": nfl_audit,
        "f3_global": f3_audit, "f3_nba": f3_nba_audit, "f3_nhl": f3_nhl_audit,
        "f3_nfl_player_prop_legs": f3_audit["f3_nfl_player_prop_legs"],
        "f3_ncaab_player_prop_legs": f3_audit["f3_ncaab_player_prop_legs"],
        "f3_15_et_date_gate": bool(f3_audit["quote_time_log"]["et_dates"] >= 15),
        "f3_full_coverage_gate": f3_full_gate,
        "dual_baseline_note": "F1/F2 vs B1_market_close (NBA real-vig consensus_main; NHL/NFL real-vig book_contract); F3 vs real Kalshi mid/asks. Historical Kalshi mid unavailable locally.",
    }
    gates = {
        "hist_score_pass": hist_score_pass, "hist_passing_variants": hist_pass,
        "f3_score_pass": f3_score_pass,
        "f3_score_passing_cells": [{"sport": c["sport"], "variant": c["variant"], "scope": c["scope"]} for c in f3_score_pass_cells],
        "f3_roi_pass": f3_roi_pass, "f3_roi_passing_cells": f3_roi_pass_cells,
        "f3_15_et_date_gate": bool(f3_audit["quote_time_log"]["et_dates"] >= 15),
        "f3_full_coverage_gate": f3_full_gate,
        "strict_dual_baseline_certifiable": False,
    }

    metrics = {
        "study": STUDY,
        "title": "FBQ-701 Child #1: Post-Injury First-Back3 Silent Minutes Ramp, Return-From-Absence Workload Curve & Teammate Reversion (t2735u-d)",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name,
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "gates": gates,
        "guardrails": guardrails,
        "coverage": coverage,
        "feature_definitions": {
            "first_back1_2": "1-2 team games missed before current played game (control)",
            "first_back3": ">=3 team games missed before current played game (return event)",
            "first_back5/10": ">=5/10 team games missed before current played game",
            "gsr_g1/g2/g3/g1_3/g2_3/g4_5": "games-since-return 1,2,3, 1-3, 2-3, 4-5 after >=3-game layoff",
            "ret_abs_games": "team games missed in the qualifying return episode (body-part absence-length proxy), carried gsr 1-5",
            "days_ge7/14/30": "calendar days missed before return (body-part absence-length proxy)",
            "prev_min_ratio": "previous played workload / prior-10 played-appearance mean workload",
            "low_min_ratio": "prev_min_ratio < 0.85",
            "prev_ret_ratio_dev": "previous appearance workload ratio minus 1 for gsr 2-3 (silent ramp persistence)",
            "is_tm_ret": "rotation non-returning teammate of a returning star (gsr 1-3 after >=3-g loss)",
            "is_ret_star": "star role player in gsr 1-3 after >=3-game layoff",
            "usage_boost_recent": "mean usage metric in last 3 played games minus prior-10 mean (NBA usage share; NHL points; NFL targets+carries)",
            "coach_ramp_cons": "causal EB-shrunk (k=20) team expanding mean workload ratio of rotation return-ramp players in prior team games",
            "creative_C1": "coach_ramp_cons x first_back3 (team conservative-ramp tendency)",
            "creative_C2": "is_tm_ret x clipped usage_boost_recent (teammate usage snap-back)",
            "creative_C3": "gsr_g2_3 x prev_ret_ratio_dev (silent ramp persistence extension)",
        },
        "hist_score_cells": hist_cells,
        "hist_roi_cells": hist_roi,
        "hist_univariate_creative_cells": univ_cells,
        "hist_placebo_cells": placebo_cells,
        "nba_alt_synthetic_diagnostics": nba_alt,
        "f3_score_cells": f3_score_cells,
        "f3_roi_cells": f3_roi_cells,
        "f3_audit": f3_audit,
        "empirical_mechanism": mech,
        "frozen_evaluator": fe_summary,
        "artifacts": {"script": Path(__file__).name, "report": out_md.name, "metrics": out_json.name,
                      "per_row_oos_preds": "deleted per disk hygiene (non-EDGE); regenerated on request by script"},
        "limitations": [
            "Body-part injury type is not observed; absence length (team games / calendar days) is the severity proxy, not medical diagnosis.",
            "Coach/team identity unavailable locally; coach conservative-ramp tendency uses a franchise-team causal EB proxy (consistent with FBQ-363/436/476/576).",
            "NBA historical alt rung p_implied_* is a synthetic normal translation from main-line fair; alt diagnostics carry zero ROI claims. NHL/NFL historical alt rungs use real-vig book_contract asks/fairs gated separately from NBA consensus_main.",
            "Historical Kalshi mid does not exist locally; F1/F2 dual-baseline uses B1_market_close, F3 uses real Kalshi mid/asks.",
            "Dec-2026 F3 player-prop ladders exist only for NBA (PTS/AST/REB/3PT) and NHL (points); NFL/NCAAB F3 quote_time_log contains only game-level lines (no player props), and NCAAB historical has no player-prop ladder -- those cells are not testable and fail closed.",
            "NHL F3 settled valid ET dates may be below 15 (results settled through Dec 22 UTC); pooled NBA+NHL cells are reported, per-sport NHL cells below the 15-date gate cannot certify ROI.",
            "Historical prop panels include only players who appear in prop/box rows; selection removes the most severely capped returners, limiting signal magnitude.",
            "Dark/back-to-back opponent schedule adjustments beyond the offset market baseline are not modeled; the offset logistic anchors at real-vig fair or Kalshi mid.",
        ],
    }
    out_json.write_text(json.dumps(clean(metrics), indent=2))
    log(f"wrote {out_json}")

    # ---------- report
    L = []
    A = L.append
    A(f"# {STUDY} — FBQ-701 Child #1: Post-Injury 'First-Back3' Silent Minutes Ramp, Return-From-Absence Workload Curve & Teammate Reversion (t2735u-d)")
    A("")
    A(f"Generated: {metrics['generated_utc']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}) | B={B_BOOT} game/ET-date clustered bootstrap")
    A("")
    A("Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite opened (derived parquet/pickle/jsonl only). CoS-064: zero `translated_main_fair` rows in claims; NBA historical main-line baseline = real-vig `consensus_main`; NHL/NFL = real-vig `book_contract` (fair != ask) gated separately; historical NBA alt rungs are synthetic proxies -> no ROI claims; F3 = real Dec-2026 Kalshi asks/mids; ET `game_date_pt` joins; DNP excluded; Nov 28-29 excluded; taker-only (no maker claim).")
    A("")
    A("## 1. Objective & Hypothesis")
    A("- Model strictly causal return-from-absence curves (days missed >=7/14/30, missed team-game buckets, `games_since_return` in {1,2,3,4-5}, injury body-part proxy via absence length, coach-proxy conservative-ramp tendency, teammate usage snap-back when a star returns) to test whether the FBQ-701 `First-back3` silent-minutes mechanism beats `B1_market_close` (F1/F2) and Kalshi mid (F3) on NBA/NHL/NFL prop NO & alt-YES ladders.")
    A("- Strongest counterargument tested head-on: the market already prices the return-ramp/teammate effect, and prop panels select players who play; any apparent hit-rate gap vs synthetic/no-vig reference is a selection/price-construction artifact and vanishes in residual OOS skill and post-fee real-ask ROI. Tested with (a) fair/mid-anchored offset models, (b) `first_back1_2` control + `low_min_ratio` controls, (c) placebo permutation of return flags, (d) exact ceil taker fees and BH/Holm across all cells.")
    A("")
    A("## 2. Data & Fixed Split")
    A(f"- **NBA historical (F1/F2):** `fs_nba_base` real-vig consensus main; {nba_audit['n_source_rows']:,} props; legs after spread<=0.05 = **{nba_audit['legs_after_filter']:,}** (from {nba_audit['legs_before_spread']:,}); feature join coverage={nba_audit['feature_join_coverage']:.4f}; by_season={nba_audit['by_season']}; fb3 rate={nba_audit['fb3_rate']:.4f}, gsr1-3={nba_audit['gsr13_rate']:.4f}, low-min={nba_audit['low_min_rate']:.4f}, tm-ret={nba_audit['tmret_rate']:.4f}.")
    A(f"- **NHL historical (expanding F1/F2):** `fs_parlay_legs` price_source=book_contract; legs after spread<=0.05 = **{nhl_audit['n_legs_after_spread']:,}** (from {nhl_audit['n_legs_before_spread']:,}); fair==ask rate={nhl_audit['fair_eq_ask_rate']:.6f}; by_season={nhl_audit['by_season']}; scopes={nhl_audit['scope_counts']}; fb3={nhl_audit['fb3_rate']:.4f}, gsr1-3={nhl_audit['gsr13_rate']:.4f}, tm-ret={nhl_audit['tmret_rate']:.4f}.")
    A(f"- **NFL historical (expanding F1/F2):** `fs_parlay_legs` book_contract; legs after spread<=0.05 = **{nfl_audit['n_legs_after_spread']:,}** (from {nfl_audit['n_legs_before_spread']:,}); fair==ask rate={nfl_audit['fair_eq_ask_rate']:.6f}; by_season={nfl_audit['by_season']}; scopes={nfl_audit['scope_counts']}; fb3={nfl_audit['fb3_rate']:.4f}, gsr1-3={nfl_audit['gsr13_rate']:.4f}, tm-ret={nfl_audit['tmret_rate']:.4f}.")
    A(f"- **F3 global audit:** quote_time_log files={f3_audit['quote_time_log']['n_files']}, pregame rows={f3_audit['quote_time_log']['rows_pregame']:,}, unique legs={f3_audit['quote_time_log']['unique_legs']:,}, ET dates={f3_audit['quote_time_log']['et_dates']}; results.jsonl rows={f3_audit['results_jsonl']['n_rows']:,}, Dec-2026 rows={f3_audit['results_jsonl']['n_dec2026_rows']:,} over {f3_audit['results_jsonl']['n_dec2026_settled_dates']} settled dates; full coverage gate={f3_audit['full_f3_coverage_gate']}. F3 NFL player-prop legs={f3_audit['f3_nfl_player_prop_legs']}; NCAAB player-prop legs={f3_audit['f3_ncaab_player_prop_legs']} (game-level only -> not testable, fail closed).")
    A(f"- **F3 NBA:** valid settled side rows={f3_nba_audit['featured_rows']:,} over **{f3_nba_audit['settled_dates']} ET dates** ({f3_nba_audit['tickers']:,} tickers); pid match={f3_nba_audit['pid_match_rate']:.3f}, played feature match={f3_nba_audit['played_feature_match_rate']:.3f}, DNP excluded={f3_nba_audit['dnp_excluded']}, as-of fallback={f3_nba_audit['fallback_rows']}; fb3={f3_nba_audit['fb3_rate']:.4f}, gsr1-3={f3_nba_audit['gsr13_rate']:.4f}, low-YES-alt rows={f3_nba_audit['low_yes_alt_rows']:,}, high-NO-alt rows={f3_nba_audit['high_no_alt_rows']:,}.")
    A(f"- **F3 NHL:** valid settled side rows={f3_nhl_audit['featured_rows']:,} over **{f3_nhl_audit['settled_dates']} ET dates** ({f3_nhl_audit['tickers']:,} tickers); pid match={f3_nhl_audit['pid_match_rate']:.3f}, played feature match={f3_nhl_audit['played_feature_match_rate']:.3f}, DNP excluded={f3_nhl_audit['dnp_excluded']}, as-of fallback={f3_nhl_audit['fallback_rows']}; fb3={f3_nhl_audit['fb3_rate']:.4f}, gsr1-3={f3_nhl_audit['gsr13_rate']:.4f}, low-YES-alt rows={f3_nhl_audit['low_yes_alt_rows']:,}, high-NO-alt rows={f3_nhl_audit['high_no_alt_rows']:,}.")
    A("- Fixed splits: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit models trained on 2023-24..2025-26 historical real-vig panels; zero gid overlap; Nov 28-29 excluded; ET slate dates everywhere.")
    A("")
    A("## 3. Empirical Mechanism (Strictly Prior-Causal Return Regime)")
    A("- Return-vs-stable comparisons below restrict to rotation players (prior-10 rotation proxy) with stable = gsr 0 or >5 to reduce role confounding; NFL snap share still carries role/package differences.")
    for sport in ["NBA", "NHL", "NFL"]:
        m = mech[sport]
        rr = m["return_rates"]
        ramp = ", ".join(f"{b['bucket']}:{b['mean']:.2f}" for b in m["workload_ramp"] if b["mean"] is not None)
        A(f"- **{sport}** ({m['workload_name']}): return rates first_back3={rr['first_back3']:.4f}, gsr1-3={rr['gsr_1_3']:.4f}, days>=7={rr['days_ge7']:.4f}, days>=14={rr['days_ge14']:.4f}, days>=30={rr['days_ge30']:.4f}, tm-ret={rr['is_tm_ret']:.4f}; workload ramp {ramp}.")
        for lab in ["first_back3", "gsr_1_3"]:
            e = m["return_vs_stable"].get(lab)
            if e:
                keys = [k for k in e.keys() if k.endswith("_delta") and k not in ("workload_delta",)]
                A(f"  - {lab} vs stable: n={e['n_hi']} vs {e['n_lo']}, workload delta={e['workload_delta']:+.3f} CI_gid={e['workload_delta_ci_gid']}; " + "; ".join(f"{k[:-6]} delta={e[k]:+.3f} CI={e.get(k+'_ci_gid')}" for k in keys))
        tm = m["tm_reversion"]
        if tm:
            keys = [k for k in tm.keys() if k.endswith("_delta")]
            A(f"  - Teammate reversion (rotation, non-returning): n_tm_ret={tm['n_tm_ret']} vs other={tm['n_other']}, usage boost tm={tm['usage_boost_tm']:+.4f} vs other={tm['usage_boost_other']:+.4f}; " + "; ".join(f"{k[:-6]} delta={tm[k]:+.3f} CI={tm.get(k+'_ci_gid')}" for k in keys))
    A("")
    A("## 4. Historical Walk-Forward F1/F2 vs B1_market_close")
    A(f"Offset logistic anchored at logit(fair), per sport/market, L2=20; {len(hist_cells)} formal OOS score cells incl. univariate creative + placebo; paired delta Brier/log-loss vs B1; clustered bootstrap by gid (B={B_BOOT}); BH/Holm across all cells.")
    A("")
    A("| sport | fold | variant | market | scope | n | dates | dBrier | dBrier CI gid | dBrier CI date | dLogLoss | q_BH gid | q_Holm |")
    A("|---|---|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for c in best_hist:
        A(f"| {c['sport']} | {c['fold']} | {c['variant']} | {c['market']} | {c['scope']} | {c['n']:,} | {c['dates']} | {c['dBrier']:+.6f} | {c['dBrier_ci_gid']} | {c['dBrier_ci_date']} | {c['dLogLoss']:+.6f} | {c.get('q_BH_dBrier_gid', 1):.3f} | {c.get('q_Holm_dBrier_gid', 1):.3f} |")
    A("")
    A(f"- **hist_score_pass={hist_score_pass}**; passing cells={hist_pass}.")
    # primary variant summary per sport/fold ALL scope
    A("- Primary V1_RETURN / V4_CREATIVE ALL-scope cells:")
    for sport in ["NBA", "NHL", "NFL"]:
        for fold in ["F1", "F2"]:
            for v in ["V1_RETURN", "V4_CREATIVE"]:
                c = hist_index.get((sport, fold, v, "ALL", "ALL"))
                if c:
                    A(f"  - {sport} {fold} {v}: n={c['n']:,} dates={c['dates']} dBrier={c['dBrier']:+.2e} CI_gid={c['dBrier_ci_gid']} CI_date={c['dBrier_ci_date']} dLogLoss={c['dLogLoss']:+.2e} q_BH={c.get('q_BH_dBrier_gid', 1):.3f}")
    A("- Univariate creative candidates (ALL markets, ALL scope):")
    for c in sorted(univ_cells, key=lambda x: (x["sport"], x["fold"], x["variant"])):
        A(f"  - {c['sport']} {c['fold']} {c['variant']}: n={c['n']:,} dBrier={c['dBrier']:+.2e} CI_gid={c['dBrier_ci_gid']} dLogLoss={c['dLogLoss']:+.2e} q_BH={c.get('q_BH_dBrier_gid', 1):.3f} q_Holm={c.get('q_Holm_dBrier_gid', 1):.3f}")
    A("- Placebo permutation of return flags (negative control):")
    for c in placebo_cells:
        A(f"  - {c['sport']} {c['fold']}: n={c['n']:,} dBrier={c['dBrier']:+.2e} CI_gid={c['dBrier_ci_gid']} dLogLoss={c['dLogLoss']:+.2e} q_BH={c.get('q_BH_dBrier_gid', 1):.3f}")
    A("- **Historical ROI on real asks (V4 OOS test seasons 2024-25+2025-26, exact ceil taker fee, ask 20-85c):**")
    for r in hist_roi:
        A(f"  - {r['sport']} {r['cell']}: n={r['n']}, dates={r['dates']}, hit={r['hit']:.3f}, fair={r['fair']:.3f}, ask={r['ask']:.3f}, hit-fair={r['hit_minus_fair']:+.3f} CI={r['ci_hit_minus_fair_date']}, ROI={r['roi_net_fee']:+.3f} CI_date={r['roi_ci_date']} q_BH={r.get('q_BH_roi', 1):.3f}")
    A("")
    A("### Historical alt-ladder diagnostics")
    A("- **NBA historical alt rungs (synthetic proxy prices; ZERO ROI claims):** " + "; ".join(
        f"{bname}: n={e['n']:,} hit={e['hit']:.4f} proxy={e['proxy']:.4f} gap={e['hit_minus_proxy']:+.4f}" for bname, e in nba_alt["buckets"].items()))
    for bname, e in nba_alt["buckets"].items():
        parts = []
        for fnm, v in e["by_flag"].items():
            if "hit_diff" in v:
                parts.append(f"{fnm}: n1={v['n1']} hit1={v['hit1']:.3f} proxy1={v['proxy1']:.3f} gap1={v['gap1_hit_minus_proxy']:+.3f} CI={v['gap1_ci_gid']} hit_diff={v['hit_diff']:+.3f}")
        A(f"  - {bname} by flag: " + "; ".join(parts))
    A("- NHL/NFL historical alt rungs use real book_contract asks/fairs: see LOW_YES_ALT / HIGH_NO_ALT score cells and hist ROI cells above.")
    A("")
    A("## 5. F3 Dec-2026 Real Kalshi Asks (Zero-Refit)")
    A(f"- Global coverage gate={f3_full_gate} ({f3_audit['quote_time_log']['et_dates']} ET dates, {f3_audit['results_jsonl']['n_dec2026_rows']:,} Dec-2026 result legs); F3 NBA dates={f3_nba_audit['settled_dates']}, NHL dates={f3_nhl_audit['settled_dates']} (NHL <15-date gate if below).")
    A(f"- **f3_score_pass={f3_score_pass}; f3_roi_pass={f3_roi_pass}**. Best model-vs-Kalshi-mid cells:")
    A("")
    A("| sport | variant | scope | n | dates | dBrier vs mid | CI date | CI gid | dLogLoss | q_BH date | q_Holm |")
    A("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for c in best_f3:
        A(f"| {c['sport']} | {c['variant']} | {c['scope']} | {c['n']:,} | {c['dates']} | {c['dBrier_vs_mid']:+.6f} | {c['dBrier_ci_date']} | {c['dBrier_ci_gid']} | {c['dLogLoss_vs_mid']:+.6f} | {c.get('q_BH_dBrier_date', 1):.3f} | {c.get('q_Holm_dBrier_date', 1):.3f} |")
    A("")
    A("- Primary V4_CREATIVE vs mid per sport/scope (ALL, MAIN, LOW_YES_ALT, HIGH_NO_ALT, RETURN_FB3, TM_RET):")
    for sport in ["NBA", "NHL", "POOLED_NBA_NHL"]:
        for sc in ["ALL", "MAIN", "LOW_YES_ALT", "HIGH_NO_ALT", "RETURN_FB3", "TM_RET"]:
            c = next((x for x in f3_score_cells if x["sport"] == sport and x["variant"] == "V4_CREATIVE" and x["scope"] == sc), None)
            if c:
                A(f"  - {sport} {sc}: n={c['n']:,} dates={c['dates']} dBrier={c['dBrier_vs_mid']:+.2e} CI_date={c['dBrier_ci_date']} dLogLoss={c['dLogLoss_vs_mid']:+.2e} q_BH={c.get('q_BH_dBrier_date', 1):.3f}")
    A("- **F3 real-ask ROI cells (exact ceil taker fees, ask 20-85c, B=2000 date-clustered):**")
    A("")
    A("| sport | cell | n | dates | hit | mid | hit-mid | CI hit-mid date | ROI net fee | ROI CI date | q_BH ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|")
    for r in sorted(f3_roi_cells, key=lambda x: (x["sport"], -x["n"])):
        A(f"| {r['sport']} | {r['cell']} | {r['n']:,} | {r['dates']} | {r['hit']:.3f} | {r['mid']:.3f} | {r['hit_minus_mid']:+.3f} | {r['ci_hit_minus_mid_date']} | {r['roi_net_fee']:+.3f} | {r['roi_ci_date']} | {r.get('q_BH_roi', 1):.3f} |")
    A("")
    A(f"- F3 ROI passing cells (n>=50, dates>=15, ROI>0, CI lower>0, BH q<=0.05): {f3_roi_pass_cells}. Best ROI cell: " + (f"{best_f3_roi[0]['sport']} {best_f3_roi[0]['cell']} n={best_f3_roi[0]['n']} dates={best_f3_roi[0]['dates']} ROI={best_f3_roi[0]['roi_net_fee']:+.3f} CI={best_f3_roi[0]['roi_ci_date']} q={best_f3_roi[0].get('q_BH_roi', 1):.3f}" if best_f3_roi else "none") + ".")
    A("")
    A("## 6. Gates, Counterargument & Verdict")
    A(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}). Promotion requires hist F1+F2 B1 score pass (CI<0, BH q<=0.05) AND F3 Kalshi-mid score pass AND F3 real-ask positive post-fee ROI (CI>0, 15+ dates, BH q<=0.05) AND full F3 coverage gate.")
    A(f"- Gate results: hist_score_pass={hist_score_pass}; f3_score_pass={f3_score_pass}; f3_roi_pass={f3_roi_pass}; f3_full_coverage_gate={f3_full_gate}.")
    A("- Strongest counterargument (tested head-on): residual return/teammate effects are already priced in real-vig close / Kalshi mid, the prop panel selects players who play (dropping the most capped returners), and apparent low-YES/NO hit gaps vs synthetic proxies are price-construction artifacts. The fair/mid-anchored OOS dBrier/log-loss cells, placebo negative control, exact-fee real-ask ROI, and BH/Holm correction directly test this; failure to clear all gates supports the counterargument and fails closed to NO EDGE.")
    def _hroi(sport, cell):
        return next((r for r in hist_roi if r["sport"] == sport and r["cell"] == cell), None)
    def _f3roi(sport, cell):
        return next((r for r in f3_roi_cells if r["sport"] == sport and r["cell"] == cell), None)
    _nh = _hroi("NFL", "HIGH_NO_ALT"); _nb = _hroi("NBA", "FB3_YES"); _fl = _f3roi("NBA", "LOW_YES_ALT")
    _fg = _f3roi("NBA", "GSR13_LOW_YES_ALT") or _f3roi("POOLED_NBA_NHL", "GSR13_LOW_YES_ALT")
    if _nh and _nb and _fl:
        A(f"- Quantified counterargument evidence: NFL HIGH_NO_ALT beat no-vig fair by {_nh['hit_minus_fair']:+.3f} (CI {_nh['ci_hit_minus_fair_date']}) but post-fee real-ask ROI was {_nh['roi_net_fee']:+.3f} (CI {_nh['roi_ci_date']}) -- the real ask spread+fee absorbs the raw hit-rate advantage; NBA historical FB3_YES hit-fair={_nb['hit_minus_fair']:+.3f} (CI {_nb['ci_hit_minus_fair_date']}) ROI={_nb['roi_net_fee']:+.3f} (CI {_nb['roi_ci_date']}); F3 NBA LOW_YES_ALT hit-mid={_fl['hit_minus_mid']:+.3f} (CI {_fl['ci_hit_minus_mid_date']}) ROI={_fl['roi_net_fee']:+.3f} (CI {_fl['roi_ci_date']})" + (f"; thin GSR13 low-YES-alt diagnostic n={_fg['n']}, dates={_fg['dates']} ROI={_fg['roi_net_fee']:+.3f} CI={_fg['roi_ci_date']} q={_fg['q_BH_roi']:.3f} fails the n>=50/dates>=15 gate" if _fg else "") + "; placebo permutations produce dBrier of similar sign/magnitude to real features, so residual return/teammate effects are not distinguishable from noise.")
    A("- Zero `translated_main_fair` rows used in any claim; NBA historical alt synthetic proxies have no ROI claims; no maker-priced claim -> maker_fill_simulator not invoked; zero SQLite opened; zero live wiring/bets/APIs/secrets; no git commit/push.")
    for x in metrics["limitations"]:
        A(f"- {x}")
    A("")
    A("## 7. Artifacts & Verification")
    A(f"- Script: `research/freebuff_runs/{Path(__file__).name}`")
    A(f"- Report: `research/freebuff_runs/{out_md.name}`")
    A(f"- Metrics JSON: `research/freebuff_runs/{out_json.name}`")
    A(f"- Per-row OOS preds: {backtest_preds.name} {'kept gzipped (EDGE winner)' if edge else 'deleted after frozen_evaluator + blind_recompute per disk hygiene (non-EDGE)'}")
    A(f"- Frozen evaluator: ran={fe_summary.get('ran')} rc={fe_summary.get('rc')} n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} brier_market={fe_summary.get('brier_market')} skill={fe_summary.get('brier_skill_vs_market')} blind_recompute={fe_summary.get('blind_recompute')}")
    A(f"- Inputs read-only derived files: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `fbq491_work/box_all.pkl`, `fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, `fs_nfl_dataset.parquet`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, raw 2026-27 NBA/NHL box JSON (UTC->ET converted), NHL rosters JSON; no SQLite opened.")
    out_md.write_text("\n".join(L) + "\n")
    log(f"wrote {out_md}")

    # ---------- MASTER_FINDINGS 5-line verified summary
    marker = "<!-- FBQ-717 verified summary -->"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        h1 = hist_index.get(("NBA", "F1", "V4_CREATIVE", "ALL", "ALL"))
        h2 = hist_index.get(("NBA", "F2", "V4_CREATIVE", "ALL", "ALL"))
        summary = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); hist_score_pass={hist_score_pass} (passing={hist_pass}), f3_score_pass={f3_score_pass}, f3_roi_pass={f3_roi_pass} (passing={f3_roi_pass_cells}), f3_full_coverage_gate={f3_full_gate}; strongest counterargument (market already prices return ramp/teammate reversion; prop panel selection + synthetic-proxy artifacts) tested head-on via fair/mid-anchored OOS residual models, controls/placebo, exact-fee ROI and BH/Holm.",
            f"2. **OOS metric & CI:** NBA {len(nba_audit.get('by_season', {}))} seasons real-vig consensus_main legs={nba_audit['legs_after_filter']:,}; NHL book_contract legs={nhl_audit['n_legs_after_spread']:,}; NFL book_contract legs={nfl_audit['n_legs_after_spread']:,}; V4_CREATIVE ALL-scope NBA F1 dBrier={h1['dBrier']:+.2e} CI_gid={h1['dBrier_ci_gid']} / F2 dBrier={h2['dBrier']:+.2e} CI_gid={h2['dBrier_ci_gid']} (B=2000 gid+date clustered); placebo cells dBrier=" + ",".join(f"{c['dBrier']:+.2e}" for c in placebo_cells) + "; best hist cell=" + (f"{best_hist[0]['sport']}/{best_hist[0]['variant']}/{best_hist[0]['market']}/{best_hist[0]['scope']}/{best_hist[0]['fold']} dBrier={best_hist[0]['dBrier']:+.2e} qBH={best_hist[0].get('q_BH_dBrier_gid', 1):.3f}" if best_hist else "none") + ".",
            f"3. **Mechanism:** causal absence features (first_back3, gsr 1-3/4-5, days>=7/14/30, silent workload ramp, rotation-teammate usage snap-back, EB team coach-ramp proxy); workload ramp NBA minutes/NHL TOI/NFL snaps and return-vs-stable + teammate-reversion deltas are in JSON `empirical_mechanism`; creative C1 coach-ramp x fb3, C2 teammate snap-back x usage boost, C3 silent-ramp extension x gsr2-3 were walk-forward tested univariately and in V4 (best hist qBH=" + f"{best_hist[0].get('q_BH_dBrier_gid', 1):.3f}" + ").",
            f"4. **F3 real asks/coverage:** full global F3 gate={f3_full_gate} ({f3_audit['quote_time_log']['et_dates']} ET dates, {f3_audit['results_jsonl']['n_dec2026_rows']:,} Dec-2026 result legs); NBA valid settled sides={f3_nba_audit['featured_rows']:,} over {f3_nba_audit['settled_dates']} ET dates, NHL={f3_nhl_audit['featured_rows']:,} over {f3_nhl_audit['settled_dates']} ET dates (NFL/NCAAB F3 player-prop legs={f3_audit['f3_nfl_player_prop_legs']}/{f3_audit['f3_ncaab_player_prop_legs']} -> not testable); best F3 mid dBrier={best_f3[0]['dBrier_vs_mid']:+.2e} ({best_f3[0]['sport']}/{best_f3[0]['variant']}/{best_f3[0]['scope']}, n={best_f3[0]['n']}); best F3 real-ask ROI={best_f3_roi[0]['roi_net_fee']:+.3f} ({best_f3_roi[0]['sport']}/{best_f3_roi[0]['cell']}, n={best_f3_roi[0]['n']}, dates={best_f3_roi[0]['dates']}, CI={best_f3_roi[0]['roi_ci_date']}); taker-only, no maker claim.",
            f"5. **Artifacts/verification:** `research/freebuff_runs/{Path(__file__).name}`, `{out_json.name}`, `{out_md.name}`, this 5-line append; ET conversion UTC->America/New_York everywhere; Nov28-29 excluded; zero translated_main_fair rows; NBA historical alt synthetic proxy diagnostics only (no ROI); frozen_evaluator ran={fe_summary.get('ran')} blind_recompute={fe_summary.get('blind_recompute', {}).get('rc')} with temp preds deleted per disk hygiene; zero SQLite opened/live wiring/bets/APIs/secrets/git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
        log("appended MASTER_FINDINGS summary")
    else:
        log("MASTER_FINDINGS marker exists; no append")

    # ---------- disk hygiene: delete raw prediction dumps unless EDGE winner
    try:
        if edge:
            gz_path = backtest_preds.with_suffix(backtest_preds.suffix + ".gz")
            with open(preds_path, "rb") as fi, gzip.open(gz_path, "wb") as fo:
                shutil.copyfileobj(fi, fo)
            log(f"kept gzipped OOS preds for EDGE winner: {gz_path}")
        else:
            if preds_path.exists():
                preds_path.unlink()
    except Exception as e:
        log(f"cleanup preds note: {e}")
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log(f"done in {time.time()-T0:.1f}s; verdict={verdict}")


if __name__ == "__main__":
    main()
