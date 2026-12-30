#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0150 -- 1Q/1H team total mispricing (NBA) at 85-90c.

Research only. Read-only derived inputs (period snapshots + settled results,
consensus opening lines, team game history, pre-2026 1H/Q1 team scoring,
2026-27 ET-dated Q1/1H score panel). No DB opened, no bets, no APIs, no live
model edits. Runs on Agent37 Tier 2: reads AGENT37_INPUT_DIR and writes
AGENT37_OUTPUT_DIR.

Hypothesis family: 1q_1h_mispricing (ledger name 1q_1h_period_markets);
best prior variant NBA 1H TEAMTOTAL YES 85-90c (MA-01).

New predeclared real-ask variant families (NBA target markets, 85-90c, both
sides, real Kalshi asks/bids, exact taker fee, exact same-ticker inverse):
  D1_hist_1h_scoring_ctx  : pre-2026 team 1H scoring level/share (1H TEAMTOTAL)
                            and pre-2026 matchup Q1 offense/share (1Q TOTAL
                            proxy); from seasons <= 2025-26 only.
  D2_rolling_1h_scoring_ctx: 2026-27 in-season rolling prior-10-game team 1H
                            scoring level/share, opponent 1H points allowed
                            (1H TEAMTOTAL) and matchup Q1 pace/offense sum
                            (1Q TOTAL); strictly et_date < slate date, min 3.
  D4_schedule_rest_ctx    : strictly-prior-date schedule rest differential and
                            opponent back-to-back flag (1H TEAMTOTAL, 1Q TOTAL).
  D5_opponent_defense_ctx : opponent prior-10-game full-game points allowed
                            (1H TEAMTOTAL), strictly prior dates, min 3.
  D6_price_microbands     : 1c sub-bands inside 85-90c (85-86..89-90), both
                            sides, NBA 1H TEAMTOTAL and 1Q TOTAL.
  D7_nearmiss_fine        : finer near-miss bands 83-85 and 90-91, both sides,
                            NBA 1H TEAMTOTAL and 1Q TOTAL, exact inverse checked.

Plus reproduction/baseline (logged, not in primary BH): early 85-90 coarse
cells (MA-01 + 1H TOTAL control + 1Q TOTAL), band grid 70-95c, boundary
near-miss reproduction (80-85, 82-85, 90-92, 92-95), and strict walk-forward
train-only top-8 near-miss selector across 3 OOS folds.

Data limitation: the frozen Kalshi period panel has KXNBA1HTEAMTOTAL but no
KXNBA1QTEAMTOTAL family (0 rows); 1Q is tested on KXNBA1QTOTAL as proxy.

Guardrails: real Kalshi bid/ask only; no translated_main_fair / zero-vig
synthetic asks; exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100; ET slate
date via tip_ts UTC -> America/New_York (no raw UTC slicing); max date
2026-12-26; Nov 28-29 excluded; spread <= 5c; quote_ts < tip_ts; 3 expanding
ET-date OOS folds; split thresholds and calibration coefficients fitted on
train dates <= 2026-11-30 only; opening consensus full-game lines only (no
closing lines); no maker-priced ROI/EDGE claim (taker ROI only; no maker-fill
simulator claim is made).
"""
from __future__ import annotations

import bisect
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN_DIR = Path(os.environ.get(
    "AGENT37_INPUT_DIR",
    str(Path(__file__).resolve().parent / "inputs"),
))
OUT_DIR = Path(os.environ.get(
    "AGENT37_OUTPUT_DIR",
    str(Path(__file__).resolve().parent / "agent37_out"),
))
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN_DIR))
import period_loader as PL  # noqa: E402

PL.PERIOD_DIR = str(IN_DIR / "periods")
CONSENSUS = IN_DIR / "consensus_games.parquet"
TEAM_GAMES = IN_DIR / "team_games.parquet"
HIST_TEAM = IN_DIR / "hist_team_1h.parquet"
ROLL_PANEL = IN_DIR / "rolling_2026_panel.parquet"
STUDY = "FBQ-FS-20261229-1856-0150"
MAX_DATE = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TRAIN_END = "2026-11-30"
FOLDS = [
    ("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
    ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]
BANDS = [
    (0.70, 0.75, "70-75"),
    (0.75, 0.80, "75-80"),
    (0.80, 0.85, "80-85"),
    (0.85, 0.87, "85-87"),
    (0.87, 0.90, "87-90"),
    (0.90, 0.93, "90-93"),
    (0.93, 0.95, "93-95"),
]
MICROBANDS = [
    ("85-86", 0.85, 0.86), ("86-87", 0.86, 0.87), ("87-88", 0.87, 0.88),
    ("88-89", 0.88, 0.89), ("89-90", 0.89, 0.90),
]
BOUNDARY_BANDS = [
    ("80-85", 0.80, 0.85), ("82-85", 0.82, 0.85), ("90-92", 0.90, 0.92),
    ("92-95", 0.92, 0.95),
]
FINE_NEARMISS = [("83-85", 0.83, 0.85), ("90-91", 0.90, 0.91)]
MARKETS = [
    ("NBA", "1H", "TEAMTOTAL"),
    ("NBA", "1Q", "TOTAL"),
    ("NBA", "1H", "TOTAL"),  # control
]
TARGET_MARKETS = [("NBA", "1H", "TEAMTOTAL"), ("NBA", "1Q", "TOTAL")]
Z_CACHE = 0.67448975
CODE_MAP = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS",
            "UTAH": "UTA", "WSH": "WAS"}


def log(msg):
    print(f"[{STUDY}] {msg}", flush=True)


def map_code(x):
    s = str(x)
    return CODE_MAP.get(s, s)


def fee1(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def bh(pvals):
    p = np.asarray([1.0 if (x is None or not np.isfinite(x)) else x for x in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    o = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for i in range(n - 1, -1, -1):
        run = min(run, p[o[i]] * n / (i + 1))
        q[o[i]] = min(1.0, run)
    return q


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if o is pd.NA:
        return None
    return o


def cluster_t(net, cost, groups):
    d = pd.DataFrame({"g": np.asarray(groups), "net": np.asarray(net, float),
                      "cost": np.asarray(cost, float)})
    dg = d.groupby("g").agg(net=("net", "sum"), cost=("cost", "sum"))
    r = (dg["net"] / dg["cost"]).to_numpy(float)
    k = len(r)
    if k < 3 or np.std(r, ddof=1) <= 1e-12:
        return 0.0, 1.0, k
    t = float(np.mean(r) / (np.std(r, ddof=1) / math.sqrt(k)))
    pv = float(stats.t.sf(t, df=k - 1))
    return t, pv, k


def metrics(price, y, dates, games):
    p = np.asarray(price, float)
    yy = np.asarray(y, float)
    if len(p) == 0:
        return None
    fee = fee1(p)
    net = yy - p - fee
    cost = p + fee
    roi = float(net.sum() / cost.sum())
    t, pv, D = cluster_t(net, cost, np.asarray(dates))
    gt, _, G = cluster_t(net, cost, np.asarray(games))
    return dict(
        n=int(len(p)), dates=int(D), games=int(G),
        mean_price=float(p.mean()), hit=float(yy.mean()),
        hit_minus_price_pp=float((yy.mean() - p.mean()) * 100.0),
        roi_post_fee=roi, date_t=t, date_p=pv, game_t=gt,
        brier=float(np.mean((p - yy) ** 2)),
        mean_fee=float(fee.mean()),
    )


def band_of(p):
    for lo, hi, lab in BANDS:
        if lo <= p < hi:
            return lab
    return None


def boundary_of(p):
    for lab, lo, hi in BOUNDARY_BANDS:
        if lo <= p < hi:
            return lab
    return None


def unit_roi(price, y):
    p = np.asarray(price, float)
    f = fee1(p)
    return (np.asarray(y, float) - p - f) / (p + f)


def pair_metrics(g):
    hi = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
    inv = metrics(g["inv_price"], g["inv_y"], g["et_date"], g["game_key"])
    diff = unit_roi(g["price"], g["y"]) - unit_roi(g["inv_price"], g["inv_y"])
    d = pd.DataFrame({"date": g["et_date"].to_numpy(), "diff": diff})
    dg = d.groupby("date")["diff"].mean().to_numpy(float)
    if len(dg) >= 3 and np.std(dg, ddof=1) > 1e-12:
        t = float(np.mean(dg) / (np.std(dg, ddof=1) / math.sqrt(len(dg))))
        pv = float(stats.t.sf(t, df=len(dg) - 1))
    else:
        t, pv = 0.0, 1.0
    return dict(
        hi=hi, exact_inverse=inv, paired_roi_diff=float(np.mean(diff)),
        paired_date_t=t, paired_date_p=pv,
    )


def fold_positives(g):
    out = {}
    for fid, _, ts, te in FOLDS:
        sub = g[(g["et_date"] >= ts) & (g["et_date"] <= te)]
        if len(sub) == 0:
            out[fid] = None
        else:
            m = metrics(sub["price"], sub["y"], sub["et_date"], sub["game_key"])
            out[fid] = m["roi_post_fee"] if m else None
    vals = [v for v in out.values() if v is not None]
    return out, (sum(1 for v in vals if v > 0) / len(vals) if vals else 0.0), len(vals)


def ladder_stats(g):
    """Same-game period ladder: median crossing, sigma from q25/q75, spacing."""
    g = g.dropna(subset=["strike"]).sort_values("strike")
    s = g["strike"].to_numpy(float)
    m = ((g["bid"].to_numpy(float) + g["ask"].to_numpy(float)) / 2.0)
    if len(s) < 2:
        return dict(med=np.nan, sig=np.nan, spacing=np.nan, n=int(len(s)))

    def lvl(target):
        for i in range(len(s)):
            if abs(m[i] - target) < 1e-9:
                return float(s[i])
        for i in range(len(s) - 1):
            if (m[i] - target) * (m[i + 1] - target) < 0 and abs(m[i + 1] - m[i]) > 1e-12:
                return float(s[i] + (target - m[i]) * (s[i + 1] - s[i]) / (m[i + 1] - m[i]))
        return float("nan")

    med = lvl(0.5)
    k25, k75 = lvl(0.25), lvl(0.75)
    sig = ((k25 - k75) / (2 * Z_CACHE)
           if (np.isfinite(k25) and np.isfinite(k75) and k25 > k75) else np.nan)
    diffs = np.diff(s)
    spacing = float(np.median(diffs)) if len(diffs) > 0 else np.nan
    return dict(med=med, sig=float(sig), spacing=spacing, n=int(len(s)))


def logistic_fit(X, y, ridge=1e-6, max_iter=40):
    """Newton-Raphson logistic regression. Returns (w, se, z, p)."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    w = np.zeros(k)
    for _ in range(max_iter):
        eta = np.clip(X @ w, -35.0, 35.0)
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(mu * (1.0 - mu), 1e-8, None)
        grad = X.T @ (y - mu) - ridge * w
        H = (X * W[:, None]).T @ X + ridge * np.eye(k)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w = w + step
        if np.max(np.abs(step)) < 1e-9:
            break
    eta = np.clip(X @ w, -35.0, 35.0)
    mu = 1.0 / (1.0 + np.exp(-eta))
    W = np.clip(mu * (1.0 - mu), 1e-8, None)
    H = (X * W[:, None]).T @ X + ridge * np.eye(k)
    try:
        cov = np.linalg.inv(H)
        se = np.sqrt(np.clip(np.diag(cov), 1e-18, None))
    except np.linalg.LinAlgError:
        se = np.full(k, np.nan)
    z = w / se
    pv = 2.0 * stats.norm.sf(np.abs(z))
    return w, se, z, pv


def main():
    data_all = PL.load_period_panel()
    assert data_all["et_date"].max() <= MAX_DATE
    assert (data_all["quote_ts"] < data_all["tip_ts"]).all()
    assert (data_all["bid"] <= data_all["ask"]).all()
    assert (data_all["bid"] > 0).all() and (data_all["ask"] < 1).all()

    raw_families = data_all["family"].value_counts().to_dict()
    raw_fam_all = {str(k): int(v) for k, v in raw_families.items()}
    n_raw = len(data_all)
    raw_dates = int(data_all["et_date"].nunique())
    nov_rows = int(data_all["et_date"].isin(NOV_EXCL).sum())
    df = data_all[data_all["spread"] <= 0.05].copy()

    # ET slate date from tip_ts UTC -> America/New_York (guardrail)
    df["loader_et_date"] = df["et_date"]
    df["et_date"] = (pd.to_datetime(df["tip_ts"], unit="s", utc=True)
                     .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
    assert df["et_date"].max() <= MAX_DATE
    date_match_share = float((df["et_date"] == df["loader_et_date"]).mean())
    nov_after = int(df["et_date"].isin(NOV_EXCL).sum())

    df["fold"] = ""
    for fid, _, ts, te in FOLDS:
        df.loc[(df["et_date"] >= ts) & (df["et_date"] <= te), "fold"] = fid

    # game_key -> team codes (period panel, ET dates)
    ev_teams = (data_all[data_all["team"].notna() & (data_all["team"] != "TIE")]
                .groupby("game_key")["team"]
                .apply(lambda s: tuple(sorted(set(s)))).to_dict())

    # ------------------------------------------------------------------
    # Build both-side legs for NBA early target + control markets
    # ------------------------------------------------------------------
    df["is_target_mkt"] = [(s, p, m) in MARKETS
                           for s, p, m in zip(df["sport"], df["period"], df["mtype"])]
    de = df[df["is_target_mkt"]].copy()
    frames = []
    for side, price, y, inv_price, inv_y in [
        ("YES", de["ask"].to_numpy(float), de["y"].to_numpy(float),
         1.0 - de["bid"].to_numpy(float), 1 - de["y"].to_numpy(float)),
        ("NO", 1.0 - de["bid"].to_numpy(float), 1 - de["y"].to_numpy(float),
         de["ask"].to_numpy(float), de["y"].to_numpy(float)),
    ]:
        t = de.copy()
        t["side"] = side
        t["price"] = price
        t["y"] = y
        t["inv_price"] = inv_price
        t["inv_y"] = inv_y
        frames.append(t)
    legs = pd.concat(frames, ignore_index=True)
    legs["band"] = [band_of(x) for x in legs["price"]]
    legs["boundary_band"] = [boundary_of(x) for x in legs["price"]]
    f_hi = fee1(legs["price"].to_numpy(float))
    f_inv = fee1(legs["inv_price"].to_numpy(float))
    legs["hi_post"] = (legs["y"] - legs["price"] - f_hi) / (legs["price"] + f_hi)
    legs["inv_post"] = (legs["inv_y"] - legs["inv_price"] - f_inv) / (legs["inv_price"] + f_inv)
    legs["is_85_90"] = (legs["price"] >= 0.85) & (legs["price"] < 0.90)
    log(f"panel rows={n_raw} dates={raw_dates} spread<=5c rows={len(df)} "
        f"NBA early target+control legs={len(legs)}")

    # ------------------------------------------------------------------
    # Full-game opening consensus line join (NBA), opening lines only
    # ------------------------------------------------------------------
    cg = pd.read_parquet(CONSENSUS)
    cg = cg[(cg["sport"] == "NBA") & (cg["et_date"] >= "2026-11-06")
            & (cg["et_date"] <= MAX_DATE)].copy()
    cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
    join_diag = {}
    fg_meta = {}
    a = data_all[data_all["sport"] == "NBA"].copy()
    et_ev = (a[a["team"].notna() & (a["team"] != "TIE")]
             .groupby("game_key")["team"]
             .apply(lambda s: tuple(sorted(set(s)))).to_dict())
    gm = a[["game_key", "et_date"]].drop_duplicates("game_key").copy()
    gm["pair"] = gm["game_key"].map(et_ev)
    gm = gm[gm["pair"].map(lambda x: len(x) if x else 0).eq(2)]
    cgs = cg[["et_date", "pair", "home_code", "away_code", "open_total", "open_home_spread"]]
    gm = gm.merge(cgs, on=["et_date", "pair"], how="left")
    join_diag["NBA"] = dict(
        n_games=int(len(gm)),
        n_games_joined=int(gm["open_total"].notna().sum()),
        join_share=float(gm["open_total"].notna().mean()),
    )
    for r in gm.drop_duplicates("game_key").itertuples(index=False):
        if pd.isna(r.open_total) or pd.isna(r.open_home_spread):
            continue
        fg_meta[r.game_key] = dict(
            home_code=r.home_code, away_code=r.away_code,
            open_total=float(r.open_total),
            open_home_spread=float(r.open_home_spread),
        )
    log(f"opening-line join={join_diag}")

    # ------------------------------------------------------------------
    # Same-game Kalshi ladder stats (spread<=5c quotes)
    # ------------------------------------------------------------------
    ladder_team = {}
    ladder_game = {}
    spec = [("NBA", "1H", "TEAMTOTAL", "team"),
            ("NBA", "1H", "TOTAL", "game"),
            ("NBA", "1Q", "TOTAL", "game")]
    for sport, period, mtype, mode in spec:
        sub = df[(df["sport"] == sport) & (df["period"] == period)
                 & (df["mtype"] == mtype)]
        if mode == "team":
            for (gk, team), g in sub.groupby(["game_key", "team"]):
                ladder_team[(gk, team)] = ladder_stats(g)
        else:
            for gk, g in sub.groupby("game_key"):
                ladder_game[(sport, period, mtype, gk)] = ladder_stats(g)
    log(f"ladders: team={len(ladder_team)} game={len(ladder_game)}")

    # ------------------------------------------------------------------
    # New context tables: historical 1H/Q1, rolling 2026 1H/Q1, rest, opp def
    # ------------------------------------------------------------------
    hist = pd.read_parquet(HIST_TEAM)
    hist = hist.set_index("team").to_dict("index")
    rollp = pd.read_parquet(ROLL_PANEL)
    rollp["et_date"] = rollp["et_date"].astype(str)
    panel_dates = sorted(df["et_date"].dropna().unique())

    # per-team game log for 2026-27 rolling stats
    team_games_2026 = {}
    for r in rollp.itertuples(index=False):
        h, aw = map_code(r.home), map_code(r.away)
        team_games_2026.setdefault(h, []).append(dict(
            date=str(r.et_date), h1_for=float(r.h1_home), h1_against=float(r.h1_away),
            q1_for=float(r.q1_home), q1_against=float(r.q1_away),
            fg_for=float(r.home_score), fg_against=float(r.away_score)))
        team_games_2026.setdefault(aw, []).append(dict(
            date=str(r.et_date), h1_for=float(r.h1_away), h1_against=float(r.h1_home),
            q1_for=float(r.q1_away), q1_against=float(r.q1_home),
            fg_for=float(r.away_score), fg_against=float(r.home_score)))
    for tm in team_games_2026:
        team_games_2026[tm].sort(key=lambda x: x["date"])

    def rolling_at(games, date):
        prior = [g for g in games if g["date"] < date]
        if len(prior) < 3:
            return None
        prior = prior[-10:]
        h1f = np.array([g["h1_for"] for g in prior], float)
        h1a = np.array([g["h1_against"] for g in prior], float)
        q1f = np.array([g["q1_for"] for g in prior], float)
        q1a = np.array([g["q1_against"] for g in prior], float)
        fgf = np.array([g["fg_for"] for g in prior], float)
        fga = np.array([g["fg_against"] for g in prior], float)
        sh = np.where(fgf > 0, h1f / np.maximum(fgf, 1e-9), np.nan)
        return dict(
            h1_off=float(h1f.mean()),
            h1_def=float(h1a.mean()),
            h1_share=float(np.nanmean(sh)) if np.isfinite(sh).any() else np.nan,
            q1_off=float(q1f.mean()),
            q1_def=float(q1a.mean()),
            q1_game_total=float((q1f + q1a).mean()),
            fg_off=float(fgf.mean()),
            fg_def=float(fga.mean()),
            n_prior=int(len(prior)),
        )

    roll_stats = {}
    for tm, games in team_games_2026.items():
        for d in panel_dates:
            roll_stats[(tm, d)] = rolling_at(games, d)
    log(f"rolling 2026-27 stats keys={len(roll_stats)} teams={len(team_games_2026)}")

    # schedule rest + full-game opponent defense from team_games (prior dates only)
    tg = pd.read_parquet(TEAM_GAMES)
    tg = tg[(tg["sport"] == "NBA") & (tg["et_date"].astype(str) <= MAX_DATE)].copy()
    tg["et_date"] = tg["et_date"].astype(str)
    tg["team"] = tg["team"].map(map_code)
    tg["opp"] = tg["opp"].map(map_code)
    tg["team_score"] = pd.to_numeric(tg["team_score"], errors="coerce")
    tg["opp_score"] = pd.to_numeric(tg["opp_score"], errors="coerce")
    tg = tg.drop_duplicates(["team", "et_date"]).sort_values(["team", "et_date"])

    team_dates = {}
    for tm, g in tg.groupby("team"):
        team_dates[tm] = sorted(g["et_date"].unique().tolist())

    def rest_at(tm, date):
        ds = team_dates.get(tm)
        if not ds:
            return np.nan
        i = bisect.bisect_left(ds, date) - 1
        if i < 0:
            return np.nan
        prev = pd.Timestamp(ds[i])
        return float((pd.Timestamp(date) - prev).days)

    def fg_def_at(tm, date):
        g = tg[(tg["team"] == tm) & (tg["et_date"] < date)]
        if len(g) < 3:
            return np.nan
        g = g.tail(10)
        return float(g["opp_score"].mean())

    rest_stats = {}
    fgdef_stats = {}
    for tm in team_dates:
        for d in panel_dates:
            rest_stats[(tm, d)] = rest_at(tm, d)
            fgdef_stats[(tm, d)] = fg_def_at(tm, d)
    log(f"rest/opp-def lookup keys={len(rest_stats)}")

    # ------------------------------------------------------------------
    # Attach all context features per leg
    # ------------------------------------------------------------------
    ctx_rows = []
    cov = dict(parity=0, hist_1h=0, hist_q1=0, roll_1h=0, roll_q1=0,
               opp_fg_def=0, rest=0)
    for r in legs.itertuples(index=False):
        info = fg_meta.get(r.game_key)
        open_total = open_spread = open_spread_size = np.nan
        home_away = team_role = None
        fg_team_implied = np.nan
        if info:
            open_total = info["open_total"]
            open_spread = info["open_home_spread"]
            open_spread_size = abs(open_spread)
            if r.team is not None and pd.notna(r.team):
                if r.team == info["home_code"]:
                    home_away = "home"
                    fg_team_implied = (open_total - open_spread) / 2.0
                    if abs(open_spread) > 1e-9:
                        team_role = "fav" if open_spread < 0 else "dog"
                elif r.team == info["away_code"]:
                    home_away = "away"
                    fg_team_implied = (open_total + open_spread) / 2.0
                    if abs(open_spread) > 1e-9:
                        team_role = "fav" if open_spread > 0 else "dog"

        sig = spacing = med = nrungs = np.nan
        if r.mtype == "TEAMTOTAL":
            st = ladder_team.get((r.game_key, r.team))
        else:
            st = ladder_game.get((r.sport, r.period, r.mtype, r.game_key))
        if st:
            sig, spacing, med, nrungs = st["sig"], st["spacing"], st["med"], st["n"]

        if r.team is not None and pd.notna(r.team) and r.team != "TIE":
            teams = (r.team,)
            opp = None
            allt = ev_teams.get(r.game_key) or ()
            for x in allt:
                if x != r.team:
                    opp = x
            opp = opp or (info["away_code"] if info and r.team == info["home_code"]
                          else (info["home_code"] if info else None))
        else:
            teams = ev_teams.get(r.game_key) or ()
            opp = None

        # parity residual vs full-game opening line
        parity = np.nan
        if np.isfinite(med):
            if r.mtype == "TEAMTOTAL" and np.isfinite(fg_team_implied):
                parity = med - 0.5 * fg_team_implied
            elif r.mtype == "TOTAL" and r.period == "1Q" and np.isfinite(open_total):
                parity = med - 0.25 * open_total
            elif r.mtype == "TOTAL" and r.period == "1H" and np.isfinite(open_total):
                parity = med - 0.50 * open_total
        if np.isfinite(parity):
            cov["parity"] += 1

        # D1 historical pre-2026 team 1H / matchup Q1
        hist_1h_off = hist_1h_share = np.nan
        hist_q1_matchup_off = hist_q1_matchup_share = np.nan
        if r.mtype == "TEAMTOTAL" and r.team in hist:
            hh = hist[r.team]
            hist_1h_off = hh.get("hist_1h_off", np.nan)
            hist_1h_share = hh.get("hist_1h_share", np.nan)
            if np.isfinite(hist_1h_off):
                cov["hist_1h"] += 1
        elif r.mtype == "TOTAL" and r.period == "1Q" and len(teams) == 2:
            vals_off, vals_sh = [], []
            for tm in teams:
                if tm in hist:
                    vals_off.append(hist[tm].get("hist_q1_off", np.nan))
                    vals_sh.append(hist[tm].get("hist_q1_share", np.nan))
            if len(vals_off) == 2 and all(np.isfinite(vals_off)) \
                    and all(np.isfinite(vals_sh)):
                hist_q1_matchup_off = float(sum(vals_off))
                hist_q1_matchup_share = float(np.mean(vals_sh))
                cov["hist_q1"] += 1

        # D2 rolling 2026-27 team 1H / matchup Q1
        roll_1h_off = roll_1h_share = roll_1h_opp_def = np.nan
        roll_q1_game_total = roll_q1_off_sum = np.nan
        if r.mtype == "TEAMTOTAL" and r.team is not None and pd.notna(r.team):
            rs = roll_stats.get((r.team, r.et_date))
            if rs:
                roll_1h_off = rs["h1_off"]
                roll_1h_share = rs["h1_share"]
            if opp is not None:
                ro = roll_stats.get((opp, r.et_date))
                if ro:
                    roll_1h_opp_def = ro["h1_def"]
            if np.isfinite(roll_1h_off):
                cov["roll_1h"] += 1
        elif r.mtype == "TOTAL" and r.period == "1Q" and len(teams) == 2:
            rss = [roll_stats.get((tm, r.et_date)) for tm in teams]
            if all(x is not None for x in rss):
                roll_q1_game_total = float(np.mean([x["q1_game_total"] for x in rss]))
                roll_q1_off_sum = float(sum(x["q1_off"] for x in rss))
                cov["roll_q1"] += 1

        # D4 schedule rest / b2b; D5 opponent full-game defense
        rest_diff = np.nan
        opp_b2b = np.nan
        any_b2b = np.nan
        rest_diff_game = np.nan
        opp_fg_def = np.nan
        if r.mtype == "TEAMTOTAL" and opp is not None:
            own_rest = rest_stats.get((r.team, r.et_date), np.nan)
            opp_rest = rest_stats.get((opp, r.et_date), np.nan)
            if np.isfinite(own_rest) and np.isfinite(opp_rest):
                rest_diff = float(own_rest - opp_rest)
                opp_b2b = 1.0 if opp_rest <= 1 else 0.0
                cov["rest"] += 1
            opp_fg_def = fgdef_stats.get((opp, r.et_date), np.nan)
            if np.isfinite(opp_fg_def):
                cov["opp_fg_def"] += 1
        elif r.mtype == "TOTAL" and r.period == "1Q":
            hc = info["home_code"] if info else None
            ac = info["away_code"] if info else None
            if hc and ac:
                hr = rest_stats.get((hc, r.et_date), np.nan)
                ar = rest_stats.get((ac, r.et_date), np.nan)
                if np.isfinite(hr) and np.isfinite(ar):
                    rest_diff_game = float(hr - ar)
                    any_b2b = 1.0 if (hr <= 1 or ar <= 1) else 0.0
                    cov["rest"] += 1

        rr = r._asdict()
        rr.update(dict(
            open_total_ctx=open_total,
            open_spread_ctx=open_spread,
            open_spread_size_ctx=open_spread_size,
            home_away=home_away,
            team_role=team_role,
            implied_sigma=sig,
            rung_spacing=spacing,
            period_implied_med=med,
            ladder_n_rungs=nrungs,
            parity_resid=parity,
            hist_1h_off=hist_1h_off,
            hist_1h_share=hist_1h_share,
            hist_q1_matchup_off=hist_q1_matchup_off,
            hist_q1_matchup_share=hist_q1_matchup_share,
            roll_1h_off=roll_1h_off,
            roll_1h_share=roll_1h_share,
            roll_1h_opp_def=roll_1h_opp_def,
            roll_q1_game_total=roll_q1_game_total,
            roll_q1_off_sum=roll_q1_off_sum,
            rest_diff=rest_diff,
            opp_b2b=opp_b2b,
            any_b2b=any_b2b,
            rest_diff_game=rest_diff_game,
            opp_fg_def=opp_fg_def,
        ))
        ctx_rows.append(rr)
    ctx = pd.DataFrame(ctx_rows)
    ctx_diag = dict(
        context_legs=int(len(ctx)),
        total_legs=int(len(legs)),
        open_total_ctx_nonnull=int(ctx["open_total_ctx"].notna().sum()),
        implied_sigma_nonnull=int(ctx["implied_sigma"].notna().sum()),
        rung_spacing_nonnull=int(ctx["rung_spacing"].notna().sum()),
        parity_resid_nonnull=int(ctx["parity_resid"].notna().sum()),
        hist_1h_nonnull=int(ctx["hist_1h_off"].notna().sum()),
        hist_q1_nonnull=int(ctx["hist_q1_matchup_off"].notna().sum()),
        roll_1h_nonnull=int(ctx["roll_1h_off"].notna().sum()),
        roll_1h_opp_def_nonnull=int(ctx["roll_1h_opp_def"].notna().sum()),
        roll_q1_nonnull=int(ctx["roll_q1_game_total"].notna().sum()),
        opp_fg_def_nonnull=int(ctx["opp_fg_def"].notna().sum()),
        rest_team_nonnull=int(ctx["rest_diff"].notna().sum()),
        rest_game_nonnull=int(ctx["rest_diff_game"].notna().sum()),
        n_full_game_context=int(len(fg_meta)),
    )
    log(f"context legs={len(ctx)} cov={cov} diag={ctx_diag}")

    # ------------------------------------------------------------------
    # Ledger machinery
    # ------------------------------------------------------------------
    ledger = []
    formal = []
    skipped_min_n = []

    def add_variant(phase, family, variant, g, include_bh=True, reproduction=False,
                    note="", record_skip=False):
        oos = g[g["fold"] != ""]
        train = g[g["et_date"] <= TRAIN_END]
        if len(oos) < 30 or oos["et_date"].nunique() < 6:
            if record_skip:
                skipped_min_n.append(dict(
                    family=family, variant=variant, n_oos=int(len(oos)),
                    dates_oos=int(oos["et_date"].nunique()),
                    reason="predeclared min-n filter (n_oos<30 or dates<6)",
                ))
            return None
        pm = pair_metrics(oos)
        hi = pm["hi"]
        if hi is None or hi["n"] < 30:
            if record_skip:
                skipped_min_n.append(dict(
                    family=family, variant=variant, n_oos=int(hi["n"] if hi else 0),
                    dates_oos=int(hi["dates"] if hi else 0),
                    reason="predeclared min-n filter (hi n_oos<30)",
                ))
            return None
        tm = (metrics(train["price"], train["y"], train["et_date"], train["game_key"])
              if len(train) else None)
        f_roi, f_pos_frac, f_n = fold_positives(g)
        full_m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
        inv = pm["exact_inverse"]
        rec = dict(
            phase=phase, family=family, variant=variant,
            n_oos=int(hi["n"]), dates_oos=int(hi["dates"]), games_oos=int(hi["games"]),
            mean_price=hi["mean_price"], hit=hi["hit"],
            hit_minus_price_pp=hi["hit_minus_price_pp"],
            roi_oos=hi["roi_post_fee"], t_oos=hi["date_t"], p_oos=hi["date_p"],
            game_t_oos=hi["game_t"], brier_oos=hi["brier"],
            train_n=(tm["n"] if tm else 0),
            train_roi=(tm["roi_post_fee"] if tm else None),
            train_t=(tm["date_t"] if tm else None),
            fold_rois=json.dumps(f_roi), fold_pos_frac=f_pos_frac, fold_n=f_n,
            full_n=(full_m["n"] if full_m else 0),
            full_roi=(full_m["roi_post_fee"] if full_m else None),
            full_t=(full_m["date_t"] if full_m else None),
            inv_n=(inv["n"] if inv else 0),
            inv_roi=(inv["roi_post_fee"] if inv else None),
            inv_t=(inv["date_t"] if inv else None),
            inv_hit=(inv["hit"] if inv else None),
            inv_mean_price=(inv["mean_price"] if inv else None),
            paired_roi_diff=pm["paired_roi_diff"],
            paired_date_t=pm["paired_date_t"],
            paired_date_p=pm["paired_date_p"],
            in_primary_bh=bool(include_bh),
            reproduction=bool(reproduction),
            note=note,
        )
        if include_bh:
            formal.append(rec)
        ledger.append(rec)
        return rec

    # ------------------------------------------------------------------
    # Reproduction/baseline: coarse 85-90, band grid, boundary near-miss
    # ------------------------------------------------------------------
    n_base = n_band = n_bound = 0
    for (sport, period, mtype), gg in ctx.groupby(["sport", "period", "mtype"]):
        mk = f"{sport}|{period}|{mtype}"
        if len(gg) == 0:
            continue
        for side, gs in gg[gg["is_85_90"]].groupby("side"):
            key = f"{mk}|85-90|{side}"
            note = ("MA-01 reproduction NBA 1H TEAMTOTAL 85-90 YES"
                    if (sport == "NBA" and period == "1H" and mtype == "TEAMTOTAL"
                        and side == "YES")
                    else (f"control reproduction NBA {period} {mtype} 85-90 {side}"
                          if mtype == "TOTAL" and period == "1H"
                          else f"reproduction early 85-90c coarse cell side={side}"))
            rec = add_variant("A_base_repro", "base_85_90_repro", key, gs,
                              include_bh=False, reproduction=True, note=note,
                              record_skip=True)
            if rec:
                n_base += 1
        for bnd, gb in gg[gg["band"].notna()].groupby("band"):
            for side, gs in gb.groupby("side"):
                key = f"{mk}|{bnd}|{side}"
                rec = add_variant("A_band_repro", "band_grid_repro", key, gs,
                                  include_bh=False, reproduction=True,
                                  note=f"band grid {bnd} side={side}", record_skip=True)
                if rec:
                    n_band += 1
        for bnd, gb in gg[gg["boundary_band"].notna()].groupby("boundary_band"):
            for side, gs in gb.groupby("side"):
                key = f"{mk}|{bnd}|{side}|nearmiss_boundary"
                rec = add_variant(
                    "A_boundary_repro", "boundary_nearmiss_repro", key, gs,
                    include_bh=False, reproduction=True,
                    note=f"boundary near-miss band {bnd} side={side} exact-inverse checked",
                    record_skip=True,
                )
                if rec:
                    n_bound += 1
    log(f"baseline 85-90 cells={n_base} band grid={n_band} boundary near-miss={n_bound}")

    # ------------------------------------------------------------------
    # New predeclared formal variants (85-90c, NBA target markets)
    # ------------------------------------------------------------------
    fam_counts = {k: 0 for k in [
        "D1_hist_1h_scoring_ctx", "D2_rolling_1h_scoring_ctx",
        "D4_schedule_rest_ctx", "D5_opponent_defense_ctx",
        "D6_price_microbands", "D7_nearmiss_fine",
    ]}
    split_diag = {}
    prim = ctx[ctx["is_85_90"]].copy()

    def train_median(gg, col):
        tr = gg[(gg["et_date"] <= TRAIN_END) & gg[col].notna()]
        if len(tr) < 10:
            return None
        return float(tr[col].median()), int(len(tr))

    def cont_split(family, mk, gg, dim, tag, desc):
        for side, gs in gg.groupby("side"):
            tv = train_median(gs, dim)
            if tv is None:
                continue
            thr, trn = tv
            split_diag[f"{family}|{mk}|{side}|{tag}"] = dict(train_thr=thr, train_n=trn)
            for lab, mask in [("high", gs[dim] >= thr), ("low", gs[dim] < thr)]:
                g2 = gs[mask & gs[dim].notna()]
                key = f"{mk}|85-90|{side}|{tag}_{lab}"
                rec = add_variant(
                    family, family, key, g2, include_bh=True,
                    note=f"{desc} {lab} train-median split thr={thr:.4f} (train_n={trn})",
                    record_skip=True,
                )
                if rec:
                    fam_counts[family] += 1

    def bool_split(family, mk, gg, dim, tag, desc):
        for side, gs in gg.groupby("side"):
            for lab_val, lab in [(1.0, "yes"), (0.0, "no")]:
                g2 = gs[gs[dim].notna() & (gs[dim] == lab_val)]
                key = f"{mk}|85-90|{side}|{tag}_{lab}"
                rec = add_variant(
                    family, family, key, g2, include_bh=True,
                    note=f"{desc} {lab}", record_skip=True,
                )
                if rec:
                    fam_counts[family] += 1

    # D1 historical pre-2026 1H / Q1 scoring
    gg = prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
              & (prim["mtype"] == "TEAMTOTAL")]
    cont_split("D1_hist_1h_scoring_ctx", "NBA|1H|TEAMTOTAL", gg,
               "hist_1h_off", "hist1hoff", "pre-2026 (2025-26) team 1H scoring avg")
    cont_split("D1_hist_1h_scoring_ctx", "NBA|1H|TEAMTOTAL", gg,
               "hist_1h_share", "hist1hshare", "pre-2026 (2025-26) team 1H share of final points")
    gg = prim[(prim["sport"] == "NBA") & (prim["period"] == "1Q")
              & (prim["mtype"] == "TOTAL")]
    cont_split("D1_hist_1h_scoring_ctx", "NBA|1Q|TOTAL", gg,
               "hist_q1_matchup_off", "histq1off", "pre-2026 (2023-26) matchup Q1 scoring sum")
    cont_split("D1_hist_1h_scoring_ctx", "NBA|1Q|TOTAL", gg,
               "hist_q1_matchup_share", "histq1share", "pre-2026 (2023-26) matchup mean Q1 share")

    # D2 rolling 2026-27 in-season 1H / Q1 scoring
    gg = prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
              & (prim["mtype"] == "TEAMTOTAL")]
    cont_split("D2_rolling_1h_scoring_ctx", "NBA|1H|TEAMTOTAL", gg,
               "roll_1h_off", "roll1hoff", "2026-27 rolling prior-10 team 1H scoring avg")
    cont_split("D2_rolling_1h_scoring_ctx", "NBA|1H|TEAMTOTAL", gg,
               "roll_1h_share", "roll1hshare", "2026-27 rolling prior-10 team 1H share")
    cont_split("D2_rolling_1h_scoring_ctx", "NBA|1H|TEAMTOTAL", gg,
               "roll_1h_opp_def", "roll1hoppdef", "2026-27 rolling prior-10 opponent 1H allowed")
    gg = prim[(prim["sport"] == "NBA") & (prim["period"] == "1Q")
              & (prim["mtype"] == "TOTAL")]
    cont_split("D2_rolling_1h_scoring_ctx", "NBA|1Q|TOTAL", gg,
               "roll_q1_game_total", "rollq1pace", "2026-27 rolling prior-10 matchup Q1 game total")
    cont_split("D2_rolling_1h_scoring_ctx", "NBA|1Q|TOTAL", gg,
               "roll_q1_off_sum", "rollq1off", "2026-27 rolling prior-10 matchup Q1 offense sum")

    # D4 schedule rest / b2b
    gg = prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
              & (prim["mtype"] == "TEAMTOTAL")]
    bool_split("D4_schedule_rest_ctx", "NBA|1H|TEAMTOTAL", gg,
               "opp_b2b", "oppb2b", "opponent on back-to-back (prior dates only)")
    cont_split("D4_schedule_rest_ctx", "NBA|1H|TEAMTOTAL", gg,
               "rest_diff", "restdiff", "own minus opponent rest days (prior dates only)")
    gg = prim[(prim["sport"] == "NBA") & (prim["period"] == "1Q")
              & (prim["mtype"] == "TOTAL")]
    bool_split("D4_schedule_rest_ctx", "NBA|1Q|TOTAL", gg,
               "any_b2b", "anyb2b", "either team on back-to-back (prior dates only)")
    cont_split("D4_schedule_rest_ctx", "NBA|1Q|TOTAL", gg,
               "rest_diff_game", "restdiffg", "home minus away rest days (prior dates only)")

    # D5 opponent full-game defense
    gg = prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
              & (prim["mtype"] == "TEAMTOTAL")]
    cont_split("D5_opponent_defense_ctx", "NBA|1H|TEAMTOTAL", gg,
               "opp_fg_def", "oppfgdef", "opponent prior-10 full-game points allowed")

    # D6 1c price microbands inside 85-90c (target markets)
    for sport, period, mtype in TARGET_MARKETS:
        mk = f"{sport}|{period}|{mtype}"
        gg = prim[(prim["sport"] == sport) & (prim["period"] == period)
                  & (prim["mtype"] == mtype)]
        for side, gs in gg.groupby("side"):
            for lab, lo, hi in MICROBANDS:
                g2 = gs[(gs["price"] >= lo) & (gs["price"] < hi)]
                key = f"{mk}|{lab}|{side}|microband"
                rec = add_variant(
                    "D6_price_microbands", "D6_price_microbands", key, g2,
                    include_bh=True,
                    note=f"1c microband {lab} inside 85-90c side={side}",
                    record_skip=True,
                )
                if rec:
                    fam_counts["D6_price_microbands"] += 1

    # D7 finer near-miss bands 83-85 and 90-91 (target markets, all prices)
    for sport, period, mtype in TARGET_MARKETS:
        mk = f"{sport}|{period}|{mtype}"
        gg = ctx[(ctx["sport"] == sport) & (ctx["period"] == period)
                 & (ctx["mtype"] == mtype)]
        for side, gs in gg.groupby("side"):
            for lab, lo, hi in FINE_NEARMISS:
                g2 = gs[(gs["price"] >= lo) & (gs["price"] < hi)]
                key = f"{mk}|{lab}|{side}|nearmiss_fine"
                rec = add_variant(
                    "D7_nearmiss_fine", "D7_nearmiss_fine", key, g2,
                    include_bh=True,
                    note=f"fine near-miss band {lab} side={side} exact-inverse checked",
                    record_skip=True,
                )
                if rec:
                    fam_counts["D7_nearmiss_fine"] += 1

    log(f"new formal variants={fam_counts} total={len(formal)} "
        f"skipped_min_n={len(skipped_min_n)}")

    # ------------------------------------------------------------------
    # BH primary over new formal variants, conservative over all ledger rows
    # ------------------------------------------------------------------
    q = bh([r["p_oos"] for r in formal])
    for r, qq in zip(formal, q):
        r["bh_q"] = float(qq)
        r["certified_winner"] = bool(
            qq <= 0.05 and r["t_oos"] >= 3.0 and r["n_oos"] >= 50
            and r["dates_oos"] >= 10 and r["roi_oos"] > 0
            and r["fold_pos_frac"] >= 2.0 / 3.0 and r["train_roi"] is not None
            and r["train_roi"] > 0
        )
    q_all = bh([r["p_oos"] for r in ledger])
    for r, qq in zip(ledger, q_all):
        r["bh_q_conservative_all"] = float(qq)
    for r in ledger:
        r.setdefault("bh_q", None)
        r.setdefault("certified_winner", False)

    winners = sum(1 for r in formal if r.get("certified_winner"))
    bh_hits = sum(1 for r in formal if (r.get("bh_q") is not None and r["bh_q"] <= 0.05))
    bh_hits_all = int(sum(1 for x in q_all if x <= 0.05))
    log(f"BH primary q<=0.05: {bh_hits}/{len(formal)}; conservative all: {bh_hits_all}; "
        f"certified winners: {winners}")

    # ------------------------------------------------------------------
    # Calibration (OOS pooled legs by market, side, band)
    # ------------------------------------------------------------------
    oos_legs = legs[legs["fold"] != ""].copy()
    calib_rows = []
    for sport, period, mtype in MARKETS:
        sub_m = oos_legs[(oos_legs["sport"] == sport)
                         & (oos_legs["period"] == period)
                         & (oos_legs["mtype"] == mtype)]
        for side in ["YES", "NO"]:
            for lo, hi, lab in BANDS:
                sub = sub_m[(sub_m["side"] == side)
                            & (sub_m["price"] >= lo) & (sub_m["price"] < hi)]
                if len(sub) == 0:
                    continue
                m = metrics(sub["price"], sub["y"], sub["et_date"], sub["game_key"])
                calib_rows.append(dict(
                    market=f"{period}|{mtype}", side=side, band=lab,
                    n=m["n"], mean_price=m["mean_price"], hit=m["hit"],
                    hit_minus_price_pp=m["hit_minus_price_pp"],
                    roi_post_fee=m["roi_post_fee"], brier=m["brier"],
                ))

    # ------------------------------------------------------------------
    # Logistic calibration diagnostic: price-only vs price+new features
    # (target markets, 70-95c legs, train <=11-30 only, OOS folds)
    # ------------------------------------------------------------------
    def logistic_diag(market, feat_cols, labels):
        sport, period, mtype = market
        d = ctx[(ctx["sport"] == sport) & (ctx["period"] == period)
                & (ctx["mtype"] == mtype)
                & (ctx["price"] >= 0.70) & (ctx["price"] < 0.95)].copy()
        d = d.replace([np.inf, -np.inf], np.nan)
        need = ["price", "y", "et_date", "side"] + feat_cols
        d = d.dropna(subset=need).copy()
        tr = d[d["et_date"] <= TRAIN_END].copy()
        oo = d[d["fold"] != ""].copy()
        if len(tr) < 100 or len(oo) < 100:
            return dict(market=f"{period}|{mtype}", error="insufficient rows",
                        n_train=int(len(tr)), n_oos=int(len(oo)))
        # standardize features on train
        Xtr_f, Xoo_f, mu, sd = [], [], {}, {}
        for c in feat_cols:
            m = float(tr[c].mean())
            s = float(tr[c].std(ddof=0))
            if not np.isfinite(s) or s < 1e-12:
                s = 1.0
            mu[c], sd[c] = m, s
            Xtr_f.append(((tr[c].to_numpy(float) - m) / s))
            Xoo_f.append(((oo[c].to_numpy(float) - m) / s))
        Xtr_price = np.column_stack([np.ones(len(tr)), tr["price"].to_numpy(float)])
        Xoo_price = np.column_stack([np.ones(len(oo)), oo["price"].to_numpy(float)])
        Xtr_full = np.column_stack([np.ones(len(tr)), tr["price"].to_numpy(float)] + Xtr_f)
        Xoo_full = np.column_stack([np.ones(len(oo)), oo["price"].to_numpy(float)] + Xoo_f)
        ytr = tr["y"].to_numpy(float)
        yoo = oo["y"].to_numpy(float)
        w0, se0, z0, p0 = logistic_fit(Xtr_price, ytr)
        w1, se1, z1, p1 = logistic_fit(Xtr_full, ytr)
        mu0_oo = 1.0 / (1.0 + np.exp(-np.clip(Xoo_price @ w0, -35, 35)))
        mu1_oo = 1.0 / (1.0 + np.exp(-np.clip(Xoo_full @ w1, -35, 35)))
        brier_price = float(np.mean((mu0_oo - yoo) ** 2))
        brier_full = float(np.mean((mu1_oo - yoo) ** 2))
        brier_mkt = float(np.mean((oo["price"].to_numpy(float) - yoo) ** 2))
        coefs = []
        for i, c in enumerate(feat_cols):
            j = 2 + i
            coefs.append(dict(feature=c, coef=float(w1[j]), z=float(z1[j]),
                              p=float(p1[j])))
        return dict(
            market=f"{period}|{mtype}", n_train=int(len(tr)), n_oos=int(len(oo)),
            n_train_yes=int(tr["y"].sum()), n_oos_yes=int(oo["y"].sum()),
            brier_market=brier_mkt, brier_price_only=brier_price,
            brier_price_plus_new=brier_full,
            delta_brier_full_minus_price=brier_full - brier_price,
            price_coef_z=float(z0[1]), price_coef_p=float(p0[1]),
            feature_coefs=coefs,
        )

    logit_1h = logistic_diag(
        ("NBA", "1H", "TEAMTOTAL"),
        ["parity_resid", "hist_1h_share", "roll_1h_share", "roll_1h_opp_def",
         "rest_diff", "opp_fg_def"],
        None)
    logit_1q = logistic_diag(
        ("NBA", "1Q", "TOTAL"),
        ["parity_resid", "hist_q1_matchup_share", "roll_q1_game_total",
         "rest_diff_game"],
        None)
    log(f"logistic diag 1H: n_train={logit_1h.get('n_train')} "
        f"dBrier={logit_1h.get('delta_brier_full_minus_price')}; "
        f"1Q: n_train={logit_1q.get('n_train')} "
        f"dBrier={logit_1q.get('delta_brier_full_minus_price')}")

    # ------------------------------------------------------------------
    # Near-miss lines, exact inverse, strict walk-forward selector
    # ------------------------------------------------------------------
    near_miss_all = [r for r in ledger
                     if r["family"] in ("boundary_nearmiss_repro", "D7_nearmiss_fine")]
    nm_roi = [r["roi_oos"] for r in near_miss_all if r.get("roi_oos") is not None]
    nm_inv = [r["inv_roi"] for r in near_miss_all if r.get("inv_roi") is not None]
    near_miss_summary = dict(
        n_nearmiss_cells=len(near_miss_all),
        mean_oos_roi=float(np.mean(nm_roi)) if nm_roi else None,
        n_positive=int(sum(1 for x in nm_roi if x > 0)),
        mean_exact_inverse_roi=float(np.mean(nm_inv)) if nm_inv else None,
    )

    sel_rows = []
    for fid, tr_end, ts, te in FOLDS:
        train = legs[(legs["et_date"] <= tr_end) & (legs["fold"] == "")
                     & legs["boundary_band"].notna()].copy()
        test = legs[legs["fold"] == fid].copy()
        if len(train) == 0 or len(test) == 0:
            continue
        cells = []
        for key, g in train.groupby(["sport", "period", "mtype", "boundary_band", "side"]):
            if len(g) < 25 or g["et_date"].nunique() < 4:
                continue
            m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
            if m:
                cells.append((m["roi_post_fee"], key))
        cells.sort(reverse=True)
        top = {k for _, k in cells[:8]}
        if not top:
            continue
        mask = [
            (s, p, mt, b, sd) in top
            for s, p, mt, b, sd in zip(test["sport"], test["period"], test["mtype"],
                                       test["boundary_band"], test["side"])
        ]
        sel = test[np.asarray(mask, bool)]
        if len(sel) < 30:
            continue
        pm = pair_metrics(sel)
        hi = pm["hi"]
        rec = dict(
            fold=fid, n_oos=int(hi["n"]), dates_oos=int(hi["dates"]),
            roi_oos=hi["roi_post_fee"], t_oos=hi["date_t"],
            inv_n=int(pm["exact_inverse"]["n"]),
            inv_roi=pm["exact_inverse"]["roi_post_fee"],
            n_cells_selected=len(top),
        )
        sel_rows.append(rec)
        ledger.append(dict(
            phase="W_selector", family="nearmiss_selector",
            variant=f"nearmiss_selector_{fid}|top8_train_only",
            n_oos=int(hi["n"]), dates_oos=int(hi["dates"]), games_oos=int(hi["games"]),
            mean_price=hi["mean_price"], hit=hi["hit"],
            hit_minus_price_pp=hi["hit_minus_price_pp"],
            roi_oos=hi["roi_post_fee"], t_oos=hi["date_t"], p_oos=hi["date_p"],
            game_t_oos=hi["game_t"], brier_oos=hi["brier"],
            train_n=0, train_roi=None, train_t=None,
            fold_rois=json.dumps({fid: hi["roi_post_fee"]}), fold_pos_frac=0.0,
            fold_n=1,
            full_n=int(hi["n"]), full_roi=hi["roi_post_fee"], full_t=hi["date_t"],
            inv_n=int(pm["exact_inverse"]["n"]),
            inv_roi=pm["exact_inverse"]["roi_post_fee"],
            inv_t=pm["exact_inverse"]["date_t"],
            inv_hit=pm["exact_inverse"]["hit"],
            inv_mean_price=pm["exact_inverse"]["mean_price"],
            paired_roi_diff=pm["paired_roi_diff"],
            paired_date_t=pm["paired_date_t"], paired_date_p=pm["paired_date_p"],
            in_primary_bh=False, reproduction=False,
            bh_q=None, certified_winner=False, bh_q_conservative_all=None,
            note="strict walk-forward train-only top-8 near-miss selector",
        ))

    q_all2 = bh([r.get("p_oos") for r in ledger])
    for r, qq in zip(ledger, q_all2):
        r["bh_q_conservative_all"] = float(qq)
    bh_hits_all = int(sum(1 for x in q_all2 if x <= 0.05))

    if winners > 0:
        verdict = dict(edge=True, deployable_fix=True,
                       headline="CERTIFIED OOS EDGE CANDIDATE (research only; forward-shadow required)")
    elif bh_hits > 0:
        verdict = dict(edge=False, deployable_fix=False,
                       headline="NO DEPLOYABLE EDGE (BH hits fragile/un-certified; WATCH only)")
    else:
        verdict = dict(edge=False, deployable_fix=False,
                       headline="NO DEPLOYABLE EDGE (WATCH only)")

    prim_cells = [r for r in ledger
                  if r.get("reproduction") and r["family"] == "base_85_90_repro"]
    top_new = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)[:20]
    top_new_t = sorted(formal, key=lambda r: r["t_oos"], reverse=True)[:20]

    results = dict(
        study=STUDY,
        title=("1Q/1H team total mispricing (NBA) at 85-90c vs full-game lines: "
               "historical/rolling 1H scoring, opponent defense & rest, 1c microbands, "
               "near-miss & inverse"),
        generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict,
        data=dict(
            panel_rows=n_raw, panel_et_dates=raw_dates,
            panel_date_min=str(data_all["et_date"].min()),
            panel_date_max=str(data_all["et_date"].max()),
            nov_excluded_rows_raw=nov_rows,
            nov_excluded_rows_after=nov_after,
            spread_le_5c_rows=int(len(df)),
            early_legs=int(len(legs)),
            early_legs_85_90=int(legs["is_85_90"].sum()),
            early_legs_85_90_target=int(
                (legs["is_85_90"] & ((legs["period"] == "1H") & (legs["mtype"] == "TEAMTOTAL")
                                     | ((legs["period"] == "1Q") & (legs["mtype"] == "TOTAL")))).sum()),
            family_inventory_nba_period=raw_fam_all,
            n_1q_team_total_rows=int(sum(v for k, v in raw_families.items()
                                         if "1QTEAMTOTAL" in k)),
            one_q_team_total_note=(
                "Frozen Kalshi period panel has KXNBA1HTEAMTOTAL but no KXNBA1QTEAMTOTAL "
                "family; 1Q is tested via KXNBA1QTOTAL as early-period proxy."),
            full_game_join=join_diag,
            consensus_source="research/freebuff_runs/matchup_rating_work/consensus_games.parquet",
            team_games_source="research/freebuff_runs/matchup_rating_work/team_games.parquet",
            hist_team_source=("research/freebuff_runs/fbq_fs_20261228_0809_0006_work/"
                              "_hist_panel.pkl + _pq_team_q1.pkl (seasons <= 2025-26 only)"),
            rolling_panel_source=("research/freebuff_runs/fbq_fs_20261228_0809_0006_work/"
                                  "_panel_2026.pkl (ET date verified from date_utc)"),
            rolling_panel_rows=int(len(rollp)),
            rolling_panel_dates=int(rollp["et_date"].nunique()),
            untested_audit_rows=["FBQ-296", "FBQ-336", "FBQ-381", "FBQ-516",
                                 "FBQ-537", "SCOUT-399"],
            untested_audit_note=("These 6 audit rows need live in-game capture or NFL props "
                                 "not present in the frozen pregame period panel; out of scope."),
        ),
        guardrails=dict(
            protected_db_opened=False,
            synthetic_ask_used=False,
            translated_main_fair_used=False,
            maker_priced_roi_or_edge_claim=False,
            maker_fill_simulator_required=False,
            maker_fill_note=("All ROI/EDGE metrics use real Kalshi asks/bids and the exact taker "
                             "fee; no maker-priced ROI/EDGE claim is made."),
            fee_rule="exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100 per contract",
            roi_definition="sum(y - real_ask - fee) / sum(real_ask + fee) over legs",
            et_slate_date_rule="tip_ts UTC -> America/New_York date (slate_date), no raw UTC slicing",
            et_tip_vs_loader_date_match_share=date_match_share,
            max_date=MAX_DATE, nov_excluded=sorted(NOV_EXCL),
            quote_ts_lt_tip_ts=bool((data_all["quote_ts"] < data_all["tip_ts"]).all()),
            bid_le_ask=bool((data_all["bid"] <= data_all["ask"]).all()),
            spread_le_5c=True,
            opening_lines_only=True,
            hist_pre_2026_only=True,
            hist_rule="hist features use seasons <= 2025-26 only (prequel history)",
            rolling_prior_only=True,
            rolling_rule="2026-27 rolling 1H/Q1/rest/def stats use only et_date < slate_date, last 10, min 3",
            train_thresholds_le=TRAIN_END,
            logistic_train_le=TRAIN_END,
            folds=[dict(id=fid, train_end=tr, test_start=ts, test_end=te)
                   for fid, tr, ts, te in FOLDS],
        ),
        context_diag=ctx_diag,
        split_thresholds=split_diag,
        new_variant_counts=fam_counts,
        n_formal_new_variants=len(formal),
        skipped_min_n=skipped_min_n,
        bh_q_le_005=bh_hits,
        bh_q_le_005_conservative_all=bh_hits_all,
        certified_winners=winners,
        calibration_oos=calib_rows,
        logistic_calibration=dict(team_total_1h=logit_1h, total_1q=logit_1q),
        near_miss_and_inverse=near_miss_summary,
        selector_folds=sel_rows,
        primary_85_90_reproduction=[dict(
            variant=r["variant"], n_oos=r["n_oos"], dates_oos=r["dates_oos"],
            mean_price=r["mean_price"], hit=r["hit"],
            hit_minus_price_pp=r["hit_minus_price_pp"], roi_oos=r["roi_oos"],
            t_oos=r["t_oos"], bh_q_conservative_all=r.get("bh_q_conservative_all"),
            inv_roi=r["inv_roi"], inv_hit=r["inv_hit"], inv_mean_price=r["inv_mean_price"],
            paired_roi_diff=r["paired_roi_diff"], paired_date_t=r["paired_date_t"],
            paired_date_p=r["paired_date_p"], note=r["note"])
            for r in sorted(prim_cells, key=lambda r: r["variant"])],
        top_new_oos=top_new,
        top_new_t=top_new_t,
        ledger_rows=ledger,
    )
    (OUT_DIR / "result.json").write_text(json.dumps(sanitize(results), indent=1))
    pd.DataFrame(ledger).to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)

    lines = []
    lines.append(f"# {STUDY} summary")
    lines.append(f"- verdict: {verdict['headline']}")
    lines.append(f"- panel rows={n_raw}, dates={raw_dates}, spread<=5c rows={len(df)}, early legs={len(legs)}")
    lines.append(f"- new formal variants={len(formal)}, BH q<=0.05={bh_hits}, "
                 f"conservative all={bh_hits_all}, certified={winners}")
    lines.append(f"- near-miss cells={near_miss_summary['n_nearmiss_cells']}, "
                 f"mean OOS ROI={near_miss_summary['mean_oos_roi']}, "
                 f"mean exact-inverse ROI={near_miss_summary['mean_exact_inverse_roi']}")
    if top_new:
        lines.append("")
        lines.append("## Top new variants by OOS ROI")
        for r in top_new[:10]:
            lines.append(f"- {r['variant']}: n={r['n_oos']}, roi={r['roi_oos']:.4f}, "
                         f"t={r['t_oos']:.2f}, inv_roi={r['inv_roi']}, bh_q={r.get('bh_q')}")
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n")
    log("wrote result.json, multiple_testing_ledger.csv, summary.md")


if __name__ == "__main__":
    main()
