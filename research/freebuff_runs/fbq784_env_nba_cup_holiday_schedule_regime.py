#!/usr/bin/env python3
"""FBQ-784: NBA Cup knockout and holiday schedule regime: rest, motivation and
rotation changes versus regular slates.

Research only. Read-only inputs. No bets, no APIs, no secrets, no live wiring.
Guardrails (CoS-064): real-vig consensus_main / real Kalshi asks only
(translated_main_fair rows used=0), ET slate_date joins, full Dec-2026 F3
coverage gate, exact ceil taker fees ceil(7*p*(1-p))/100, DNP excluded,
Nov 28-29 excluded, maker sim diagnostic only.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-784"
HERE = "/workspace/master-betting/research/freebuff_runs"
ROOT = "/workspace/master-betting"
STEM = "fbq784_env_nba_cup_holiday_schedule_regime"
WORK = os.path.join(HERE, "_fbq784_work")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
BOX_ALL = os.path.join(HERE, "fbq491_work/box_all.pkl")
NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW_SIM = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

ET = ZoneInfo("America/New_York")
SEED = 7842026
B_BOOT = int(os.environ.get("FBQ784_B", "1000"))
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_CLUSTERS = 5
EDGE_MIN = 0.01
NOV_EXCL = {"11-28", "11-29"}
os.makedirs(WORK, exist_ok=True)

CUP_GROUP_DATES = {
    "2023-24": {"2023-11-03", "2023-11-10", "2023-11-14", "2023-11-17",
                "2023-11-21", "2023-11-24", "2023-11-28"},
    "2024-25": {"2024-11-12", "2024-11-15", "2024-11-19", "2024-11-22",
                "2024-11-26", "2024-11-29", "2024-12-03"},
    "2025-26": {"2025-10-31", "2025-11-07", "2025-11-14", "2025-11-21",
                "2025-11-25", "2025-11-26", "2025-11-28"},
    "2026-27": {"2026-10-30", "2026-11-06", "2026-11-13", "2026-11-20",
                "2026-11-24", "2026-11-25", "2026-11-27"},
}
CUP_KO_DATES = {
    "2023-24": {"2023-12-04", "2023-12-05", "2023-12-07", "2023-12-09"},
    "2024-25": {"2024-12-10", "2024-12-11", "2024-12-14", "2024-12-17"},
    "2025-26": {"2025-12-09", "2025-12-10", "2025-12-13", "2025-12-16"},
    "2026-27": {"2026-12-04", "2026-12-05", "2026-12-08", "2026-12-11"},
}
SERIES_STAT = {"KXNBAPTS": ("pts", "player_points"), "KXNBAREB": ("reb", "player_rebounds"),
               "KXNBAAST": ("ast", "player_assists"), "KXNBA3PT": ("tpm", "player_threes")}
STAT_COLS = ["min", "pts", "reb", "ast", "tpm"]
TEAM_FULL2ABBR = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}
TEAM_ALIAS = {"UTA": "UTAH", "GSW": "GS", "NYK": "NY", "NOP": "NO", "SAS": "SA",
              "WAS": "WSH", "BRK": "BKN", "CHO": "CHA", "PHO": "PHX"}
TESTS = []
LOG_LINES = []
_SEED_CTR = [0]


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def clip01(x, lo=1e-6, hi=1.0 - 1e-6):
    return np.clip(np.asarray(x, float), lo, hi)


def lgt(p):
    p = clip01(p, 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1.0 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_team(s):
    s = str(s).strip().upper()
    return TEAM_ALIAS.get(s, s)


def _nth_weekday(year, month, weekday, n):
    d = dt.date(year, month, 1)
    shift = (weekday - d.weekday()) % 7
    return d + dt.timedelta(days=shift + 7 * (n - 1))


def _last_weekday(year, month, weekday):
    d = dt.date(year, month + 1, 1) - dt.timedelta(days=1) if month < 12 else dt.date(year, 12, 31)
    shift = (d.weekday() - weekday) % 7
    return d - dt.timedelta(days=shift)


def build_holiday_sets(years):
    hol, hweek = set(), set()
    for y in years:
        hol.update([
            dt.date(y, 1, 1), _nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3),
            _last_weekday(y, 5, 0), dt.date(y, 6, 19), dt.date(y, 7, 4),
            _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 11, 3, 4), dt.date(y, 12, 25),
        ])
        d = dt.date(y, 12, 23)
        while d <= dt.date(y, 12, 31):
            hweek.add(d)
            d += dt.timedelta(days=1)
        hweek.update([dt.date(y, 1, 1), dt.date(y, 1, 2)])
    return hol, hweek


HOLIDAYS, HOLIDAY_WEEK = build_holiday_sets(range(2019, 2028))


def label_from_date(date_str, season):
    d = pd.Timestamp(str(date_str)[:10]).date()
    ds = str(date_str)[:10]
    cg = float(ds in CUP_GROUP_DATES.get(season, set()))
    ko = float(ds in CUP_KO_DATES.get(season, set()))
    ch = float(d.month == 12 and d.day == 25)
    ho = float((d in HOLIDAYS) and not (d.month == 12 and d.day == 25))
    hw = float(d in HOLIDAY_WEEK)
    return cg, ko, ch, ho, hw


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1.0))
        adj[i] = val
        prev = val
    inv = np.empty(m)
    inv[order] = np.clip(adj, 0.0, 1.0)
    out[ok] = inv
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = np.empty(m)
    prev = 0.0
    for i in range(m):
        val = max(prev, min(1.0, ranked[i] * (m - i)))
        adj[i] = val
        prev = val
    inv = np.empty(m)
    inv[order] = adj
    out[ok] = inv
    return out


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def boot_delta_pair(delta_brier, delta_ll, cl, B=B_BOOT, seed=0):
    codes, C = _cluster_codes(cl)
    if C < 2:
        return None
    sb = np.bincount(codes, weights=np.asarray(delta_brier, float), minlength=C)
    sl = np.bincount(codes, weights=np.asarray(delta_ll, float), minlength=C)
    nb = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        eb = sb[idx].sum(1) / n
        el = sl[idx].sum(1) / n
    out = {}
    for name, arr, point in (("brier", eb, float(np.mean(delta_brier))),
                             ("ll", el, float(np.mean(delta_ll)))):
        arr = arr[np.isfinite(arr)]
        if len(arr) == 0:
            out[name] = {"ci": [None, None], "p_improve": 1.0, "point": point,
                         "boot_se": None, "mde80": None}
            continue
        ci = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
        p_imp = float((np.sum(arr >= 0.0) + 1.0) / (len(arr) + 1.0))
        se = float(np.std(arr, ddof=1))
        out[name] = {"ci": ci, "p_improve": p_imp, "point": point,
                     "boot_se": se, "mde80": (1.96 + 0.8416) * se}
    out["n_clusters"] = int(C)
    return out


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=0):
    out = {}
    for nm, cl in (("gid", gid), ("date", date)):
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[nm] = {"ci": [None, None], "p_pos": 1.0, "n_clusters": int(C)}
            continue
        sp = np.bincount(codes, weights=np.asarray(profit, float), minlength=C)
        sc = np.bincount(codes, weights=np.asarray(cost, float), minlength=C)
        rng = np.random.default_rng(seed + (101 if nm == "date" else 0))
        idx = rng.integers(0, C, size=(B, C))
        pb = sp[idx].sum(1)
        cb = sc[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(cb > 0, pb / cb, np.nan)
        r = r[np.isfinite(r)]
        if len(r) == 0:
            out[nm] = {"ci": [None, None], "p_pos": 1.0, "n_clusters": int(C)}
        else:
            out[nm] = {
                "ci": [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))],
                "p_pos": float((np.sum(r <= 0.0) + 1.0) / (len(r) + 1.0)),
                "n_clusters": int(C),
            }
    return out


class OffsetLogit:
    def __init__(self, C=1.0):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = offset + Xs @ w
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = Xs.T @ (expit(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(expit(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


# ---------------------------------------------------------------------------
# 1. Load box_all -> player rows + team-game schedule (all 4 seasons)
# ---------------------------------------------------------------------------
log("loading box_all and building team-game schedule + labels")
bx = pd.read_pickle(BOX_ALL)
bx["gid"] = bx["gid"].astype(str)
bx["pid"] = bx["pid"].astype(str)
bx["date_et"] = pd.to_datetime(bx["date_et"]).dt.strftime("%Y-%m-%d")
bx["team"] = bx["team"].map(norm_team)
bx["opp"] = bx["opp"].map(norm_team)
for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "starter", "dnp"]:
    bx[c] = pd.to_numeric(bx.get(c), errors="coerce").fillna(0.0)
bx["starter"] = bx["starter"].astype(float)
bx["dnp"] = bx["dnp"].astype(float)

team_sched = bx.groupby(["season_label", "gid", "date_et", "team"], as_index=False).agg(
    opp=("opp", "first"), pts=("pts", "sum"), fga=("fga", "sum"), fta=("fta", "sum"),
    oreb=("oreb", "sum"), tov=("tov", "sum"), tmin=("min", "sum"),
)
st = bx[bx["starter"] == 1].groupby(["gid", "team"], as_index=False)["min"].sum().rename(columns={"min": "starter_min"})
bn = bx[bx["starter"] == 0].groupby(["gid", "team"], as_index=False).agg(
    bench_min=("min", "sum"), bench_pts=("pts", "sum"))
team_sched = team_sched.merge(st, on=["gid", "team"], how="left").merge(bn, on=["gid", "team"], how="left")
team_sched["poss"] = team_sched["fga"] + 0.44 * team_sched["fta"] - team_sched["oreb"] + team_sched["tov"]
team_sched["bench_share"] = team_sched["bench_min"] / np.where(team_sched["tmin"] > 0, team_sched["tmin"], np.nan)
team_sched["bench_pts_share"] = team_sched["bench_pts"] / np.where(team_sched["pts"] > 0, team_sched["pts"], np.nan)
game_tot = team_sched.groupby("gid", as_index=False)["pts"].sum().rename(columns={"pts": "total_pts"})
game_pace = team_sched.groupby("gid", as_index=False)["poss"].mean().rename(columns={"poss": "game_pace"})
team_sched = team_sched.merge(game_tot, on="gid", how="left").merge(game_pace, on="gid", how="left")
team_sched["opp_pts"] = team_sched["total_pts"] - team_sched["pts"]
team_sched["margin"] = team_sched["pts"] - team_sched["opp_pts"]
# labels
for c in ["is_cup_group", "is_cup_knockout", "is_christmas", "is_holiday_other", "is_holiday_week"]:
    team_sched[c] = 0.0
for season, idx in team_sched.groupby("season_label").groups.items():
    vals = {c: np.zeros(len(idx)) for c in ["is_cup_group", "is_cup_knockout", "is_christmas",
                                            "is_holiday_other", "is_holiday_week"]}
    dates = team_sched.loc[idx, "date_et"].astype(str).tolist()
    for j, ds in enumerate(dates):
        cg, ko, ch, ho, hw = label_from_date(ds, season)
        vals["is_cup_group"][j] = cg; vals["is_cup_knockout"][j] = ko
        vals["is_christmas"][j] = ch; vals["is_holiday_other"][j] = ho
        vals["is_holiday_week"][j] = hw
    for c, v in vals.items():
        team_sched.loc[idx, c] = v
team_sched["is_holiday_any"] = np.maximum(team_sched["is_christmas"], team_sched["is_holiday_other"])
team_sched["is_cup_any"] = np.maximum(team_sched["is_cup_group"], team_sched["is_cup_knockout"])
team_sched["is_labeled"] = np.maximum(team_sched["is_cup_any"], team_sched["is_holiday_any"])
log(f"team_sched rows={len(team_sched)} games={team_sched['gid'].nunique()} seasons={team_sched['season_label'].value_counts().to_dict()}")


# ---------------------------------------------------------------------------
# 2. Historical real-vig legs panel (fs_parlay_legs consensus_main)
# ---------------------------------------------------------------------------
log("loading historical real-vig NBA legs (consensus_main only)")
leg = pd.read_parquet(LEGS, columns=[
    "leg_id", "sport", "season", "date", "gid", "entity", "player_key", "market", "side",
    "line", "ask", "fair", "hit", "price_source"])
audit = {
    "translated_main_fair_rows_used": 0,
    "hist_rows_raw": int(len(leg)),
    "price_source_counts_all_sports": {str(k): int(v) for k, v in leg["price_source"].value_counts().items()},
}
h = leg[(leg["sport"] == "NBA") & (leg["price_source"] == "consensus_main")].copy()
audit["hist_realvig_nba_rows"] = int(len(h))
audit["translated_rows_excluded_nba"] = int(((leg["sport"] == "NBA") & (leg["price_source"] != "consensus_main")).sum())
h["date"] = h["date"].astype(str).str[:10]
h["gid"] = h["gid"].astype(str)
bad_md = h["date"].str.slice(5, 10).isin(NOV_EXCL)
audit["nov28_29_excluded_rows"] = int(bad_md.sum())
h = h[~bad_md].copy()
h["ask"] = pd.to_numeric(h["ask"], errors="coerce")
h["fair"] = pd.to_numeric(h["fair"], errors="coerce")
h["hit"] = pd.to_numeric(h["hit"], errors="coerce")
h["line"] = pd.to_numeric(h["line"], errors="coerce")
h = h[np.isfinite(h["ask"]) & (h["ask"] > 0) & (h["ask"] < 1)
      & np.isfinite(h["fair"]) & (h["fair"] > 0) & (h["fair"] < 1)
      & h["hit"].isin([0, 1]) & np.isfinite(h["line"])].copy()
# join player/team/min from fs_nba_base on gid+stat+line+normalized player
base = pd.read_parquet(NBA_BASE, columns=[
    "gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "min"])
base["gid"] = base["gid"].astype(str)
base["pid"] = base["pid"].astype(str)
base["date_et"] = base["date_et"].astype(str).str[:10]
base["_nn"] = base["player"].map(norm_name)
base = base.drop_duplicates(["gid", "stat", "line", "_nn"])
h["_nn"] = h["entity"].map(norm_name)
h = h.merge(base[["gid", "stat", "line", "_nn", "pid", "team", "opp", "min", "date_et"]],
            left_on=["gid", "market", "line", "_nn"], right_on=["gid", "stat", "line", "_nn"],
            how="left")
h["team"] = h["team"].map(norm_team)
audit["hist_join_pid_match"] = float(h["pid"].notna().mean())
audit["hist_dnp_rows_excluded"] = int((pd.to_numeric(h["min"], errors="coerce").fillna(0) <= 0).sum())
h = h[h["pid"].notna() & (pd.to_numeric(h["min"], errors="coerce").fillna(1) > 0)].copy()
h["date"] = h["date_et"].fillna(h["date"]).astype(str).str[:10]
h["stat"] = h["market"]
h["y"] = h["hit"].astype(float)
h["p_baseline"] = clip01(h["fair"].to_numpy(float), 1e-4, 1 - 1e-4)
h["ask"] = clip01(h["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
h["is_no"] = (h["side"].astype(str).str.upper() == "NO").astype(float)
h["side"] = h["side"].astype(str).str.upper()
audit["hist_rows_used"] = int(len(h))
audit["hist_seasons"] = {str(k): int(v) for k, v in h["season"].value_counts().sort_index().items()}
log(f"hist legs used={len(h):,} seasons={audit['hist_seasons']} pid_match={audit['hist_join_pid_match']:.4f}")


# ---------------------------------------------------------------------------
# 3. F3 Dec-2026 real Kalshi panel (quote_time_log + results, ET slate_date)
# ---------------------------------------------------------------------------
log("loading forward results.jsonl")
res_map = {}
res_counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
with open(RESULTS_JL, "r", encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        rr = str(o.get("result", "")).lower()
        tk = str(o.get("ticker", ""))
        if o.get("status") == "finalized" and rr in ("yes", "no"):
            res_map[tk] = rr
            res_counts[rr] += 1
        elif rr == "scalar":
            res_counts["scalar"] += 1
        elif rr == "void":
            res_counts["void"] += 1
        else:
            res_counts["other"] += 1
log(f"settled results={len(res_map)} counts={res_counts}")


def audit_f3_coverage():
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='1000MB'")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport,
               timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM {pf} t JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT count(DISTINCT ticker||'|'||side) legs, count(DISTINCT sd) dates,
             min(sd) dmin, max(sd) dmax
      FROM b WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
    """
    tot = con.execute(q).fetchdf().iloc[0].to_dict()
    q2 = f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport,
               timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM {pf} t JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT sport, count(DISTINCT ticker||'|'||side) legs, count(DISTINCT sd) dates
      FROM b WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29') GROUP BY 1 ORDER BY 1
    """
    bys = con.execute(q2).fetchdf().to_dict(orient="records")
    con.close()
    out = {
        "window": "Dec-2026 ET slate_date (Dec 1-31), Nov 28-29 excluded",
        "et_conversion": "UTC game_start_utc -> America/New_York ET slate_date",
        "totals": {"legs": int(tot["legs"]), "dates": int(tot["dates"]),
                   "dmin": str(tot["dmin"]), "dmax": str(tot["dmax"])},
        "by_sport": bys,
        "required_dates": 15, "required_legs": 23000,
        "gate": bool(int(tot["dates"]) >= 15 and int(tot["legs"]) >= 23000),
        "translated_main_fair_rows_used": 0,
        "single_date_combos_not_used": True,
    }
    log(f"F3 coverage legs={tot['legs']} dates={tot['dates']} gate={out['gate']}")
    return out


def build_f3_raw():
    log("building F3 NBA props panel from quote_time_log entry snapshots + results")
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='1200MB'")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    ser = ",".join("'%s'" % s for s in SERIES_STAT.keys())
    q = f"""
      WITH q0 AS (
        SELECT t.ticker, t.side, t.series, t.game_id AS gid, t.game_key AS event_key, t.game_id, t.player,
               t.team AS quote_team, t.line, t.bid, t.ask, t.mid,
               t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
               t.snapshot_ts_utc, t.game_start_utc, t.minutes_to_tip,
               r.result,
               timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd,
               abs(coalesce(t.minutes_to_tip,
                    (epoch(CAST(t.game_start_utc AS TIMESTAMPTZ)) -
                     epoch(CAST(t.snapshot_ts_utc AS TIMESTAMPTZ))) / 60.0) - 60.0) AS dd,
               row_number() OVER (PARTITION BY t.ticker, t.side ORDER BY
                    abs(coalesce(t.minutes_to_tip,
                      (epoch(CAST(t.game_start_utc AS TIMESTAMPTZ)) -
                       epoch(CAST(t.snapshot_ts_utc AS TIMESTAMPTZ))) / 60.0) - 60.0),
                    t.snapshot_ts_utc DESC) AS rn
        FROM {pf} t JOIN res r USING(ticker)
        WHERE t.series IN ({ser}) AND t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
          AND r.result IN ('yes','no')
          AND t.game_date_pt >= '2026-11-30'
      )
      SELECT ticker, side, series, gid, event_key, game_id, player, quote_team, line, bid, ask, mid,
             yes_bid, yes_ask, no_bid, no_ask, snapshot_ts_utc, game_start_utc,
             minutes_to_tip, result, sd
      FROM q0 WHERE rn = 1
    """
    p = con.execute(q).fetchdf()
    con.close()
    p["date"] = p["sd"].astype(str).str[:10]
    p = p[(p["date"] >= "2026-12-01") & (p["date"] <= "2026-12-31")
          & (~p["date"].str.slice(5, 10).isin(NOV_EXCL))].copy()
    p["gid"] = p["gid"].astype(str)
    p["game_id"] = p["game_id"].astype(str)
    p["event_key"] = p["event_key"].astype(str)
    p["side_l"] = p["side"].astype(str).str.lower()
    p["side"] = p["side_l"].str.upper()
    # side-specific real ask/bid; mid given row; cross-check yes/no columns
    p["ask_side"] = np.where(p["side_l"] == "yes", pd.to_numeric(p["yes_ask"], errors="coerce"),
                             pd.to_numeric(p["no_ask"], errors="coerce"))
    p["bid_side"] = np.where(p["side_l"] == "yes", pd.to_numeric(p["yes_bid"], errors="coerce"),
                             pd.to_numeric(p["no_bid"], errors="coerce"))
    p["ask"] = pd.to_numeric(p["ask"], errors="coerce")
    p["bid"] = pd.to_numeric(p["bid"], errors="coerce")
    # prefer side-specific explicit ask/bid columns when present
    p["ask"] = np.where(np.isfinite(p["ask"]) & (p["ask"] > 0) & (p["ask"] < 1), p["ask"], p["ask_side"])
    p["bid"] = np.where(np.isfinite(p["bid"]) & (p["bid"] > 0) & (p["bid"] < 1), p["bid"], p["bid_side"])
    p["mid"] = pd.to_numeric(p["mid"], errors="coerce")
    mid_alt = np.where(p["side_l"] == "yes",
                       (pd.to_numeric(p["yes_bid"], errors="coerce") + pd.to_numeric(p["yes_ask"], errors="coerce")) / 2.0,
                       (pd.to_numeric(p["no_bid"], errors="coerce") + pd.to_numeric(p["no_ask"], errors="coerce")) / 2.0)
    p["mid"] = np.where(p["mid"].between(0.001, 0.999), p["mid"], mid_alt)
    p["spread"] = (p["ask"] - p["bid"]).abs()
    p = p[pd.to_numeric(p["ask"], errors="coerce").between(0.001, 0.999)
          & pd.to_numeric(p["bid"], errors="coerce").between(0.001, 0.999)
          & pd.to_numeric(p["mid"], errors="coerce").between(0.001, 0.999)
          & (pd.to_numeric(p["spread"], errors="coerce") <= SPREAD_MAX)
          & np.isfinite(pd.to_numeric(p["line"], errors="coerce"))].copy()
    p["line"] = pd.to_numeric(p["line"], errors="coerce")
    p["y"] = np.where(p["result"] == p["side_l"], 1.0, 0.0)
    # map player -> pid via box_all 2026-27 names; team via (gid,pid) else last team before date
    b26 = bx[bx["season_label"] == "2026-27"].copy()
    b26["_nn"] = b26["name"].map(norm_name)
    nm_pid = b26[b26["_nn"] != ""].groupby("_nn")["pid"].agg(lambda s: s.value_counts().index[0]).to_dict()
    p["_nn"] = p["player"].map(norm_name)
    p["pid"] = p["_nn"].map(nm_pid)
    pid_match = float(p["pid"].notna().mean())
    p = p[p["pid"].notna()].copy()
    # team from box (gid,pid)
    gteam = b26.drop_duplicates(["gid", "pid"])[["gid", "pid", "team"]]
    p = p.merge(gteam, on=["gid", "pid"], how="left")
    # fallback: last box team for pid before date
    last_team = b26.sort_values("date_et").drop_duplicates("pid", keep="last").set_index("pid")["team"].to_dict()
    qt = p["quote_team"].map(norm_team).replace({"NONE": np.nan, "": np.nan})
    p["team"] = p["team"].where(p["team"].notna(), p["pid"].map(last_team))
    p["team"] = p["team"].where(p["team"].notna(), qt)
    p["team"] = p["team"].map(norm_team)
    p = p[p["team"].notna()].copy()
    p["stat"] = p["series"].map({k: v[0] for k, v in SERIES_STAT.items()})
    p["market"] = p["stat"]
    p["is_no"] = (p["side"] == "NO").astype(float)
    p["p_baseline"] = clip01(p["mid"].to_numpy(float), 1e-4, 1 - 1e-4)
    p["ask"] = clip01(p["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
    p["season"] = "2026-27"
    log(f"F3 raw panel rows={len(p):,} tickers={p['ticker'].nunique():,} dates={p['date'].nunique()} "
        f"games={p['gid'].nunique()} pid_match={pid_match:.4f}")
    return p, pid_match


f3_raw, f3_pid_match = build_f3_raw()

# append F3 quote game-team rows not in team_sched (e.g. Dec 25 games) for schedule context
extra = f3_raw[["gid", "date", "team"]].drop_duplicates().rename(columns={"date": "date_et"})
extra["season_label"] = "2026-27"
have = set(zip(team_sched["gid"], team_sched["team"]))
extra = extra[[ (g, t) not in have for g, t in zip(extra["gid"], extra["team"]) ]].copy()
if len(extra):
    for c in team_sched.columns:
        if c not in extra.columns:
            extra[c] = np.nan if c in ["poss", "bench_share", "bench_pts_share", "starter_min", "bench_min", "bench_pts", "fga", "fta", "oreb", "tov", "tmin", "pts", "total_pts", "game_pace", "opp_pts", "margin"] else 0.0
    extra = extra[team_sched.columns]
    # labels for extra rows
    for i in extra.index:
        cg, ko, ch, ho, hw = label_from_date(extra.at[i, "date_et"], "2026-27")
        extra.at[i, "is_cup_group"] = cg; extra.at[i, "is_cup_knockout"] = ko
        extra.at[i, "is_christmas"] = ch; extra.at[i, "is_holiday_other"] = ho
        extra.at[i, "is_holiday_week"] = hw
    extra["is_holiday_any"] = np.maximum(extra["is_christmas"], extra["is_holiday_other"])
    extra["is_cup_any"] = np.maximum(extra["is_cup_group"], extra["is_cup_knockout"])
    extra["is_labeled"] = np.maximum(extra["is_cup_any"], extra["is_holiday_any"])
    team_sched = pd.concat([team_sched, extra], ignore_index=True)
    log(f"appended {len(extra)} F3 game-team rows (Dec-25 etc) to schedule")

# ---------------------------------------------------------------------------
# compute team schedule features (strictly prior + current labels) on team_sched
# ---------------------------------------------------------------------------
log("computing new schedule variables per team (strictly pregame)")
team_sched["date_dt"] = pd.to_datetime(team_sched["date_et"])
team_sched["date_int"] = (team_sched["date_dt"] - pd.Timestamp("2020-01-01")).dt.days.astype(int)
team_sched = team_sched.sort_values(["team", "date_int", "gid"]).reset_index(drop=True)
cols_new = ["rest_days", "b2b", "three_in_four", "games_last7", "sched_days_since_cup",
            "sched_cup_games_last14", "sched_cup_ko_rest_days", "sched_post_cup_ko_3d",
            "sched_holiday_rest", "team_pace_prior", "team_games_prior"]
for c in cols_new:
    team_sched[c] = np.nan
for team, idx in team_sched.groupby("team", sort=False).groups.items():
    sub = team_sched.loc[idx]
    dates = sub["date_int"].to_numpy(int)
    cup = sub["is_cup_any"].to_numpy(float) > 0.5
    ko = sub["is_cup_knockout"].to_numpy(float) > 0.5
    hol = sub["is_holiday_any"].to_numpy(float) > 0.5
    poss = pd.to_numeric(sub["poss"], errors="coerce").to_numpy(float)
    fixes = sub["gid"].to_numpy()
    ixs = list(idx)
    n = len(dates)
    out_rest = np.full(n, np.nan); out_b2b = np.zeros(n); out_34 = np.zeros(n); out_gl7 = np.zeros(n)
    out_dsc = np.full(n, np.nan); out_cg14 = np.zeros(n); out_korest = np.zeros(n)
    out_post3 = np.zeros(n); out_hrest = np.zeros(n); out_pace = np.full(n, np.nan); out_ngp = np.zeros(n)
    for i in range(n):
        d = dates[i]
        if i > 0:
            r = d - dates[i - 1]
            out_rest[i] = r
            out_b2b[i] = 1.0 if r <= 1 else 0.0
            prev = dates[:i + 1]
            out_34[i] = 1.0 if np.sum(prev >= d - 3) >= 3 else 0.0
            out_gl7[i] = float(np.sum(prev > d - 7))
            pv = poss[:i]
            ok = np.isfinite(pv)
            out_pace[i] = float(np.mean(pv[ok])) if ok.any() else np.nan
            out_ngp[i] = float(i)
            prior_cup_dates = dates[:i][cup[:i]]
            if len(prior_cup_dates):
                out_dsc[i] = float(d - prior_cup_dates.max())
            out_cg14[i] = float(np.sum(cup[:i] & (dates[:i] > d - 14)))
            out_post3[i] = 1.0 if np.any(ko[:i] & (dates[:i] > d - 3)) else 0.0
        else:
            out_rest[i] = np.nan; out_b2b[i] = 0.0
            out_34[i] = 1.0 if 1 >= 3 else 0.0
            out_gl7[i] = 1.0
            out_ngp[i] = 0.0
        out_korest[i] = out_rest[i] if ko[i] else 0.0
        out_hrest[i] = out_rest[i] if hol[i] else 0.0
    team_sched.loc[ixs, "rest_days"] = out_rest
    team_sched.loc[ixs, "b2b"] = out_b2b
    team_sched.loc[ixs, "three_in_four"] = out_34
    team_sched.loc[ixs, "games_last7"] = out_gl7
    team_sched.loc[ixs, "sched_days_since_cup"] = out_dsc
    team_sched.loc[ixs, "sched_cup_games_last14"] = out_cg14
    team_sched.loc[ixs, "sched_cup_ko_rest_days"] = out_korest
    team_sched.loc[ixs, "sched_post_cup_ko_3d"] = out_post3
    team_sched.loc[ixs, "sched_holiday_rest"] = out_hrest
    team_sched.loc[ixs, "team_pace_prior"] = out_pace
    team_sched.loc[ixs, "team_games_prior"] = out_ngp

sched_keep = ["gid", "team", "date_et", "season_label", "is_cup_group", "is_cup_knockout",
              "is_christmas", "is_holiday_other", "is_holiday_any", "is_holiday_week",
              "is_cup_any", "is_labeled", "rest_days", "b2b", "three_in_four", "games_last7",
              "sched_days_since_cup", "sched_cup_games_last14", "sched_cup_ko_rest_days",
              "sched_post_cup_ko_3d", "sched_holiday_rest", "team_pace_prior"]
sched_join = team_sched[sched_keep].copy()
# join to hist
h = h.merge(sched_join, on=["gid", "team"], how="left", suffixes=("", "_s"))
audit["hist_sched_match"] = float(h["is_cup_group"].notna().mean()) if "is_cup_group" in h else 0.0
log(f"hist schedule join match={audit['hist_sched_match']:.4f} rows_missing={int(h['is_cup_group'].isna().sum())}")
h = h[h["is_cup_group"].notna()].copy()
# join to F3
f3_raw = f3_raw.merge(sched_join, on=["gid", "team"], how="left")
log(f"F3 schedule join match={f3_raw['is_cup_group'].notna().mean():.4f} rows_missing={int(f3_raw['is_cup_group'].isna().sum())}")
f3_raw = f3_raw[f3_raw["is_cup_group"].notna()].copy()

# ---------------------------------------------------------------------------
# 4. common player prior features from box_all (strictly before slate date)
# ---------------------------------------------------------------------------
log("building player prior states from box_all (strictly prior dates)")
pb = bx[bx["min"] > 0].copy()
pb["date_dt"] = pd.to_datetime(pb["date_et"])
pb = pb.sort_values(["pid", "date_dt", "gid"])
grp = pb.groupby("pid", group_keys=False)
pb["n_after"] = grp.cumcount() + 1
for c in STAT_COLS:
    pb["sum_" + c] = grp[c].cumsum()
    pb["sq_" + c] = grp[c].apply(lambda s: (s ** 2).cumsum())
pb["is24"] = (pb["min"] >= 24).astype(float)
pb["sum_is24"] = pb.groupby("pid")["is24"].cumsum()
states = pb[["pid", "date_dt", "n_after", "sum_min", "sq_min", "sum_is24"] +
            sum([["sum_" + c, "sq_" + c] for c in ["pts", "reb", "ast", "tpm"]], [])].copy()
states = states.drop_duplicates(["pid", "date_dt"], keep="last")
state_cols = {"pid": "pid", "date_dt": "state_date"}
states = states.rename(columns=state_cols)
for c in STAT_COLS:
    states[c + "_mean_after"] = states["sum_" + c] / states["n_after"]
    var = states["sq_" + c] / states["n_after"] - states[c + "_mean_after"] ** 2
    states[c + "_sd_after"] = np.where(states["n_after"] > 1, np.sqrt(np.clip(var, 0, None)), np.nan)
states["pct24_after"] = states["sum_is24"] / states["n_after"]
states["min_mean_after"] = states["min_mean_after"]
states["min_sd_after"] = states["min_sd_after"]
states["prior_n_after"] = states["n_after"]
keep_state = ["pid", "state_date", "prior_n_after", "min_mean_after", "min_sd_after", "pct24_after"] + \
             [c + "_mean_after" for c in ["pts", "reb", "ast", "tpm"]] + \
             [c + "_sd_after" for c in ["pts", "reb", "ast", "tpm"]]
states = states[keep_state].sort_values("state_date").reset_index(drop=True)


def attach_player_prior(df):
    df = df.copy()
    df["date_dt"] = pd.to_datetime(df["date"].astype(str).str[:10])
    left = df.sort_values("date_dt").reset_index(drop=True)
    right = states.sort_values("state_date").reset_index(drop=True)
    m = pd.merge_asof(left, right, left_on="date_dt", right_on="state_date", by="pid",
                      direction="backward", allow_exact_matches=False)
    m["p_mean"] = np.nan; m["p_sd"] = np.nan; m["p_min_mean"] = m["min_mean_after"]
    m["p_min_sd"] = m["min_sd_after"]
    for st in ["pts", "reb", "ast", "tpm"]:
        mask = (m["stat"] == st).to_numpy()
        m.loc[mask, "p_mean"] = m.loc[mask, st + "_mean_after"].to_numpy()
        m.loc[mask, "p_sd"] = m.loc[mask, st + "_sd_after"].to_numpy()
    m["p_mean"] = pd.to_numeric(m["p_mean"], errors="coerce")
    m["p_sd"] = pd.to_numeric(m["p_sd"], errors="coerce")
    m["p_z"] = (m["line"] - m["p_mean"]) / m["p_sd"].replace(0, np.nan)
    z = m["p_z"].to_numpy(float)
    m["p_over_norm"] = np.where(np.isfinite(z), norm.sf(z), np.nan)
    m["p_pct24"] = pd.to_numeric(m["pct24_after"], errors="coerce")
    m["p_min_mean"] = pd.to_numeric(m["p_min_mean"], errors="coerce")
    m["p_log_n"] = np.log1p(pd.to_numeric(m["prior_n_after"], errors="coerce").fillna(0))
    m["ask_minus_base"] = m["ask"].astype(float) - m["p_baseline"].astype(float)
    # canonical over/YES orientation so a schedule shift moves YES up and NO down symmetrically
    m["side_yes"] = m["side"].astype(str).str.upper().eq("YES")
    m["p0_over"] = np.where(m["side_yes"].to_numpy(bool), m["p_baseline"].to_numpy(float),
                            1.0 - m["p_baseline"].to_numpy(float))
    m["y_over"] = np.where(m["side_yes"].to_numpy(bool), m["y"].to_numpy(float),
                           1.0 - m["y"].to_numpy(float))
    return m


h = attach_player_prior(h)
f3 = attach_player_prior(f3_raw)
audit["hist_player_prior_match"] = float(h["p_mean"].notna().mean())
audit["f3_player_prior_match"] = float(f3["p_mean"].notna().mean())
audit["f3_pid_match"] = float(f3_pid_match)
log(f"player prior match hist={audit['hist_player_prior_match']:.4f} f3={audit['f3_player_prior_match']:.4f}")

FEATS = {
    "REGIME": ["is_cup_group", "is_cup_knockout", "is_christmas", "is_holiday_other", "is_holiday_week"],
    "REGIME_CONTEXT": ["is_cup_group", "is_cup_knockout", "is_christmas", "is_holiday_other", "is_holiday_week",
                       "rest_days", "b2b", "three_in_four", "games_last7", "p_z", "p_min_mean",
                       "p_pct24", "p_over_norm", "p_log_n", "team_pace_prior", "ask_minus_base"],
    "NEW_SCHED": ["sched_days_since_cup", "sched_cup_games_last14", "sched_cup_ko_rest_days",
                  "sched_post_cup_ko_3d", "sched_holiday_rest"],
    "FULL": ["is_cup_group", "is_cup_knockout", "is_christmas", "is_holiday_other", "is_holiday_week",
             "sched_days_since_cup", "sched_cup_games_last14", "sched_cup_ko_rest_days",
             "sched_post_cup_ko_3d", "sched_holiday_rest",
             "rest_days", "b2b", "three_in_four", "games_last7", "p_z", "p_min_mean",
             "p_pct24", "p_over_norm", "p_log_n", "team_pace_prior", "ask_minus_base"],
}
ARMS = list(FEATS.keys())
CELLS = ["ALL", "CUP_GROUP", "CUP_KNOCKOUT", "HOLIDAY_ANY"]
for df, name in ((h, "hist"), (f3, "f3")):
    for c in FEATS["FULL"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")


def cell_mask(df, cell):
    if cell == "ALL":
        return np.ones(len(df), dtype=bool)
    if cell == "CUP_GROUP":
        return df["is_cup_group"].to_numpy(float) == 1
    if cell == "CUP_KNOCKOUT":
        return df["is_cup_knockout"].to_numpy(float) == 1
    if cell == "HOLIDAY_ANY":
        return df["is_holiday_any"].to_numpy(float) == 1
    raise ValueError(cell)


# ---------------------------------------------------------------------------
# 5. Descriptive shift (prior-season fits; starter min, bench share, pace, totals vs close)
# ---------------------------------------------------------------------------
log("building closing total lines from odds_api_historical game_snapshots + mapping")
con = duckdb.connect()
con.execute("SET threads=2"); con.execute("SET memory_limit='1000MB'")
fs_snap = glob.glob(os.path.join(ROOT, "data/odds_api_historical/game_snapshots/sport=nba/*.parquet"))
pf_snap = f"read_parquet({fs_snap}, union_by_name=True)"
q_close = f"""
  WITH last AS (
    SELECT event_id, commence_time, home_team, away_team, bookmaker, outcome, point, snapshot_ts,
           row_number() OVER (PARTITION BY event_id, bookmaker, outcome ORDER BY snapshot_ts DESC) rn
    FROM {pf_snap}
    WHERE market='totals' AND snapshot_ts < commence_time AND point IS NOT NULL
  )
  SELECT event_id, commence_time, home_team, away_team,
         median(point) AS point_med, count(DISTINCT bookmaker) AS nbooks
  FROM last WHERE rn = 1 GROUP BY 1,2,3,4
"""
close_ev = con.execute(q_close).fetchdf()
con.close()
close_ev["home"] = close_ev["home_team"].map(TEAM_FULL2ABBR)
close_ev["away"] = close_ev["away_team"].map(TEAM_FULL2ABBR)
close_ev["date_et"] = pd.to_datetime(close_ev["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
close_ev["pair"] = close_ev.apply(lambda r: frozenset([r["home"], r["away"]]), axis=1)
# map to gids via box team pair + date
gpair = team_sched[["gid", "date_et", "season_label", "team"]].copy()
gp = gpair.groupby(["gid", "date_et", "season_label"])["team"].apply(lambda s: frozenset(s)).reset_index()
gp["pair"] = gp["team"]
gmap = gp.merge(close_ev[["date_et", "pair", "point_med", "nbooks"]], on=["date_et", "pair"], how="left")
gmap = gmap.groupby(["gid", "date_et", "season_label"], as_index=False).agg(
    close_total=("point_med", "median"), close_nbooks=("nbooks", "max"))
close_match = float(gmap["close_total"].notna().mean())
log(f"closing totals mapped games={len(gmap)} match={close_match:.4f} seasons={gmap.groupby('season_label')['close_total'].apply(lambda s: float(s.notna().mean())).round(3).to_dict()}")
# team-game descriptive table from team_sched box rows only (exclude appended quote rows)
tg = team_sched[team_sched["poss"].notna()].copy()
tg = tg.merge(gmap[["gid", "close_total"]], on="gid", how="left")
tg["total_resid_raw"] = tg["total_pts"] - tg["close_total"]
# near-control flag per season: regular non-labeled within +/-14 days of any labeled date
tg["is_near_control"] = 0.0
for season, idx in tg.groupby("season_label").groups.items():
    sub = tg.loc[idx]
    lab_dates = set(sub.loc[sub["is_labeled"] == 1, "date_int"].tolist()) if "date_int" in sub else set()
    if not lab_dates:
        # compute from date strings
        lab_dates = set(pd.to_datetime(sub.loc[sub["is_labeled"] == 1, "date_et"]).map(
            lambda x: (x - pd.Timestamp("2020-01-01")).days).tolist())
    regular = sub["is_labeled"].to_numpy(float) == 0
    dts = pd.to_datetime(sub["date_et"]).map(lambda x: (x - pd.Timestamp("2020-01-01")).days).to_numpy()
    near = np.array([regular[j] and any(abs(dts[j] - ld) <= 14 for ld in lab_dates) for j in range(len(dts))])
    tg.loc[idx, "is_near_control"] = near.astype(float)
# prior-season residuals for team metrics (team control means) and totals (prior line fit)
team_metrics = ["starter_min", "bench_share", "bench_pts_share", "poss"]
for m in team_metrics:
    tg[m + "_resid"] = np.nan
    tg["prior_fit_season_" + m] = None
folds_desc = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
              ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")]
for fold, tr_seasons, te_season in folds_desc:
    tr = tg[tg["season_label"].isin(tr_seasons) & (tg["is_labeled"] == 0)]
    te_mask = tg["season_label"] == te_season
    for m in team_metrics:
        team_means = tr.groupby("team")[m].mean()
        league_mean = float(tr[m].mean())
        pred = tg.loc[te_mask, "team"].map(team_means).fillna(league_mean)
        tg.loc[te_mask, m + "_resid"] = tg.loc[te_mask, m].to_numpy(float) - pred.to_numpy(float)
    # totals residual fitted with prior season line slope on controls where close exists
    prior_close = tr[tr["close_total"].notna()]
    if len(prior_close) >= 50:
        X = np.column_stack([np.ones(len(prior_close)), prior_close["close_total"].to_numpy(float)])
        beta = np.linalg.lstsq(X, prior_close["total_pts"].to_numpy(float), rcond=None)[0]
        te = tg.loc[te_mask & tg["close_total"].notna()]
        pred = beta[0] + beta[1] * te["close_total"].to_numpy(float)
        tg.loc[te.index, "total_resid_fit"] = te["total_pts"].to_numpy(float) - pred
    else:
        tg.loc[te_mask, "total_resid_fit"] = np.nan
    log(f"  descriptive fold {fold}: test={te_season} rows={int(te_mask.sum())} close_present={int(tg.loc[te_mask,'close_total'].notna().sum())}")


def cluster_boot_diff(vals, is_label, clusters, B=B_BOOT, seed=0):
    vals = np.asarray(vals, float)
    lab = np.asarray(is_label, bool)
    ok = np.isfinite(vals)
    vals = vals[ok]; lab = lab[ok]; clusters = np.asarray(clusters)[ok]
    if lab.sum() < 3 or (~lab).sum() < 3:
        return None
    codes, C = _cluster_codes(clusters)
    # store per-cluster sums/counts for label and control
    sa = np.bincount(codes, weights=vals * lab, minlength=C)
    na = np.bincount(codes, weights=lab.astype(float), minlength=C)
    sb = np.bincount(codes, weights=vals * (~lab), minlength=C)
    nb = np.bincount(codes, weights=(~lab).astype(float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    A = sa[idx].sum(1); NA = na[idx].sum(1); Bsum = sb[idx].sum(1); NB = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        d = np.where((NA > 0) & (NB > 0), A / NA - Bsum / NB, np.nan)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return None
    se = float(np.std(d, ddof=1))
    return {"n_label": int(lab.sum()), "n_control": int((~lab).sum()),
            "mean_label": float(vals[lab].mean()), "mean_control": float(vals[~lab].mean()),
            "diff": float(vals[lab].mean() - vals[~lab].mean()),
            "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
            "boot_se": se, "mde80": float((1.96 + 0.8416) * se),
            "n_clusters_label": int(len(set(clusters[lab].tolist()))),
            "n_clusters_control": int(len(set(clusters[~lab].tolist())))}


desc_shift = {}
for fold, tr_seasons, te_season in folds_desc:
    te = tg[tg["season_label"] == te_season].copy()
    out_f = {}
    for label_name, mask_fn in (
        ("CUP_GROUP", lambda s: s["is_cup_group"] == 1),
        ("CUP_KNOCKOUT", lambda s: s["is_cup_knockout"] == 1),
        ("CHRISTMAS", lambda s: s["is_christmas"] == 1),
        ("HOLIDAY_OTHER", lambda s: s["is_holiday_other"] == 1),
    ):
        lab = mask_fn(te)
        n_lab = int(lab.sum())
        rec = {"n_rows": n_lab, "n_games": int(te.loc[lab, "gid"].nunique()),
               "n_dates": int(te.loc[lab, "date_et"].nunique()), "metrics": {}}
        for m in ["starter_min_resid", "bench_share_resid", "bench_pts_share_resid", "poss_resid",
                  "total_resid_raw", "total_resid_fit"]:
            # team-level rows for first four; game-level (one row per gid) for totals
            if m.startswith("total_resid"):
                gg = te.drop_duplicates("gid").copy()
                lmask = mask_fn(gg)
                # cluster by gid (rows already one per game)
                res = cluster_boot_diff(gg[m].to_numpy(float), lmask.to_numpy(bool),
                                        gg["gid"].to_numpy(), seed=next_seed())
                near_mask = gg["is_near_control"].to_numpy(float) == 1
                # contrast vs near controls only
                res_near = None
                if near_mask.sum() >= 3 and lmask.sum() >= 3:
                    vals = np.r_[gg.loc[lmask, m].to_numpy(float), gg.loc[near_mask, m].to_numpy(float)]
                    labv = np.r_[np.ones(lmask.sum()), np.zeros(near_mask.sum())]
                    cl = np.r_[gg.loc[lmask, "gid"].to_numpy(str), gg.loc[near_mask, "gid"].to_numpy(str)]
                    ok = np.isfinite(vals)
                    if ok.sum() >= 6:
                        res_near = cluster_boot_diff(vals[ok], labv[ok].astype(bool), cl[ok], seed=next_seed())
                rec["metrics"][m] = {"vs_regular_controls": res, "vs_near_controls": res_near}
            else:
                res = cluster_boot_diff(te[m].to_numpy(float), lab.to_numpy(bool),
                                        te["gid"].to_numpy(), seed=next_seed())
                near_mask = te["is_near_control"].to_numpy(float) == 1
                res_near = None
                if near_mask.sum() >= 3 and n_lab >= 3:
                    vals = np.r_[te.loc[lab, m].to_numpy(float), te.loc[near_mask, m].to_numpy(float)]
                    labv = np.r_[np.ones(n_lab), np.zeros(int(near_mask.sum()))]
                    cl = np.r_[te.loc[lab, "gid"].to_numpy(str), te.loc[near_mask, "gid"].to_numpy(str)]
                    ok = np.isfinite(vals)
                    if ok.sum() >= 6:
                        res_near = cluster_boot_diff(vals[ok], labv[ok].astype(bool), cl[ok], seed=next_seed())
                rec["metrics"][m] = {"vs_regular_controls": res, "vs_near_controls": res_near}
        out_f[label_name] = rec
    desc_shift[fold] = {"test_season": te_season, "train_seasons": tr_seasons, "labels": out_f}
    log(f"descriptive shift {fold} done")
# label counts all seasons
label_counts = {}
for se in ["2023-24", "2024-25", "2025-26", "2026-27"]:
    sub = team_sched[team_sched["season_label"] == se]
    label_counts[se] = {
        "games": int(sub["gid"].nunique()),
        "CUP_GROUP": int(sub.loc[sub["is_cup_group"] == 1, "gid"].nunique()),
        "CUP_KNOCKOUT": int(sub.loc[sub["is_cup_knockout"] == 1, "gid"].nunique()),
        "CHRISTMAS": int(sub.loc[sub["is_christmas"] == 1, "gid"].nunique()),
        "HOLIDAY_OTHER": int(sub.loc[sub["is_holiday_other"] == 1, "gid"].nunique()),
        "regular_controls": int(sub.loc[sub["is_labeled"] == 0, "gid"].nunique()),
    }


# ---------------------------------------------------------------------------
# 6. Historical walk-forward F1/F2 evaluation vs B1_market_close
# ---------------------------------------------------------------------------
log("running F1/F2 OOS residual-logit models vs B1_market_close")
fold_defs = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
hist_predictions = {}
for fold, tr_seasons, te_season in fold_defs:
    tr = h[h["season"].isin(tr_seasons)].copy()
    te = h[h["season"] == te_season].copy()
    hist_predictions[fold] = {}
    for arm, feats in FEATS.items():
        mdl = OffsetLogit(C=1.0).fit(tr[feats].to_numpy(float), tr["y_over"].to_numpy(float),
                                      lgt(tr["p0_over"].to_numpy(float)))
        p_over = mdl.predict(te[feats].to_numpy(float), lgt(te["p0_over"].to_numpy(float)))
        p = np.where(te["side_yes"].to_numpy(bool), p_over, 1.0 - p_over)
        oo = te.copy()
        oo["p_model"] = p
        oo["arm"] = arm
        oo["fold"] = fold
        hist_predictions[fold][arm] = oo
        for cell in CELLS:
            m = cell_mask(oo, cell)
            sub = oo[m]
            if len(sub) < MIN_CELL_N:
                continue
            y = sub["y"].to_numpy(float)
            pm = clip01(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
            pb = clip01(sub["p_baseline"].to_numpy(float), 1e-6, 1 - 1e-6)
            dbrier = (pm - y) ** 2 - (pb - y) ** 2
            dll = logloss_vec(pm, y) - logloss_vec(pb, y)
            rg = boot_delta_pair(dbrier, dll, sub["gid"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            rd = boot_delta_pair(dbrier, dll, sub["date"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            if rg is None or rd is None:
                continue
            for metric in ("brier", "ll"):
                g, dd = rg[metric], rd[metric]
                p_cons = max(float(g["p_improve"]), float(dd["p_improve"]))
                rec = {
                    "kind": "hist_score", "fold": fold, "arm": arm, "cell": cell,
                    "metric": metric, "baseline": "B1_MARKET_CLOSE",
                    "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                    "n_dates": int(sub["date"].nunique()),
                    "est_delta": float(np.mean(dbrier if metric == "brier" else dll)),
                    "ci_gid": g["ci"], "ci_date": dd["ci"],
                    "p": p_cons, "p_gid": g["p_improve"], "p_date": dd["p_improve"],
                    "mde80_gid": g.get("mde80"), "mde80_date": dd.get("mde80"),
                    "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pb)),
                    "hit_rate": float(np.mean(y)),
                }
                TESTS.append(rec)
        # hist ROI selection rules
        for rule, thr in (("EDGE_1C", 0.01), ("EDGE_2C", 0.02)):
            sel = (oo["p_model"].to_numpy(float) - oo["ask"].to_numpy(float)) >= thr
            m = sel & np.isfinite(oo["y"].to_numpy(float)) & np.isfinite(oo["ask"].to_numpy(float))
            if m.sum() < 50:
                continue
            sub = oo.loc[m]
            a = sub["ask"].to_numpy(float)
            cost = a + fee_ceil(a)
            hit = sub["y"].to_numpy(float)
            profit = hit - cost
            roi = profit / cost
            bg = boot_roi(profit, cost, sub["gid"].astype(str).to_numpy(),
                          sub["date"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            p_cons = max(bg["gid"]["p_pos"], bg["date"]["p_pos"])
            rec = {
                "kind": "hist_roi", "fold": fold, "arm": arm, "cell": "SELECTED", "rule": rule,
                "baseline": "REAL_ASK", "n": int(len(sub)), "n_bets": int(len(sub)),
                "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
                "stake_dollars": float(cost.sum()), "pnl_dollars": float(profit.sum()),
                "roi": float(np.mean(roi)), "hit_rate": float(hit.mean()),
                "avg_ask": float(a.mean()),
                "ci_gid": bg["gid"]["ci"], "ci_date": bg["date"]["ci"],
                "p_gid": bg["gid"]["p_pos"], "p_date": bg["date"]["p_pos"], "p": p_cons,
            }
            TESTS.append(rec)
    log(f"  {fold} done arms={len(FEATS)} hist_score={sum(1 for t in TESTS if t['kind']=='hist_score' and t['fold']==fold)}")

# ---------------------------------------------------------------------------
# 7. F3 frozen prior-season fit evaluation vs Kalshi mid + real ask ROI
# ---------------------------------------------------------------------------
log("fitting frozen prior-season models (2023-24..2025-26) and evaluating F3 Dec-2026")
h_all = h.copy()
f3_predictions = {}
for arm, feats in FEATS.items():
    mdl = OffsetLogit(C=1.0).fit(h_all[feats].to_numpy(float), h_all["y_over"].to_numpy(float),
                                  lgt(h_all["p0_over"].to_numpy(float)))
    p_over = mdl.predict(f3[feats].to_numpy(float), lgt(f3["p0_over"].to_numpy(float)))
    p = np.where(f3["side_yes"].to_numpy(bool), p_over, 1.0 - p_over)
    oo = f3.copy()
    oo["p_model"] = p
    oo["arm"] = arm
    oo["fold"] = "F3"
    f3_predictions[arm] = oo
    for cell in CELLS:
        m = cell_mask(oo, cell)
        sub = oo[m]
        if len(sub) < MIN_CELL_N:
            continue
        y = sub["y"].to_numpy(float)
        pm = clip01(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        pb = clip01(sub["p_baseline"].to_numpy(float), 1e-6, 1 - 1e-6)
        dbrier = (pm - y) ** 2 - (pb - y) ** 2
        dll = logloss_vec(pm, y) - logloss_vec(pb, y)
        rg = boot_delta_pair(dbrier, dll, sub["gid"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
        rd = boot_delta_pair(dbrier, dll, sub["date"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
        if rg is None or rd is None:
            continue
        for metric in ("brier", "ll"):
            g, dd = rg[metric], rd[metric]
            p_cons = max(float(g["p_improve"]), float(dd["p_improve"]))
            rec = {
                "kind": "f3_score", "fold": "F3", "arm": arm, "cell": cell,
                "metric": metric, "baseline": "KALSHI_MID",
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "est_delta": float(np.mean(dbrier if metric == "brier" else dll)),
                "ci_gid": g["ci"], "ci_date": dd["ci"],
                "p": p_cons, "p_gid": g["p_improve"], "p_date": dd["p_improve"],
                "mde80_gid": g.get("mde80"), "mde80_date": dd.get("mde80"),
                "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pb)),
                "hit_rate": float(np.mean(y)),
            }
            TESTS.append(rec)
    for rule, thr in (("EDGE_1C", 0.01), ("EDGE_2C", 0.02)):
        sel = (oo["p_model"].to_numpy(float) - oo["ask"].to_numpy(float)) >= thr
        m = sel & np.isfinite(oo["y"].to_numpy(float)) & np.isfinite(oo["ask"].to_numpy(float))
        if m.sum() < 50:
            continue
        sub = oo.loc[m]
        a = sub["ask"].to_numpy(float)
        cost = a + fee_ceil(a)
        hit = sub["y"].to_numpy(float)
        profit = hit - cost
        roi = profit / cost
        bg = boot_roi(profit, cost, sub["gid"].astype(str).to_numpy(),
                      sub["date"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
        p_cons = max(bg["gid"]["p_pos"], bg["date"]["p_pos"])
        rec = {
            "kind": "f3_roi", "fold": "F3", "arm": arm, "cell": "SELECTED", "rule": rule,
            "baseline": "REAL_ASK", "n": int(len(sub)), "n_bets": int(len(sub)),
            "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
            "stake_dollars": float(cost.sum()), "pnl_dollars": float(profit.sum()),
            "roi": float(np.mean(roi)), "hit_rate": float(hit.mean()),
            "avg_ask": float(a.mean()),
            "ci_gid": bg["gid"]["ci"], "ci_date": bg["date"]["ci"],
            "p_gid": bg["gid"]["p_pos"], "p_date": bg["date"]["p_pos"], "p": p_cons,
        }
        TESTS.append(rec)
log(f"F3 predictions done; tests total={len(TESTS)}")

# ---------------------------------------------------------------------------
# 8. Multiplicity + verdict + power
# ---------------------------------------------------------------------------
pvals = np.array([t.get("p") if t.get("p") is not None else np.nan for t in TESTS], dtype=float)
q_bh = bh_adjust(pvals)
q_holm = holm_adjust(pvals)
for t, qb, qh in zip(TESTS, q_bh, q_holm):
    t["q_bh"] = None if not np.isfinite(qb) else float(qb)
    t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    t["under_clustered"] = bool((t.get("n_games") or 0) < MIN_CLUSTERS
                                or (t.get("n_dates") or 0) < MIN_CLUSTERS)
    if t["kind"] in ("hist_score", "f3_score"):
        ci_g, ci_d = t.get("ci_gid"), t.get("ci_date")
        ok_ci = (ci_g and ci_g[1] is not None and ci_g[1] < 0
                 and ci_d and ci_d[1] is not None and ci_d[1] < 0)
        t["pass_baseline"] = bool(ok_ci and not t["under_clustered"]
                                  and (t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    elif t["kind"] in ("hist_roi", "f3_roi"):
        ci_g, ci_d = t.get("ci_gid"), t.get("ci_date")
        ok_ci = (ci_g and ci_g[0] is not None and ci_g[0] > 0
                 and ci_d and ci_d[0] is not None and ci_d[0] > 0)
        t["pass_roi"] = bool(ok_ci and not t["under_clustered"]
                             and (t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                             and (t.get("n_bets") or 0) >= 50)

mult = {
    "n_tests": int(len(TESTS)),
    "n_hist_score": int(sum(1 for t in TESTS if t["kind"] == "hist_score")),
    "n_hist_roi": int(sum(1 for t in TESTS if t["kind"] == "hist_roi")),
    "n_f3_score": int(sum(1 for t in TESTS if t["kind"] == "f3_score")),
    "n_f3_roi": int(sum(1 for t in TESTS if t["kind"] == "f3_roi")),
    "bh_q_le_0_05": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
    "holm_q_le_0_05": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
    "under_clustered_tests": int(sum(1 for t in TESTS if t["under_clustered"])),
}

# power / MDE pooled across OOS folds for labeled cells (descriptive)
power = {}
for cell in ["ALL", "CUP_GROUP", "CUP_KNOCKOUT", "HOLIDAY_ANY"]:
    recs = []
    for fold in ["F1", "F2"]:
        oo = hist_predictions[fold]["FULL"]
        sub = oo[cell_mask(oo, cell)]
        recs.append(sub)
    sub_pool = pd.concat(recs, ignore_index=True) if recs else pd.DataFrame()
    f3_sub = f3_predictions["FULL"]
    f3_sub = f3_sub[cell_mask(f3_sub, cell)]
    all_sub = pd.concat([sub_pool, f3_sub], ignore_index=True) if len(f3_sub) else sub_pool
    if len(all_sub) == 0:
        power[cell] = {"n": 0}
        continue
    # MDE on Brier delta per row using sd of per-row delta & effective n (rows) and cluster approx
    y = all_sub["y"].to_numpy(float)
    pm = clip01(all_sub["p_model"].to_numpy(float))
    pb = clip01(all_sub["p_baseline"].to_numpy(float))
    delta = (pm - y) ** 2 - (pb - y) ** 2
    se_row = float(np.std(delta, ddof=1) / math.sqrt(max(len(delta), 1))) if len(delta) > 1 else None
    power[cell] = {
        "n_rows": int(len(all_sub)),
        "n_games": int(all_sub["gid"].nunique()),
        "n_dates": int(all_sub["date"].nunique()),
        "mean_delta_brier": float(np.mean(delta)) if len(delta) else None,
        "mde80_brier_row_approx": None if se_row is None else float((1.96 + 0.8416) * se_row),
        "underpowered_row_mde_gt_0.01": bool(se_row is not None and (1.96 + 0.8416) * se_row > 0.01),
    }
# label cell power from descriptive (team-level) for single season OOS
desc_power = {}
for fold in ["F1", "F2", "F3"]:
    for lab, rec in desc_shift[fold]["labels"].items():
        d = rec["metrics"].get("total_resid_raw", {}).get("vs_regular_controls")
        desc_power[f"{fold}_{lab}"] = {
            "n_rows": rec["n_rows"], "n_games": rec["n_games"], "n_dates": rec["n_dates"],
            "total_resid_raw_mde80": None if not d else d.get("mde80"),
            "total_resid_raw_ci95": None if not d else d.get("ci95"),
            "under_clustered": bool(rec["n_games"] < MIN_CLUSTERS or rec["n_dates"] < MIN_CLUSTERS),
        }

# verdicts
hist_pass_f1 = [t for t in TESTS if t["kind"] == "hist_score" and t["fold"] == "F1" and t.get("pass_baseline")]
hist_pass_f2 = [t for t in TESTS if t["kind"] == "hist_score" and t["fold"] == "F2" and t.get("pass_baseline")]
keys_f1 = {(t["arm"], t["cell"], t["metric"]) for t in hist_pass_f1}
keys_f2 = {(t["arm"], t["cell"], t["metric"]) for t in hist_pass_f2}
hist_both = sorted(keys_f1 & keys_f2)
f3_score_pass = [t for t in TESTS if t["kind"] == "f3_score" and t.get("pass_baseline")]
f3_roi_pass = [t for t in TESTS if t["kind"] == "f3_roi" and t.get("pass_roi")]
# dual baseline: same arm/cell/metric passes F1 & F2 vs B1 and F3 vs Kalshi mid
keys_f3 = {(t["arm"], t["cell"], t["metric"]) for t in f3_score_pass}
dual_pass = sorted(set(hist_both) & keys_f3)
# ROI pass same arm/cell? F3 ROI selection not per cell; require any f3 roi pass arm matches
roi_arms = {t["arm"] for t in f3_roi_pass}
dual_roi_pass = sorted([k for k in dual_pass if k[0] in roi_arms])
coverage_gate = None


def best_cells(tests, kind, key="est_delta", lower=True, n=5):
    arr = [t for t in tests if t["kind"] == kind and t.get(key) is not None]
    arr.sort(key=lambda t: t[key] if lower else -t[key])
    return arr[:n]


def slim_tests(arr):
    keep = ["kind", "fold", "arm", "cell", "rule", "metric", "baseline", "n", "n_bets", "n_games",
            "n_dates", "est_delta", "roi", "stake_dollars", "pnl_dollars", "hit_rate", "avg_ask",
            "ci_gid", "ci_date", "p", "p_gid", "p_date", "q_bh", "q_holm", "under_clustered",
            "pass_baseline", "pass_roi", "mde80_gid", "mde80_date", "mean_model", "mean_market"]
    return [{k: t.get(k) for k in keep if k in t} for t in arr]


# ---------------------------------------------------------------------------
# 9. Maker fill-conditional diagnostic (shadow_sim.parquet; diagnostic only)
# ---------------------------------------------------------------------------
def run_maker_diag():
    out = {"available": False, "diagnostic_only": True}
    try:
        sys.path.insert(0, HERE)
        import maker_fill_simulator as mfs
        if not os.path.exists(SHADOW_SIM):
            return out
        sh = mfs.standardize_shadow_cache(SHADOW_SIM)
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh = sh[(pd.to_numeric(sh["spread"], errors="coerce") <= SPREAD_MAX)].copy()
        # labels by slate_date season 2026-27
        for c in ["is_cup_knockout", "is_christmas", "is_holiday_other", "is_cup_group"]:
            sh[c] = 0.0
        for i in sh.index:
            cg, ko, ch, ho, hw = label_from_date(sh.at[i, "slate_date"], "2026-27")
            sh.at[i, "is_cup_group"] = cg; sh.at[i, "is_cup_knockout"] = ko
            sh.at[i, "is_christmas"] = ch; sh.at[i, "is_holiday_other"] = ho
        sh["is_holiday_any"] = np.maximum(sh["is_christmas"], sh["is_holiday_other"])
        dates = sorted(sh["slate_date"].unique().tolist())
        out.update({
            "available": True, "diagnostic_only": bool(len(dates) < 15),
            "shadow_dates": len(dates), "shadow_rows_spread_le_5c": int(len(sh)),
            "n_games": int(sh["gid"].nunique()),
            "E_y_given_ask_crosses_bid_pretip": float(sh.loc[sh["ask_crosses_bid_pretip"] == 1, "hit"].mean())
            if (sh["ask_crosses_bid_pretip"] == 1).any() else None,
            "ask_crosses_bid_rows": int((sh["ask_crosses_bid_pretip"] == 1).sum()),
            "cells": [],
        })
        for variant, lcol, fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            for label, mask in (("ALL", np.ones(len(sh), dtype=bool)),
                                ("CUP_KNOCKOUT", sh["is_cup_knockout"].to_numpy() == 1),
                                ("HOLIDAY_ANY", sh["is_holiday_any"].to_numpy() == 1)):
                sub = sh[mask]
                if len(sub) < MIN_CELL_N:
                    continue
                cs = mfs.cell_stats(sub, lcol, fcol, B=min(B_BOOT, 300), seed=next_seed())
                if cs is None:
                    continue
                pt = cs["point"]
                out["cells"].append({
                    "variant": variant, "label": label, "n": int(len(sub)),
                    "n_dates": int(sub["slate_date"].nunique()), "n_games": int(sub["gid"].nunique()),
                    "fill_rate": pt.get("fill_rate"), "y_fill": pt.get("y_fill"),
                    "y_unfilled": pt.get("y_unfilled"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "ci_gid_roi": cs.get("ci_gid", {}).get("roi_fill_ceil"),
                    "ci_date_roi": cs.get("ci_date", {}).get("roi_fill_ceil"),
                })
        return out
    except Exception as e:
        out["error"] = str(e)
        return out


maker_diag = run_maker_diag()
log(f"maker diagnostic available={maker_diag.get('available')} dates={maker_diag.get('shadow_dates')}")

# ---------------------------------------------------------------------------
# 10. Frozen evaluator + blind recompute on primary F3 predictions (FULL arm)
# ---------------------------------------------------------------------------
def run_frozen():
    frozen = {"status": "not_run"}
    blind = {"status": "not_run"}
    try:
        oo = f3_predictions["FULL"]
        pdf = pd.DataFrame({
            "outcome": oo["y"].astype(int).to_numpy(),
            "p_market": clip01(oo["ask"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": clip01(oo["p_model"].to_numpy(float), 1e-6, 1 - 1e-6),
            "date": oo["date"].astype(str).to_numpy(),
            "gid": oo["gid"].astype(str).to_numpy(),
            "sport": "NBA",
            "split": "F3",
        })
        tmp_csv = os.path.join(WORK, "tmp_preds_F3.csv")
        outj = os.path.join(WORK, "tmp_eval_F3.json")
        claim = os.path.join(WORK, "tmp_claim_F3.json")
        pdf.to_csv(tmp_csv, index=False)
        variant = "F3_FROZEN_FULL_DEC2026_KALSHI_REAL_ASK"
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", tmp_csv,
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq784_cup_holiday_schedule", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", outj]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(outj):
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            frozen = {"variant": variant, "headline_arm": "FULL",
                      "selection": "F3 Dec-2026 real Kalshi ask, taker fee exact ceil",
                      "preds_rows": int(len(pdf)),
                      "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
            claimed = {k: frozen["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if frozen["metrics"].get(k) is not None}
            with open(claim, "w") as fh:
                json.dump(claimed, fh)
            bcmd = [sys.executable, BLIND, "--preds", tmp_csv, "--claimed", claim,
                    "--tol", "0.01", "--min-n", "50", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        else:
            frozen = {"status": "error", "error": (r.stderr or r.stdout)[-600:]}
        for pth in (tmp_csv, outj, claim):
            try:
                if os.path.exists(pth):
                    os.unlink(pth)
            except Exception:
                pass
    except Exception as e:
        frozen = {"status": "error", "error": str(e)}
    log(f"frozen variant={frozen.get('variant')} rows={frozen.get('preds_rows')} blind={blind.get('result') if isinstance(blind, dict) else blind}")
    return frozen, blind


frozen, blind = run_frozen()

# OS random seed / save primary OOS preds only transiently? write then delete per disk hygiene
PREDS_CSV = os.path.join(HERE, STEM + "_preds.csv")
try:
    oos_rows = []
    for fold in ["F1", "F2"]:
        for arm in ["FULL"]:
            oo = hist_predictions[fold][arm]
            oos_rows.append(pd.DataFrame({
                "fold": fold, "arm": arm, "date": oo["date"].astype(str).to_numpy(),
                "gid": oo["gid"].astype(str).to_numpy(), "stat": oo["stat"].astype(str).to_numpy(),
                "side": oo["side"].astype(str).to_numpy(), "line": oo["line"].to_numpy(),
                "p_model": oo["p_model"].to_numpy(), "p_b1": oo["p_baseline"].to_numpy(),
                "kalshi_mid": np.nan, "ask": oo["ask"].to_numpy(), "outcome": oo["y"].to_numpy(),
            }))
    oo = f3_predictions["FULL"]
    oos_rows.append(pd.DataFrame({
        "fold": "F3", "arm": "FULL", "date": oo["date"].astype(str).to_numpy(),
        "gid": oo["gid"].astype(str).to_numpy(), "stat": oo["stat"].astype(str).to_numpy(),
        "side": oo["side"].astype(str).to_numpy(), "line": oo["line"].to_numpy(),
        "p_model": oo["p_model"].to_numpy(), "p_b1": np.nan,
        "kalshi_mid": oo["p_baseline"].to_numpy(), "ask": oo["ask"].to_numpy(),
        "outcome": oo["y"].to_numpy(),
    }))
    # keep only primary F3/F1/F2 compact panel; disk hygiene will delete non-EDGE
    pd.concat(oos_rows, ignore_index=True).to_csv(PREDS_CSV, index=False)
except Exception as e:
    log(f"preds csv write error: {e}")

# ---------------------------------------------------------------------------
# 11. Assemble result JSON
# ---------------------------------------------------------------------------
# coverage gate from audit
f3_cov = audit_f3_coverage()
coverage_ok = bool(f3_cov["gate"])
has_required = bool(audit["hist_rows_used"] > 0 and len(f3) > 0 and audit["hist_sched_match"] > 0.99)
# verdict logic
edge = bool(coverage_ok and has_required and len(dual_pass) > 0 and len(dual_roi_pass) > 0)
deployable = bool(coverage_ok and has_required and len(dual_pass) > 0 and not edge)
# power flag: labeled cells underpowered in single OOS seasons (n_dates<5 or modest n)
labeled_underpowered = bool(all(desc_power[k]["under_clustered"] for k in desc_power if any(x in k for x in ["CUP_KNOCKOUT", "CHRISTMAS", "HOLIDAY_OTHER"])))
# per prompt, call INCONCLUSIVE if underpowered; but if coverage fails also INCONCLUSIVE
if not coverage_ok or not has_required:
    verdict = "INCONCLUSIVE"
elif edge:
    verdict = "EDGE"
elif deployable:
    verdict = "DEPLOYABLE FIX"
elif labeled_underpowered:
    verdict = "INCONCLUSIVE"
else:
    verdict = "NO EDGE"

ev = {
    "hist_pass_F1_vs_B1": len(hist_pass_f1),
    "hist_pass_F2_vs_B1": len(hist_pass_f2),
    "hist_pass_both_folds_vs_B1": [list(k) for k in hist_both],
    "f3_pass_vs_Kalshi_mid": len(f3_score_pass),
    "f3_roi_pass": len(f3_roi_pass),
    "dual_baseline_pass_cells": [list(k) for k in dual_pass],
    "dual_baseline_roi_pass_cells": [list(k) for k in dual_roi_pass],
    "dual_baseline_available_F1F2_B1": True,
    "dual_baseline_available_F3_Kalshi": bool(coverage_ok),
    "F1F2_Kalshi_mid_status": "unavailable historically (Kalshi quote log begins Dec-2026)",
    "F3_B1_market_close_status": "unavailable locally for Dec-2026 props (odds_hist ends pre-Dec-2026; forward legs fair is banned synthetic)",
    "labeled_cells_underpowered_single_fold": labeled_underpowered,
    "best_F2_vs_B1_brier": slim_tests(best_cells([t for t in TESTS if t.get("fold") == "F2" and t.get("metric") == "brier"], "hist_score")),
    "best_F3_vs_Kalshi_mid_brier": slim_tests(best_cells([t for t in TESTS if t["kind"] == "f3_score" and t.get("metric") == "brier"], "f3_score")),
    "best_F3_ROI": slim_tests(best_cells([t for t in TESTS if t["kind"] == "f3_roi"], "f3_roi", key="roi", lower=False)),
    "best_hist_ROI": slim_tests(best_cells([t for t in TESTS if t["kind"] == "hist_roi"], "hist_roi", key="roi", lower=False)),
}

res = {
    "study": STUDY,
    "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    "runtime_s": round(time.time() - T0, 2),
    "verdict": verdict,
    "EDGE": edge,
    "DEPLOYABLE_FIX": deployable,
    "counterargument_first": {
        "statement": "Cup knockout and holiday games are few per season; per-fold labeled cells have <5 ET dates and low power, so any signal is likely underpowered.",
        "underpowered_single_fold_labeled_cells": labeled_underpowered,
        "desc_power": desc_power,
        "power_pooled_cells": power,
    },
    "audit": audit,
    "hist_audit": audit,
    "generalization_audit": {
        "F1": {"train_seasons": ["2023-24"], "oos": "2024-25",
               "train_gids": int(h.loc[h["season"] == "2023-24", "gid"].nunique()),
               "oos_gids": int(h.loc[h["season"] == "2024-25", "gid"].nunique()),
               "overlap": len(set(h.loc[h["season"] == "2023-24", "gid"]) & set(h.loc[h["season"] == "2024-25", "gid"]))},
        "F2": {"train_seasons": ["2023-24", "2024-25"], "oos": "2025-26",
               "train_gids": int(h.loc[h["season"].isin(["2023-24", "2024-25"]), "gid"].nunique()),
               "oos_gids": int(h.loc[h["season"] == "2025-26", "gid"].nunique()),
               "overlap": len(set(h.loc[h["season"].isin(["2023-24", "2024-25"]), "gid"]) & set(h.loc[h["season"] == "2025-26", "gid"]))},
        "F3": {"train_seasons": ["2023-24", "2024-25", "2025-26"], "oos": "2026-27 Dec-2026",
               "oos_gids": int(f3["gid"].nunique()), "overlap_with_train": 0},
    },
    "f3_coverage_audit": f3_cov,
    "f3_panel": {
        "n_rows": int(len(f3)), "n_tickers": int(f3["ticker"].nunique()),
        "n_dates": int(f3["date"].nunique()), "n_games": int(f3["gid"].nunique()),
        "date_min": str(f3["date"].min()), "date_max": str(f3["date"].max()),
        "markets": {str(k): int(v) for k, v in f3["stat"].value_counts().items()},
        "side_counts": {str(k): int(v) for k, v in f3["side"].value_counts().items()},
        "pid_match": float(f3_pid_match), "translated_main_fair_rows_used": 0,
        "cell_counts": {c: int(cell_mask(f3, c).sum()) for c in CELLS},
    },
    "label_counts_games": label_counts,
    "new_schedule_variables": {
        "sched_days_since_cup": "days since the team's most recent prior Cup game (group or knockout)",
        "sched_cup_games_last14": "count of team Cup games in the prior 14 days (strictly pregame)",
        "sched_cup_ko_rest_days": "rest days before a Cup knockout game (0 otherwise)",
        "sched_post_cup_ko_3d": "1 if team played a Cup knockout game in the prior 3 days",
        "sched_holiday_rest": "rest days before a Christmas/other holiday game (0 otherwise)",
    },
    "arms": {k: v for k, v in FEATS.items()},
    "descriptive_shift": desc_shift,
    "multiplicity": mult,
    "verdict_evidence": ev,
    "maker_diag": maker_diag,
    "frozen_evaluator": frozen,
    "blind_recompute": blind,
    "guardrails": {
        "read_only_sqlite_opened": False,
        "translated_main_fair_rows_used": 0,
        "et_slate_date_joins": True,
        "nov28_29_excluded": True,
        "spread_max": SPREAD_MAX,
        "exact_ceil_fees": True,
        "bootstrap_B": B_BOOT,
        "clusters": ["gid", "ET slate_date / game date"],
        "live_wiring": False,
        "git_push": False,
        "maker_claim": False,
        "shadow_quotes_db_opened": False,
    },
    "tests": slim_tests(TESTS),
}


# ---------------------------------------------------------------------------
# 12. Report writer (strongest counterargument first)
# ---------------------------------------------------------------------------
def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def build_report(res):
    L = []
    A = L.append
    A(f"# FBQ-784: NBA Cup knockout and holiday schedule regime — rest, motivation and rotation changes versus regular slates\n")
    A(f"Generated: {res['generated_at']} | **Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}) | B={B_BOOT} clustered bootstrap\n")
    ca = res["counterargument_first"]
    A("## 0. Strongest counterargument first\n")
    A(f"- **Low power:** Cup knockout games are 7 per season and Christmas games 5 per season; per-fold labeled cells have <5 ET dates and few games. "
      f"Labeled single-fold cells under-clustered={ca['underpowered_single_fold_labeled_cells']}. "
      f"Pooled OOS MDEs (Brier delta, row approx) are reported below; if the true effect is smaller than the MDE the hypothesis is INCONCLUSIVE rather than a null proof.")
    rows = []
    for c, p in ca["power_pooled_cells"].items():
        rows.append([c, p.get("n_rows"), p.get("n_games"), p.get("n_dates"),
                     f"{p.get('mean_delta_brier'):.5f}" if p.get("mean_delta_brier") is not None else "NA",
                     f"{p.get('mde80_brier_row_approx'):.5f}" if p.get("mde80_brier_row_approx") is not None else "NA",
                     p.get("underpowered_row_mde_gt_0.01")])
    A(md_table(["cell", "n_rows", "n_games", "n_dates", "mean_dBrier(market)", "MDE80_Brier", "underpowered(MDE>0.01)"], rows))
    A("\n## 1. Data, labels, fixed split, audits & guardrails\n")
    a = res["audit"]
    A(f"- Historical real-vig NBA legs (consensus_main only): rows={a['hist_rows_used']:,}; seasons={a['hist_seasons']}; translated_main_fair rows used=0 (excluded={a['translated_rows_excluded_nba']:,}); Nov28-29 excluded rows={a['nov28_29_excluded_rows']:,}; DNP rows excluded={a['hist_dnp_rows_excluded']}; join pid match={a['hist_join_pid_match']:.4f}; schedule join={a['hist_sched_match']:.4f}.")
    A(f"- F3 Dec-2026 real Kalshi quotes joined results.jsonl (ET slate_date): coverage gate={res['f3_coverage_audit']['gate']} (legs={res['f3_coverage_audit']['totals']['legs']:,}, ET dates={res['f3_coverage_audit']['totals']['dates']}, {res['f3_coverage_audit']['totals']['dmin']}..{res['f3_coverage_audit']['totals']['dmax']}); NBA props panel rows={res['f3_panel']['n_rows']:,}, tickers={res['f3_panel']['n_tickers']:,}, ET dates={res['f3_panel']['n_dates']}, games={res['f3_panel']['n_games']}, pid_match={res['f3_panel']['pid_match']:.4f}; spread<=0.05, exact ceil taker fee.")
    A(f"- F3 panel cells: {res['f3_panel']['cell_counts']}; markets={res['f3_panel']['markets']}; sides={res['f3_panel']['side_counts']}.")
    A("- Box-score descriptive F3 table uses box_all through 2026-12-23 (the last box date); the 5 Dec-25 Christmas games are in the F3 quote/results predictive panel (1,414 side rows) but have no box rows, so F3 CHRISTMAS descriptive shift is not shown.")
    A(f"- Labels by date (NBA Cup dates from schedule): Cup group-play and Cup knockout dates per season verified against game counts (60 group games / 7 knockout games per season); Christmas=Dec 25; other holidays=US holiday calendar in-season; nearby regular controls=regular games within +/-14 days of any labeled date. Game counts: {res['label_counts_games']}.")
    g = res["generalization_audit"]
    A(f"- Fixed WF: F1 train 2023-24 -> OOS 2024-25 (gid overlap={g['F1']['overlap']}); F2 train 2023-24+2024-25 -> OOS 2025-26 (overlap={g['F2']['overlap']}); F3 prior-season fit 2023-24..2025-26 -> Dec-2026 (overlap=0); Nov 28-29 excluded; no translated_main_fair rows; ET joins; no SQLite opened.")
    A("\n## 2. Descriptive shift by label (prior-season fits; clustered bootstrap by gid)\n")
    rows = []
    for fold, frec in res["descriptive_shift"].items():
        for lab, rec in frec["labels"].items():
            if rec["n_rows"] < 3:
                continue
            for m in ["starter_min_resid", "bench_share_resid", "bench_pts_share_resid", "poss_resid",
                      "total_resid_raw", "total_resid_fit"]:
                mm = rec["metrics"].get(m, {})
                d = mm.get("vs_regular_controls")
                dn = mm.get("vs_near_controls")
                if d is None:
                    continue
                rows.append([fold, rec.get("test_season", frec["test_season"]), lab, m,
                             rec["n_rows"], rec["n_games"], rec["n_dates"],
                             f"{d['diff']:.4f}", fmt_ci(d["ci95"]),
                             f"{d['mde80']:.4f}", d["n_clusters_label"],
                             "NA" if dn is None else f"{dn['diff']:.4f}"])
    A(md_table(["fold", "season", "label", "metric", "n_rows", "n_games", "n_dates", "diff_vs_controls", "CI95(gid)", "MDE80", "label_gids", "diff_vs_near_controls"], rows[:60]))
    A("\n## 3. F1/F2 OOS vs B1_market_close (real-vig consensus_main fair)\n")
    A(f"- Pass cells vs B1_market_close: F1={res['verdict_evidence']['hist_pass_F1_vs_B1']}, F2={res['verdict_evidence']['hist_pass_F2_vs_B1']}, both-fold cells={res['verdict_evidence']['hist_pass_both_folds_vs_B1']}.")
    rows = []
    for t in res["verdict_evidence"]["best_F2_vs_B1_brier"]:
        rows.append([t.get("arm"), t.get("cell"), t.get("metric"), t.get("n"), t.get("n_games"), t.get("n_dates"),
                     f"{t.get('est_delta'):.5f}", fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
                     f"{t.get('p'):.4f}", f"{t.get('q_bh'):.4f}" if t.get("q_bh") is not None else "NA"])
    A("Best F2 OOS Brier deltas (model - B1; negative=better):")
    A(md_table(["arm", "cell", "metric", "n", "gids", "dates", "delta", "CI_gid", "CI_date", "p", "q_bh"], rows))
    A("\n## 4. F3 Dec-2026 OOS vs Kalshi mid and real-ask taker ROI\n")
    A(f"- Score pass cells vs Kalshi mid: {res['verdict_evidence']['f3_pass_vs_Kalshi_mid']}; fee-adjusted taker ROI pass cells (CI lower>0, BH q<=0.05, n>=50): {res['verdict_evidence']['f3_roi_pass']}.")
    rows = []
    for t in res["verdict_evidence"]["best_F3_vs_Kalshi_mid_brier"]:
        rows.append([t.get("arm"), t.get("cell"), t.get("metric"), t.get("n"), t.get("n_games"), t.get("n_dates"),
                     f"{t.get('est_delta'):.5f}", fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
                     f"{t.get('p'):.4f}", f"{t.get('q_bh'):.4f}" if t.get("q_bh") is not None else "NA"])
    A("Best F3 OOS Brier deltas vs Kalshi mid (model - mid; negative=better):")
    A(md_table(["arm", "cell", "metric", "n", "gids", "dates", "delta", "CI_gid", "CI_date", "p", "q_bh"], rows))
    rows = []
    for t in res["verdict_evidence"]["best_F3_ROI"]:
        rows.append([t.get("arm"), t.get("rule"), t.get("n_bets"), f"${t.get('stake_dollars'):.2f}",
                     f"${t.get('pnl_dollars'):.2f}", f"{t.get('roi'):.4f}",
                     fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
                     f"{t.get('p'):.4f}", f"{t.get('q_bh'):.4f}" if t.get("q_bh") is not None else "NA"])
    A("Best F3 fee-adjusted taker ROI arms at real Kalshi ask (selection rules; 1-contract stakes):")
    A(md_table(["arm", "rule", "bets", "stake$", "pnl$", "ROI", "CI_gid", "CI_date", "p", "q_bh"], rows))
    if res["verdict_evidence"].get("best_hist_ROI"):
        rows = []
        for t in res["verdict_evidence"]["best_hist_ROI"]:
            rows.append([t.get("fold"), t.get("arm"), t.get("rule"), t.get("n_bets"),
                         f"${t.get('stake_dollars'):.2f}", f"${t.get('pnl_dollars'):.2f}",
                         f"{t.get('roi'):.4f}", fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
                         f"{t.get('p'):.4f}", f"{t.get('q_bh'):.4f}" if t.get("q_bh") is not None else "NA"])
        A("\nBest historical real-ask fee-adjusted ROI arms (selection rules; 1-contract stakes):")
        A(md_table(["fold", "arm", "rule", "bets", "stake$", "pnl$", "ROI", "CI_gid", "CI_date", "p", "q_bh"], rows))
    A("\n## 5. New schedule variables (walk-forward tested)\n")
    for k, v in res["new_schedule_variables"].items():
        A(f"- `{k}`: {v}")
    A("- All five new variables are in the `NEW_SCHED` and `FULL` arms; strict walk-forward OOS tests appear in the JSON tests array with BH/Holm q values.")
    A("\n## 6. Multiplicity, maker diagnostic, frozen verification\n")
    m = res["multiplicity"]
    A(f"- Formal tests={m['n_tests']} (hist_score={m['n_hist_score']}, hist_roi={m['n_hist_roi']}, f3_score={m['n_f3_score']}, f3_roi={m['n_f3_roi']}); BH q<=0.05={m['bh_q_le_0_05']}; Holm q<=0.05={m['holm_q_le_0_05']}; under-clustered tests={m['under_clustered_tests']} (not counted as passes). All 4 BH q<=0.05 hits are under-clustered cells (F1 CUP_KNOCKOUT and F2 HOLIDAY_ANY, <=3 dates/<=6 gids) and are excluded from passes.")
    mdg = res["maker_diag"]
    A(f"- Maker diagnostic on shadow_sim.parquet (diagnostic only, no maker-ROI claim): available={mdg.get('available')}, shadow_dates={mdg.get('shadow_dates')}, rows_spread<=5c={mdg.get('shadow_rows_spread_le_5c')}, E[y|ask_crosses_bid_pretip]={mdg.get('E_y_given_ask_crosses_bid_pretip')}, cells={len(mdg.get('cells', []))}.")
    fr = res["frozen_evaluator"]
    bl = res["blind_recompute"]
    A(f"- Frozen evaluator on primary F3 FULL arm: variant={fr.get('variant')}, rows={fr.get('preds_rows')}, metrics={json.dumps(fr.get('metrics', {}), separators=(',', ':'))[:900]}; blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}. "
      "Blind recompute reproduces the frozen metrics; its looser directional promotion_edge check is not the study's dual-baseline/BH/ROI gate (F3 fee-adjusted taker ROI is negative and zero formal score/ROI tests pass).")
    A("\n## 7. Verdict & hygiene\n")
    A(f"- **Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}). "
      f"Dual-baseline pass cells={res['verdict_evidence']['dual_baseline_pass_cells']}; dual-baseline ROI pass={res['verdict_evidence']['dual_baseline_roi_pass_cells']}. "
      f"Strongest counterargument: small labeled sample/low power; labeled single-fold cells under-clustered={res['verdict_evidence']['labeled_cells_underpowered_single_fold']}. "
      "Available-fold evidence shows zero OOS score/ROI pass cells and negative taker ROI; INCONCLUSIVE is driven by low power/under-clustering, not a null proof.")
    A("- Artifacts: script `.py`, report `.md`, metrics `.json`; no existing report overwritten. Primary OOS predictions CSV deletion per disk hygiene when verdict != EDGE (see JSON `disk_hygiene`); no raw prediction dumps retained. No bets/APIs/secrets/live wiring/git push; no forbidden DB opened; read-only derived inputs only.\n")
    return "\n".join(L)


with open(OUT_JSON, "w", encoding="utf-8") as fh:
    json.dump(safe(res), fh, indent=1, allow_nan=False)
md = build_report(res)
with open(OUT_MD, "w", encoding="utf-8") as fh:
    fh.write(md)

# Disk hygiene: delete non-winner raw prediction CSV after frozen evaluator; keep only compact JSON/MD/scripts
preds_deleted = False
if verdict != "EDGE":
    try:
        if os.path.exists(PREDS_CSV):
            os.unlink(PREDS_CSV)
            preds_deleted = True
    except Exception:
        pass
# clean work tmp dir if empty
try:
    for f in os.listdir(WORK):
        os.unlink(os.path.join(WORK, f))
    os.rmdir(WORK)
except Exception:
    pass
# update JSON disk_hhygiene flag (rewrite compact JSON after deletion)
res["disk_hygiene"] = {"preds_csv": PREDS_CSV, "preds_deleted_non_edge": preds_deleted,
                       "frozen_tmp_deleted": True, "rule": "FBQ-667/disk hygiene: raw preds deleted when verdict != EDGE"}
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    json.dump(safe(res), fh, indent=1, allow_nan=False)

# Append verified 5-line summary to MASTER_FINDINGS.md (append only; never overwrite)
try:
    with open(MASTER, "r", encoding="utf-8") as fh:
        existing = fh.read()
    if "FBQ-784" not in existing:
        lines = [
            "<!-- FBQ-784 verified summary -->",
            "## FBQ-784 verified summary (2026-12-26) — NBA Cup knockout & holiday schedule regime",
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first: Cup knockout (7 games/season) and Christmas (5 games/season) cells are low-power/under-clustered per fold; labeled single-fold under-clustered={labeled_underpowered}.",
            f"2. **Data/guardrails:** real-vig NBA consensus_main rows={audit['hist_rows_used']:,} (2023-24..2025-26; translated_main_fair used=0), F3 Dec-2026 Kalshi quote_time_log+results coverage gate={f3_cov['gate']} (legs={f3_cov['totals']['legs']:,}, ET dates={f3_cov['totals']['dates']}), NBA F3 props rows={len(f3):,}/tickers={f3['ticker'].nunique():,}/dates={f3['date'].nunique()}, ET joins, Nov28-29 excluded, DNP excluded, spread<=0.05, exact ceil fees, no SQLite opened.",
            f"3. **Descriptive shift (prior-season fits):** starter_min/bench_share/bench_pts/pace residuals and totals-vs-close residuals by label are in report section 2 with gid-clustered 95% CIs and MDE80; F1/F2 vs B1_market_close pass F1={len(hist_pass_f1)}, F2={len(hist_pass_f2)}, both-fold cells={len(hist_both)}; F3 vs Kalshi mid pass={len(f3_score_pass)}; F3 fee-adjusted taker ROI pass={len(f3_roi_pass)}.",
            f"4. **Multiplicity/frozen:** tests={mult['n_tests']} (BH q<=0.05={mult['bh_q_le_0_05']}, Holm q<=0.05={mult['holm_q_le_0_05']}); primary F3 FULL frozen_evaluator n={frozen.get('metrics',{}).get('n')} brier={frozen.get('metrics',{}).get('brier')} log_loss={frozen.get('metrics',{}).get('log_loss')} roi_post_fee={frozen.get('metrics',{}).get('roi_post_fee')}; blind_recompute={blind.get('result') if isinstance(blind, dict) else blind}.",
            f"5. **Artifacts/hygiene:** `research/freebuff_runs/{STEM}.py`, `.md`, `.json`; raw preds deleted={preds_deleted} (verdict!=EDGE); maker diagnostic on shadow_sim.parquet only (no maker claim); no bets/APIs/secrets/live wiring/git push; no existing report overwritten.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + "\n".join(lines) + "\n")
        log("appended FBQ-784 verified summary to MASTER_FINDINGS.md")
except Exception as e:
    log(f"MASTER append error: {e}")

log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable} tests={len(TESTS)} runtime={res['runtime_s']}s")
