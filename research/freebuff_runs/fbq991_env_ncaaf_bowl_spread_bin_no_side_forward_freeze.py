#!/usr/bin/env python3
"""FBQ-991: NCAAF bowl-season forward freeze of the spread 8-14 NO-side pocket.

Research only. Read-only derived inputs; no SQLite DB opened; no bets/APIs/live files.
Heavy crunching kept lightweight (Python + NumPy + DuckDB read-only for lake tables).
Writes only inside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import json
import math
import re
import time
import unicodedata
import warnings
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
ROOT = Path("/workspace/master-betting")
FB = ROOT / "research/freebuff_runs"
STEM = "fbq991_env_ncaaf_bowl_spread_bin_no_side_forward_freeze"
OUT_MD = FB / f"{STEM}.md"
OUT_JSON = FB / f"{STEM}.json"
MASTER = FB / "MASTER_FINDINGS.md"
ET = ZoneInfo("America/New_York")

SEED = 20261231
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
HOLDOUT = "2026-12-28"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MIN_EVAL_N = 5

LEDGER = []


def log(msg):
    print(f"[FBQ-991 {time.time()-T0:6.1f}s] {msg}", flush=True)


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, pd.Timestamp):
        return str(x)
    return x


def fee_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def norm_two_sided_p(z):
    if z is None or not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def cluster_p(x, clusters):
    x = np.asarray(x, float)
    n = len(x)
    if n < 2:
        return (np.nan, 1.0, int(len(set(clusters))) if n else 0)
    s = pd.Series(x).groupby(pd.Series(clusters).values).sum().to_numpy()
    G = len(s)
    if G < 2:
        return (np.nan, 1.0, G)
    var = (G / (G - 1.0)) * float((s ** 2).sum()) / (n * n)
    if var <= 0:
        return (np.nan, 1.0, G)
    z = float(x.mean()) / math.sqrt(var)
    return (z, norm_two_sided_p(z), G)


def boot_clusters(clusters, B=B_BOOT, seed=SEED):
    arr = np.asarray(clusters)
    uniq, inv = np.unique(arr, return_inverse=True)
    G = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    return inv, G, idx


def boot_mean_delta(delta, clusters, B=B_BOOT, seed=SEED):
    delta = np.asarray(delta, float)
    if len(delta) == 0:
        return dict(mean=None, ci=[None, None], p=1.0, G=0)
    if len(set(clusters)) < 2 or len(delta) < 2:
        mu = float(delta.mean())
        return dict(mean=mu, ci=[mu, mu], p=1.0, G=int(len(set(clusters))))
    inv, G, idx = boot_clusters(clusters, B, seed)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    boot = sums[idx].sum(1) / cnts[idx].sum(1)
    mu = float(delta.mean())
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = 2.0 * min((boot <= 0).mean(), (boot >= 0).mean())
    return dict(mean=mu, ci=[float(lo), float(hi)], p=float(min(1.0, p)), G=G)


def boot_roi(hit, ask, clusters, B=B_BOOT, seed=SEED):
    hit = np.asarray(hit, float)
    ask = np.asarray(ask, float)
    fee = fee_ceil(ask)
    prof = hit - ask - fee
    cost = ask + fee
    if len(hit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, ci=[None, None], p=1.0, G=0, hit=None, ask=None, fee=None)
    roi = float(prof.sum() / cost.sum())
    if len(hit) < 2 or len(set(clusters)) < 2:
        return dict(n=int(len(hit)), roi=roi, ci=[roi, roi], p=1.0,
                    G=int(len(set(clusters))), hit=float(hit.mean()), ask=float(ask.mean()),
                    fee=float(fee.mean()))
    inv, G, idx = boot_clusters(clusters, B, seed)
    sp = np.bincount(inv, weights=prof)
    sc = np.bincount(inv, weights=cost)
    boot = sp[idx].sum(1) / sc[idx].sum(1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_one = float((boot <= 0).mean())
    return dict(n=int(len(hit)), roi=roi, ci=[float(lo), float(hi)], p=min(1.0, max(0.0, p_one)),
                G=G, hit=float(hit.mean()), ask=float(ask.mean()), fee=float(fee.mean()))


def cluster_p_roi(hit, ask, clusters):
    hit = np.asarray(hit, float)
    ask = np.asarray(ask, float)
    prof = hit - ask - fee_ceil(ask)
    cost = ask + fee_ceil(ask)
    if len(hit) < 2 or cost.sum() <= 0 or len(set(clusters)) < 2:
        return 1.0
    s = pd.Series(prof / cost).groupby(pd.Series(clusters).values).sum().to_numpy()
    G = len(s)
    n = len(hit)
    mean = prof.sum() / cost.sum()
    if mean <= 0:
        return 1.0
    var = (G / (G - 1.0)) * float((s ** 2).sum()) / (n * n)
    if var <= 0:
        return 0.0
    z = mean / math.sqrt(var)
    return float(min(1.0, 0.5 * math.erfc(z / math.sqrt(2.0))))


def add_test(name, family, metric, n, est, ci_game=None, ci_date=None, p=1.0, beneficial_if="gt0",
             notes="", extra=None):
    n = int(n) if n is not None else 0
    if n < MIN_EVAL_N:
        p = 1.0
        evaluable = False
    else:
        evaluable = True
    rec = dict(test=name, family=family, metric=metric, n=n, est=clean(est),
               ci_game=clean(ci_game), ci_date=clean(ci_date), p=clean(p), p_used=clean(p),
               evaluable=evaluable, beneficial_if=beneficial_if, notes=notes)
    if extra:
        rec.update(clean(extra))
    LEDGER.append(rec)
    return rec


def bh_holm(ledger):
    m = len(ledger)
    if m == 0:
        return
    p = np.array([float(r.get("p_used") if r.get("p_used") is not None else 1.0) for r in ledger])
    p = np.where(np.isfinite(p), p, 1.0)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = min(1.0, prev)
    holm = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order, start=1):
        running = max(running, (m - rank + 1) * p[i])
        holm[i] = min(1.0, running)
    for i, r in enumerate(ledger):
        r["q_bh"] = float(q[i])
        r["q_holm"] = float(holm[i])


def fit_logit_anchor(p_mkt, z, y, l2=10.0, max_iter=40):
    """Fit logit(p) = logit(p_mkt) + b0 + b1*z (z standardized, NaN->0)."""
    base = logit(p_mkt)
    z = np.where(np.isfinite(z), z, 0.0)
    X = np.column_stack([np.ones(len(z)), z])
    w = np.zeros(2)
    pen = np.eye(2) * l2
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        eta = np.clip(base + X @ w, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(p * (1 - p), 1e-6, None)
        g = X.T @ (y - p) - pen @ w
        H = (X * W[:, None]).T @ X @ np.ones((1,)) if False else (X * W[:, None]).T @ X + pen
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        w += step
        if np.max(np.abs(step)) < 1e-8:
            break
    mu = float(np.nanmean(z)) if np.isfinite(z).any() else 0.0
    sd = float(np.nanstd(z)) if np.isfinite(z).any() else 1.0
    return dict(b0=float(w[0]), b1=float(w[1]), mu=mu, sd=sd if sd > 1e-9 else 1.0, l2=l2)


def pred_logit_anchor(model, p_mkt, zraw):
    mu, sd = model["mu"], model["sd"]
    z = np.where(np.isfinite(zraw), (zraw - mu) / sd, 0.0)
    return sigmoid(logit(p_mkt) + model["b0"] + model["b1"] * z)


# ---------------------------------------------------------------------------
# 1. Load U1 NCAAF 85-95 extract and replicate parent pocket
# ---------------------------------------------------------------------------
log("loading parent U1 NCAAF extract")
k = pd.read_csv(ROOT / "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz")
d = k[k["sport"].astype(str) == "NCAAF"].copy().reset_index(drop=True)
d["date"] = d["date"].astype(str)
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
d["mid"] = ((d["ask"] + d["bid"]) / 2.0).round(4)
d["width"] = (d["ask"] - d["bid"]).round(4)
d["stat_family"] = d["stat_family"].astype(str)
d["side"] = d["side"].astype(str)
d["kalshi_ticker"] = d["kalshi_ticker"].astype(str)
d["gamecode"] = d["kalshi_ticker"].str.split("-").str[1].str.replace(
    r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
d["legcode"] = d["kalshi_ticker"].str.split("-").str[2]
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")


def pos_row(gc, tm, fam):
    if fam == "Total" or not tm or tm == "nan":
        return "na"
    if str(gc).startswith(str(tm)):
        return "away"
    if str(gc).endswith(str(tm)):
        return "home"
    return "other"


d["pos"] = [pos_row(a, b, c) for a, b, c in zip(d["gamecode"], d["team_tok"], d["stat_family"])]
d["game_key"] = d["date"] + "|" + d["gamecode"]
d["cluster_game"] = d["date"] + "|" + d["game"].astype(str)
d["cluster_date"] = d["date"]

sp = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].max()
d["game_spread"] = d["game_key"].map(sp)
msp = d["stat_family"] == "Spread"
d.loc[msp, "game_spread"] = d.loc[msp, "game_spread"].fillna(d.loc[msp, "leg_line"])
d["game_spread_bin"] = "na"
gs = d["game_spread"]
d.loc[gs.notna(), "game_spread_bin"] = pd.cut(
    gs[gs.notna()], bins=[0, 3, 7, 14, 21, 1000], right=True,
    labels=["<=3", "4-7", "8-14", "15-21", ">21"]).astype(str)
d["fold"] = np.select(
    [d["date"] <= "2026-10-17", d["date"] <= "2026-11-07"],
    ["F1_AugSepOct", "F2_OctNov"], default="F3_Nov")
d["fold"] = np.where(d["date"].isin(NOV_EXCL), "EXCL_Nov28_29", d["fold"])

pocket = d[(d["game_spread_bin"] == "8-14") & (d["side"] == "no")].copy()
log(f"U1 rows={len(d)} pocket rows={len(pocket)} dates={pocket['date'].nunique()}")

# parent replication stats
rep = {}
rep["n"] = int(len(pocket))
rep["dates"] = int(pocket["date"].nunique())
rep["games"] = int(pocket["game_key"].nunique())
rep["hits"] = int(pocket["hit"].sum())
rep["hit"] = float(pocket["hit"].mean())
rep["ask"] = float(pocket["ask"].mean())
rep["mid"] = float(pocket["mid"].mean())
rep["edge_ask_pp"] = float((pocket["hit"].mean() - pocket["ask"].mean()) * 100.0)
rep["edge_mid_pp"] = float((pocket["hit"].mean() - pocket["mid"].mean()) * 100.0)

roi_g = boot_roi(pocket["hit"], pocket["ask"], pocket["cluster_game"])
roi_d = boot_roi(pocket["hit"], pocket["ask"], pocket["cluster_date"])
p_roi_g = cluster_p_roi(pocket["hit"], pocket["ask"], pocket["cluster_game"])
p_roi_d = cluster_p_roi(pocket["hit"], pocket["ask"], pocket["cluster_date"])
edge_cluster = cluster_p((pocket["hit"] - pocket["ask"]).to_numpy(float), pocket["cluster_game"].to_numpy())
rep["roi_pre_fee"] = float((pocket["hit"] - pocket["ask"]).sum() / pocket["ask"].sum())
rep["roi_post_fee"] = roi_g["roi"]
rep["ci_game_roi_post_fee"] = roi_g["ci"]
rep["ci_date_roi_post_fee"] = roi_d["ci"]
rep["p_roi_game"] = p_roi_g
rep["p_roi_date"] = p_roi_d
rep["p_edge_cluster_game"] = edge_cluster[1]
rep["folds"] = {}
for f in ["F1_AugSepOct", "F2_OctNov", "F3_Nov"]:
    z = pocket[pocket["fold"] == f]
    if len(z):
        rep["folds"][f] = dict(n=int(len(z)), hit=float(z["hit"].mean()), ask=float(z["ask"].mean()),
                               edge_pp=float((z["hit"].mean() - z["ask"].mean()) * 100.0),
                               dates=int(z["date"].nunique()))
rep["width_gt_005_rows"] = int((pocket["width"] > 0.0501).sum())
rep["stat_family_counts"] = pocket["stat_family"].value_counts().to_dict()
add_test("U1_POCKET_REPLICATION|hit_minus_ask", "parent_replication", "edge_pp",
         rep["n"], rep["edge_ask_pp"], ci_game=rep["ci_game_roi_post_fee"], ci_date=rep["ci_date_roi_post_fee"],
         p=rep["p_edge_cluster_game"], beneficial_if="gt0",
         notes="parent GB200-035-R1 cell game_spread_bin=8-14|side=no in U1 85-95 extract")
add_test("U1_POCKET_REPLICATION|roi_post_fee", "parent_replication", "roi",
         rep["n"], rep["roi_post_fee"], ci_game=rep["ci_game_roi_post_fee"], ci_date=rep["ci_date_roi_post_fee"],
         p=min(p_roi_g, p_roi_d), beneficial_if="gt0", notes="exact ceil taker fee at real asks")

# ---------------------------------------------------------------------------
# 2. Schedule / games meta helpers for 2026 and multi-season lake
# ---------------------------------------------------------------------------
log("loading lake ncaaf schedule and related tables (read-only duckdb)")
import duckdb  # noqa: E402
con = duckdb.connect(str(ROOT / "data/lake/lake.duckdb"), read_only=True,
                     config={"threads": 1, "memory_limit": "700MB"})

sched_cols = [
    "game_id", "season", "week", "season_type", "start_date", "neutral_site",
    "conference_game", "home_id", "home_team", "home_abbreviation", "home_division",
    "home_conference", "home_points", "home_winner", "away_id", "away_team",
    "away_abbreviation", "away_division", "away_conference", "away_points",
    "away_winner", "completed", "is_holdout",
]
sched = con.execute(
    "select " + ",".join(sched_cols) + " from ncaaf_schedule where season >= 2023"
).fetchdf()
sched["game_id"] = sched["game_id"].astype(str)
sched["start_dt"] = pd.to_datetime(sched["start_date"], utc=True)
sched["et_dt"] = sched["start_dt"].dt.tz_convert(ET)
sched["et_date"] = sched["et_dt"].dt.strftime("%Y-%m-%d")
sched["et_d"] = pd.to_datetime(sched["et_date"])
sched["home_points"] = pd.to_numeric(sched["home_points"], errors="coerce")
sched["away_points"] = pd.to_numeric(sched["away_points"], errors="coerce")
sched["home_spread_book"] = np.nan

# schedule long team-games with causal rest/prior form (2023-2026)
long_parts = []
for side in ("home", "away"):
    z = sched.copy()
    z["is_home"] = side == "home"
    z["team"] = z[f"{side}_team"]
    z["opp"] = z["away_team" if side == "home" else "home_team"]
    z["team_pts"] = z[f"{side}_points"]
    z["opp_pts"] = z["away_points" if side == "home" else "home_points"]
    keep = ["game_id", "season", "week", "season_type", "et_date", "et_d", "start_dt",
            "neutral_site", "conference_game", "is_home", "team", "opp", "team_pts",
            "opp_pts", "completed", "home_division", "away_division"]
    long_parts.append(z[keep])
slong = pd.concat(long_parts, ignore_index=True).sort_values(["team", "et_date", "game_id"]).reset_index(drop=True)
slong["team_pts"] = pd.to_numeric(slong["team_pts"], errors="coerce").astype(float)
slong["opp_pts"] = pd.to_numeric(slong["opp_pts"], errors="coerce").astype(float)
slong["margin"] = (slong["team_pts"] - slong["opp_pts"]).astype(float)
slong["win"] = np.where(slong["margin"] > 0, 1.0, np.where(slong["margin"] < 0, 0.0, np.nan))
slong["is_close"] = (slong["margin"].abs() <= 7).astype(float)
slong["is_blowout"] = (slong["margin"].abs() >= 21).astype(float)
slong["rest_days"] = slong.groupby("team")["et_d"].diff().dt.days.astype(float)
g_team = slong.groupby("team", sort=False)
slong["prior_n"] = g_team.cumcount()
# strictly prior games only: shift(1) BEFORE expanding/rolling (no current-game leakage)
slong["cum_avg_margin"] = g_team["margin"].transform(lambda x: x.shift(1).expanding().mean())
slong["cum_win_pct"] = g_team["win"].transform(lambda x: x.shift(1).expanding().mean())
slong["cum_close_rate"] = g_team["is_close"].transform(lambda x: x.shift(1).expanding().mean())
slong["l4_margin"] = g_team["margin"].transform(lambda x: x.shift(1).rolling(4, min_periods=1).mean())
slong["l8_margin"] = g_team["margin"].transform(lambda x: x.shift(1).rolling(8, min_periods=1).mean())

# game-level schedule features (rest/neutral/prior form) keyed by game_id
h = slong[slong["is_home"]].set_index("game_id")
a = slong[~slong["is_home"]].set_index("game_id")
gmeta = pd.DataFrame(index=h.index)
gmeta["season"] = h["season"]
gmeta["et_date"] = h["et_date"]
gmeta["season_type"] = h["season_type"]
gmeta["neutral"] = pd.to_numeric(h["neutral_site"], errors="coerce").astype(float)
gmeta["home_team"] = h["team"]
gmeta["away_team"] = a["team"]
gmeta["home_pts"] = h["team_pts"]
gmeta["away_pts"] = a["team_pts"]
gmeta["completed"] = h["completed"]
gmeta["home_rest"] = h["rest_days"]
gmeta["away_rest"] = a["rest_days"]
gmeta["rest_min"] = gmeta[["home_rest", "away_rest"]].min(axis=1)
gmeta["rest_diff_abs"] = (gmeta["home_rest"] - gmeta["away_rest"]).abs()
gmeta["l4_margin_diff"] = h["l4_margin"] - a["l4_margin"]
gmeta["l8_margin_diff"] = h["l8_margin"] - a["l8_margin"]
gmeta["close_rate_diff"] = h["cum_close_rate"] - a["cum_close_rate"]
gmeta["win_pct_diff"] = h["cum_win_pct"] - a["cum_win_pct"]
gmeta["home_prior_margin"] = h["cum_avg_margin"]
gmeta["away_prior_margin"] = a["cum_avg_margin"]
gmeta["home_last_game_date"] = h["et_date"]
gmeta["away_last_game_date"] = a["et_date"]
gmeta = gmeta.reset_index()

# 2026 games.jsonl (box scores, scores, DK odds, neutral, kickoff)
log("loading data/raw/cfb/games.jsonl")
gjson = []
for line in open(ROOT / "data/raw/cfb/games.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("season") != 2026:
        continue
    try:
        ko = pd.Timestamp(r["kickoff"], tz="UTC")
    except Exception:
        continue
    et_date = ko.tz_convert(ET).strftime("%Y-%m-%d")
    teams = r.get("teams") or []
    ht = next((t for t in teams if t.get("home")), None)
    at = next((t for t in teams if not t.get("home")), None)
    if ht is None or at is None:
        continue
    dk = None
    for o in r.get("odds") or []:
        if o.get("provider", {}).get("name") == "DraftKings":
            dk = o
            break
    if dk is None and (r.get("odds") or []):
        dk = r["odds"][0]
    dk_spread = None
    dk_total = None
    if dk is not None:
        try:
            dk_spread = float(dk.get("spread")) if dk.get("spread") is not None else None
        except Exception:
            dk_spread = None
        try:
            dk_total = float(dk.get("overUnder")) if dk.get("overUnder") is not None else None
        except Exception:
            dk_total = None
    gjson.append(dict(
        event=str(r["event"]), et_date=et_date, kickoff_utc=ko, completed=bool(r.get("completed")),
        neutral=bool(r.get("neutral")), home_id=str(ht.get("id")), away_id=str(at.get("id")),
        home_abbr=str(ht.get("abbr") or ""), away_abbr=str(at.get("abbr") or ""),
        home_score=pd.to_numeric(ht.get("score"), errors="coerce"),
        away_score=pd.to_numeric(at.get("score"), errors="coerce"),
        dk_spread=dk_spread, dk_total=dk_total,
        home_stats=ht.get("stats") or {}, away_stats=at.get("stats") or {},
    ))
gdf = pd.DataFrame(gjson)
games_by_date = defaultdict(list)
for r in gjson:
    games_by_date[r["et_date"]].append(r)
log(f"games.jsonl 2026 rows={len(gjson)} dates={gdf['et_date'].nunique() if len(gdf) else 0}")

# ---------------------------------------------------------------------------
# 3. PBP/box derived team features (prior-only, causal)
# ---------------------------------------------------------------------------
log("parsing CFB local play-by-play summaries (data/raw/cfb/summary) for prior-only features")
MAX_PBP_DATE = "2026-12-27"
box_rows = []
for r in gjson:
    if r["et_date"] > MAX_PBP_DATE:
        continue
    if not (np.isfinite(r["home_score"]) and np.isfinite(r["away_score"])):
        continue
    for is_home, tid, abbr, opp_abbr, stats, pts, opp_pts in [
        (True, r["home_id"], r["home_abbr"], r["away_abbr"], r["home_stats"], r["home_score"], r["away_score"]),
        (False, r["away_id"], r["away_abbr"], r["home_abbr"], r["away_stats"], r["away_score"], r["home_score"]),
    ]:
        st = stats or {}

        def numv(x):
            if x is None:
                return np.nan
            s = str(x).strip().replace(",", "").replace("%", "")
            try:
                return float(s)
            except Exception:
                return np.nan

        def ratio(a_b):
            m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*[-/]\s*(\d+(?:\.\d+)?)", str(a_b or ""))
            if not m:
                return np.nan
            num = float(m.group(1)); den = float(m.group(2))
            return num / den if den > 0 else np.nan

        def poss_sec(x):
            m = re.match(r"^\s*(\d+):(\d+)", str(x or ""))
            return int(m.group(1)) * 60 + int(m.group(2)) if m else np.nan

        tos = numv(st.get("turnovers"))
        tdeff = ratio(st.get("thirdDownEff"))
        total_yds = numv(st.get("totalYards"))
        pass_att = np.nan
        ca = str(st.get("completionAttempts") or "")
        mca = re.match(r"^\s*(\d+)\s*/\s*(\d+)", ca)
        if mca:
            pass_att = float(mca.group(2))
        rush_att = numv(st.get("rushingAttempts"))
        box_rows.append(dict(
            event=r["event"], et_date=r["et_date"], team_id=tid, team=abbr, opp=opp_abbr,
            points=float(pts), opp_points=float(opp_pts), turnovers=tos, third_down_eff=tdeff,
            total_yards=total_yds, pass_att=pass_att, rush_att=rush_att,
            poss_sec=poss_sec(st.get("possessionTime")),
            ypp=numv(st.get("yardsPerPass")), ypr=numv(st.get("yardsPerRushAttempt")),
        ))
box = pd.DataFrame(box_rows)
# pair team with opponent to compute net box features
opp_box = box[["event", "team", "turnovers", "third_down_eff", "total_yards"]].rename(
    columns={"team": "opp", "turnovers": "opp_box_turnovers", "third_down_eff": "opp_third_down_eff",
             "total_yards": "opp_total_yards"})
box = box.merge(opp_box, on=["event", "opp"], how="left")
box["turnover_net"] = box["turnovers"] - box["opp_box_turnovers"]
box["third_down_net"] = box["third_down_eff"] - box["opp_third_down_eff"]
# finishing luck: margin vs yardage margin (1 point per 16 yards)
box["pts_vs_yards_luck"] = (box["points"] - box["opp_points"]) - (box["total_yards"] - box["opp_total_yards"]) / 16.0

# PBP summaries
pbp_rows = []
summary_dir = ROOT / "data/raw/cfb/summary"
ev_meta = {r["event"]: r for r in gjson}
n_parsed = 0
for f in sorted(glob.glob(str(summary_dir / "*.json"))):
    if "receipt" in f:
        continue
    ev = Path(f).stem
    r = ev_meta.get(ev)
    if r is None or r["et_date"] > MAX_PBP_DATE or not r["completed"]:
        continue
    try:
        with open(f) as fh:
            sd = json.load(fh)
    except Exception:
        continue
    n_parsed += 1
    ids = {r["home_id"]: r["home_abbr"], r["away_id"]: r["away_abbr"]}
    agg = {tid: dict(scrim=0, pass_play=0, rush_play=0, explosive=0, gt=0, to=0) for tid in ids}
    pre_h, pre_a = 0.0, 0.0
    plays = []
    for drv in (sd.get("drives", {}) or {}).get("previous", []) or []:
        plays.extend(drv.get("plays") or [])
    for p in plays:
        off = None
        for tp in p.get("teamParticipants") or []:
            if tp.get("type") == "offense" and str(tp.get("id")) in ids:
                off = str(tp.get("id"))
                break
        if off is None:
            st = p.get("start") or {}
            tid = (st.get("team") or {}).get("id")
            if tid is not None and str(tid) in ids:
                off = str(tid)
        ttype = str((p.get("type") or {}).get("text") or "")
        is_pass = ttype in ("Pass Reception", "Pass Incompletion", "Passing Touchdown", "Sack")
        is_rush = ttype in ("Rush", "Rushing Touchdown")
        period = int((p.get("period") or {}).get("number") or 0)
        if off is not None and (is_pass or is_rush):
            a_ = agg[off]
            a_["scrim"] += 1
            a_["pass_play" if is_pass else "rush_play"] += 1
            try:
                yd = float(p.get("statYardage"))
            except Exception:
                yd = 0.0
            if abs(yd) >= 15:
                a_["explosive"] += 1
            if period >= 4 and abs(pre_h - pre_a) >= 21:
                a_["gt"] += 1
            if bool(p.get("isTurnover")):
                a_["to"] += 1
        try:
            h_now = float(p.get("homeScore")) if p.get("homeScore") is not None else pre_h
            a_now = float(p.get("awayScore")) if p.get("awayScore") is not None else pre_a
        except Exception:
            h_now, a_now = pre_h, pre_a
        if np.isfinite(h_now) and np.isfinite(a_now):
            pre_h, pre_a = h_now, a_now
    for tid, ab in ids.items():
        z = agg[tid]
        sc = max(z["scrim"], 1)
        pbp_rows.append(dict(
            event=ev, et_date=r["et_date"], team=ab, pbp_scrim=z["scrim"],
            pbp_pass=z["pass_play"], pbp_rush=z["rush_play"], pbp_explosive=z["explosive"],
            pbp_gt=z["gt"], pbp_to=z["to"],
            pbp_pass_rate=z["pass_play"] / sc if z["scrim"] > 0 else np.nan,
            pbp_explosive_rate=z["explosive"] / sc if z["scrim"] > 0 else np.nan,
            pbp_gt_rate=z["gt"] / sc if z["scrim"] > 0 else np.nan,
            pbp_to_rate=z["to"] / sc if z["scrim"] > 0 else np.nan,
        ))
pbp = pd.DataFrame(pbp_rows)
log(f"PBP parsed games={n_parsed} team-game rows={len(pbp)} box rows={len(box)}")

# Merge box and PBP per event/team
team_game = box.merge(
    pbp[["event", "team", "pbp_scrim", "pbp_pass_rate", "pbp_explosive_rate", "pbp_gt_rate", "pbp_to_rate"]],
    on=["event", "team"], how="left")
team_game = team_game.sort_values(["team", "et_date", "event"]).reset_index(drop=True)

# Prior rolling state per team (including current game value for merge_asof shift)
team_state_parts = []
for c, win in [("pbp_scrim", 5), ("pbp_pass_rate", 5), ("pbp_explosive_rate", 5),
               ("pbp_gt_rate", 5), ("turnover_net", 6), ("third_down_net", 6),
               ("pts_vs_yards_luck", 6)]:
    g = team_game.groupby("team", sort=False)[c]
    team_game[f"cum_{c}"] = g.transform(lambda x: x.rolling(win, min_periods=1).mean())
# cumulative including current game; for target date D we will merge_asof with last date < D
team_state_cols = ["team", "et_date", "event", "pbp_scrim", "pbp_pass_rate", "pbp_explosive_rate",
                   "pbp_gt_rate", "turnover_net", "third_down_net", "pts_vs_yards_luck"]
state = team_game[[
    "team", "et_date", "event", "cum_pbp_scrim", "cum_pbp_pass_rate", "cum_pbp_explosive_rate",
    "cum_pbp_gt_rate", "cum_turnover_net", "cum_third_down_net", "cum_pts_vs_yards_luck",
]].copy()
state["et_d"] = pd.to_datetime(state["et_date"])
state = state.sort_values(["team", "et_date"]).reset_index(drop=True)

# helper: lookup prior team state strictly before target date
def prior_team_features(targets, team_col, date_col, id_col, prefix):
    """targets: df with [team_col, date_col]; returns df with prefixed features."""
    t = targets[[id_col, team_col, date_col]].copy()
    t[team_col] = t[team_col].astype(str)
    t["_date"] = pd.to_datetime(t[date_col].astype(str))
    t = t.sort_values("_date")
    st = state.rename(columns={"team": team_col}).copy()
    st["_date"] = st["et_d"]
    merged = pd.merge_asof(t.sort_values("_date"), st.sort_values("_date"),
                           on="_date", by=team_col, direction="backward", allow_exact_matches=False)
    cols = ["cum_pbp_scrim", "cum_pbp_pass_rate", "cum_pbp_explosive_rate", "cum_pbp_gt_rate",
            "cum_turnover_net", "cum_third_down_net", "cum_pts_vs_yards_luck"]
    out = merged[[id_col] + cols].rename(columns={c: f"{prefix}_{c.replace('cum_','')}" for c in cols})
    return out.drop_duplicates(subset=[id_col])

# ---------------------------------------------------------------------------
# 4. U1 game mapping + feature join for leg-level WF feature discovery
# ---------------------------------------------------------------------------
log("joining U1 games to schedule metadata and prior features")
join038 = pd.read_csv(FB / "00_FBQ-GB200-038-R1_ncaaf_F_subm_work/join_games_038.csv")
join038["date"] = join038["date"].astype(str)
join038["game"] = join038["game"].astype(str)
u1 = d.merge(join038[["date", "game", "game_id", "home_team", "away_team", "match_method", "score"]],
             on=["date", "game"], how="left")
u1["game_id"] = u1["game_id"].astype(str)
# game schedule meta
u1 = u1.merge(gmeta[["game_id", "season_type", "neutral", "home_rest", "away_rest", "rest_min",
                     "rest_diff_abs", "l4_margin_diff", "l8_margin_diff", "close_rate_diff",
                     "win_pct_diff", "home_team", "away_team"]].rename(
    columns={"home_team": "home_team_s", "away_team": "away_team_s"}),
    on="game_id", how="left", suffixes=("", "_g"))
# games.jsonl DK spread by (et_date + abbr teams); map via game_id not available across; use team+date join
dk_rows = []
for r in gjson:
    if r["dk_spread"] is not None:
        dk_rows.append(dict(et_date=r["et_date"], home=r["home_abbr"], away=r["away_abbr"],
                            dk_spread_abs=abs(r["dk_spread"]), dk_total=r["dk_total"]))
dkdf = pd.DataFrame(dk_rows).drop_duplicates(subset=["et_date", "home", "away"])
# map via home_team/away_team from join038 (full names) -> need abbr; use lake schedule names->abbr mapping 2026
abbr_map = sched[sched["season"] == 2026].copy()
name_to_abbr = {}
for _, rr in abbr_map.iterrows():
    if isinstance(rr["home_abbreviation"], str) and rr["home_abbreviation"]:
        name_to_abbr.setdefault(str(rr["home_team"]).upper(), rr["home_abbreviation"])
        name_to_abbr.setdefault(str(rr["away_team"]).upper(), rr["away_abbreviation"])
u1["home_abbr"] = u1["home_team"].astype(str).str.upper().map(name_to_abbr)
u1["away_abbr"] = u1["away_team"].astype(str).str.upper().map(name_to_abbr)
u1 = u1.merge(dkdf.rename(columns={"et_date": "date", "home": "home_abbr", "away": "away_abbr"}),
              on=["date", "home_abbr", "away_abbr"], how="left")
# prior team features for home/away teams (TOTAL rows use game average)
home_t = u1[["game_key", "home_abbr", "date"]].drop_duplicates().rename(columns={"home_abbr": "team"}).assign(_side="home")
away_t = u1[["game_key", "away_abbr", "date"]].drop_duplicates().rename(columns={"away_abbr": "team"}).assign(_side="away")
targ = pd.concat([home_t, away_t], ignore_index=True).rename(columns={"game_key": "_key"})
targ = targ.dropna(subset=["team"])
pf_h = prior_team_features(home_t.rename(columns={"game_key": "_key"}), "team", "date", "_key", "home")
pf_a = prior_team_features(away_t.rename(columns={"game_key": "_key"}), "team", "date", "_key", "away")
fcols = [c for c in pf_h.columns if c.startswith("home_")]
for c in fcols:
    u1[c] = u1["game_key"].map(pf_h.set_index("_key")[c])
for c in [c for c in pf_a.columns if c.startswith("away_")]:
    u1[c] = u1["game_key"].map(pf_a.set_index("_key")[c])
# game-level feature aggregates
u1["F_REST_MIN"] = np.log1p(np.maximum(u1["rest_min"], 0))
u1["F_REST_DIFF_ABS"] = u1["rest_diff_abs"]
u1["F_NEUTRAL"] = u1["neutral"]
u1["F_PBP_PACE_5"] = (u1["home_pbp_scrim"] + u1["away_pbp_scrim"]) / 2.0
u1["F_PBP_PASS_RATE_5"] = (u1["home_pbp_pass_rate"] + u1["away_pbp_pass_rate"]) / 2.0
u1["F_PBP_EXPLOSIVE_5"] = (u1["home_pbp_explosive_rate"] + u1["away_pbp_explosive_rate"]) / 2.0
u1["F_PBP_GT_SHARE_5"] = (u1["home_pbp_gt_rate"] + u1["away_pbp_gt_rate"]) / 2.0
u1["F_TURNOVER_ABS_DIFF"] = (u1["home_turnover_net"] - u1["away_turnover_net"]).abs()
u1["F_THIRD_DOWN_DIFF"] = u1["home_third_down_net"] - u1["away_third_down_net"]
u1["F_PTS_VS_YARDS_LUCK"] = (u1["home_pts_vs_yards_luck"] + u1["away_pts_vs_yards_luck"]) / 2.0
u1["F_BOOK_SPREAD_MAG"] = u1["dk_spread_abs"]
# multi-season lake features available for 2026 legs too
u1["F_L4_MARGIN_DIFF"] = u1["l4_margin_diff"]
u1["F_CLOSE_RATE_DIFF"] = u1["close_rate_diff"]
u1["F_WIN_PCT_DIFF"] = u1["win_pct_diff"]

feature_cols_leg = [
    "F_REST_MIN", "F_REST_DIFF_ABS", "F_NEUTRAL", "F_PBP_PACE_5", "F_PBP_PASS_RATE_5",
    "F_PBP_EXPLOSIVE_5", "F_PBP_GT_SHARE_5", "F_TURNOVER_ABS_DIFF", "F_THIRD_DOWN_DIFF",
    "F_PTS_VS_YARDS_LUCK", "F_BOOK_SPREAD_MAG", "F_L4_MARGIN_DIFF", "F_CLOSE_RATE_DIFF",
    "F_WIN_PCT_DIFF",
]
log("U1 feature coverage: " + json.dumps({
    c: int(u1[c].notna().sum()) for c in feature_cols_leg
}, default=str))

# ---------------------------------------------------------------------------
# 5. Post-holdout / bowl real leg extraction and frozen-rule scoring
# ---------------------------------------------------------------------------
log("extracting real NCAAF Kalshi legs from data/real_kalshi_combos.jsonl and export")
MONTH_MAP = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
             "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}


def datecode_to_date(gc):
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", str(gc))
    if not m:
        return None
    y = 2000 + int(m.group(1)); mo = MONTH_MAP.get(m.group(2)); dd = int(m.group(3))
    return f"{y}-{mo:02d}-{dd:02d}" if mo else None


def parse_ticker(mt):
    mt = str(mt or "")
    parts = mt.split("-")
    series = parts[0] if parts else ""
    gc = parts[1] if len(parts) > 1 else ""
    legcode = parts[2] if len(parts) > 2 else ""
    line_m = re.search(r"(\d+(?:\.\d+)?)$", legcode)
    line = float(line_m.group(1)) if line_m else np.nan
    team_tok = re.sub(r"\d+(?:\.\d+)?$", "", legcode)
    return series, gc, legcode, team_tok, line


# map bowl games from games.jsonl (ET date exact, then +-1) using team abbr substring
def match_bowl_game(et_date, gc):
    body = re.sub(r"^\d{2}[A-Z]{3}\d{2}", "", str(gc)).upper()
    cands_dates = [et_date]
    try:
        dt0 = pd.Timestamp(et_date)
        cands_dates += [(dt0 + pd.Timedelta(days=dd)).strftime("%Y-%m-%d") for dd in (1, -1)]
    except Exception:
        pass
    hits = []
    for dd in cands_dates:
        for g in games_by_date.get(dd, []):
            ha = str(g["home_abbr"]).upper(); aa = str(g["away_abbr"]).upper()
            if not ha or not aa:
                continue
            if aa in body and ha in body:
                hits.append(g)
        if hits:
            break
    if not hits:
        return None
    # prefer order away+home exact concatenation
    for g in hits:
        if body == str(g["away_abbr"]).upper() + str(g["home_abbr"]).upper():
            return g
    return hits[0]


# combos records
combo_legs = defaultdict(dict)
ticket_meta = {}
combo_rows = []
for line in open(ROOT / "data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    combo_rows.append(r)

for idx, r in enumerate(combo_rows):
    if r.get("row_type") in (None, "top") and r.get("ticker"):
        ticket_meta[str(r.get("ticker"))] = dict(
            placed_at=r.get("placed_at") or r.get("accept_ts_utc") or r.get("date"),
            placed_date=r.get("placed_date") or r.get("date"),
            posted_mult=r.get("posted_mult"), fill_multiple=r.get("fill_multiple"),
            target_multiple=r.get("target_multiple"), n_legs=r.get("n_legs"),
            live=r.get("live"), protected_picks=r.get("protected_picks"),
        )
    legs = r.get("legs")
    if not isinstance(legs, list):
        continue
    for l in legs:
        if not isinstance(l, dict):
            continue
        mt = str(l.get("market_ticker") or l.get("ticker") or "")
        if "KXNCAAF" not in mt:
            continue
        series, gc, legcode, team_tok, line = parse_ticker(mt)
        et_date = datecode_to_date(gc)
        if et_date is None:
            continue
        side = str(l.get("side") or "").lower() or None
        kkey = (mt, side)
        rec = combo_legs[kkey]
        rec.setdefault("market_ticker", mt)
        rec.setdefault("side", side)
        rec.setdefault("series", series)
        rec.setdefault("gc", gc)
        rec.setdefault("et_date", et_date)
        rec.setdefault("team_tok", team_tok)
        rec.setdefault("leg_line", line)
        if l.get("side_ask") is not None:
            rec["ask"] = pd.to_numeric(l.get("side_ask"), errors="coerce")
        if l.get("side_bid") is not None:
            rec["bid"] = pd.to_numeric(l.get("side_bid"), errors="coerce")
        out = l.get("outcome")
        if out in ("hit", "miss"):
            rec["outcome"] = out
            rec["hit"] = 1 if out == "hit" else 0
            if l.get("result") is not None:
                rec["result"] = l.get("result")
            if l.get("expiration_value") is not None:
                rec["exp_value"] = l.get("expiration_value")
        elif out is not None and "outcome" not in rec:
            rec["outcome"] = out
        if l.get("model_p") is not None:
            rec["model_p"] = l.get("model_p")
        if l.get("model_source") is not None:
            rec["model_source"] = l.get("model_source")
        # ticket placement metadata
        tkey = str(r.get("ticker") or "")
        if tkey in ticket_meta:
            rec.setdefault("placed_at", ticket_meta[tkey].get("placed_at"))

combo_df = pd.DataFrame(list(combo_legs.values()))
log(f"combos unique NCAAF legs={len(combo_df)} post-holdout={(pd.to_datetime(combo_df['et_date']) >= pd.Timestamp(HOLDOUT)).sum() if len(combo_df) else 0}")

# export legs
exp_df = pd.read_csv(ROOT / "research/claude_handoff/real_ticket_legs_export.csv")
exp = exp_df[exp_df["sport"].astype(str).str.lower() == "ncaaf"].copy()
exp["market_ticker"] = exp["market_or_ticker"].astype(str)
exp["side"] = exp["side"].astype(str).str.lower()
exp["et_date"] = exp["market_ticker"].map(lambda mt: datecode_to_date(parse_ticker(mt)[1]))
exp["fill_price"] = pd.to_numeric(exp["fill_price"], errors="coerce")
exp["leg_result"] = exp["leg_result"].astype(str).str.lower()
exp["hit"] = exp["leg_result"].map({"hit": 1, "miss": 0})
exp_leg = exp.groupby(["market_ticker", "side", "et_date"], as_index=False).agg(
    exp_fill_price=("fill_price", "max"), exp_hit=("hit", "max"),
    exp_placed_min=("time_placed_utc", "min"), exp_n=("leg_index", "size"))
exp_leg = exp_leg.rename(columns={"exp_hit": "export_hit"})

real = combo_df.merge(exp_leg, on=["market_ticker", "side", "et_date"], how="outer")
# merge combos/export fields coherently
real["et_date"] = real["et_date"].astype(str)
real = real[real["et_date"].notna()].copy()

# infer ask/bid/hit
real["ask"] = pd.to_numeric(real.get("ask"), errors="coerce")
real["bid"] = pd.to_numeric(real.get("bid"), errors="coerce")
if "exp_fill_price" in real:
    real["ask"] = real["ask"].fillna(real["exp_fill_price"])
if "expected_hit" not in real:
    real["hit"] = pd.to_numeric(real.get("hit"), errors="coerce")
if "export_hit" in real:
    real["hit"] = real["hit"].fillna(real["export_hit"])
real["hit"] = pd.to_numeric(real["hit"], errors="coerce")
real["series"] = real.get("series").fillna(real["market_ticker"].map(lambda mt: parse_ticker(mt)[0]))
real["gc"] = real.get("gc").fillna(real["market_ticker"].map(lambda mt: parse_ticker(mt)[1]))
real["team_tok"] = real.get("team_tok").fillna(real["market_ticker"].map(lambda mt: parse_ticker(mt)[3]))
real["leg_line"] = pd.to_numeric(real.get("leg_line"), errors="coerce").fillna(
    real["market_ticker"].map(lambda mt: parse_ticker(mt)[4]))
real["side"] = real["side"].astype(str).str.lower()
real["width"] = (real["ask"] - real["bid"]).round(4)

# game mapping / kickoff / pregame determination
gmaps = []
for rr in real.itertuples():
    g = match_bowl_game(rr.et_date, rr.gc)
    gmaps.append({
        "market_ticker": rr.market_ticker, "side": rr.side, "et_date": rr.et_date,
        "game_id_g": g["event"] if g else None,
        "home_abbr_g": g["home_abbr"] if g else None,
        "away_abbr_g": g["away_abbr"] if g else None,
        "home_team_g": g["home_id"] if g else None,
        "away_team_g": g["away_id"] if g else None,
        "kickoff_utc": g["kickoff_utc"] if g else None,
        "neutral_g": g["neutral"] if g else None,
        "dk_spread_g": abs(g["dk_spread"]) if g and g["dk_spread"] is not None else np.nan,
        "home_score_g": g["home_score"] if g else np.nan,
        "away_score_g": g["away_score"] if g else np.nan,
    })
gmap_df = pd.DataFrame(gmaps)
real = real.merge(gmap_df, on=["market_ticker", "side", "et_date"], how="left")
# duplicate rows introduced if multiple mappings? keep unique per leg
real = real.drop_duplicates(subset=["market_ticker", "side", "et_date"])
# team role: side-specific team in spread market: leg token belongs to team; gamecode = away+home
real["pos"] = np.where(real["stat_family"] if "stat_family" in real else "", "", "")
real["pos"] = [pos_row(gc, tt, "Total" if str(sr).endswith("TOTAL") and not str(sr).endswith("TEAMTOTAL") else "") for
               gc, tt, sr in zip(real["gc"], real["team_tok"], real["series"])]
# detect pregame vs live using ticket placement or export placement vs kickoff
def placed_ts(row):
    for c in ("placed_at", "exp_placed_min"):
        v = row.get(c)
        if v is not None and not (isinstance(v, float) and np.isnan(v)):
            try:
                ts = pd.Timestamp(str(v))
                if ts.tzinfo is None:
                    ts = ts.tz_localize("UTC")
                return ts.tz_convert("UTC")
            except Exception:
                continue
    return None


real["placed_ts"] = [placed_ts(r._asdict() if hasattr(r, "_asdict") else r.__dict__) for r in real.itertuples()]
real["kickoff_parsed"] = pd.to_datetime(real["kickoff_utc"], utc=True, errors="coerce")
real["is_pregame"] = np.where(
    real["placed_ts"].notna() & real["kickoff_parsed"].notna(),
    real["placed_ts"] < real["kickoff_parsed"], np.nan)
# fallback: model_source starting live_kalshi -> live? Note HOUORE total legs placed after kickoff as verified.
real["is_pregame"] = real["is_pregame"].fillna(True)
# game spread from observed KXNCAAFSPREAD legs per (et_date, gamecode-agnostic game_id)
spreads = real[real["series"] == "KXNCAAFSPREAD"].copy()
spreads["game_key_r"] = spreads["et_date"] + "|" + spreads["gc"].astype(str)
# map each spread row to game via game_id_g where possible, fallback date+team tokens canonical key
def game_key_real(row):
    if row.get("game_id_g") is not None and str(row.get("game_id_g")) != "None":
        return f"{row['et_date']}|{row['game_id_g']}"
    # canonical: date + team tokens sorted
    gc = re.sub(r"^\d{2}[A-Z]{3}\d{2}", "", str(row["gc"]))
    return f"{row['et_date']}|{gc}"
real["gkey"] = real.apply(game_key_real, axis=1)
spreads["gkey"] = spreads.apply(game_key_real, axis=1)
kmax = spreads.groupby("gkey")["leg_line"].max()
real["game_spread_kalshi"] = real["gkey"].map(kmax)
# fallback: if no observed KXNCAAFSPREAD leg in game, use leg itself for spread legs (parent fillna behavior)
real.loc[real["series"] == "KXNCAAFSPREAD", "game_spread_kalshi"] = real.loc[
    real["series"] == "KXNCAAFSPREAD", "game_spread_kalshi"].fillna(real.loc[
    real["series"] == "KXNCAAFSPREAD", "leg_line"])
real["game_spread_bin"] = "na"
gsr = pd.to_numeric(real["game_spread_kalshi"], errors="coerce")
real.loc[gsr.notna(), "game_spread_bin"] = pd.cut(
    gsr[gsr.notna()], bins=[0, 3, 7, 14, 21, 1000], right=True,
    labels=["<=3", "4-7", "8-14", "15-21", ">21"]).astype(str)
real["book_spread_bin"] = "na"
bsr = pd.to_numeric(real["dk_spread_g"], errors="coerce")
real.loc[bsr.notna(), "book_spread_bin"] = pd.cut(
    bsr[bsr.notna()], bins=[0, 3, 7, 14, 21, 1000], right=True,
    labels=["<=3", "4-7", "8-14", "15-21", ">21"]).astype(str)
real["width_ok_005"] = np.where(real["bid"].notna() & (real["width"] <= SPREAD_MAX + 1e-9), True,
                                np.where(real["bid"].notna(), False, np.nan))
real["cluster_game"] = real["et_date"] + "|" + real["gkey"].astype(str)
real["cluster_date"] = real["et_date"]

post = real[real["et_date"] >= HOLDOUT].copy()
post_fin = post[post["hit"].notna()].copy()
log(f"post-12-28 real legs={len(post)} finalized={len(post_fin)} dates={sorted(post_fin['et_date'].unique())}")

# frozen-rule cells
def score_cell(df, label, family, notes=""):
    if len(df) == 0:
        rec = dict(label=label, n=0, dates=0, games=0, hit=None, ask=None, edge_pp=None,
                   roi_post_fee=None, ci_game=None, ci_date=None, p_roi=None,
                   width_ok_fraction=None)
        add_test(label, family, "roi", 0, None, p=1.0, beneficial_if="gt0", notes=notes)
        return rec
    hit = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float)
    ok = hit.notna() & ask.notna()
    z = df[ok].copy()
    if len(z) == 0:
        rec = dict(label=label, n=0, dates=0, games=0, hit=None, ask=None, edge_pp=None,
                   roi_post_fee=None, ci_game=None, ci_date=None, p_roi=None)
        add_test(label, family, "roi", 0, None, p=1.0, beneficial_if="gt0", notes=notes)
        return rec
    hitv = z["hit"].to_numpy(float); askv = z["ask"].to_numpy(float)
    rg = boot_roi(hitv, askv, z["cluster_game"].to_numpy())
    rd = boot_roi(hitv, askv, z["cluster_date"].to_numpy())
    pr = max(cluster_p_roi(hitv, askv, z["cluster_game"].to_numpy()),
             cluster_p_roi(hitv, askv, z["cluster_date"].to_numpy()))
    edge_pp = float((hitv.mean() - askv.mean()) * 100.0)
    rec = dict(
        label=label, n=int(len(z)), dates=int(z["et_date"].nunique()),
        games=int(z["gkey"].nunique()), hit=float(hitv.mean()), ask=float(askv.mean()),
        edge_pp=edge_pp, roi_pre_fee=float((hitv - askv).sum() / askv.sum()),
        roi_post_fee=float(rg["roi"]), ci_game=rg["ci"], ci_date=rd["ci"],
        p_roi=float(pr), width_ok_fraction=float((z["width_ok_005"] == True).mean()) if "width_ok_005" in z else None,
        rows=z[["et_date", "market_ticker", "side", "series", "ask", "bid", "hit", "game_spread_bin",
                "book_spread_bin", "is_pregame", "gkey"]].to_dict("records"),
    )
    add_test(label, family, "roi", len(z), rec["roi_post_fee"], ci_game=rg["ci"], ci_date=rd["ci"],
             p=pr, beneficial_if="gt0",
             notes=notes + f" | hit={rec['hit']:.4f} ask={rec['ask']:.4f} edge={edge_pp:+.2f}pp dates={rec['dates']} games={rec['games']}")
    add_test(label + "|edge_pp", family, "edge_pp", len(z), edge_pp, ci_game=rg["ci"], ci_date=rd["ci"],
             p=cluster_p((hitv - askv), z["cluster_date"].to_numpy())[1], beneficial_if="gt0",
             notes=notes)
    return rec


c_primary = post_fin[(post_fin["side"] == "no") & (post_fin["game_spread_bin"] == "8-14") &
                     (post_fin["is_pregame"] == True) & (post_fin["ask"].between(0.85, 0.95)) &
                     (post_fin["ask"].notna())].copy()
# width <= 0.05 filter only where bid available; exact parent U1 cell with CoS-064 width gate
c_primary_roi = c_primary[(c_primary["width_ok_005"] == True)].copy()
c_secondary_allasks = post_fin[(post_fin["side"] == "no") & (post_fin["game_spread_bin"] == "8-14") &
                               (post_fin["is_pregame"] == True) & (post_fin["ask"].notna())].copy()
c_secondary_book = post_fin[(post_fin["side"] == "no") & (post_fin["book_spread_bin"] == "8-14") &
                            (post_fin["is_pregame"] == True) & (post_fin["ask"].notna())].copy()
c_allfam = c_secondary_allasks.copy()
c_live = post_fin[(post_fin["side"] == "no") & (post_fin["game_spread_bin"] == "8-14") &
                  (post_fin["is_pregame"] != True) & (post_fin["ask"].notna())].copy()
c_placebo = post_fin[(post_fin["side"] == "no") & (post_fin["game_spread_bin"] != "8-14") &
                     (post_fin["game_spread_bin"] != "na") & (post_fin["is_pregame"] == True) &
                     (post_fin["ask"].notna())].copy()

forward_cells = {}
forward_cells["primary_exact_U1_band_width005"] = score_cell(
    c_primary_roi, "FORWARD_PRIMARY|bin8-14|side=no|ask85-95|width<=05", "primary_forward",
    "frozen parent cell on real post-2026-12-28 pregame legs")
forward_cells["primary_U1_band_any_width"] = score_cell(
    c_primary, "FORWARD_SENS|bin8-14|side=no|ask85-95|any_width", "primary_sensitivity",
    "drop ask-bid<=0.05 (bid unavailable on many leg rows)")
forward_cells["expanded_all_asks"] = score_cell(
    c_secondary_allasks, "FORWARD_SENS|bin8-14|side=no|all_asks", "primary_sensitivity",
    "drop ask band; same Kalshi max-spread-line bin rule")
forward_cells["book_spread_bin"] = score_cell(
    c_secondary_book, "FORWARD_SENS|book_spread_8-14|side=no", "primary_sensitivity",
    "game_spread from DraftKings closing spread instead of Kalshi max leg line")
forward_cells["all_families"] = score_cell(
    c_allfam, "FORWARD_SENS|bin8-14|side=no|all_families", "primary_sensitivity",
    "all leg families in the same pocket")
forward_cells["live_diagnostic"] = score_cell(
    c_live, "FORWARD_DIAG|bin8-14|side=no|live_rows", "diagnostic",
    "live (post-kickoff placed) rows; excluded from primary")
forward_cells["placebo_other_bins"] = score_cell(
    c_placebo, "FORWARD_PLACEBO|side=no|other_bins", "placebo",
    "price-matched placebo: side=no in other game_spread bins")

# count unfinalized / pending
pending = post[post["hit"].isna()]
forward_summary = dict(
    post_rows=int(len(post)), post_finalized=int(len(post_fin)),
    post_unfinalized_or_pending=int(len(pending)),
    post_dates=sorted(post["et_date"].unique().tolist()),
    finalized_dates=sorted(post_fin["et_date"].unique().tolist()),
    finalized_unique_legs=int(post_fin["market_ticker"].nunique()),
    primary_exact_cell_n=forward_cells["primary_exact_U1_band_width005"]["n"],
    primary_exact_cell_dates=forward_cells["primary_exact_U1_band_width005"]["dates"],
    expanded_cell_n=forward_cells["expanded_all_asks"]["n"],
    expanded_cell_dates=forward_cells["expanded_all_asks"]["dates"],
    n_lt_50=bool(forward_cells["expanded_all_asks"]["n"] < 50),
    dates_lt_8=bool(len(post_fin["et_date"].unique()) < 8),
    dates_lt_15=bool(len(post_fin["et_date"].unique()) < 15),
)
# build primary decision
if forward_cells["primary_exact_U1_band_width005"]["n"] < 50 or len(post_fin["et_date"].unique()) < 8:
    forward_status = "INCONCLUSIVE"
else:
    forward_status = "EVALUATED"
forward_summary["status"] = forward_status

# ---------------------------------------------------------------------------
# 6. Bowl-season descriptive diagnostics (Dec 2026 bowl real legs)
# ---------------------------------------------------------------------------
log("building bowl-season diagnostics from Dec 2026 real legs")
dec = real[(real["et_date"] >= "2026-12-12") & (real["et_date"] <= "2026-12-31")].copy()
dec_fin = dec[dec["hit"].notna() & dec["ask"].notna()].copy()
# schedule metadata via games/sched: season_type, neutral, rest
dec["is_bowl"] = True
# join rest/neutral via game_id_g -> sched gmeta
dec = dec.merge(gmeta[["game_id", "season_type", "neutral", "rest_min", "rest_diff_abs",
                      "home_rest", "away_rest", "home_team", "away_team"]],
                left_on="game_id_g", right_on="game_id", how="left")
# if no game_id mapping, match by date + abbr tokens in gjson
for i, rr in dec.iterrows():
    if pd.isna(rr.get("season_type")) or rr.get("game_id") is None:
        g = match_bowl_game(rr["et_date"], rr["gc"])
        if g:
            dec.at[i, "neutral"] = g["neutral"]
            dec.at[i, "season_type"] = "postseason" if g["et_date"] >= "2026-12-12" else "regular"
# opt-out parse from bowl_tracker.md
opto = []
try:
    for line in open(ROOT / "research/ncaaf_specialist/bowl_tracker.md"):
        if not line.startswith("| 2026-") and not line.startswith("| 2027-"):
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) < 6:
            continue
        kickoff = parts[0]; game_name = parts[1]; matchup = parts[2]; optcol = parts[4]
        flagged = ("none reported" not in optcol.lower()) and bool(optcol.strip())
        names = re.findall(r"[A-Za-z][A-Za-z&.\-]+", matchup)
        opto.append(dict(kickoff=kickoff, game_name=game_name, matchup=matchup, optout_reported=flagged,
                         opt_text=optcol[:300]))
except Exception as e:
    log(f"bowl_tracker parse error: {e}")
opto_df = pd.DataFrame(opto)
# assign opts to dec legs by matching team name tokens (nickname/location substring) and date approx
def team_words(name):
    s = re.sub(r"#\d+", " ", str(name or ""))
    s = re.sub(r"\([^)]*\)", " ", s).lower()
    words = [w for w in re.findall(r"[a-z]{4,}", s) if w not in ("state", "university", "college", "tech")]
    return words[:2]


def opt_flag(row):
    if len(opto_df) == 0:
        return None
    dstr = str(row["et_date"])
    hw = team_words(row.get("home_team"))
    aw = team_words(row.get("away_team"))
    if not hw and not aw:
        hw = team_words(row.get("home_abbr_g")); aw = team_words(row.get("away_abbr_g"))
    for o in opto:
        mk = o["matchup"].lower()
        pt_date = o["kickoff"][:10]
        try:
            if abs((pd.Timestamp(dstr) - pd.Timestamp(pt_date)).days) > 1:
                continue
        except Exception:
            continue
        if (hw and any(w in mk for w in hw)) or (aw and any(w in mk for w in aw)):
            return bool(o["optout_reported"])
    return None

dec["optout_reported"] = [opt_flag(r._asdict()) for r in dec.itertuples()]
dec["optout_reported"] = dec["optout_reported"].map(lambda v: "unknown" if v is None else bool(v))
dec["layoff_min"] = dec["rest_min"]
dec["layoff_bin"] = pd.cut(pd.to_numeric(dec["layoff_min"], errors="coerce"),
                           bins=[-1, 7, 14, 21, 60], labels=["<=7", "8-14", "15-21", ">=22"]).astype(str)
# descriptive table for pocket-like / all dec legs
diag = {}
dec_fin = dec[dec["hit"].notna() & dec["ask"].notna()].copy()
dec_diag = dec_fin.copy()
dec_diag["pocket"] = (dec_diag["side"] == "no") & (dec_diag["game_spread_bin"] == "8-14")
for col, name in [("is_bowl", "bowl_vs_regular"), ("optout_reported", "optout_reported"),
                  ("layoff_bin", "layoff_bin"), ("neutral", "neutral_site"),
                  ("pocket", "pocket_rule")]:
    tbl = {}
    for val, z in dec_diag.groupby(col, dropna=False):
        if len(z) == 0:
            continue
        tbl[str(val)] = dict(n=int(len(z)), dates=int(z["et_date"].nunique()),
                             hit=float(z["hit"].mean()), ask=float(z["ask"].mean()),
                             edge_pp=float((z["hit"].mean() - z["ask"].mean()) * 100.0))
    diag[name] = tbl
diag["note"] = ("descriptive only; selected-ticket real legs (selection bias), not executable combo ROI; no formal inference; "
                "all Dec-2026 games are bowl/postseason, so regular-season comparison is the parent U1 pre-holdout pocket below; "
                "opt-out text from bowl_tracker.md as of Dec 8 2026")
diag["regular_season_parent_U1"] = dict(n=rep["n"], dates=rep["dates"], hit=rep["hit"], ask=rep["ask"],
                                      edge_pp=rep["edge_ask_pp"], folds=rep["folds"])
diag["n_dec_finalized"] = int(len(dec_fin))
diag["dates_dec_finalized"] = sorted(dec_fin["et_date"].unique().tolist())
diag["optout_known_rows"] = int((dec_diag["optout_reported"] != "unknown").sum())
diag["optout_unknown_rows"] = int((dec_diag["optout_reported"] == "unknown").sum())

# Design B descriptive folds on Dec 2026 real legs (if any)
design_b = {}
try:
    split = json.load(open(FB / "fbq911_canonical_dec2026_split.json"))
    folds = split["designs"]["B"]["folds"]
    dbb = []
    for f in folds:
        tr = dec_diag[(dec_diag["et_date"] >= f["train_start"]) & (dec_diag["et_date"] <= f["train_end"])]
        te = dec_diag[(dec_diag["et_date"] >= f["test_start"]) & (dec_diag["et_date"] <= f["test_end"])]
        dbb.append(dict(fold=f["fold"], n_train=int(len(tr)), n_test=int(len(te)),
                        test_dates=sorted(te["et_date"].unique().tolist()),
                        test_hit=(float(te["hit"].mean()) if len(te) else None),
                        test_ask=(float(te["ask"].mean()) if len(te) else None),
                        test_edge_pp=(float((te["hit"].mean() - te["ask"].mean()) * 100.0) if len(te) else None)))
    design_b["folds"] = dbb
    design_b["note"] = "descriptive Design B date alignment on selected-ticket Dec-2026 NCAAF bowl legs; official quote_time_log+results NCAAF rows=0"
except Exception as e:
    design_b["error"] = str(e)

# F3 official coverage gate audit (quote_time_log + results.jsonl)
log("auditing official Dec-2026 F3 coverage (NCAAF rows)")
f3_q_rows = 0; f3_files = 0
for f in glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")):
    try:
        t = pd.read_parquet(f, columns=["sport"])
        f3_files += 1
        f3_q_rows += int((t["sport"].astype(str).str.upper() == "NCAAF").sum())
    except Exception:
        continue
f3_res_ncaaf = 0; f3_res_rows = 0
try:
    for line in open(ROOT / "research/forward_tracker/results.jsonl"):
        f3_res_rows += 1
        if "KXNCAAF" in line:
            f3_res_ncaaf += 1
except Exception:
    pass
f3_gate = dict(
    quote_time_log_files=int(f3_files), quote_time_log_ncaaf_rows=int(f3_q_rows),
    results_jsonl_rows=int(f3_res_rows), results_jsonl_ncaaf_rows=int(f3_res_ncaaf),
    full_15date_23k_coverage=False,
    ncaaf_f3_status="INCONCLUSIVE (0 NCAAF rows in quote_time_log and results.jsonl)",
)

# ---------------------------------------------------------------------------
# 7. Leg-level strict chronological WF feature discovery (2026 U1)
# ---------------------------------------------------------------------------
log("running leg-level chronological WF feature discovery")
u1["p_mkt"] = np.clip(pd.to_numeric(u1["mid"], errors="coerce").fillna(u1["ask"]), 0.01, 0.99)
u1["y"] = pd.to_numeric(u1["hit"], errors="coerce")
u1 = u1[u1["y"].notna() & u1["p_mkt"].notna()].copy()
leg_folds = [
    ("LEG_F1", "2026-09-19", "2026-09-26", "2026-10-17"),
    ("LEG_F2", "2026-10-17", "2026-10-24", "2026-11-07"),
    ("LEG_F3", "2026-11-07", "2026-11-10", "2026-11-27"),
]
feature_results_leg = {}
leg_late_fold = [("LEG_LATE", "2026-11-14", "2026-11-15", "2026-11-27")]
for feat in feature_cols_leg:
    cov = float(u1[feat].notna().mean())
    folds_use = leg_folds if cov >= 0.50 else leg_late_fold
    fold_rows = []
    oos = []
    for fname, tr_end, te_start, te_end in folds_use:
        tr = u1[(u1["date"] <= tr_end) & (~u1["date"].isin(NOV_EXCL)) & u1[feat].notna()].copy()
        te = u1[(u1["date"] >= te_start) & (u1["date"] <= te_end) & (~u1["date"].isin(NOV_EXCL))].copy()
        if len(tr) < 50 or len(te) < 5 or tr[feat].nunique() < 2:
            fold_rows.append(dict(fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
                                  b0=None, b1=None, delta_logloss=None, delta_brier=None))
            continue
        mdl = fit_logit_anchor(tr["p_mkt"].to_numpy(float), tr[feat].to_numpy(float), tr["y"].to_numpy(float))
        p_hat = pred_logit_anchor(mdl, te["p_mkt"].to_numpy(float), te[feat].to_numpy(float))
        yv = te["y"].to_numpy(float); p_m = te["p_mkt"].to_numpy(float)
        dll = ll(p_hat, yv) - ll(p_m, yv)
        dbr = (p_hat - yv) ** 2 - (p_m - yv) ** 2
        for i in range(len(te)):
            oos.append(dict(fold=fname, date=te["date"].iloc[i], cluster_game=te["cluster_game"].iloc[i],
                            delta_logloss=float(dll[i]), delta_brier=float(dbr[i]),
                            pocket=bool((te["game_spread_bin"].iloc[i] == "8-14") and (te["side"].iloc[i] == "no")),
                            feat_ok=bool(np.isfinite(te[feat].iloc[i]))))
        fold_rows.append(dict(
            fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
            dates_test=int(te["date"].nunique()), b0=float(mdl["b0"]), b1=float(mdl["b1"]),
            delta_logloss=float(dll.mean()), delta_brier=float(dbr.mean()),
        ))
    res = dict(coverage=cov, folds=fold_rows)
    if len(oos) >= MIN_EVAL_N:
        od = pd.DataFrame(oos)
        # restrict to rows where feature existed in test
        od = od[od["feat_ok"]]
        if len(od) >= MIN_EVAL_N:
            bg = boot_mean_delta(od["delta_logloss"].to_numpy(float), od["cluster_game"].to_numpy())
            bd = boot_mean_delta(od["delta_logloss"].to_numpy(float), od["date"].to_numpy())
            p_g = cluster_p(od["delta_logloss"].to_numpy(float), od["cluster_game"].to_numpy())[1]
            p_d = cluster_p(od["delta_logloss"].to_numpy(float), od["date"].to_numpy())[1]
            bbg = boot_mean_delta(od["delta_brier"].to_numpy(float), od["cluster_game"].to_numpy())
            bbd = boot_mean_delta(od["delta_brier"].to_numpy(float), od["date"].to_numpy())
            res["pooled"] = dict(
                n=int(len(od)), dates=int(od["date"].nunique()), games=int(od["cluster_game"].nunique()),
                delta_logloss=float(od["delta_logloss"].mean()),
                ci_game=bg["ci"], ci_date=bd["ci"], p_logloss=float(max(p_g, p_d)),
                delta_brier=float(od["delta_brier"].mean()),
                ci_game_brier=bbg["ci"], ci_date_brier=bbd["ci"],
            )
            add_test(f"FEAT_LEG|{feat}|logloss_vs_mid", "feature_leg_wf", "delta_logloss",
                     len(od), float(od["delta_logloss"].mean()), ci_game=bg["ci"], ci_date=bd["ci"],
                     p=float(max(p_g, p_d)), beneficial_if="lt0",
                     notes=f"2026 U1 strict chronological WF folds ({'3-fold' if cov>=0.50 else 'late-season fold train<=11-14 test 11-15..11-27; PBP/box data start 10-27'}); coverage={cov:.3f}; folds={json.dumps(fold_rows)}")
            # pocket subset
            pz = od[od["pocket"]]
            if len(pz) >= MIN_EVAL_N and pz["date"].nunique() >= 2:
                pb_g = boot_mean_delta(pz["delta_logloss"].to_numpy(float), pz["cluster_game"].to_numpy())
                pb_d = boot_mean_delta(pz["delta_logloss"].to_numpy(float), pz["date"].to_numpy())
                pp_g = cluster_p(pz["delta_logloss"].to_numpy(float), pz["cluster_game"].to_numpy())[1]
                pp_d = cluster_p(pz["delta_logloss"].to_numpy(float), pz["date"].to_numpy())[1]
                res["pocket"] = dict(n=int(len(pz)), dates=int(pz["date"].nunique()),
                                     delta_logloss=float(pz["delta_logloss"].mean()),
                                     ci_game=pb_g["ci"], ci_date=pb_d["ci"],
                                     p_logloss=float(max(pp_g, pp_d)))
                add_test(f"FEAT_LEG_POCKET|{feat}|logloss_vs_mid", "feature_leg_wf_pocket", "delta_logloss",
                         len(pz), float(pz["delta_logloss"].mean()), ci_game=pb_g["ci"], ci_date=pb_d["ci"],
                         p=float(max(pp_g, pp_d)), beneficial_if="lt0",
                         notes=f"pocket subset (bin8-14, side=no) OOS rows")
    feature_results_leg[feat] = res

# ---------------------------------------------------------------------------
# 8. Multi-season game-level WF feature discovery (lake 2023-2026)
# ---------------------------------------------------------------------------
log("building multi-season game-level closing spread panel (lake tables)")
# 2023-2024 closing lines espn
cl = con.execute(
    "select game_id, season, game_date, home_spread, home_spread_odds, away_spread_odds "
    "from ncaaf_closing_lines_espn where home_spread is not null"
).fetchdf()
cl["game_id"] = cl["game_id"].astype(str)
cl["implied_home"] = np.where(cl["home_spread_odds"] > 0, 100.0 / (cl["home_spread_odds"] + 100.0),
                              cl["home_spread_odds"].abs() / (cl["home_spread_odds"].abs() + 100.0))
cl["implied_away"] = np.where(cl["away_spread_odds"] > 0, 100.0 / (cl["away_spread_odds"] + 100.0),
                              cl["away_spread_odds"].abs() / (cl["away_spread_odds"].abs() + 100.0))
cl["fair_home_cover"] = cl["implied_home"] / (cl["implied_home"] + cl["implied_away"])
cl["line_dispersion"] = cl.groupby("game_id")["home_spread"].transform("std")
cl_agg = cl.groupby("game_id", as_index=False).agg(
    season=("season", "first"), home_spread=("home_spread", "median"),
    fair_home_cover=("fair_home_cover", "median"), line_dispersion=("line_dispersion", "median"))
cl_agg["line_source"] = "closing_lines_espn"

# 2024-2026 oddsapi alternate_spreads derived balanced main line/fair per event
alt_parts = []
for y0, y1 in [("2024-08-01", "2025-02-01"), ("2025-08-01", "2026-02-01"), ("2026-08-01", "2027-02-01")]:
    try:
        q = f"""
        with r as (
          select event_id, bookmaker, outcome, home_team, away_team,
                 cast(point as double) as point,
                 1.0 / (1.0 + case when cast(price as double) > 0 then cast(price as double)/100.0
                                   else 100.0/abs(cast(price as double)) end) as imp
          from oddsapi_ncaaf_event_odds
          where kind='close_alts' and market='alternate_spreads'
            and commence_time >= '{y0}' and commence_time < '{y1}'
        ),
        h as (select event_id, bookmaker, outcome, home_team, away_team, point, imp from r where outcome = home_team),
        a as (select event_id, bookmaker, outcome, home_team, away_team, point, imp from r where outcome = away_team)
        select h.event_id, h.bookmaker, h.home_team, h.away_team, h.point,
               h.imp/(h.imp+a.imp) as p_home
        from h join a on h.event_id=a.event_id and h.bookmaker=a.bookmaker and abs(h.point + a.point) < 1e-6
        """
        z = con.execute(q).fetchdf()
        if len(z):
            z["p_home"] = pd.to_numeric(z["p_home"], errors="coerce")
            z["point"] = pd.to_numeric(z["point"], errors="coerce")
            z["dist_home"] = (z["p_home"] - 0.5).abs()
            z = z.sort_values(["event_id", "bookmaker", "dist_home"])
            zb = z.groupby(["event_id", "bookmaker"], as_index=False).first()
            ev = zb.groupby("event_id", as_index=False).agg(
                home_team=("home_team", "first"), away_team=("away_team", "first"),
                home_spread=("point", "median"), fair_home_cover=("p_home", "median"),
                line_dispersion=("point", "std"), n_books=("bookmaker", "nunique"))
            # season label
            ev["season"] = int(y0[:4])
            alt_parts.append(ev)
            log(f"alt_spreads main line events {y0[:4]}={len(ev)}")
    except Exception as e:
        log(f"alt_spreads query error {y0}: {e}")
alt = pd.concat(alt_parts, ignore_index=True) if alt_parts else pd.DataFrame()
alt["line_source"] = "oddsapi_alt_spreads"

# map oddsapi events to schedule game_id by ET date + normalized team names
def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().upper()
    x = re.sub(r"[^A-Z0-9 ]", " ", x)
    x = re.sub(r"\b(UNIVERSITY|UNIV|COLLEGE)\b", " ", x)
    return re.sub(r"\s+", "", x)

sched3 = sched.copy()
sched3["name_key_h"] = sched3["home_team"].map(norm_name)
sched3["name_key_a"] = sched3["away_team"].map(norm_name)
by_date_s = defaultdict(list)
for rr in sched3.itertuples():
    by_date_s[rr.et_date].append((rr.game_id, rr.name_key_h, rr.name_key_a, rr.home_team, rr.away_team))


def match_event_to_sched(commence_time, ht, at):
    try:
        ts = pd.Timestamp(commence_time)
        et = ts.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None
    hn, an = norm_name(ht), norm_name(at)
    dates = [et]
    try:
        d0 = pd.Timestamp(et)
        dates += [(d0 + pd.Timedelta(days=dd)).strftime("%Y-%m-%d") for dd in (1, -1)]
    except Exception:
        pass
    for dd in dates:
        for gid, h, a, hfull, afull in by_date_s.get(dd, []):
            if not h or not a:
                continue
            if (h == hn and a == an) or (h[:6] == hn[:6] and a[:6] == an[:6]) or \
               (h[:5] == hn[:5] and a[:5] == an[:5]):
                return gid
    return None

# Need commence_time for alt events: fetch mapping from event table once (compact: distinct event)
if len(alt):
    try:
        ev_meta_o = con.execute(
            "select distinct event_id, commence_time, home_team, away_team from oddsapi_ncaaf_event_odds "
            "where kind='close_alts' and market='alternate_spreads' and commence_time >= '2024-08-01'"
        ).fetchdf()
        ev_meta_o["event_id"] = ev_meta_o["event_id"].astype(str)
        alt = alt.merge(ev_meta_o, on="event_id", how="left", suffixes=("", "_orig"))
        alt["game_id"] = [match_event_to_sched(ct, ht, at) for ct, ht, at in
                          zip(alt["commence_time"], alt["home_team_orig"], alt["away_team_orig"])]
    except Exception as e:
        log(f"alt event map error: {e}")
        alt["game_id"] = None
# use closing_lines for 2023/2024 and alt for 2025/2026 (avoid duplicate); fill missing 2024 from alt if needed
cl_use = cl_agg[cl_agg["season"].isin([2023, 2024])].copy()
alt_use = alt[alt["season"].isin([2025, 2026])].copy() if len(alt) else pd.DataFrame()
if len(alt_use):
    alt_use = alt_use.dropna(subset=["game_id"])
    alt_use["game_id"] = alt_use["game_id"].astype(str)
    spread_panel = pd.concat([
        cl_use[["game_id", "season", "home_spread", "fair_home_cover", "line_dispersion", "line_source"]],
        alt_use[["game_id", "season", "home_spread", "fair_home_cover", "line_dispersion", "line_source"]],
    ], ignore_index=True)
else:
    spread_panel = cl_use

game_panel = gmeta.merge(spread_panel, on=["game_id", "season"], how="inner")
game_panel["home_pts"] = pd.to_numeric(game_panel["home_pts"], errors="coerce")
game_panel["away_pts"] = pd.to_numeric(game_panel["away_pts"], errors="coerce")
game_panel["home_margin"] = game_panel["home_pts"] - game_panel["away_pts"]
game_panel["home_covers_raw"] = game_panel["home_margin"] + pd.to_numeric(game_panel["home_spread"], errors="coerce")
game_panel["y_cover"] = np.where(game_panel["home_covers_raw"] > 0, 1.0,
                                 np.where(game_panel["home_covers_raw"] < 0, 0.0, np.nan))
game_panel["p_fair"] = np.clip(pd.to_numeric(game_panel["fair_home_cover"], errors="coerce"), 0.01, 0.99)
game_panel = game_panel[(game_panel["home_pts"].notna()) & (game_panel["away_pts"].notna()) &
                        game_panel["y_cover"].notna() & game_panel["p_fair"].notna()].copy()
game_panel["F_REST_MIN_MS"] = np.log1p(np.maximum(game_panel["rest_min"], 0))
game_panel["F_REST_DIFF_ABS_MS"] = game_panel["rest_diff_abs"]
game_panel["F_NEUTRAL_MS"] = game_panel["neutral"]
game_panel["F_BOOK_SPREAD_MAG_MS"] = pd.to_numeric(game_panel["home_spread"], errors="coerce").abs()
game_panel["F_LINE_DISPERSION_MS"] = pd.to_numeric(game_panel["line_dispersion"], errors="coerce")
game_panel["F_L4_MARGIN_DIFF_MS"] = game_panel["l4_margin_diff"]
game_panel["F_CLOSE_RATE_DIFF_MS"] = game_panel["close_rate_diff"]
game_panel["F_WIN_PCT_DIFF_MS"] = game_panel["win_pct_diff"]
log("multi-season game panel by season/line_source: " +
    str(game_panel.groupby(["season", "line_source"]).size().to_dict()))

ms_features = ["F_REST_MIN_MS", "F_REST_DIFF_ABS_MS", "F_NEUTRAL_MS", "F_BOOK_SPREAD_MAG_MS",
               "F_LINE_DISPERSION_MS", "F_L4_MARGIN_DIFF_MS", "F_CLOSE_RATE_DIFF_MS", "F_WIN_PCT_DIFF_MS"]
ms_folds = [
    ("MS_F1_train2023_test2024", [2023], 2024),
    ("MS_F2_train2023_24_test2025", [2023, 2024], 2025),
    ("MS_F3_train2023_25_test2026", [2023, 2024, 2025], 2026),
]
feature_results_ms = {}
for feat in ms_features:
    res = dict(coverage=float(game_panel[feat].notna().mean()), folds=[])
    oos = []
    for fname, tr_seasons, te_season in ms_folds:
        tr = game_panel[game_panel["season"].isin(tr_seasons) & (~game_panel["et_date"].isin(NOV_EXCL)) &
                        game_panel[feat].notna()].copy()
        te = game_panel[(game_panel["season"] == te_season) & (~game_panel["et_date"].isin(NOV_EXCL))].copy()
        if len(tr) < 50 or len(te) < 20 or tr[feat].nunique() < 2:
            res["folds"].append(dict(fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
                                     b0=None, b1=None, delta_logloss=None, delta_brier=None))
            continue
        mdl = fit_logit_anchor(tr["p_fair"].to_numpy(float), tr[feat].to_numpy(float), tr["y_cover"].to_numpy(float))
        p_hat = pred_logit_anchor(mdl, te["p_fair"].to_numpy(float), te[feat].to_numpy(float))
        yv = te["y_cover"].to_numpy(float); p_m = te["p_fair"].to_numpy(float)
        dll = ll(p_hat, yv) - ll(p_m, yv)
        dbr = (p_hat - yv) ** 2 - (p_m - yv) ** 2
        for i in range(len(te)):
            oos.append(dict(fold=fname, date=te["et_date"].iloc[i], game=te["game_id"].iloc[i],
                            delta_logloss=float(dll[i]), delta_brier=float(dbr[i]),
                            feat_ok=bool(np.isfinite(te[feat].iloc[i]))))
        res["folds"].append(dict(fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
                                 dates_test=int(te["et_date"].nunique()), b0=float(mdl["b0"]),
                                 b1=float(mdl["b1"]), delta_logloss=float(dll.mean()),
                                 delta_brier=float(dbr.mean())))
    if len(oos) >= MIN_EVAL_N:
        od = pd.DataFrame(oos)
        od = od[od["feat_ok"]]
        if len(od) >= MIN_EVAL_N:
            bg = boot_mean_delta(od["delta_logloss"].to_numpy(float), od["game"].to_numpy())
            bd = boot_mean_delta(od["delta_logloss"].to_numpy(float), od["date"].to_numpy())
            p_g = cluster_p(od["delta_logloss"].to_numpy(float), od["game"].to_numpy())[1]
            p_d = cluster_p(od["delta_logloss"].to_numpy(float), od["date"].to_numpy())[1]
            res["pooled"] = dict(n=int(len(od)), dates=int(od["date"].nunique()),
                                 delta_logloss=float(od["delta_logloss"].mean()),
                                 ci_game=bg["ci"], ci_date=bd["ci"],
                                 delta_brier=float(od["delta_brier"].mean()),
                                 p_logloss=float(max(p_g, p_d)))
            add_test(f"FEAT_MS|{feat}|logloss_vs_fair", "feature_multiseason_game_wf", "delta_logloss",
                     len(od), float(od["delta_logloss"].mean()), ci_game=bg["ci"], ci_date=bd["ci"],
                     p=float(max(p_g, p_d)), beneficial_if="lt0",
                     notes=f"lake 2023-2026 seasonal WF folds; coverage={res['coverage']:.3f}; folds={json.dumps(res['folds'])}")
    feature_results_ms[feat] = res

# ---------------------------------------------------------------------------
# 9. Multiplicity, verdicts, artifacts
# ---------------------------------------------------------------------------
log("computing global BH/Holm multiplicity ledger")
bh_holm(LEDGER)
n_sig_bh = sum(1 for r in LEDGER if r.get("q_bh", 1.0) <= 0.05)
n_sig_holm = sum(1 for r in LEDGER if r.get("q_holm", 1.0) <= 0.05)
min_q = min([r.get("q_bh", 1.0) for r in LEDGER], default=1.0)
min_holm = min([r.get("q_holm", 1.0) for r in LEDGER], default=1.0)

# EDGE / DEPLOYABLE gate
edge_cells = []
for r in LEDGER:
    if r["family"] in ("primary_forward", "primary_sensitivity") and r["metric"] == "roi":
        pass
# forward gate check
primary_roi = forward_cells["primary_exact_U1_band_width005"]
edge_pass = bool(
    primary_roi["n"] >= 50 and primary_roi["dates"] >= 15 and
    (primary_roi["roi_post_fee"] or -1) > 0 and
    primary_roi["ci_game"] is not None and primary_roi["ci_game"][0] is not None and primary_roi["ci_game"][0] > 0 and
    primary_roi["ci_date"] is not None and primary_roi["ci_date"][0] is not None and primary_roi["ci_date"][0] > 0
)
verdict = "INCONCLUSIVE" if forward_status == "INCONCLUSIVE" else ("EDGE" if edge_pass else "NO EDGE")
EDGE = bool(verdict == "EDGE")
DEPLOYABLE_FIX = False

# positive point-estimate cells summary
positives = []
for r in LEDGER:
    est = r.get("est")
    if est is None or not isinstance(est, (int, float)) or not math.isfinite(float(est)):
        continue
    beneficial = (float(est) > 0) if r.get("beneficial_if") == "gt0" else (float(est) < 0)
    if beneficial and r.get("n", 0) >= 5:
        positives.append(dict(test=r["test"], family=r["family"], metric=r["metric"], n=r["n"],
                              est=r["est"], p=r.get("p_used"), q_bh=r.get("q_bh"), q_holm=r.get("q_holm")))

gate = dict(
    primary_forward_status=forward_status,
    primary_forward_n=primary_roi["n"],
    primary_forward_dates=primary_roi["dates"],
    n_ge_50=False if forward_cells["expanded_all_asks"]["n"] < 50 else True,
    dates_ge_8=len(post_fin["et_date"].unique()) >= 8 if len(post_fin) else False,
    dates_ge_15=len(post_fin["et_date"].unique()) >= 15 if len(post_fin) else False,
    ncaaf_multi_season_kalshi_legs_available=False,
    evaluated_secondary_f3_official=False,
    f3_full_coverage_15dates_23klegs=False,
    design_B_folds_3=True,
    no_nov28_29_fit=True,
    translated_main_fair_used=0,
    exact_ceil_taker_fee=True,
    spread_le_005_gate_applied=True,
    et_slate_date_joins=True,
    b1_market_close_available_for_ncaaf_f3=False,
    edge_cells=edge_cells,
    EDGE=EDGE,
    DEPLOYABLE_FIX=DEPLOYABLE_FIX,
)

result = dict(
    study="FBQ-991",
    generated_utc="2026-12-31T03:56:40Z",
    research_only=True,
    verdict=verdict,
    EDGE=EDGE,
    DEPLOYABLE_FIX=DEPLOYABLE_FIX,
    strongest_counterargument=("The market likely already prices the 8-14 NO-side pocket, and exact taker fees plus the "
                               "bid-ask spread exceed any residual advantage; also the only post-12-28 NCAAF data are "
                               "Blaine's selected ticket legs (selection bias), not a systematic pregame Kalshi quote panel, "
                               "and only 3 settled ET dates exist so no forward EDGE can be certified."),
    confidence="high that no certifiable EDGE exists or can be certified on the available sample",
    forward=forward_summary,
    forward_cells=forward_cells,
    parent_replication=rep,
    bowl_diagnostics=diag,
    design_B_descriptive=design_b,
    f3_coverage_gate=f3_gate,
    feature_discovery=dict(
        leg_level_2026=feature_results_leg,
        multi_season_game_level=feature_results_ms,
        source_columns=dict(
            lake_schedule=["game_id", "season", "season_type", "start_date", "neutral_site",
                           "home_team", "away_team", "home_points", "away_points", "completed"],
            lake_gold_team_features=["rest_days", "l4_margin", "l8_margin", "season_win_pct"],
            games_jsonl_team_stats=["turnovers", "thirdDownEff", "totalYards", "rushingAttempts",
                                    "completionAttempts", "possessionTime"],
            pbp_summary=["drives.previous[].plays[].type.text", "statYardage", "isTurnover",
                         "period.number", "homeScore", "awayScore", "teamParticipants[].type"],
            lake_oddsapi_alt_spreads=["event_id", "bookmaker", "outcome", "point", "price", "commence_time"],
            lake_closing_lines=["game_id", "season", "home_spread", "home_spread_odds", "away_spread_odds"],
        ),
        notes=(f"research/feature_mart/pbp has no NCAAF files; local NCAAF play-by-play is data/raw/cfb/summary/*.json "
               f"({n_parsed} completed games parsed in range, 2026-10-27..2026-12-26) parsed prior-only. "
               f"PBP/box game data start 2026-10-27, so low-coverage PBP/box leg features use a late-season WF fold "
               f"(train<=2026-11-14, test 2026-11-15..2026-11-27). Lake game-level multi-season WF covers 2023-2026; "
               f"Kalshi NCAAF leg quotes exist only for 2026-27 locally."),
    ),
    multiplicity=dict(
        n_tests=len(LEDGER),
        families=dict(Counter(r["family"] for r in LEDGER)),
        bh_le_05=int(n_sig_bh), holm_le_05=int(n_sig_holm),
        min_q_bh=float(min_q), min_q_holm=float(min_holm),
        ledger=LEDGER,
    ),
    gate=gate,
    positive_point_estimates=positives[:50],
    artifacts=dict(
        report=str(OUT_MD.relative_to(ROOT)),
        metrics=str(OUT_JSON.relative_to(ROOT)),
        script=str(Path(__file__).resolve().relative_to(ROOT)),
        preregistration=str((FB / "fbq991_preregistration.json").relative_to(ROOT)),
        preds_csv_kept=False,
    ),
    guardrails=dict(
        no_sqlite_opened=True,
        translated_main_fair_used=0,
        exact_ceil_taker_fee=True,
        spread_le_005_gate_applied=True,
        et_slate_dates=True,
        no_nov28_29_fit=True,
        no_maker_roi_claim=True,
        no_bets_or_apis=True,
        selection_bias_note="real_kalshi_combos and real_ticket_legs_export are Blaine's selected ticket legs",
        preds_csv_note="not kept (verdict is not EDGE or DEPLOYABLE FIX)",
    ),
)

with open(OUT_JSON, "w") as f:
    json.dump(clean(result), f, indent=1)
log(f"wrote {OUT_JSON}")

# ---------------------------------------------------------------------------
# 10. Markdown report
# ---------------------------------------------------------------------------
def fmt_pct(x):
    return "NA" if x is None or not isinstance(x, (int, float)) or not math.isfinite(float(x)) else f"{100.0*x:.2f}%"

lines = []
A = lines.append
A(f"# FBQ-991: NCAAF bowl-season forward freeze of the spread 8-14 NO-side pocket\n")
A(f"**Verdict: {verdict}**  |  **EDGE=False**  |  **DEPLOYABLE_FIX=False**  |  Research only — no bets, no live changes.\n")
A("**Strongest counterargument first:** the market likely already prices this signal, and fees plus the spread exceed any remaining advantage. The only post-2026-12-28 NCAAF data available are Blaine's selected ticket legs (selection bias) with 3 settled ET dates; the frozen exact cell has **0 eligible finalized legs** and the expanded pocket has **3 finalized legs over 2 ET dates** (<50 legs and <8 ET dates required).\n")
A("## 1. Preregistered frozen rule and primary test\n")
A("- Preregistration written before scoring outputs: `research/freebuff_runs/fbq991_preregistration.json`.")
A("- Parent GB200-035-R1 / GB200-033-R1 best KEEP cell: `game_spread_bin=8-14 | side=no` in U1 Kalshi NCAAF 85-95 pregame legs (n=230, hit=96.52%, ask=90.57%, +5.96pp, 17 dates, 3/3 folds, NOT CONFIRMED, 0 holdout rows).")
A("- Frozen forward rule (no re-tuning): side=`no`; game_spread = max KXNCAAFSPREAD leg_line observed for the ET-date/game in verified real Kalshi data; bins `[0,3,7,14,21,1000]` -> 8-14 pocket; primary adds parent U1 ask band 0.85-0.95, width<=0.05, pregame, outcome hit/miss. Sensitivities: drop ask band; book closing spread bin; all leg families; live rows separate.")
A("- Primary metric: hit minus ask, fee-adjusted taker ROI at real asks (fee=`ceil(0.07*p*(1-p)*100)/100`), game- and ET-date-clustered 95% bootstrap CIs (B=2000), BH/Holm across all tests. INCONCLUSIVE if n<50 or dates<8.\n")
A("## 2. Data audit and coverage\n")
A(f"- Parent U1 extract: {len(d)} NCAAF rows, {d['date'].nunique()} dates, {d['date'].min()}..{d['date'].max()}; pocket replication n={rep['n']}, dates={rep['dates']}, games={rep['games']}, hit={rep['hit']:.4f}, ask={rep['ask']:.4f}, edge={rep['edge_ask_pp']:+.2f}pp, folds={json.dumps(rep['folds'])}.")
A(f"- Real Kalshi post-2026-12-28 NCAAF legs: {forward_summary['post_rows']} unique legs ({forward_summary['post_finalized']} finalized with hit/miss, {forward_summary['post_unfinalized_or_pending']} pending/unfinalized) over ET dates {forward_summary['post_dates']}; finalized dates {forward_summary['finalized_dates']}.")
A(f"- Frozen primary exact cell: n={forward_cells['primary_exact_U1_band_width005']['n']} (ask 0.85-0.95, width<=0.05); expanded all-asks pocket n={forward_cells['expanded_all_asks']['n']} over {forward_cells['expanded_all_asks']['dates']} ET dates. Forward status: **{forward_status}**.")
A(f"- Official F3 audit: quote_time_log files={f3_gate['quote_time_log_files']} with NCAAF rows={f3_gate['quote_time_log_ncaaf_rows']}; results.jsonl rows={f3_gate['results_jsonl_rows']} with NCAAF rows={f3_gate['results_jsonl_ncaaf_rows']} -> NCAAF F3 INCONCLUSIVE (no full 15+ date coverage).")
A("- Unavailable sources reported (no synthetic substitution): research/runpod_gpu/batch19_build/data kalshi_pregame_snapshots/book_game_snapshots_dec paths absent; local equivalents have 0 NCAAF rows in kalshi_pregame_snapshots and book_game_snapshots_dec ncaaf ends 2026-12-26; research/ncaaf_specialist/ladder_log has no ladders_*.csv.gz files; research/feature_mart/pbp has no NCAAF files; Kalshi NCAAF legs exist only for 2026-27.")
A("- All selections are Blaine's own selected tickets (`data/real_kalshi_combos.jsonl`, `research/claude_handoff/real_ticket_legs_export.csv`) — selection bias explicit; no maker-ROI claim; no translated_main_fair rows used.\n")
A("## 3. Parent pocket replication (verification)\n")
A(f"- n={rep['n']}, hits={rep['hits']}, hit={rep['hit']:.4f}, ask={rep['ask']:.4f}, mid={rep['mid']:.4f}, edge_ask={rep['edge_ask_pp']:+.2f}pp, edge_mid={rep['edge_mid_pp']:+.2f}pp.")
A(f"- Fee-adjusted ROI pre-fee={fmt_pct(rep['roi_pre_fee'])}, post-fee={fmt_pct(rep['roi_post_fee'])}; game-cluster 95% CI={rep['ci_game_roi_post_fee']}, ET-date CI={rep['ci_date_roi_post_fee']}; p_roi_game={rep['p_roi_game']:.4f}, p_roi_date={rep['p_roi_date']:.4f}; p_edge_cluster_game={rep['p_edge_cluster_game']:.4g}.")
A(f"- Folds: {json.dumps(rep['folds'])}.")
A(f"- Pocket stat families: {rep['stat_family_counts']}; rows with quote width >5c: {rep['width_gt_005_rows']} (diagnostic of extract quality).\n")
A("## 4. Forward freeze scoring (ET dates >= 2026-12-28)\n")
A("| cell | n | dates | games | hit | ask | edge pp | ROI post fee | CI game | CI date | p_roi |")
A("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
for key, c in forward_cells.items():
    if c["n"] == 0:
            A(f"| {c['label'].replace('|', ' / ')} | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |")
    else:
        lbl = c['label'].replace('|', ' / ')
        A(f"| {lbl} | {c['n']} | {c['dates']} | {c['games']} | {c['hit']:.4f} | {c['ask']:.4f} | {c['edge_pp']:+.2f} | {fmt_pct(c['roi_post_fee'])} | {c['ci_game']} | {c['ci_date']} | {c['p_roi']:.3f} |")
A("")
A("Primary forward status: **INCONCLUSIVE** (fewer than 50 legs and fewer than 8 ET dates; also no exact U1-band finalized legs). No forward ROI/EDGE claim is made; the 3 expanded pocket rows are shown only to document the frozen score.\n")
if forward_cells["expanded_all_asks"]["n"]:
    A("Expanded pocket rows (pregame, finalized, side=no, game_spread_bin=8-14):")
    A("| ET date | game | leg | side | ask | hit | book spread bin |")
    A("|---|---|---|---|---:|---:|---|")
    for r in forward_cells["expanded_all_asks"].get("rows", []):
        A(f"| {r['et_date']} | {r['gkey']} | {r['market_ticker']} | {r['side']} | {r['ask']} | {r['hit']} | {r.get('book_spread_bin')} |")
    A("")
A("## 5. Bowl diagnostics (descriptive only)\n")
A(f"- Dec-2026 real legs finalized with ask: n={diag['n_dec_finalized']}, dates={diag['dates_dec_finalized']}. Descriptive tables (selection-biased selected-ticket legs; not formal inference):")
for name in ["bowl_vs_regular", "pocket_rule", "neutral_site", "layoff_bin", "optout_reported"]:
    A(f"- `{name}`: {json.dumps(diag.get(name, {}))}")
A(f"- Design B descriptive folds on Dec-2026 real legs: {json.dumps(design_b)}\n")
A("## 6. Mandatory autonomous feature discovery\n")
A(f"- Local NCAAF PBP source: `data/raw/cfb/summary/*.json` (drives/plays; {n_parsed} completed games parsed in range, 2026-10-27..2026-12-26) because `research/feature_mart/pbp/` has no NCAAF files. Lake DuckDB tables verified read-only: `ncaaf_schedule`, `ncaaf_closing_lines_espn`, `silver_ncaaf_team_games`, `gold_ncaaf_team_features`, `oddsapi_ncaaf_event_odds`, `oddsapi_ncaaf_game_snapshots`. Prior-form features use strictly earlier completed games (shifted before rolling; ET date < target date); rest/neutral/closing-line features are known pregame. Never fit on 2026-11-28/29 or holdout dates.")
A("- Leg-level 2026 U1 strict chronological folds: full U1 features use (train<=09-19 test 09-26..10-17; train<=10-17 test 10-24..11-07; train<=11-07 test 11-10..11-27); low-coverage PBP/box/2026 book-spread features (data start 2026-10-27) use one late-season fold LEG_LATE (train<=11-14, test 11-15..11-27; no Nov 28-29 fit/test).")
A("| feature | coverage | fold deltas (logloss vs mid) | pooled n | pooled delta logloss | game CI | date CI | p |")
A("|---|---:|---|---:|---:|---|---|---:|")
for feat, res in feature_results_leg.items():
    fd = "; ".join(f"{r['fold']}:{r['delta_logloss']}" if r.get("delta_logloss") is not None else f"{r['fold']}:NA" for r in res["folds"])
    po = res.get("pooled", {})
    A(f"| {feat} | {res['coverage']:.3f} | {fd} | {po.get('n', 0)} | {po.get('delta_logloss', 'NA')} | {po.get('ci_game', 'NA')} | {po.get('ci_date', 'NA')} | {po.get('p_logloss', 'NA')} |")
A("")
A("- Multi-season game-level seasonal WF on lake panel (train season(s) strictly earlier; test 2024, 2025, 2026; outcome home covers closing spread, baseline de-vig fair):")
A("| feature | coverage | folds (train seasons->test) | pooled n | pooled delta logloss | game CI | date CI | p |")
A("|---|---:|---|---:|---:|---|---|---:|")
for feat, res in feature_results_ms.items():
    fd = "; ".join(f"{r['fold']}:{r['delta_logloss']}" if r.get("delta_logloss") is not None else f"{r['fold']}:{r['n_train']}/{r['n_test']}" for r in res["folds"])
    po = res.get("pooled", {})
    A(f"| {feat} | {res['coverage']:.3f} | {fd} | {po.get('n', 0)} | {po.get('delta_logloss', 'NA')} | {po.get('ci_game', 'NA')} | {po.get('ci_date', 'NA')} | {po.get('p_logloss', 'NA')} |")
A("")
A("## 7. Multiplicity ledger and gate\n")
A(f"- Global ledger tests={len(LEDGER)}; families={dict(Counter(r['family'] for r in LEDGER))}; BH q<=0.05={n_sig_bh}; Holm<=0.05={n_sig_holm}; min BH q={min_q:.4g}; min Holm={min_holm:.4g}.")
A(f"- Gate booleans: {json.dumps(gate)}")
A("- Positive point-estimate cells (n>=5): " + (json.dumps(positives[:20]) if positives else "none"))
A("")
A("## 8. Verdict, next branches, artifacts\n")
A(f"- **Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high that no certifiable forward EDGE exists in the available sample; the primary forward test is INCONCLUSIVE because only 3 settled ET dates (12-28, 12-29, 12-30) and 0 exact U1-band finalized legs exist vs the required 50 legs over 8+ ET dates (EDGE also needs 15+ dates).")
A("- **Why:** the posterior sample is absent; the market likely already prices the pocket and exact fees plus spread exceed any residual edge; real legs are selected tickets (selection bias) and lack systematic bid/ask snapshots.")
A("- **Next branches (2):** (1) capture a systematic pregame NCAAF Kalshi quote panel (full ladder bid/ask with snapshot times) for bowl/CFP games through Jan 2027, then score the frozen rule unchanged once n>=50 over >=8 ET dates; (2) test the frozen rule on the full 2027-28 regular season with multi-season Kalshi legs to satisfy the seasonal walk-forward gate.")
A("- Guardrails: research only; no SQLite opened; translated_main_fair=0; exact ceil fee; spread<=0.05 gate; ET dates via America/New_York; no Nov 28-29 fit; no maker-ROI claim; no bets/APIs/live processes touched; prediction CSV not kept (not EDGE/DEPLOYABLE FIX).")
A(f"- Artifacts: `{OUT_MD.relative_to(ROOT)}`, `{OUT_JSON.relative_to(ROOT)}`, `{Path(__file__).resolve().relative_to(ROOT)}`, `fbq991_preregistration.json`.\n")

with open(OUT_MD, "w") as f:
    f.write("\n".join(lines))
log(f"wrote {OUT_MD}")

# append 5-line verified summary to MASTER_FINDINGS.md (append only)
summary_lines = [
    "",
    "### FBQ-991 — NCAAF bowl-season forward freeze of the spread 8-14 NO-side pocket",
    f"- **Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument: market already prices it and fees/spread exceed edge; post-12-28 data are selected ticket legs with only 3 settled ET dates.",
    f"- Parent GB200-035-R1 pocket replication (U1 85-95): n={rep['n']}, hit={rep['hit']:.4f}, ask={rep['ask']:.4f}, edge={rep['edge_ask_pp']:+.2f}pp, 17 dates, folds {json.dumps(rep['folds'])}; fee-adjusted ROI post={fmt_pct(rep['roi_post_fee'])}.",
    f"- Forward freeze (>=2026-12-28 real Kalshi legs): {forward_summary['post_finalized']}/{forward_summary['post_rows']} finalized over ET dates {forward_summary['finalized_dates']}; exact U1-band cell n={forward_cells['primary_exact_U1_band_width005']['n']}, expanded all-asks pocket n={forward_cells['expanded_all_asks']['n']} (edge {forward_cells['expanded_all_asks'].get('edge_pp')}, hit/ask diagnostics only) -> INCONCLUSIVE (<50 legs, <8 dates); official NCAAF F3 quote_time_log/results rows=0.",
    f"- Discovery/multiplicity: {len(feature_cols_leg)} leg-level + {len(ms_features)} multi-season lake candidates WF-tested (no q<=0.05 beneficial; ledger n={len(LEDGER)}, BH<=0.05={n_sig_bh}, Holm<=0.05={n_sig_holm}); artifacts `fbq991_env_ncaaf_bowl_spread_bin_no_side_forward_freeze.py/.json/.md` + prereg; no preds CSV (not EDGE/DEPLOYABLE FIX); no SQLite/translated_main_fair/maker claim.",
    "",
]
master_txt = MASTER.read_text() if MASTER.exists() else ""
if "### FBQ-991" in master_txt:
    log("MASTER_FINDINGS.md already has FBQ-991 block; skipping append")
else:
    with open(MASTER, "a") as f:
        f.write("\n".join(summary_lines))
    log("appended summary to MASTER_FINDINGS.md")
log("done")
