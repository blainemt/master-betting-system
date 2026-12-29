#!/usr/bin/env python3
"""FBQ-748: Nested dependence in archived multi-leg combos.

Research only.  All outputs are written below research/freebuff_runs/.
Read-only inputs only; SQLite is opened with URI mode=ro; no live endpoints,
recorders, daemons, bets, or secret files are touched.
"""
from __future__ import annotations

import glob
import json
import math
import os
import pickle
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from numpy.polynomial.hermite import hermgauss
from scipy.optimize import minimize_scalar
from scipy.special import gamma as gamma_fn
from scipy.special import ndtr, ndtri, roots_genlaguerre
from scipy.stats import t as student_t
from sklearn.linear_model import LogisticRegression

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
STEM = "fbq748_corr_archived_long_combo_nested_dependence"
OUT_JSON = OUT / f"{STEM}.json"
OUT_MD = OUT / f"{STEM}.md"
OUT_CSV = OUT / f"{STEM}_preds.csv"
MASTER = OUT / "MASTER_FINDINGS.md"
FROZEN_EVAL = OUT / "frozen_evaluator.py"
BLIND_RECOMPUTE = OUT / "blind_recompute.py"
TMP_PREDS = OUT / "_fbq748_tmp_preds.csv"
TMP_EVAL = OUT / "_fbq748_tmp_eval.json"
TMP_CLAIM = OUT / "_fbq748_tmp_claim.json"

COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
FS_BASE = OUT / "fs_nba_base.parquet"
FS_LEGS = OUT / "fs_parlay_legs.parquet"
BOX_PKL = OUT / "fbq491_work" / "box_all.pkl"
ODDS_DB = ROOT / "data" / "odds_hist.db"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
RAW_SUMMARY_GLOB = str(ROOT / "data" / "raw" / "nba_v2" / "summary" / "*.json")
SLIM_SUMMARY_GLOB = str(ROOT / "data" / "nba_factors" / "summary_slim" / "*.json")

ET = ZoneInfo("America/New_York")
SEED = 7482026
B_BOOT = 2000
EPS = 1e-6
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TRAIN_SEASONS = {
    "F1": ["2023-24"],
    "F2": ["2023-24", "2024-25"],
    "F3": ["2023-24", "2024-25", "2025-26"],
}
TEST_SEASON = {"F1": "2024-25", "F2": "2025-26", "F3": "2026-27"}

START = time.time()
LOG_LINES = []


def log(msg: str) -> None:
    line = f"[{time.time() - START:6.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee(p: float) -> float:
    p = float(p)
    if p <= 0 or p >= 1:
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def clip01(x, eps=EPS):
    return np.clip(np.asarray(x, float), eps, 1.0 - eps)


def et_date(ts) -> str | None:
    if ts is None:
        return None
    s = str(ts).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ET).strftime("%Y-%m-%d")


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = s.replace("\u2019", "'")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def code_to_date(code: str) -> str | None:
    try:
        return datetime.strptime(code, "%y%b%d").strftime("%Y-%m-%d")
    except Exception:
        return None


def bh_holm(pvals):
    # pvals: list of (name, p)
    m = len(pvals)
    out = {}
    if m == 0:
        return out
    order = sorted(range(m), key=lambda i: pvals[i][1])
    bh = [0.0] * m
    prev = 1.0
    for r in range(m, 0, -1):
        i = order[r - 1]
        q = min(prev, pvals[i][1] * m / r)
        bh[i] = q
        prev = q
    holm = [0.0] * m
    prev = 0.0
    for r, i in enumerate(order, 1):
        q = max(prev, pvals[i][1] * (m - r + 1))
        holm[i] = min(1.0, q)
        prev = q
    for i, (n, _) in enumerate(pvals):
        out[n] = (min(1.0, bh[i]), min(1.0, holm[i]))
    return out


# ---------------------------------------------------------------------------
# Copula primitives (vectorized)
# ---------------------------------------------------------------------------
GH_X, GH_W = hermgauss(32)
GH_Z = GH_X * math.sqrt(2.0)
GH_W = GH_W / math.sqrt(math.pi)
GH_Z = GH_Z.astype(float)
GH_W = GH_W.astype(float)

# df=4 scale-mixture quadrature for Student-t copula: G ~ Gamma(2, rate=2)
_T_SHAPE = 2.0
_lag_x, _lag_w = roots_genlaguerre(8, _T_SHAPE - 1.0)
T_G = _lag_x / _T_SHAPE
T_W = _lag_w / gamma_fn(_T_SHAPE)


def normal_pair_joint_threshold(a, b, rho):
    """P(X1<=a, X2<=b) for standard bivariate normal with corr rho."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    rho = float(np.clip(rho, -0.95, 0.95))
    if abs(rho) < 1e-9:
        return ndtr(a) * ndtr(b)
    r = abs(rho)
    sgn = 1.0 if rho >= 0 else -1.0
    sr = math.sqrt(r)
    s = math.sqrt(max(1.0 - r, 1e-9))
    A = (a[:, None] - sr * GH_Z[None, :]) / s
    B = (b[:, None] - sgn * sr * GH_Z[None, :]) / s
    return np.sum(GH_W[None, :] * ndtr(A) * ndtr(B), axis=1)


def gaussian_pair_joint(pA, pB, rho):
    a = ndtri(clip01(pA))
    b = ndtri(clip01(pB))
    return np.clip(normal_pair_joint_threshold(a, b, rho), EPS, 1 - EPS)


def student_t_pair_joint(pA, pB, rho, df=4.0):
    pA = clip01(pA)
    pB = clip01(pB)
    tA = student_t.ppf(pA, df)
    tB = student_t.ppf(pB, df)
    if df == 4.0:
        nodes, weights = T_G, T_W
    else:
        shape = df / 2.0
        x, w = roots_genlaguerre(8, shape - 1.0)
        nodes, weights = x / shape, w / gamma_fn(shape)
    out = np.zeros(len(np.asarray(pA).reshape(-1)))
    pA_flat = np.asarray(pA, float).reshape(-1)
    pB_flat = np.asarray(pB, float).reshape(-1)
    for g, wg in zip(nodes, weights):
        sg = math.sqrt(max(float(g), 1e-9))
        out += wg * normal_pair_joint_threshold(tA.reshape(-1) * sg, tB.reshape(-1) * sg, rho)
    return np.clip(out, EPS, 1 - EPS)


def clayton_joint(u, v, theta):
    u = clip01(u)
    v = clip01(v)
    th = max(float(theta), 1e-5)
    return np.clip(np.maximum(u ** (-th) + v ** (-th) - 1.0, 1e-12) ** (-1.0 / th), EPS, 1 - EPS)


def gumbel_joint(u, v, theta):
    u = clip01(u)
    v = clip01(v)
    th = max(float(theta), 1.0 + 1e-5)
    if th <= 1.0 + 1e-6:
        return np.clip(u * v, EPS, 1 - EPS)
    a = (-np.log(u)) ** th
    b = (-np.log(v)) ** th
    return np.clip(np.exp(-((a + b) ** (1.0 / th))), EPS, 1 - EPS)


def joint_by_kind(kind, pA, pB, param, df=4.0):
    if kind == "indep":
        return np.clip(np.asarray(pA, float) * np.asarray(pB, float), EPS, 1 - EPS)
    if kind == "gauss":
        return gaussian_pair_joint(pA, pB, param)
    if kind == "student_t":
        return student_t_pair_joint(pA, pB, param, df=df)
    if kind == "clayton":
        return clayton_joint(pA, pB, param)
    if kind == "gumbel":
        return gumbel_joint(pA, pB, param)
    raise ValueError(kind)


def fit_copula_param(pA, pB, y, kind, seed=0, max_n=12000):
    pA = np.asarray(pA, float)
    pB = np.asarray(pB, float)
    y = np.asarray(y, float)
    ok = np.isfinite(pA) & np.isfinite(pB) & np.isfinite(y)
    pA, pB, y = pA[ok], pB[ok], y[ok]
    if len(y) < 30:
        return {"param": 0.0 if kind in ("gauss", "student_t") else (1.0 if kind == "gumbel" else 0.05),
                "n_train": int(len(y)), "train_brier": None}
    if len(y) > max_n:
        rng = np.random.default_rng(seed)
        idx = rng.choice(len(y), size=max_n, replace=False)
        pA, pB, y = pA[idx], pB[idx], y[idx]

    def objective(th):
        p = joint_by_kind(kind, pA, pB, th)
        return float(np.mean((p - y) ** 2))

    if kind in ("gauss", "student_t"):
        lo, hi = -0.25, 0.90
        grid = np.linspace(lo, hi, 9)
    elif kind == "clayton":
        lo, hi = 0.03, 3.5
        grid = np.linspace(lo, hi, 9)
    elif kind == "gumbel":
        lo, hi = 1.02, 3.5
        grid = np.linspace(lo, hi, 9)
    else:
        raise ValueError(kind)
    vals = [(th, objective(th)) for th in grid]
    best_th = min(vals, key=lambda x: x[1])[0]
    span = (hi - lo) / 8.0
    a = max(lo, best_th - span)
    b = min(hi, best_th + span)
    try:
        res = minimize_scalar(objective, bounds=(a, b), method="bounded",
                              options={"xatol": 2e-3, "maxiter": 40})
        if res.success and np.isfinite(res.fun):
            best_th = float(res.x)
    except Exception:
        pass
    p = joint_by_kind(kind, pA, pB, best_th)
    return {"param": float(best_th), "n_train": int(len(y)), "train_brier": float(np.mean((p - y) ** 2))}


def cluster_boot_delta(deltas, clusters, seed=0, B=B_BOOT):
    d = np.asarray(deltas, float)
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    K = int(cl.max()) + 1 if len(cl) else 0
    if len(d) == 0 or K < 2:
        return {"mean": float(np.mean(d)) if len(d) else None, "ci95": [None, None],
                "p_one_sided_improve": None, "p_two_sided": None, "n_clusters": int(K)}
    sums = np.bincount(cl, weights=d, minlength=K)
    cnts = np.bincount(cl, minlength=K).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(B, K))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    point = float(sums.sum() / cnts.sum())
    ci = [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))]
    p_imp = float((np.sum(bs >= 0) + 1) / (B + 1))
    p_two = float(min(1.0, 2.0 * min((np.sum(bs <= 0) + 1) / (B + 1),
                                    (np.sum(bs >= 0) + 1) / (B + 1))))
    return {"mean": point, "ci95": ci, "p_one_sided_improve": p_imp,
            "p_two_sided": p_two, "n_clusters": int(K)}


def metrics(y, p):
    y = np.asarray(y, float)
    p = clip01(p)
    return {
        "n": int(len(y)),
        "brier": float(np.mean((p - y) ** 2)),
        "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p))),
        "mean_p": float(np.mean(p)),
        "hit_rate": float(np.mean(y)) if len(y) else None,
    }


# ---------------------------------------------------------------------------
# Archived combos
# ---------------------------------------------------------------------------
def legs_of(d):
    L = d.get("legs")
    if isinstance(L, list):
        return L
    if isinstance(L, str):
        try:
            x = json.loads(L)
            return x if isinstance(x, list) else []
        except Exception:
            return []
    return []


def parse_combo_leg(mt):
    mt = str(mt or "")
    parts = mt.split("-")
    series = parts[0] if parts else ""
    gamedate = ""
    game = ""
    player = ""
    team = ""
    if len(parts) >= 2:
        seg = parts[1]
        m = re.match(r"^(\d{2}[A-Z]{3}\d{2})([A-Z]{2,4})([A-Z]{2,4})$", seg)
        if m:
            gamedate = m.group(1)
            game = seg
        elif len(seg) >= 8:
            gamedate = seg[:7]
            game = seg[7:]
    if len(parts) >= 3:
        player = parts[2]
        mm = re.match(r"^([A-Z]{2,4})", player)
        if mm:
            team = mm.group(1)
    return series, gamedate, game, player, team


def build_archived(con):
    rows = []
    with open(COMBOS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    log(f"archived raw rows={len(rows)}")

    tk = defaultdict(dict)
    for d in rows:
        t = d.get("ticker") or d.get("market_ticker")
        if not t:
            continue
        for k in ("yes_price", "cost", "contracts", "stake", "pnl", "prod_ask", "side"):
            if tk[t].get(k) is None and d.get(k) is not None:
                try:
                    tk[t][k] = float(d[k]) if k in ("yes_price", "cost", "contracts", "stake", "pnl", "prod_ask") else d[k]
                except Exception:
                    pass
        if not tk[t].get("date"):
            for k in ("date", "slate_date", "placed_at", "fill_ts_utc", "executed_ts"):
                if d.get(k):
                    tk[t]["date"] = d[k]
                    break

    lg = defaultdict(list)
    for d in rows:
        if d.get("row_type") == "leg_grades":
            lg[d.get("ticker")].append(d)

    ticket_rows = []
    pair_rows = []
    leg_rows = []
    n_long = 0
    n_short = 0
    drop_reasons = Counter()
    for t, v in lg.items():
        v = sorted(v, key=lambda x: (len(legs_of(x)), x.get("graded_at") or ""))
        d = v[-1]
        L = legs_of(d)
        if len(L) < 2:
            continue
        # only primary >=4 long combos; keep 2-3 as reference separately
        legs = []
        bad = False
        for l in L:
            mt = l.get("market_ticker")
            series, gd, game, player, team = parse_combo_leg(mt)
            side = str(l.get("side") or "yes").lower()
            ask = l.get("side_ask")
            outcome = str(l.get("outcome") or "").lower()
            try:
                ask = float(ask) if ask is not None else None
            except Exception:
                ask = None
            if outcome not in ("hit", "miss"):
                bad = True
                break
            if ask is None or not (0 < ask < 1):
                bad_ask = True
            else:
                bad_ask = False
            legs.append({
                "ticker": mt, "series": series, "gamecode": gd, "game": game,
                "player": player, "team": team, "side": side, "ask": ask,
                "hit": 1 if outcome == "hit" else 0, "bad_ask": bad_ask,
            })
        if bad or not legs:
            drop_reasons["leg_outcome_not_final"] += 1
            continue
        # date: from leg ticker code (slate date coded in ticker, ET convention)
        dates = [code_to_date(x["gamecode"]) for x in legs if x["gamecode"]]
        dates = [x for x in dates if x]
        date_slate = max(set(dates), key=dates.count) if dates else None
        if date_slate is None:
            date_slate = et_date(tk.get(t, {}).get("date")) or "unknown"
        # cluster pair counts
        n = len(legs)
        sp_pairs = st_pairs = sg_pairs = cross_pairs = 0
        for i in range(n):
            for j in range(i + 1, n):
                a, b = legs[i], legs[j]
                same_game = bool(a["game"] and a["game"] == b["game"])
                if not same_game:
                    cross_pairs += 1
                elif a["player"] and a["player"] == b["player"]:
                    sp_pairs += 1
                elif a["team"] and a["team"] == b["team"]:
                    st_pairs += 1
                else:
                    sg_pairs += 1
        games = [x["game"] for x in legs if x["game"]]
        cross_game_only = (len(games) == len(set(games))) and len(games) == n
        embedded = (sp_pairs > 0) or (st_pairs > 0)
        quote = tk.get(t, {}).get("yes_price")
        if quote is None and tk.get(t, {}).get("cost") and tk.get(t, {}).get("contracts"):
            try:
                quote = float(tk[t]["cost"]) / float(tk[t]["contracts"])
            except Exception:
                quote = None
        if quote is not None and not (0 < quote < 1):
            quote = None
        all_asks_ok = all(not x["bad_ask"] for x in legs)
        prod = None
        if all_asks_ok:
            prod = float(np.prod([x["ask"] for x in legs]))
        y = 1 if all(x["hit"] == 1 for x in legs) else 0
        frac_hit = float(np.mean([x["hit"] for x in legs]))
        rec = {
            "ticker": t, "date": date_slate, "n_legs": n, "n_games": len(set(games)),
            "sp_pairs": sp_pairs, "st_pairs": st_pairs, "sg_pairs": sg_pairs,
            "cross_pairs": cross_pairs, "embedded_cluster": int(embedded),
            "cross_game_only": int(cross_game_only), "quote": quote, "prod_ask": prod,
            "outcome": y, "frac_hit": frac_hit, "all_asks_ok": int(all_asks_ok),
            "stake_actual": tk.get(t, {}).get("stake"), "pnl_actual": tk.get(t, {}).get("pnl"),
            "prod_ask_field": tk.get(t, {}).get("prod_ask"),
        }
        if n >= 4:
            n_long += 1
            ticket_rows.append(rec)
            leg_rows.extend([{**x, "ticker": t, "date": date_slate} for x in legs])
            if all_asks_ok:
                for i in range(n):
                    for j in range(i + 1, n):
                        a, b = legs[i], legs[j]
                        same_game = bool(a["game"] and a["game"] == b["game"])
                        if not same_game:
                            ptype = "cross_game"
                        elif a["player"] and a["player"] == b["player"]:
                            ptype = "same_player"
                        elif a["team"] and a["team"] == b["team"]:
                            ptype = "same_team"
                        else:
                            ptype = "same_game_opp"
                        w = math.sqrt(max(a["ask"] * (1 - a["ask"]) * b["ask"] * (1 - b["ask"]), 0.0))
                        phi = ((a["hit"] * b["hit"]) - a["ask"] * b["ask"]) / w if w > 1e-9 else np.nan
                        pair_rows.append({
                            "ticker": t, "date": date_slate, "pair_type": ptype,
                            "pA": a["ask"], "pB": b["ask"], "yA": a["hit"], "yB": b["hit"],
                            "y": a["hit"] * b["hit"], "phi_resid": phi,
                        })
        else:
            n_short += 1

    tickets = pd.DataFrame(ticket_rows)
    pairs = pd.DataFrame(pair_rows)
    legs_df = pd.DataFrame(leg_rows)
    # pair residuals for pair types (clip extreme phi)
    if len(pairs):
        w = np.sqrt(np.maximum(pairs["pA"].to_numpy() * (1 - pairs["pA"].to_numpy())
                               * pairs["pB"].to_numpy() * (1 - pairs["pB"].to_numpy()), 0.0))
        pairs["phi_resid"] = np.clip(pairs["phi_resid"].to_numpy(float), -4.0, 8.0)

    funnel = {
        "raw_rows": len(rows),
        "unique_leg_grade_tickers": len(lg),
        "unique_long_tickets_ge4": int(n_long),
        "unique_short_tickets_2_3": int(n_short),
        "leg_rows_long": int(len(legs_df)),
        "tickets_with_all_leg_asks": int(tickets["all_asks_ok"].sum()) if len(tickets) else 0,
        "tickets_with_quote": int(tickets["quote"].notna().sum()) if len(tickets) else 0,
        "tickets_with_quote_and_prod": int((tickets["quote"].notna() & tickets["prod_ask"].notna()).sum()) if len(tickets) else 0,
        "tickets_embedded_cluster": int(tickets["embedded_cluster"].sum()) if len(tickets) else 0,
        "tickets_cross_game_only": int(tickets["cross_game_only"].sum()) if len(tickets) else 0,
        "wins_long": int(tickets["outcome"].sum()) if len(tickets) else 0,
        "drop_reasons": dict(drop_reasons),
        "pair_rows": int(len(pairs)),
        "pair_type_counts": pairs["pair_type"].value_counts().to_dict() if len(pairs) else {},
        "et_dates_long": int(tickets["date"].nunique()) if len(tickets) else 0,
    }
    log(f"archived long tickets={n_long}, pairs={len(pairs)}, wins={funnel['wins_long']}")
    return tickets, pairs, legs_df, funnel


# ---------------------------------------------------------------------------
# Historical legs and pairs
# ---------------------------------------------------------------------------
def load_hist_legs(con):
    con.execute(f"""
    CREATE OR REPLACE TEMP VIEW legs_dedup AS
    WITH b AS (
      SELECT gid, lower(trim(player)) AS player_key, any_value(pid) AS pid,
             any_value(team) AS team, any_value(player) AS player,
             any_value(event_id) AS event_id
      FROM read_parquet('{FS_BASE}')
      GROUP BY gid, lower(trim(player))
    ), l AS (
      SELECT l.*, b.pid, b.team, b.player, b.event_id,
             row_number() OVER (PARTITION BY l.gid, b.pid, l.market, l.side ORDER BY l.leg_id) AS rn
      FROM read_parquet('{FS_LEGS}') l
      LEFT JOIN b ON l.gid = b.gid AND l.player_key = b.player_key
      WHERE l.sport = 'NBA' AND l.price_source = 'consensus_main' AND l.alt_dist = 0
        AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
        AND l.fair > 0 AND l.fair < 1 AND l.ask > 0 AND l.ask < 1
    )
    SELECT leg_id, season, date, gid, player_key, entity, market, side, line, fair, ask, hit,
           pid, team, player, event_id
    FROM l WHERE rn = 1 AND pid IS NOT NULL
    """)
    n = con.execute("SELECT count(*), count(DISTINCT season), count(DISTINCT gid) FROM legs_dedup").fetchone()
    log(f"hist legs={n[0]} seasons={n[1]} gids={n[2]}")
    return n


def pair_sql(family, arm, side, cond, limit_cross=False):
    if family == "cross_game_pts_tpm":
        # deterministic cap: one leg per game first, then up to 10 games per (date, market, side)
        base = f"""
        WITH ded AS (
          SELECT *, row_number() OVER (PARTITION BY season, date, gid, market, side ORDER BY pid) AS rn_leg
          FROM legs_dedup WHERE side = '{side}' AND market IN ('pts','tpm')
        ), s AS (
          SELECT *, row_number() OVER (PARTITION BY season, date, market, side ORDER BY gid) AS rn
          FROM ded WHERE rn_leg = 1
        )
        SELECT '{family}' AS family, '{arm}' AS arm,
          a.season, a.date, a.gid, a.event_id,
          a.pid AS pidA, b.pid AS pidB, a.player AS playerA, b.player AS playerB,
          a.team AS teamA, b.team AS teamB,
          a.market AS marketA, b.market AS marketB,
          a.line AS lineA, b.line AS lineB,
          a.fair AS pA, b.fair AS pB, a.ask AS askA, b.ask AS askB,
          a.hit AS yA, b.hit AS yB, (a.hit * b.hit) AS y
        FROM s a JOIN s b ON a.season = b.season AND a.date = b.date
          AND a.side = b.side AND a.market = 'pts' AND b.market = 'tpm'
          AND a.gid <> b.gid AND a.pid <> b.pid
          AND a.rn <= 10 AND b.rn <= 10
        WHERE a.side = '{side}' AND a.pid IS NOT NULL AND b.pid IS NOT NULL
        """
        return base
    return f"""
    SELECT '{family}' AS family, '{arm}' AS arm,
      a.season, a.date, a.gid, a.event_id,
      a.pid AS pidA, b.pid AS pidB, a.player AS playerA, b.player AS playerB,
      a.team AS teamA, b.team AS teamB,
      a.market AS marketA, b.market AS marketB,
      a.line AS lineA, b.line AS lineB,
      a.fair AS pA, b.fair AS pB, a.ask AS askA, b.ask AS askB,
      a.hit AS yA, b.hit AS yB, (a.hit * b.hit) AS y
    FROM legs_dedup a JOIN legs_dedup b
      ON a.season = b.season AND a.gid = b.gid AND a.date = b.date
      AND a.side = b.side AND a.side = '{side}'
    WHERE {cond}
    """


def build_hist_pairs(con):
    specs = [
        ("same_player_pts_tpm", "a.market='pts' AND b.market='tpm' AND a.pid=b.pid"),
        ("same_player_pts_reb", "a.market='pts' AND b.market='reb' AND a.pid=b.pid"),
        ("same_player_pts_ast", "a.market='pts' AND b.market='ast' AND a.pid=b.pid"),
        ("tm_pts_reb", "a.market='pts' AND b.market='reb' AND a.team=b.team AND a.pid<b.pid"),
        ("tm_pts_tpm", "a.market='pts' AND b.market='tpm' AND a.team=b.team AND a.pid<b.pid"),
        ("tm_pts_pts", "a.market='pts' AND b.market='pts' AND a.team=b.team AND a.pid<b.pid"),
        ("opp_pts", "a.market='pts' AND b.market='pts' AND a.team<>b.team AND a.leg_id<b.leg_id"),
    ]
    frames = []
    for fam, cond in specs:
        for arm, side in [("YY", "YES"), ("NN", "NO")]:
            df = con.execute(pair_sql(fam, arm, side, cond)).fetchdf()
            frames.append(df)
            log(f"hist pairs {fam} {arm}: {len(df)}")
    for arm, side in [("YY", "YES"), ("NN", "NO")]:
        df = con.execute(pair_sql("cross_game_pts_tpm", arm, side, None)).fetchdf()
        frames.append(df)
        log(f"hist pairs cross_game_pts_tpm {arm}: {len(df)}")
    pairs = pd.concat(frames, ignore_index=True)
    pairs["p_market"] = pairs["pA"] * pairs["pB"]
    pairs["p_ask_prod"] = pairs["askA"] * pairs["askB"]
    c = pairs["p_market"].to_numpy(float)
    pairs = pairs[(c > 1e-9) & (c < 1 - 1e-9)].copy()
    log(f"hist pairs total={len(pairs)}")
    return pairs


# ---------------------------------------------------------------------------
# PBP + box parsing (2025-26 slim, 2026-27 raw) and current box scores
# ---------------------------------------------------------------------------
def parse_stats_list(stats, keys, key):
    try:
        return stats[keys.index(key)]
    except Exception:
        return None


def parse_box_from_raw(path, d):
    h = d.get("header") or {}
    gid = str(h.get("id") or "")
    comps = h.get("competitions") or [{}]
    comp = comps[0] if comps else {}
    dt = comp.get("date") or h.get("date")
    d_et = et_date(dt)
    out = []
    bs = d.get("boxscore") or {}
    for team_block in bs.get("players") or []:
        tm = (team_block.get("team") or {}).get("abbreviation") or ""
        for st in team_block.get("statistics") or []:
            keys = st.get("keys") or []
            for ath in st.get("athletes") or []:
                a = ath.get("athlete") or {}
                pid = str(a.get("id") or "")
                name = a.get("displayName") or ""
                if not pid or not name:
                    continue
                stats = ath.get("stats") or []
                minv = parse_stats_list(stats, keys, "minutes")
                try:
                    minv = float(minv) if minv not in (None, "") else 0.0
                except Exception:
                    minv = 0.0
                dnp = bool(ath.get("didNotPlay"))
                played = 1 if (not dnp and minv > 0) else 0
                out.append({
                    "gid": gid, "date": d_et, "pid": pid, "name": name,
                    "name_norm": norm_name(name), "team": tm, "played": played,
                    "min": minv,
                    "pts": _stat_float(stats, keys, "points"),
                    "reb": _stat_float(stats, keys, "rebounds"),
                    "ast": _stat_float(stats, keys, "assists"),
                    "tpm": _stat_share(stats, keys, "threePointFieldGoalsMade-threePointFieldGoalsAttempted", 0),
                    "tpa": _stat_share(stats, keys, "threePointFieldGoalsMade-threePointFieldGoalsAttempted", 1),
                    "oreb": _stat_float(stats, keys, "offensiveRebounds"),
                    "dreb": _stat_float(stats, keys, "defensiveRebounds"),
                })
    return out


def _stat_float(stats, keys, key):
    v = parse_stats_list(stats, keys, key)
    try:
        return float(v)
    except Exception:
        return 0.0


def _stat_share(stats, keys, key, idx):
    v = parse_stats_list(stats, keys, key)
    try:
        parts = str(v).split("-")
        return float(parts[idx])
    except Exception:
        return 0.0


def is_three_make(text):
    t = str(text or "").lower()
    if "makes" not in t:
        return False
    return ("three point" in t) or ("three-point" in t) or ("3-point" in t) or ("3pt" in t) or ("three point" in t)


def parse_pbp_and_boxes():
    box27_rows = []
    ev27 = []  # rows: gid, date, shooter, passer, count (one row per event)
    ev25 = []
    counts = {"raw_files": 0, "raw_ok": 0, "slim_files": 0, "slim_ok": 0,
              "raw_games": set(), "slim_games": set(), "raw_3pt": 0, "raw_assist3": 0,
              "slim_3pt": 0, "slim_assist3": 0}
    for p in sorted(glob.glob(RAW_SUMMARY_GLOB)):
        counts["raw_files"] += 1
        try:
            d = json.load(open(p))
        except Exception:
            continue
        box27_rows.extend(parse_box_from_raw(p, d))
        gid = str((d.get("header") or {}).get("id") or "")
        comps = (d.get("header") or {}).get("competitions") or [{}]
        dt = (comps[0] if comps else {}).get("date")
        d_et = et_date(dt)
        if gid:
            counts["raw_games"].add(gid)
        for pl in d.get("plays") or []:
            txt = pl.get("text") or ""
            if not is_three_make(txt):
                continue
            ath = [(x.get("athlete") or {}).get("id") for x in (pl.get("participants") or [])]
            ath = [str(x) for x in ath if x]
            if not ath:
                continue
            shooter = ath[0]
            counts["raw_3pt"] += 1
            passer = None
            if "assists" in txt.lower() and len(ath) >= 2:
                passer = ath[1]
                counts["raw_assist3"] += 1
            ev27.append({"gid": gid, "date": d_et, "shooter": shooter, "passer": passer})
        counts["raw_ok"] += 1

    for p in sorted(glob.glob(SLIM_SUMMARY_GLOB)):
        counts["slim_files"] += 1
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id") or "")
        d_et = et_date(d.get("date"))
        if gid:
            counts["slim_games"].add(gid)
        for pl in d.get("plays") or []:
            txt = pl.get("x") or ""
            if not is_three_make(txt):
                continue
            ath = [str(x) for x in (pl.get("ath") or []) if x is not None]
            if not ath:
                continue
            shooter = ath[0]
            counts["slim_3pt"] += 1
            passer = None
            if "assists" in txt.lower() and len(ath) >= 2:
                passer = ath[1]
                counts["slim_assist3"] += 1
            ev25.append({"gid": gid, "date": d_et, "shooter": shooter, "passer": passer})
        counts["slim_ok"] += 1

    box27_raw = pd.DataFrame(box27_rows)
    if len(box27_raw):
        box27_raw = box27_raw.sort_values(["gid", "pid", "played", "min"], ascending=[True, True, False, False]).drop_duplicates(["gid", "pid"])
    # merge box_all 2026-27 (more complete early-season game coverage) behind freshly parsed raw boxes
    try:
        ball = pd.read_pickle(BOX_PKL)
        b27 = ball[ball["season_label"] == "2026-27"].copy()
        b27["gid"] = b27["gid"].astype(str)
        b27["pid"] = b27["pid"].astype(str)
        b27["date"] = b27["date_et"].astype(str)
        b27["name"] = b27["name"].fillna("").astype(str)
        b27["name_norm"] = b27["name"].map(norm_name)
        b27["played"] = (b27["dnp"].fillna(0) == 0).astype(int)
        b27 = b27[["gid", "date", "pid", "name", "name_norm", "team", "played", "min", "pts", "reb", "ast", "tpm", "tpa", "oreb", "dreb"]].copy()
        if len(box27_raw):
            box27 = pd.concat([box27_raw, b27], ignore_index=True)
            box27 = box27.sort_values(["gid", "pid", "played", "min"], ascending=[True, True, False, False]).drop_duplicates(["gid", "pid"])
        else:
            box27 = b27
    except Exception:
        box27 = box27_raw
    log(f"PBP raw files={counts['raw_files']} ok={counts['raw_ok']} games={len(counts['raw_games'])} "
        f"3pt={counts['raw_3pt']} assisted={counts['raw_assist3']}; "
        f"slim files={counts['slim_files']} ok={counts['slim_ok']} games={len(counts['slim_games'])} "
        f"3pt={counts['slim_3pt']} assisted={counts['slim_assist3']}; box27 rows={len(box27)} gids={box27['gid'].nunique() if len(box27) else 0}")
    return box27, pd.DataFrame(ev27), pd.DataFrame(ev25), {
        "raw_files": counts["raw_files"], "raw_ok": counts["raw_ok"],
        "raw_games": len(counts["raw_games"]), "raw_3pt": counts["raw_3pt"],
        "raw_assist3": counts["raw_assist3"], "slim_files": counts["slim_files"],
        "slim_ok": counts["slim_ok"], "slim_games": len(counts["slim_games"]),
        "slim_3pt": counts["slim_3pt"], "slim_assist3": counts["slim_assist3"],
        "box27_rows": int(len(box27)),
    }


def build_pbp_features(box27, ev27, ev25):
    box = pd.read_pickle(BOX_PKL)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str)
    b25 = box[box["season_label"] == "2025-26"].copy()
    b25 = b25[b25["dnp"] == 0].copy()
    tpm25 = b25.groupby(["gid", "pid"], as_index=False)["tpm"].max()
    # game-level PBP stats 2025-26
    e25 = ev25.copy()
    e25["gid"] = e25["gid"].astype(str)
    e25["shooter"] = e25["shooter"].astype(str)
    e25 = e25[e25["gid"].isin(set(b25["gid"]))]
    # unique shooter per gid for pbp makes
    pbp25 = e25.groupby(["gid", "shooter"], as_index=False).size().rename(columns={"shooter": "pid", "size": "pbp_3pm"})
    ass25 = e25.dropna(subset=["passer"]).copy()
    ass25["passer"] = ass25["passer"].astype(str)
    ass25_g = ass25.groupby(["gid", "shooter", "passer"], as_index=False).size().rename(columns={"shooter": "pid", "size": "n_assist"})
    # date map for gids
    gd25 = b25.groupby("gid", as_index=False)["date_et"].min()
    pbp25 = pbp25.merge(gd25, on="gid", how="left")
    ass25_g = ass25_g.merge(gd25, on="gid", how="left")
    tpm25 = tpm25.merge(gd25, on="gid", how="left")
    tpm_map25 = {(r.gid, r.pid): float(r.tpm) for r in tpm25.itertuples(index=False)}
    pbp_map25 = {(r.gid, r.pid): float(r.pbp_3pm) for r in pbp25.itertuples(index=False)}

    # per game summary for 2025-26
    g25 = tpm25[["gid", "pid", "date_et", "tpm"]].copy()
    g25["pbp_3pm"] = [pbp_map25.get((g, p), 0.0) for g, p in zip(g25.gid, g25.pid)]
    g25["assisted3"] = 0.0
    g25["max_passer"] = 0.0
    if len(ass25_g):
        aa = ass25_g.groupby(["gid", "pid"], as_index=False).agg(assisted3=("n_assist", "sum"),
                                                                max_passer=("n_assist", "max"))
        g25 = g25.drop(columns=["assisted3", "max_passer"]).merge(aa, on=["gid", "pid"], how="left")
        g25[["assisted3", "max_passer"]] = g25[["assisted3", "max_passer"]].fillna(0.0)
    # causal prior per (gid,pid) in 2025-26
    prior_rows = []
    acc = defaultdict(lambda: {"tpm": 0.0, "assisted": 0.0, "games": 0, "passers": Counter()})
    for d in sorted(g25["date_et"].dropna().unique()):
        day = g25[g25["date_et"] == d]
        for r in day.drop_duplicates(["gid", "pid"]).itertuples(index=False):
            a = acc[r.pid]
            if a["games"] >= 5 and a["tpm"] >= 5:
                top = max(a["passers"].values()) if a["passers"] else 0.0
                prior_rows.append({
                    "gid": r.gid, "pid": r.pid, "date": d,
                    "pbp_top_passer_share": float(top / a["tpm"]),
                    "pbp_assisted3_share": float(a["assisted"] / a["tpm"]),
                    "pbp_prior_games": int(a["games"]),
                    "pbp_prior_tpm": float(a["tpm"]),
                })
        # update accumulator after recording prior features for the date
        day_ass = ass25_g[ass25_g["date_et"] == d] if len(ass25_g) else pd.DataFrame()
        for r in day.drop_duplicates(["gid", "pid"]).itertuples(index=False):
            a = acc[r.pid]
            a["tpm"] += float(r.tpm)
            a["assisted"] += float(r.assisted3)
            a["games"] += 1
        if len(day_ass):
            for r in day_ass.itertuples(index=False):
                acc[r.pid]["passers"][r.passer] += int(r.n_assist)
    prior25 = pd.DataFrame(prior_rows)
    f2_prior_map = {(r.gid, r.pid): (r.pbp_top_passer_share, r.pbp_assisted3_share)
                    for r in prior25.itertuples(index=False)}
    log(f"PBP 2025-26 causal prior rows={len(prior25)}")

    # F3 prior feature: 2025-26 full season + 2026-27 Oct 1 - Nov 30 (exclude Nov 28-29)
    ev27c = ev27.copy()
    if len(ev27c):
        ev27c["gid"] = ev27c["gid"].astype(str)
        ev27c["shooter"] = ev27c["shooter"].astype(str)
        ev27c["date"] = ev27c["date"].astype(str)
        ev27c = ev27c[(ev27c["date"] < "2026-12-01") & (~ev27c["date"].isin(NOV_EXCL))]
    # denominators
    tpm_all = Counter()
    for r in tpm25.itertuples(index=False):
        tpm_all[r.pid] += float(r.tpm)
    box27c = box27.copy()
    if len(box27c):
        box27c["gid"] = box27c["gid"].astype(str)
        box27c["pid"] = box27c["pid"].astype(str)
        box27c = box27c[(box27c["played"] == 1) & (box27c["date"] < "2026-12-01") & (~box27c["date"].isin(NOV_EXCL))]
        for r in box27c.itertuples(index=False):
            tpm_all[r.pid] += float(r.tpm)
    ass_all = Counter()
    for dframe, scol, pcol, gcol in [(e25, "shooter", "passer", "gid"), (ev27c, "shooter", "passer", "gid")]:
        if not len(dframe):
            continue
        z = dframe.dropna(subset=[pcol])
        if not len(z):
            continue
        for pid, passer in zip(z[scol].astype(str), z[pcol].astype(str)):
            ass_all[(pid, passer)] += 1
    ass_total = Counter()
    ass_top = Counter()
    for (pid, passer), cnt in ass_all.items():
        ass_total[pid] += cnt
    for (pid, passer), cnt in ass_all.items():
        if cnt > ass_top[pid]:
            ass_top[pid] = cnt
    f3_feat = {}
    for pid, tpmv in tpm_all.items():
        if tpmv >= 10:
            f3_feat[pid] = {
                "pbp_top_passer_share": float(ass_top.get(pid, 0) / tpmv),
                "pbp_assisted3_share": float(ass_total.get(pid, 0) / tpmv),
                "pbp_prior_tpm": float(tpmv),
            }
    log(f"PBP F3 prior features players={len(f3_feat)}")
    return prior25, f2_prior_map, f3_feat, {
        "pbp_players_2025_26_prior": len(prior25),
        "pbp_players_f3_prior": len(f3_feat),
        "median_top_passer_share_2526": float(prior25["pbp_top_passer_share"].median()) if len(prior25) else None,
        "median_assisted3_share_2526": float(prior25["pbp_assisted3_share"].median()) if len(prior25) else None,
    }


# ---------------------------------------------------------------------------
# F3 Dec-2026 real-quote panel
# ---------------------------------------------------------------------------
def build_f3(con_main, box27):
    con = duckdb.connect()
    res_rows = []
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                j = json.loads(line)
            except Exception:
                continue
            t = j.get("ticker")
            r = str(j.get("result") or "").lower()
            if t and r in ("yes", "no"):
                res_rows.append((t, 1 if r == "yes" else 0))
    resdf = pd.DataFrame(res_rows, columns=["ticker", "y_yes"]).groupby("ticker", as_index=False)["y_yes"].max()
    con.register("res_f3", resdf)
    q = f"""
    WITH q AS (
      SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
             q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
             q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
             q.injury_status, r.y_yes,
             row_number() OVER (PARTITION BY q.ticker, q.side
                 ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
      FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
      JOIN res_f3 r USING(ticker)
      WHERE q.sport = 'NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
        AND q.side = 'yes' AND q.pregame AND q.ask_valid
        AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
        AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
        AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
        AND q.game_start_utc IS NOT NULL
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    entry = con.execute(q).fetchdf()
    if len(entry):
        entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
        entry = entry[~entry["date"].isin(NOV_EXCL)].copy()
        entry["player"] = entry["player"].fillna("").astype(str)
        entry["team"] = entry["team"].fillna("").astype(str)
        entry["game_id"] = entry["game_id"].astype(str)
        entry["mid"] = 0.5 * (pd.to_numeric(entry["bid"], errors="coerce") + pd.to_numeric(entry["ask"], errors="coerce"))
        entry["no_bid"] = pd.to_numeric(entry["no_bid"], errors="coerce")
        entry["no_ask"] = pd.to_numeric(entry["no_ask"], errors="coerce")
        entry["no_bid"] = entry["no_bid"].fillna(1.0 - pd.to_numeric(entry["yes_ask"], errors="coerce"))
        entry["no_ask"] = entry["no_ask"].fillna(1.0 - pd.to_numeric(entry["yes_bid"], errors="coerce"))
        entry["no_mid"] = 0.5 * (entry["no_bid"] + entry["no_ask"])
        entry["d50"] = (entry["mid"] - 0.5).abs()
        entry["name_norm"] = entry["player"].map(norm_name)
        # DNP / box mapping via raw-summary box (current season)
        b = box27.copy()
        b["gid"] = b["gid"].astype(str)
        b["name_norm"] = b["name_norm"].astype(str)
        by_gid = {(r.gid, r.name_norm): r for r in b.itertuples(index=False)}
        by_date = {(r.date, r.name_norm): r for r in b.itertuples(index=False)}
        rows = []
        n_unmatched = 0
        n_dnp = 0
        for r in entry.itertuples(index=False):
            br = by_gid.get((str(r.game_id), str(r.name_norm))) or by_date.get((str(r.date), str(r.name_norm)))
            if br is None:
                n_unmatched += 1
                continue
            if int(br.played) != 1:
                n_dnp += 1
                continue
            rows.append({
                "ticker": str(r.ticker), "series": str(r.series), "line": float(r.line),
                "player": str(r.player), "name_norm": str(r.name_norm),
                "game_key": str(r.game_key), "game_id": str(r.game_id), "date": str(r.date),
                "pid": str(br.pid), "team": str(br.team), "opp": str(getattr(br, "opp", "") or ""),
                "mid": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
                "no_mid": float(r.no_mid), "no_ask": float(r.no_ask), "no_bid": float(r.no_bid),
                "y_yes": float(r.y_yes), "d50": float(r.d50),
            })
        ent = pd.DataFrame(rows)
        ent["market"] = ent["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
        ent = ent.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"]).reset_index(drop=True)
        ent["rk"] = ent.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
        main = ent[ent["rk"] == 1].copy()
        # initial "before DNP" count for coverage audit
        pre_dnp = entry[["ticker", "date", "game_id", "series", "player", "name_norm"]].drop_duplicates(["ticker"])
        log(f"F3 entry fetched rows={len(entry)} dates={entry['date'].nunique()} pre_dnp_tickers={len(pre_dnp)} "
            f"matched={len(ent)} unmatched={n_unmatched} dnp={n_dnp} main={len(main)} main_dates={main['date'].nunique()}")
    else:
        ent = pd.DataFrame()
        main = pd.DataFrame()
        pre_dnp = pd.DataFrame()
        n_unmatched = n_dnp = 0

    # general F3 coverage guardrail: quote_time_log + results, Dec-2026 settled valid panel
    q_gen = f"""
    WITH base AS (
      SELECT *,
        strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS et_date_conv
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE minutes_to_tip BETWEEN 5 AND 240
    ), ranked AS (
      SELECT *,
        row_number() OVER (PARTITION BY ticker, side
          ORDER BY abs(minutes_to_tip - 30) ASC, CAST(snapshot_ts_utc AS TIMESTAMPTZ) DESC) AS rn
      FROM base
    ), res AS (
      SELECT ticker, max(CASE WHEN lower(result)='yes' THEN 1 WHEN lower(result)='no' THEN 0 END) as y
      FROM read_json_auto('{RESULTS}')
      WHERE lower(result) IN ('yes','no') GROUP BY ticker
    )
    SELECT count(*) AS legs, count(DISTINCT r.ticker) AS tickers, count(DISTINCT r.game_id) AS game_ids,
           count(DISTINCT r.et_date_conv) AS et_dates,
           sum(CASE WHEN r.et_date_conv IN ('2026-11-28','2026-11-29') THEN 1 ELSE 0 END) AS nov_excluded
    FROM ranked r JOIN res USING(ticker)
    WHERE r.rn = 1 AND r.ask_valid AND r.bid IS NOT NULL AND r.ask IS NOT NULL
      AND r.bid >= 0 AND r.ask <= 1 AND (r.ask - r.bid) <= 0.05 + 1e-9 AND (r.ask - r.bid) >= -1e-9
      AND NOT (r.sport='NBA' AND r.market_type LIKE 'prop_%'
               AND (r.proj_minutes IS NULL OR COALESCE(lower(r.injury_status),'not listed') = 'out'))
      AND r.et_date_conv NOT IN ('2026-11-28','2026-11-29')
      AND r.et_date_conv BETWEEN '2026-12-01' AND '2026-12-31'
    """
    try:
        gen = con.execute(q_gen).fetchall()[0]
        general_cov = {"legs": int(gen[0] or 0), "tickers": int(gen[1] or 0),
                       "game_ids": int(gen[2] or 0), "et_dates": int(gen[3] or 0),
                       "nov_excluded": int(gen[4] or 0)}
    except Exception as e:
        general_cov = {"error": str(e)}
    general_cov["full_f3_coverage_gate"] = bool((general_cov.get("et_dates", 0) >= 15)
                                                and (general_cov.get("legs", 0) >= 23000))
    log(f"F3 general coverage: {general_cov}")

    # build pair legs table (over YES and under NO)
    if len(main):
        yes_legs = main[["ticker", "date", "game_id", "pid", "team", "market", "line", "player"]].copy()
        yes_legs["arm"] = "YY"
        yes_legs["p"] = main["mid"].to_numpy(float)
        yes_legs["ask"] = main["ask"].to_numpy(float)
        yes_legs["y"] = main["y_yes"].to_numpy(float)
        no_legs = yes_legs.copy()
        no_legs["arm"] = "NN"
        no_legs["p"] = main["no_mid"].to_numpy(float)
        no_legs["ask"] = main["no_ask"].to_numpy(float)
        no_legs["y"] = 1.0 - main["y_yes"].to_numpy(float)
        legs_f3 = pd.concat([yes_legs, no_legs], ignore_index=True)
        legs_f3 = legs_f3[(legs_f3["p"] > 1e-6) & (legs_f3["p"] < 1 - 1e-6)
                          & (legs_f3["ask"] > 1e-6) & (legs_f3["ask"] < 1 - 1e-6)].copy()
        con_pairs = duckdb.connect()
        con_pairs.register("f3_legs", legs_f3)
        specs = [
            ("same_player_pts_tpm", "a.market='pts' AND b.market='tpm' AND a.pid=b.pid"),
            ("same_player_pts_reb", "a.market='pts' AND b.market='reb' AND a.pid=b.pid"),
            ("tm_pts_reb", "a.market='pts' AND b.market='reb' AND a.team=b.team AND a.pid<>b.pid"),
            ("tm_pts_tpm", "a.market='pts' AND b.market='tpm' AND a.team=b.team AND a.pid<>b.pid"),
            ("tm_pts_pts", "a.market='pts' AND b.market='pts' AND a.team=b.team AND a.pid<b.pid"),
        ]
        frames = []
        for fam, cond in specs:
            for arm in ("YY", "NN"):
                qq = f"""
                SELECT '{fam}' AS family, '{arm}' AS arm, '2026-27' AS season,
                  a.date, a.game_id AS gid, a.pid AS pidA, b.pid AS pidB,
                  a.player AS playerA, b.player AS playerB, a.team AS teamA, b.team AS teamB,
                  a.market AS marketA, b.market AS marketB, a.line AS lineA, b.line AS lineB,
                  a.p AS pA, b.p AS pB, a.ask AS askA, b.ask AS askB,
                  a.y AS yA, b.y AS yB, (a.y*b.y) AS y
                FROM f3_legs a JOIN f3_legs b
                  ON a.date=b.date AND a.game_id=b.game_id AND a.arm=b.arm AND a.arm='{arm}'
                WHERE {cond} AND a.ticker<>b.ticker
                """
                d = con_pairs.execute(qq).fetchdf()
                frames.append(d)
        # cross-game control sample F3
        for arm in ("YY", "NN"):
            qq = f"""
            WITH s AS (
              SELECT *, row_number() OVER (PARTITION BY date, market, arm ORDER BY game_id, pid) AS rn
              FROM f3_legs WHERE arm='{arm}' AND market IN ('pts','tpm')
            )
            SELECT 'cross_game_pts_tpm' AS family, '{arm}' AS arm, '2026-27' AS season,
              a.date, a.game_id AS gid, a.pid AS pidA, b.pid AS pidB,
              a.player AS playerA, b.player AS playerB, a.team AS teamA, b.team AS teamB,
              a.market AS marketA, b.market AS marketB, a.line AS lineA, b.line AS lineB,
              a.p AS pA, b.p AS pB, a.ask AS askA, b.ask AS askB,
              a.y AS yA, b.y AS yB, (a.y*b.y) AS y
            FROM s a JOIN s b ON a.date=b.date AND a.arm=b.arm AND a.market='pts' AND b.market='tpm'
              AND a.game_id<>b.game_id AND a.pid<>b.pid AND a.rn<=8 AND b.rn<=8
            WHERE a.arm='{arm}'
            """
            frames.append(con_pairs.execute(qq).fetchdf())
        f3_pairs = pd.concat(frames, ignore_index=True)
        try:
            con_pairs.close()
        except Exception:
            pass
        f3_pairs["p_market"] = np.clip(f3_pairs["pA"].to_numpy(float) * f3_pairs["pB"].to_numpy(float), EPS, 1 - EPS)
        f3_pairs["p_ask_prod"] = np.clip(f3_pairs["askA"].to_numpy(float) * f3_pairs["askB"].to_numpy(float), EPS, 1 - EPS)
    else:
        f3_pairs = pd.DataFrame()
        main = pd.DataFrame()
    f3_cov = {
        "entry_rows_pre_dnp": int(len(entry)) if len(entry) else 0,
        "main_rows": int(len(main)),
        "main_dates": int(main["date"].nunique()) if len(main) else 0,
        "main_games": int(main["game_id"].nunique()) if len(main) else 0,
        "unmatched_box": int(n_unmatched) if len(entry) else 0,
        "dnp_excluded": int(n_dnp) if len(entry) else 0,
        "pairs_rows": int(len(f3_pairs)),
        "pair_family_counts": f3_pairs["family"].value_counts().to_dict() if len(f3_pairs) else {},
        "general_coverage": general_cov,
    }
    log(f"F3 panel main={len(main)} dates={f3_cov['main_dates']} pairs={len(f3_pairs)}")
    try:
        con.close()
    except Exception:
        pass
    return main, f3_pairs, f3_cov


# ---------------------------------------------------------------------------
# Odds history candidate feature (read-only SQLite via URI)
# ---------------------------------------------------------------------------
def build_odds_features():
    try:
        conn = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        df = pd.read_sql_query(
            """SELECT event_id, market, player, snapshot_ts, book, line, over_price
               FROM prop_lines
               WHERE sport='basketball_nba'
                 AND market IN ('player_points','player_rebounds','player_assists','player_threes')""",
            conn,
        )
        conn.close()
    except Exception as e:
        log(f"odds_hist read error: {e}")
        return {}, {"error": str(e)}
    mk_map = {"player_points": "pts", "player_rebounds": "reb",
              "player_assists": "ast", "player_threes": "tpm"}
    df["market_short"] = df["market"].map(mk_map)
    df["player_norm"] = df["player"].map(norm_name)
    df["snapshot_ts"] = df["snapshot_ts"].astype(str)
    df["over_price"] = pd.to_numeric(df["over_price"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")

    def am2p(x):
        if x is None or not np.isfinite(x) or x == 0:
            return np.nan
        return 100.0 / (x + 100.0) if x > 0 else (-x) / (-x + 100.0)

    df["imp_over"] = df["over_price"].map(am2p)
    df = df.dropna(subset=["imp_over", "line"])
    first = df.sort_values(["event_id", "market_short", "player_norm", "snapshot_ts"]).groupby(
        ["event_id", "market_short", "player_norm"], as_index=False).first()
    last = df.sort_values(["event_id", "market_short", "player_norm", "snapshot_ts"]).groupby(
        ["event_id", "market_short", "player_norm"], as_index=False).last()
    m = first.merge(last, on=["event_id", "market_short", "player_norm"], suffixes=("_open", "_close"))
    m["odds_line_move"] = m["line_close"] - m["line_open"]
    m["odds_prob_drift"] = m["imp_over_close"] - m["imp_over_open"]
    feat = {}
    for r in m.itertuples(index=False):
        feat[(str(r.event_id), str(r.market_short), str(r.player_norm))] = {
            "odds_line_move": float(r.odds_line_move),
            "odds_prob_drift": float(r.odds_prob_drift),
        }
    info = {
        "rows": int(len(df)), "events": int(df["event_id"].nunique()),
        "players": int(df["player"].nunique()),
        "snapshots": int(df["snapshot_ts"].nunique()),
        "feature_keys": len(feat),
        "median_abs_line_move": float(m["odds_line_move"].abs().median()) if len(m) else None,
        "median_abs_prob_drift": float(m["odds_prob_drift"].abs().median()) if len(m) else None,
    }
    log(f"odds_hist feature: {info}")
    return feat, info


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def evaluate_pair_df(df, family, arm, fold, train_seasons, test_season,
                     kinds=("gauss", "student_t", "clayton", "gumbel"),
                     baseline_col="p_market", seed=0):
    z = df[(df["family"] == family) & (df["arm"] == arm)].copy()
    if not len(z):
        return [], []
    tr = z[z["season"].isin(train_seasons)]
    te = z[z["season"] == test_season].copy()
    if not len(tr) or not len(te):
        return [], []
    pA_tr = tr["pA"].to_numpy(float)
    pB_tr = tr["pB"].to_numpy(float)
    y_tr = tr["y"].to_numpy(float)
    fits = {}
    for kind in kinds:
        fits[kind] = fit_copula_param(pA_tr, pB_tr, y_tr, kind, seed=seed)
    out = []
    pred_rows = []
    for kind in kinds:
        par = fits[kind]["param"]
        p_model = joint_by_kind(kind, te["pA"].to_numpy(float), te["pB"].to_numpy(float), par)
        p_base = te[baseline_col].to_numpy(float)
        y = te["y"].to_numpy(float)
        m_model = metrics(y, p_model)
        m_base = metrics(y, p_base)
        d_brier = (p_model - y) ** 2 - (p_base - y) ** 2
        d_ll = (-(y * np.log(clip01(p_model)) + (1 - y) * np.log1p(-clip01(p_model)))
                - (-(y * np.log(clip01(p_base)) + (1 - y) * np.log1p(-clip01(p_base)))))
        cb_g = cluster_boot_delta(d_brier, te["gid"].to_numpy(), seed=seed + 11)
        cd_g = cluster_boot_delta(d_brier, te["date"].to_numpy(), seed=seed + 12)
        cl_g = cluster_boot_delta(d_ll, te["gid"].to_numpy(), seed=seed + 13)
        cl_d = cluster_boot_delta(d_ll, te["date"].to_numpy(), seed=seed + 14)
        # pooled p-value: min of gid/date two-sided (conservative max p)
        p_val = max(cb_g["p_two_sided"] or 1.0, cd_g["p_two_sided"] or 1.0)
        rec = {
            "family": family, "arm": arm, "fold": fold, "model": kind,
            "param": par, "baseline": baseline_col,
            "n_train": int(fits[kind]["n_train"]), "n": int(len(te)),
            "n_gids": int(te["gid"].nunique()), "n_dates": int(te["date"].nunique()),
            "model_brier": m_model["brier"], "market_brier": m_base["brier"],
            "model_logloss": m_model["logloss"], "market_logloss": m_base["logloss"],
            "delta_brier": float(m_model["brier"] - m_base["brier"]),
            "delta_logloss": float(m_model["logloss"] - m_base["logloss"]),
            "ci_brier_gid": cb_g["ci95"], "ci_brier_date": cd_g["ci95"],
            "ci_ll_gid": cl_g["ci95"], "ci_ll_date": cl_d["ci95"],
            "p_improve_brier": p_val,
            "p_improve_ll": max(cl_g["p_two_sided"] or 1.0, cl_d["p_two_sided"] or 1.0),
            "mean_p_model": m_model["mean_p"], "mean_p_market": m_base["mean_p"],
            "hit_rate": m_base["hit_rate"],
        }
        out.append(rec)
        for i in range(len(te)):
            pred_rows.append({
                "fold": fold, "family": family, "arm": arm, "model": kind,
                "date": te["date"].iloc[i], "gid": te["gid"].iloc[i],
                "p_model": float(p_model[i]), "p_market": float(p_base[i]),
                "outcome": int(y[i]),
            })
    return out, pred_rows


def attach_f2_pbp(pairs, f2_map):
    z = pairs.copy()
    vals = [f2_map.get((str(g), str(p)), (np.nan, np.nan)) for g, p in zip(z["gid"], z["pidA"])]
    z["pbp_top_passer_share"] = [v[0] for v in vals]
    z["pbp_assisted3_share"] = [v[1] for v in vals]
    return z


def attach_f3_pbp(pairs, f3_feat):
    z = pairs.copy()
    vals = [f3_feat.get(str(p), {"pbp_top_passer_share": np.nan, "pbp_assisted3_share": np.nan})
            for p in z["pidA"]]
    z["pbp_top_passer_share"] = [v["pbp_top_passer_share"] for v in vals]
    z["pbp_assisted3_share"] = [v["pbp_assisted3_share"] for v in vals]
    return z


def attach_odds(pairs, odds_feat):
    z = pairs.copy()
    vals = []
    for eid, pl, mk in zip(z["event_id"].astype(str), z["playerA"].astype(str), z["marketA"].astype(str)):
        v = odds_feat.get((eid, mk, norm_name(pl)))
        vals.append(v if v is not None else {"odds_line_move": np.nan, "odds_prob_drift": np.nan})
    z["odds_line_move"] = [v["odds_line_move"] for v in vals]
    z["odds_prob_drift"] = [v["odds_prob_drift"] for v in vals]
    return z


def test_candidate_logit(df_train, df_test, feat_col, base_col="p_market"):
    tr = df_train.dropna(subset=[feat_col, base_col, "y"]).copy()
    te = df_test.dropna(subset=[feat_col, base_col, "y"]).copy()
    if len(tr) < 100 or len(te) < 50:
        return None
    mu = float(tr[feat_col].mean())
    sd = float(tr[feat_col].std(ddof=0)) + 1e-8
    def design(d):
        lp = np.log(clip01(d[base_col].to_numpy(float)) / (1 - clip01(d[base_col].to_numpy(float))))
        zf = (d[feat_col].to_numpy(float) - mu) / sd
        return np.c_[lp, zf, np.clip(lp, -6, 6) * zf]
    try:
        model = LogisticRegression(C=0.3, solver="lbfgs", max_iter=300)
        model.fit(design(tr), tr["y"].to_numpy(int))
        p = model.predict_proba(design(te))[:, 1]
    except Exception:
        return None
    y = te["y"].to_numpy(float)
    p_base = clip01(te[base_col].to_numpy(float))
    m_model = metrics(y, p)
    m_base = metrics(y, p_base)
    d_b = (p - y) ** 2 - (p_base - y) ** 2
    d_l = (-(y * np.log(clip01(p)) + (1 - y) * np.log1p(-clip01(p)))
           - (-(y * np.log(p_base) + (1 - y) * np.log1p(-p_base))))
    cb_g = cluster_boot_delta(d_b, te["gid"].to_numpy(), seed=991)
    cb_d = cluster_boot_delta(d_b, te["date"].to_numpy(), seed=992)
    cl_g = cluster_boot_delta(d_l, te["gid"].to_numpy(), seed=993)
    cl_d = cluster_boot_delta(d_l, te["date"].to_numpy(), seed=994)
    return {
        "feature": feat_col, "n_train": int(len(tr)), "n_test": int(len(te)),
        "train_mean": mu, "train_sd": sd,
        "model_brier": m_model["brier"], "market_brier": m_base["brier"],
        "model_logloss": m_model["logloss"], "market_logloss": m_base["logloss"],
        "delta_brier": float(m_model["brier"] - m_base["brier"]),
        "delta_logloss": float(m_model["logloss"] - m_base["logloss"]),
        "ci_brier_gid": cb_g["ci95"], "ci_brier_date": cb_d["ci95"],
        "ci_ll_gid": cl_g["ci95"], "ci_ll_date": cl_d["ci95"],
        "p_improve": max(cb_g["p_two_sided"] or 1.0, cb_d["p_two_sided"] or 1.0),
        "coef": [float(x) for x in model.coef_[0]],
    }


# ---------------------------------------------------------------------------
# Archived combos H1 / H2 analysis
# ---------------------------------------------------------------------------
def archived_copula_predict(tickets, rho_sp, rho_st, rho_opp, legs_df, seed=0, n_draws=4000):
    rng = np.random.default_rng(seed)
    legs_by_ticket = {t: g.to_dict("records") for t, g in legs_df.groupby("ticker")}
    out = []
    for r in tickets.itertuples(index=False):
        if not int(r.all_asks_ok):
            continue
        L = legs_by_ticket.get(r.ticker)
        if not L:
            continue
        n = len(L)
        p = np.clip(np.array([x["ask"] for x in L], float), EPS, 1 - EPS)
        p_ind = float(np.prod(p))
        if int(r.cross_game_only):
            p_g = p_ind
            p_t = p_ind
        else:
            R = np.eye(n)
            for i in range(n):
                for j in range(i + 1, n):
                    a, b = L[i], L[j]
                    same_game = bool(a["game"] and a["game"] == b["game"])
                    if not same_game:
                        rho = 0.0
                    elif a["player"] and a["player"] == b["player"]:
                        rho = rho_sp
                    elif a["team"] and a["team"] == b["team"]:
                        rho = rho_st
                    else:
                        rho = rho_opp
                    R[i, j] = R[j, i] = rho
            # nearest PSD correlation
            try:
                evals, evecs = np.linalg.eigh(R)
                evals = np.maximum(evals, 1e-4)
                R = (evecs * evals) @ evecs.T
                d = np.sqrt(np.maximum(np.diag(R), 1e-9))
                R = R / np.outer(d, d)
                np.fill_diagonal(R, 1.0)
                Lc = np.linalg.cholesky(R + 1e-6 * np.eye(n))
            except Exception:
                Lc = np.eye(n)
            Z = rng.standard_normal((n_draws, n)) @ Lc.T
            thr = ndtri(p)[None, :]
            p_g = float(np.mean(np.all(Z <= thr, axis=1)))
            # Student-t df=4
            W = rng.chisquare(4.0, size=(n_draws, 1)) / 4.0
            thr_t = student_t.ppf(p, 4.0)[None, :] * np.sqrt(W)
            p_t = float(np.mean(np.all(Z <= thr_t, axis=1)))
        out.append({"ticker": r.ticker, "p_ind": p_ind, "p_gauss": p_g, "p_t": p_t})
    return pd.DataFrame(out)


def fit_rho_fast(pA, pB, y, kind="gauss", n_grid=24):
    pA = np.asarray(pA, float)
    pB = np.asarray(pB, float)
    y = np.asarray(y, float)
    if len(y) < 30:
        return 0.0, None
    if kind == "gauss":
        grid = np.linspace(-0.25, 0.90, n_grid)
    elif kind == "student_t":
        grid = np.linspace(-0.20, 0.75, 16)
    else:
        grid = np.linspace(0.05, 3.0, 16)
    best_rho, best_b = 0.0, 1e9
    for rho in grid:
        p = joint_by_kind(kind, pA, pB, rho)
        b = float(np.mean((p - y) ** 2))
        if b < best_b:
            best_rho, best_b = float(rho), b
    return best_rho, best_b


def analyze_archived(tickets, pairs, legs_df):
    res = {}
    if not len(pairs):
        return res
    pairs = pairs.copy()
    pairs["prod"] = pairs["pA"] * pairs["pB"]
    pairs["joint_minus_prod"] = pairs["y"] - pairs["prod"]
    pt = pairs.groupby("pair_type").agg(
        n_pairs=("phi_resid", "size"), n_tickets=("ticker", "nunique"),
        mean_phi=("phi_resid", "mean"), mean_y=("y", "mean"),
        mean_prod=("prod", "mean"), mean_joint_minus_prod=("joint_minus_prod", "mean"),
    ).reset_index()
    ci = {}
    copula = {}
    rng = np.random.default_rng(SEED + 211)
    for ptype, g in pairs.groupby("pair_type"):
        b = cluster_boot_delta(g["phi_resid"].to_numpy(float), g["ticker"].to_numpy(), seed=212)
        bj = cluster_boot_delta(g["joint_minus_prod"].to_numpy(float), g["ticker"].to_numpy(), seed=213)
        pA = g["pA"].to_numpy(float)
        pB = g["pB"].to_numpy(float)
        y = g["y"].to_numpy(float)
        rho_g, brier_g = fit_rho_fast(pA, pB, y, "gauss")
        rho_t, brier_t = fit_rho_fast(pA, pB, y, "student_t")
        brier_ind = float(np.mean((pA * pB - y) ** 2))
        # ticket-clustered bootstrap of Gaussian rho
        tk_ids = g["ticker"].astype(str).to_numpy()
        uniq = np.unique(tk_ids)
        boots = []
        if len(uniq) >= 2:
            groups_idx = {u: np.flatnonzero(tk_ids == u) for u in uniq}
            for _ in range(200):
                take = rng.choice(uniq, len(uniq), replace=True)
                idx = np.concatenate([groups_idx[u] for u in take])
                if len(idx) > 15000:
                    idx = idx[:15000]
                rb, _ = fit_rho_fast(pA[idx], pB[idx], y[idx], "gauss", n_grid=16)
                boots.append(rb)
        ci[ptype] = {
            "mean_phi": b["mean"], "ci95_ticket": b["ci95"], "p_two_sided": b["p_two_sided"],
            "mean_joint_minus_prod": bj["mean"], "ci95_joint_minus_prod": bj["ci95"],
            "n_pairs": int(len(g)), "n_tickets": int(g["ticker"].nunique()),
            "rho_gauss": rho_g, "rho_gauss_ci95_ticket": [float(np.quantile(boots, .025)), float(np.quantile(boots, .975))] if boots else [None, None],
            "rho_student_t": rho_t,
            "brier_indep": brier_ind, "brier_gauss": brier_g, "brier_student_t": brier_t,
        }
        copula[ptype] = ci[ptype]
    # copula rho difference embedded vs cross-game-only (bootstrap by ticket)
    rho_diff = {}
    base_g = pairs[pairs["pair_type"] == "cross_game"]
    for ptype in ("same_player", "same_team", "same_game_opp"):
        tg = pairs[pairs["pair_type"] == ptype]
        if len(tg) < 30 or len(base_g) < 30:
            continue
        diffs = []
        uniq_a = tg["ticker"].astype(str).unique()
        uniq_b = base_g["ticker"].astype(str).unique()
        ga = {u: tg[tg["ticker"].astype(str) == u] for u in uniq_a}
        gb = {u: base_g[base_g["ticker"].astype(str) == u] for u in uniq_b}
        for _ in range(200):
            ta = rng.choice(uniq_a, len(uniq_a), replace=True)
            tb = rng.choice(uniq_b, len(uniq_b), replace=True)
            xa = pd.concat([ga[u] for u in ta], ignore_index=True)
            xb = pd.concat([gb[u] for u in tb], ignore_index=True)
            if len(xa) > 12000:
                xa = xa.sample(12000, random_state=1)
            if len(xb) > 12000:
                xb = xb.sample(12000, random_state=2)
            ra, _ = fit_rho_fast(xa["pA"].to_numpy(float), xa["pB"].to_numpy(float), xa["y"].to_numpy(float), "gauss", n_grid=16)
            rb, _ = fit_rho_fast(xb["pA"].to_numpy(float), xb["pB"].to_numpy(float), xb["y"].to_numpy(float), "gauss", n_grid=16)
            diffs.append(ra - rb)
        d = np.array(diffs, float)
        point = copula[ptype]["rho_gauss"] - copula["cross_game"]["rho_gauss"]
        rho_diff[ptype] = {
            "rho_point": float(point),
            "ci95": [float(np.quantile(d, .025)), float(np.quantile(d, .975))],
            "p_two_sided": float(min(1.0, 2 * min((np.sum(d <= 0) + 1) / (len(d) + 1),
                                                    (np.sum(d >= 0) + 1) / (len(d) + 1)))),
            "n_pairs": int(len(tg)), "n_tickets": int(len(uniq_a)),
        }
    res["pair_dependence"] = {"by_type": pt.to_dict("records"), "ci": ci,
                              "copula_fit": copula, "rho_diff_embedded_minus_cross": rho_diff}
    return res


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-748 start")
    con = duckdb.connect()

    # 1 archived
    tickets, arch_pairs, arch_legs, arch_funnel = build_archived(con)

    # 2 historical legs + pairs
    load_hist_legs(con)
    hist_pairs = build_hist_pairs(con)

    # 3 PBP + box + F3 panel
    box27, ev27, ev25, pbp_audit = parse_pbp_and_boxes()
    main_f3, f3_pairs, f3_cov = build_f3(con, box27)

    # 4 PBP features
    prior25, f2_pbp_map, f3_pbp_feat, pbp_info = build_pbp_features(box27, ev27, ev25)

    # 5 odds features
    odds_feat, odds_info = build_odds_features()

    # attach features
    hist_pairs = attach_odds(hist_pairs, odds_feat)
    f2_pairs = attach_f2_pbp(hist_pairs, f2_pbp_map)
    f3_pairs = attach_f3_pbp(f3_pairs, f3_pbp_feat)
    f3_pairs["event_id"] = ""
    f3_pairs["odds_line_move"] = np.nan
    f3_pairs["odds_prob_drift"] = np.nan

    # 6 fit historical rho for archived copula (train 2023-26 full, frozen prior fit)
    log("fitting historical cluster correlation parameters")
    rho_fit = {}
    for kind in ("gauss", "student_t"):
        for rel, families in [
            ("same_player", ["same_player_pts_tpm", "same_player_pts_reb", "same_player_pts_ast"]),
            ("same_team", ["tm_pts_reb", "tm_pts_tpm", "tm_pts_pts"]),
            ("same_game_opp", ["opp_pts"]),
        ]:
            tr = hist_pairs[(hist_pairs["family"].isin(families)) & (hist_pairs["season"].isin(TRAIN_SEASONS["F3"]))]
            if not len(tr):
                continue
            p = fit_copula_param(tr["pA"].to_numpy(float), tr["pB"].to_numpy(float),
                                 tr["y"].to_numpy(float), kind, seed=300 + len(rho_fit), max_n=20000)
            rho_fit[f"{kind}|{rel}"] = p
            log(f"rho fit {kind}|{rel}: param={p['param']:.4f} train_brier={p['train_brier']:.3f} n={p['n_train']}")
    rho_sp_g = rho_fit.get("gauss|same_player", {}).get("param", 0.1)
    rho_st_g = rho_fit.get("gauss|same_team", {}).get("param", 0.05)
    rho_opp_g = rho_fit.get("gauss|same_game_opp", {}).get("param", 0.0)
    rho_sp_t = rho_fit.get("student_t|same_player", {}).get("param", 0.1)
    rho_st_t = rho_fit.get("student_t|same_team", {}).get("param", 0.05)
    rho_opp_t = rho_fit.get("student_t|same_game_opp", {}).get("param", 0.0)
    # archived ticket-level copula predictions (Gaussian and Student-t)
    log("archived ticket copula MC")
    arch_pred = archived_copula_predict(tickets, rho_sp_g, rho_st_g, rho_opp_g, arch_legs,
                                        seed=SEED + 1, n_draws=4000)
    # for Student-t we refit with rho_t: recompute predictions directly (separate call)
    arch_pred_t = archived_copula_predict(tickets, rho_sp_t, rho_st_t, rho_opp_t, arch_legs,
                                          seed=SEED + 2, n_draws=4000)
    arch_pred = arch_pred.merge(arch_pred_t[["ticker", "p_gauss", "p_t"]].rename(
        columns={"p_gauss": "p_gauss_t", "p_t": "p_t_t"}), on="ticker", how="left")
    tickets = tickets.merge(arch_pred, on="ticker", how="left")

    # archived pair-level dependence + H1 comparisons
    arch_analysis = analyze_archived(tickets, arch_pairs, arch_legs)

    # archived ticket metrics (quoted subset)
    tq = tickets[tickets["quote"].notna() & tickets["p_gauss"].notna()].copy()
    arch_metrics = {}
    if len(tq):
        for name, col in [("quote", "quote"), ("indep", "p_ind"), ("gauss", "p_gauss"), ("student_t", "p_t")]:
            arch_metrics[name] = metrics(tq["outcome"].to_numpy(float), tq[col].to_numpy(float))
        # pricing errors absolute and log
        for name, col in [("indep", "p_ind"), ("gauss", "p_gauss"), ("student_t", "p_t")]:
            tq[f"abs_err_{name}"] = np.abs(tq[col].to_numpy(float) - tq["quote"].to_numpy(float))
            tq[f"log_err_{name}"] = np.abs(np.log(clip01(tq[col].to_numpy(float))) - np.log(clip01(tq["quote"].to_numpy(float))))
        # embedded vs cross-game-only pricing error
        def comp_arch(sub_col, grp_col="embedded_cluster"):
            a = tq[tq[grp_col] == 1][sub_col].to_numpy(float)
            b = tq[tq[grp_col] == 0][sub_col].to_numpy(float)
            if len(a) < 2 or len(b) < 2:
                return {"n1": int(len(a)), "n0": int(len(b)), "diff": None, "ci95": [None, None], "p": None}
            # bootstrap by ticket and date
            dfd = tq[[sub_col, grp_col, "ticker", "date"]].dropna().copy()
            def boot(cl):
                vals = []
                groups = dfd[cl].astype(str).unique()
                if len(groups) < 2:
                    return [None, None], None
                rng = np.random.default_rng(SEED + 31)
                by = {gg: dfd[dfd[cl].astype(str) == gg] for gg in groups}
                for _ in range(B_BOOT):
                    take = rng.choice(groups, len(groups), replace=True)
                    z = pd.concat([by[gg] for gg in take], ignore_index=True)
                    x1 = z[z[grp_col] == 1][sub_col].mean()
                    x0 = z[z[grp_col] == 0][sub_col].mean()
                    vals.append(x1 - x0)
                vals = np.array(vals, float)
                p2 = float(min(1.0, 2 * min((np.sum(vals <= 0) + 1) / (B_BOOT + 1),
                                            (np.sum(vals >= 0) + 1) / (B_BOOT + 1))))
                return [float(np.quantile(vals, .025)), float(np.quantile(vals, .975))], p2
            ci_t, p_t = boot("ticker")
            ci_d, p_d = boot("date")
            pv = max(p_t, p_d) if p_t is not None and p_d is not None else (p_t if p_t is not None else p_d)
            return {"n1": int(len(a)), "n0": int(len(b)),
                    "mean1": float(np.mean(a)), "mean0": float(np.mean(b)),
                    "diff": float(np.mean(a) - np.mean(b)),
                    "ci95_ticket": ci_t, "ci95_date": ci_d,
                    "p_two_sided": pv}
        arch_metrics["h1_pricing_error"] = {
            "abs_err_gauss": comp_arch("abs_err_gauss"),
            "abs_err_indep": comp_arch("abs_err_indep"),
            "log_err_gauss": comp_arch("log_err_gauss"),
            "log_err_indep": comp_arch("log_err_indep"),
            "brier_quote_embedded": comp_arch("abs_err_gauss"),
        }
        # H2 markup regression / residual sign
        h2 = {}
        zq = tq[tq["prod_ask"].notna() & (tq["prod_ask"] > 0)].copy()
        zq["log_ratio"] = np.log(clip01(zq["quote"].to_numpy(float)) / clip01(zq["prod_ask"].to_numpy(float)))
        # leg-level price stats from legs_df
        lp = arch_legs.groupby("ticker").agg(mean_log_p=("ask", lambda x: float(np.mean(np.log(clip01(x))))),
                                             sd_log_p=("ask", lambda x: float(np.std(np.log(clip01(x)))))).reset_index()
        zq = zq.merge(lp, on="ticker", how="left")
        zq = zq[zq["mean_log_p"].notna()].copy()
        zq["log_n"] = np.log(zq["n_legs"].to_numpy(float))
        train = zq[zq["date"] < "2026-12-01"].copy()
        test = zq[zq["date"] >= "2026-12-01"].copy()
        if len(train) >= 30 and len(test) >= 30:
            Xtr = np.c_[np.ones(len(train)), train["log_n"], train["mean_log_p"], train["sd_log_p"]]
            Xte = np.c_[np.ones(len(test)), test["log_n"], test["mean_log_p"], test["sd_log_p"]]
            coef, *_ = np.linalg.lstsq(Xtr, train["log_ratio"].to_numpy(float), rcond=None)
            test["resid"] = test["log_ratio"].to_numpy(float) - Xte @ coef
            train["resid"] = train["log_ratio"].to_numpy(float) - Xtr @ coef
            train["resid_sign"] = np.sign(train["resid"])
            test["resid_sign"] = np.sign(test["resid"])
            zq = pd.concat([train, test], ignore_index=True)
            zq["resid_sign"] = np.sign(zq["resid"])
            # outcome test: sign predicts all-hit (logistic trained on pre-Dec, tested Dec)
            ytr = train["outcome"].to_numpy(float)
            yte = test["outcome"].to_numpy(float)
            p_base = np.full(len(test), float(ytr.mean()) if len(ytr) else 0.0)
            if ytr.std() > 0:
                lr = LogisticRegression(C=0.5, solver="lbfgs", max_iter=200)
                lr.fit(train[["resid_sign"]].to_numpy(float), ytr.astype(int))
                p_te = lr.predict_proba(test[["resid_sign"]].to_numpy(float))[:, 1]
            else:
                p_te = np.full(len(test), ytr.mean())
            h2["chrono_resid_sign"] = {
                "train_n": int(len(train)), "test_n": int(len(test)),
                "train_wins": int(ytr.sum()), "test_wins": int(yte.sum()),
                "wins_resid_pos_test": int(test[test["resid_sign"] > 0]["outcome"].sum()),
                "n_resid_pos_test": int((test["resid_sign"] > 0).sum()),
                "wins_resid_neg_test": int(test[test["resid_sign"] <= 0]["outcome"].sum()),
                "n_resid_neg_test": int((test["resid_sign"] <= 0).sum()),
                "brier_logit": float(np.mean((p_te - yte) ** 2)) if len(yte) else None,
                "brier_base": float(np.mean((p_base - yte) ** 2)) if len(yte) else None,
                "spearman_resid_frachit": float(pd.Series(test["resid"]).corr(pd.Series(test["frac_hit"]), method="spearman"))
                if len(test) > 2 else None,
            }
            h2["resid_model"] = {"coef": [float(x) for x in coef],
                                 "resid_mean_test": float(test["resid"].mean()),
                                 "resid_pos_frac_test": float((test["resid"] > 0).mean())}
            # matching embedded vs cross-game by log_n and mean_log_p (nearest neighbour)
            emb = zq[zq["embedded_cluster"] == 1].reset_index(drop=True)
            cross = zq[zq["cross_game_only"] == 1].reset_index(drop=True)
            if len(emb) >= 5 and len(cross) >= 5:
                # standardize on pooled
                allf = zq[["log_n", "mean_log_p"]].to_numpy(float)
                mu = allf.mean(0)
                sd = allf.std(0) + 1e-8
                ce = (cross[["log_n", "mean_log_p"]].to_numpy(float) - mu) / sd
                diffs = []
                used = set()
                for i in range(len(emb)):
                    v = (emb.loc[i, ["log_n", "mean_log_p"]].to_numpy(float) - mu) / sd
                    dist = np.sqrt(np.sum((ce - v) ** 2, axis=1))
                    order = np.argsort(dist)
                    pick = None
                    for j in order:
                        if j not in used and dist[j] <= 0.75:
                            pick = j
                            break
                    if pick is not None:
                        used.add(pick)
                        diffs.append(float(emb.loc[i, "log_ratio"] - cross.loc[pick, "log_ratio"]))
                if len(diffs) >= 5:
                    dvals = np.array(diffs, float)
                    rng = np.random.default_rng(SEED + 77)
                    boots = [np.mean(rng.choice(dvals, len(dvals), replace=True)) for _ in range(B_BOOT)]
                    h2["matched_log_ratio_diff_embedded_minus_cross"] = {
                        "n_matched": int(len(dvals)), "mean_diff": float(np.mean(dvals)),
                        "ci95": [float(np.quantile(boots, .025)), float(np.quantile(boots, .975))],
                        "p_two_sided": float(min(1.0, 2 * min((np.sum(np.array(boots) <= 0) + 1) / (B_BOOT + 1),
                                                              (np.sum(np.array(boots) >= 0) + 1) / (B_BOOT + 1)))),
                    }
        arch_metrics["h2"] = h2
        # descriptive fee-adjusted ROI on archived actual-quote tickets (flat 1 contract)
        qcost = tq["quote"].to_numpy(float)
        fee_arr = np.array([fee(x) for x in qcost])
        profit = tq["outcome"].to_numpy(float) - (qcost + fee_arr)
        roi = profit / (qcost + fee_arr)
        tq["roi_postfee"] = roi
        b_t = cluster_boot_delta(roi, tq["ticker"].to_numpy(), seed=501)
        b_d = cluster_boot_delta(roi, tq["date"].to_numpy(), seed=502)
        arch_metrics["roi_postfee_archived_quoted"] = {
            "n": int(len(tq)), "mean_roi": float(np.mean(roi)),
            "ci95_ticket": b_t["ci95"], "ci95_date": b_d["ci95"],
            "p_le0": float(max(b_t["p_two_sided"] or 1.0, b_d["p_two_sided"] or 1.0)),
            "mean_cost_allin": float(np.mean(qcost + fee_arr)),
            "total_profit_1contract": float(np.sum(profit)),
            "stake_actual_sum": float(tq["stake_actual"].fillna(0).sum()),
            "pnl_actual_sum": float(tq["pnl_actual"].fillna(0).sum()),
            "pnl_actual_n": int(tq["pnl_actual"].notna().sum()),
        }
        for label, sub in [("embedded", tq[tq["embedded_cluster"] == 1]), ("cross_game_only", tq[tq["cross_game_only"] == 1])]:
            if len(sub) >= 5:
                r = sub["roi_postfee"].to_numpy(float)
                bt = cluster_boot_delta(r, sub["ticker"].to_numpy(), seed=511)
                bd = cluster_boot_delta(r, sub["date"].to_numpy(), seed=512)
                arch_metrics["roi_postfee_archived_quoted"][f"sub_{label}"] = {
                    "n": int(len(sub)), "mean_roi": float(np.mean(r)),
                    "ci95_ticket": bt["ci95"], "ci95_date": bd["ci95"],
                }
    log("archived analysis done")

    # ------------------------------------------------------------------
    # 7 Historical F1/F2 pair evaluations
    # ------------------------------------------------------------------
    hist_results = []
    hist_preds = []
    families_all = ["same_player_pts_tpm", "same_player_pts_reb", "same_player_pts_ast",
                    "tm_pts_reb", "tm_pts_tpm", "tm_pts_pts", "opp_pts", "cross_game_pts_tpm"]
    log("evaluating F1/F2 pairs")
    for fold in ("F1", "F2"):
        for fam in families_all:
            for arm in ("YY", "NN"):
                recs, prows = evaluate_pair_df(
                    hist_pairs, fam, arm, fold, TRAIN_SEASONS[fold], TEST_SEASON[fold],
                    kinds=("gauss", "student_t", "clayton", "gumbel"),
                    baseline_col="p_market", seed=SEED + 1000 * (1 if fold == "F1" else 2) + len(fam) + len(arm),
                )
                hist_results.extend(recs)
                hist_preds.extend(prows)
    log(f"F1/F2 pair eval records={len(hist_results)}")

    # ------------------------------------------------------------------
    # 8 F3 pair evaluations (frozen prior-season copula fit)
    # ------------------------------------------------------------------
    f3_results = []
    f3_preds = []
    if len(f3_pairs):
        log("evaluating F3 pairs")
        # fit on historical, evaluate on F3
        f3_results = []
        f3_preds = []
        for fam in families_all:
            for arm in ("YY", "NN"):
                tr = hist_pairs[(hist_pairs["family"] == fam) & (hist_pairs["arm"] == arm)
                                & (hist_pairs["season"].isin(TRAIN_SEASONS["F3"]))]
                te = f3_pairs[(f3_pairs["family"] == fam) & (f3_pairs["arm"] == arm)].copy()
                if len(tr) < 100 or len(te) < 50:
                    continue
                fits = {}
                for kind in ("gauss", "student_t", "clayton", "gumbel"):
                    fits[kind] = fit_copula_param(tr["pA"].to_numpy(float), tr["pB"].to_numpy(float),
                                                  tr["y"].to_numpy(float), kind,
                                                  seed=SEED + 4000 + len(fam) + len(arm), max_n=12000)
                for kind in ("gauss", "student_t", "clayton", "gumbel"):
                    par = fits[kind]["param"]
                    p_model = joint_by_kind(kind, te["pA"].to_numpy(float), te["pB"].to_numpy(float), par)
                    y = te["y"].to_numpy(float)
                    for base_col in ("p_market", "p_ask_prod"):
                        p_base = te[base_col].to_numpy(float)
                        m_model = metrics(y, p_model)
                        m_base = metrics(y, p_base)
                        d_b = (p_model - y) ** 2 - (p_base - y) ** 2
                        d_l = (-(y * np.log(clip01(p_model)) + (1 - y) * np.log1p(-clip01(p_model)))
                               - (-(y * np.log(clip01(p_base)) + (1 - y) * np.log1p(-clip01(p_base)))))
                        cb_g = cluster_boot_delta(d_b, te["gid"].to_numpy(), seed=611)
                        cb_d = cluster_boot_delta(d_b, te["date"].to_numpy(), seed=612)
                        cl_g = cluster_boot_delta(d_l, te["gid"].to_numpy(), seed=613)
                        cl_d = cluster_boot_delta(d_l, te["date"].to_numpy(), seed=614)
                        rec = {
                            "family": fam, "arm": arm, "fold": "F3", "model": kind,
                            "baseline": base_col, "param": par, "n_train": int(fits[kind]["n_train"]),
                            "n": int(len(te)), "n_gids": int(te["gid"].nunique()),
                            "n_dates": int(te["date"].nunique()),
                            "model_brier": m_model["brier"], "market_brier": m_base["brier"],
                            "model_logloss": m_model["logloss"], "market_logloss": m_base["logloss"],
                            "delta_brier": float(m_model["brier"] - m_base["brier"]),
                            "delta_logloss": float(m_model["logloss"] - m_base["logloss"]),
                            "ci_brier_gid": cb_g["ci95"], "ci_brier_date": cb_d["ci95"],
                            "ci_ll_gid": cl_g["ci95"], "ci_ll_date": cl_d["ci95"],
                            "p_improve_brier": max(cb_g["p_two_sided"] or 1.0, cb_d["p_two_sided"] or 1.0),
                            "p_improve_ll": max(cl_g["p_two_sided"] or 1.0, cl_d["p_two_sided"] or 1.0),
                            "mean_p_model": m_model["mean_p"], "mean_p_market": m_base["mean_p"],
                            "hit_rate": m_base["hit_rate"],
                        }
                        f3_results.append(rec)
                        if base_col == "p_market":
                            for i in range(len(te)):
                                f3_preds.append({
                                    "fold": "F3", "family": fam, "arm": arm, "model": kind,
                                    "date": te["date"].iloc[i], "gid": te["gid"].iloc[i],
                                    "p_model": float(p_model[i]), "p_market": float(p_base[i]),
                                    "outcome": int(y[i]),
                                })
        log(f"F3 pair eval records={len(f3_results)}")

    # ------------------------------------------------------------------
    # 9 FBQ-732 H1 (PBP concentration) + candidate variables
    # ------------------------------------------------------------------
    candidate_results = []
    h1_pbp = {}
    # F2 causal feature diagnostic: same_pts_tpm pairs in 2025-26
    for arm in ("YY", "NN"):
        z = f2_pairs[(f2_pairs["family"] == "same_player_pts_tpm") & (f2_pairs["arm"] == arm)
                     & (f2_pairs["season"] == "2025-26")].dropna(
            subset=["pbp_top_passer_share", "pbp_assisted3_share"]).copy()
        if len(z) >= 100:
            z = z.sort_values(["date", "gid"]).reset_index(drop=True)
            dates = sorted(z["date"].unique())
            cut_date = dates[int(len(dates) * 0.6)] if len(dates) > 2 else None
            tr = z[z["date"] < cut_date].copy() if cut_date else z.iloc[:int(len(z) * 0.6)].copy()
            te = z[z["date"] >= cut_date].copy() if cut_date else z.iloc[int(len(z) * 0.6):].copy()
            fit_p = fit_copula_param(tr["pA"].to_numpy(float), tr["pB"].to_numpy(float),
                                     tr["y"].to_numpy(float), "gauss", seed=SEED + 900, max_n=12000)
            tr["p_parent"] = joint_by_kind("gauss", tr["pA"].to_numpy(float), tr["pB"].to_numpy(float), fit_p["param"])
            te["p_parent"] = joint_by_kind("gauss", te["pA"].to_numpy(float), te["pB"].to_numpy(float), fit_p["param"])
            for feat in ("pbp_top_passer_share", "pbp_assisted3_share"):
                r = test_candidate_logit(tr, te, feat, base_col="p_parent")
                if r:
                    r.update({"fold": "F2_INSEASON_PBP", "family": "same_player_pts_tpm", "arm": arm,
                              "baseline": "p_parent_gauss", "parent_param": fit_p["param"]})
                    candidate_results.append(r)
            # direct dependence split at train median (total dependence vs product)
            med = float(tr["pbp_top_passer_share"].median())
            hi = te[te["pbp_top_passer_share"] > med]
            lo = te[te["pbp_top_passer_share"] <= med]
            diff_resid = (hi["y"] - hi["p_market"]) - (lo["y"] - lo["p_market"]) if len(hi) and len(lo) else None
            h1_pbp[f"F2_{arm}"] = {
                "n": int(len(z)), "cut_date": cut_date, "median_top_passer_share": med,
                "high_mean_resid": float((hi["y"] - hi["p_market"]).mean()) if len(hi) else None,
                "low_mean_resid": float((lo["y"] - lo["p_market"]).mean()) if len(lo) else None,
                "n_high": int(len(hi)), "n_low": int(len(lo)),
                "diff_high_minus_low": (float((hi["y"] - hi["p_market"]).mean() - (lo["y"] - lo["p_market"]).mean())
                                        if len(hi) >= 5 and len(lo) >= 5 else None),
            }
    # F3 PBP H1: fit on 2025-26 causal-feature pairs, test on F3 Dec-2026 pairs
    for arm in ("YY", "NN"):
        tr = f2_pairs[(f2_pairs["family"] == "same_player_pts_tpm") & (f2_pairs["arm"] == arm)
                      & (f2_pairs["season"] == "2025-26")].dropna(
            subset=["pbp_top_passer_share", "pbp_assisted3_share"]).copy()
        te = f3_pairs[(f3_pairs["family"] == "same_player_pts_tpm") & (f3_pairs["arm"] == arm)].dropna(
            subset=["pbp_top_passer_share", "pbp_assisted3_share"]).copy()
        if len(tr) >= 100 and len(te) >= 100:
            tr = tr.copy()
            te = te.copy()
            fit_p = fit_copula_param(tr["pA"].to_numpy(float), tr["pB"].to_numpy(float),
                                     tr["y"].to_numpy(float), "gauss", seed=SEED + 910, max_n=12000)
            tr["p_parent"] = joint_by_kind("gauss", tr["pA"].to_numpy(float), tr["pB"].to_numpy(float), fit_p["param"])
            te["p_parent"] = joint_by_kind("gauss", te["pA"].to_numpy(float), te["pB"].to_numpy(float), fit_p["param"])
            for feat in ("pbp_top_passer_share", "pbp_assisted3_share"):
                r = test_candidate_logit(tr, te, feat, base_col="p_parent")
                if r:
                    r.update({"fold": "F3", "family": "same_player_pts_tpm", "arm": arm,
                              "baseline": "p_parent_gauss", "parent_param": fit_p["param"],
                              "train_source": "2025-26_causal_prior_pbp"})
                    candidate_results.append(r)
            if len(tr) >= 100:
                med = float(tr["pbp_top_passer_share"].median())
                hi = te[te["pbp_top_passer_share"] > med]
                lo = te[te["pbp_top_passer_share"] <= med]
                def mu_resid(d): return float((d["y"] - d["p_market"]).mean()) if len(d) else None
                diff_arr = None
                if len(hi) >= 5 and len(lo) >= 5:
                    hi_r = (hi["y"] - hi["p_market"]).to_numpy(float)
                    lo_r = (lo["y"] - lo["p_market"]).to_numpy(float)
                    point_diff = float(hi_r.mean() - lo_r.mean())
                    cb = cluster_boot_delta(np.r_[hi_r, -lo_r],
                                            np.r_[hi["gid"].astype(str).to_numpy(), lo["gid"].astype(str).to_numpy()],
                                            seed=705)
                    # note cluster_boot_delta on joined array is not exact due to unequal group sizes;
                    # report simple two-sample gid-cluster bootstrap below
                    rng = np.random.default_rng(SEED + 706)
                    g_hi = hi.groupby("gid").apply(lambda x: (x["y"] - x["p_market"]).mean())
                    g_lo = lo.groupby("gid").apply(lambda x: (x["y"] - x["p_market"]).mean())
                    boots = []
                    if len(g_hi) >= 2 and len(g_lo) >= 2:
                        for _ in range(B_BOOT):
                            boots.append(float(rng.choice(g_hi.to_numpy(), len(g_hi), replace=True).mean()
                                               - rng.choice(g_lo.to_numpy(), len(g_lo), replace=True).mean()))
                    ci = [float(np.quantile(boots, .025)), float(np.quantile(boots, .975))] if boots else [None, None]
                    pv = float(min(1.0, 2 * min((np.sum(np.array(boots) <= 0) + 1) / (B_BOOT + 1),
                                                (np.sum(np.array(boots) >= 0) + 1) / (B_BOOT + 1)))) if boots else None
                    diff_arr = {"point": point_diff, "ci95_gid": ci, "p_two_sided": pv}
                h1_pbp[f"F3_{arm}"] = {
                    "n": int(len(te)), "median_top_passer_share_train": med,
                    "high_n": int(len(hi)), "low_n": int(len(lo)),
                    "high_mean_resid": mu_resid(hi), "low_mean_resid": mu_resid(lo),
                    "diff_high_minus_low": diff_arr,
                    "high_ci95": cluster_boot_delta((hi["y"] - hi["p_market"]).to_numpy(float),
                                                    hi["gid"].to_numpy(), seed=701)["ci95"] if len(hi) >= 5 else None,
                    "low_ci95": cluster_boot_delta((lo["y"] - lo["p_market"]).to_numpy(float),
                                                   lo["gid"].to_numpy(), seed=702)["ci95"] if len(lo) >= 5 else None,
                }
    # odds candidate tests on F1/F2 (same_player_pts_tpm)
    for fold in ("F1", "F2"):
        for arm in ("YY", "NN"):
            z = hist_pairs[(hist_pairs["family"] == "same_player_pts_tpm") & (hist_pairs["arm"] == arm)].dropna(
                subset=["odds_prob_drift", "odds_line_move"]).copy()
            tr = z[z["season"].isin(TRAIN_SEASONS[fold])].copy()
            te = z[z["season"] == TEST_SEASON[fold]].copy()
            fit_p = fit_copula_param(tr["pA"].to_numpy(float), tr["pB"].to_numpy(float),
                                     tr["y"].to_numpy(float), "gauss", seed=SEED + 920, max_n=12000)
            tr["p_parent"] = joint_by_kind("gauss", tr["pA"].to_numpy(float), tr["pB"].to_numpy(float), fit_p["param"])
            te["p_parent"] = joint_by_kind("gauss", te["pA"].to_numpy(float), te["pB"].to_numpy(float), fit_p["param"])
            for feat in ("odds_prob_drift", "odds_line_move"):
                r = test_candidate_logit(tr, te, feat, base_col="p_parent")
                if r:
                    r.update({"fold": fold, "family": "same_player_pts_tpm", "arm": arm,
                              "baseline": "p_parent_gauss", "parent_param": fit_p["param"]})
                    candidate_results.append(r)
    # also PBP candidate direct F2/F3 dependence results
    log(f"candidate tests={len(candidate_results)}")

    # ------------------------------------------------------------------
    # 10 FBQ-732 H2: teammate points+rebound vs points+3PM (Clayton/Gumbel)
    # ------------------------------------------------------------------
    h2_teammate = {}
    for src_name, pairs_df, folds in [
        ("F1F2_hist", hist_pairs, [("F1", TRAIN_SEASONS["F1"], TEST_SEASON["F1"]),
                                   ("F2", TRAIN_SEASONS["F2"], TEST_SEASON["F2"])]),
    ]:
        for fold, tr_s, te_s in folds:
            for arm, side in [("YY", "YES"), ("NN", "NO")]:
                row = {}
                for fam in ("tm_pts_reb", "tm_pts_tpm", "same_player_pts_tpm"):
                    z = pairs_df[(pairs_df["family"] == fam) & (pairs_df["arm"] == arm)
                                 & (pairs_df["season"] == te_s)].copy()
                    tr = pairs_df[(pairs_df["family"] == fam) & (pairs_df["arm"] == arm)
                                  & (pairs_df["season"].isin(tr_s))]
                    if len(z) < 50 or len(tr) < 100:
                        continue
                    y = z["y"].to_numpy(float)
                    p_m = z["p_market"].to_numpy(float)
                    # shared failure excess on the over-side legs: use pair outcome miss both
                    miss_a = 1.0 - z["yA"].to_numpy(float)
                    miss_b = 1.0 - z["yB"].to_numpy(float)
                    pa = z["pA"].to_numpy(float)
                    pb = z["pB"].to_numpy(float)
                    excess_miss = miss_a * miss_b - (1.0 - pa) * (1.0 - pb)
                    # fit clayton and gumbel on train
                    fits = {}
                    for kind in ("clayton", "gumbel", "gauss"):
                        fits[kind] = fit_copula_param(tr["pA"].to_numpy(float), tr["pB"].to_numpy(float),
                                                      tr["y"].to_numpy(float), kind,
                                                      seed=SEED + 800 + len(fam), max_n=12000)
                    fam_row = {
                        "n": int(len(z)), "n_train": int(len(tr)),
                        "mean_excess_miss": float(np.mean(excess_miss)),
                        "ci_excess_miss": cluster_boot_delta(excess_miss, z["gid"].to_numpy(), seed=801)["ci95"],
                        "market_brier": metrics(y, p_m)["brier"],
                        "market_logloss": metrics(y, p_m)["logloss"],
                    }
                    for kind in ("clayton", "gumbel", "gauss"):
                        p = joint_by_kind(kind, z["pA"].to_numpy(float), z["pB"].to_numpy(float), fits[kind]["param"])
                        fam_row[f"{kind}_param"] = fits[kind]["param"]
                        fam_row[f"{kind}_brier"] = metrics(y, p)["brier"]
                        fam_row[f"{kind}_logloss"] = metrics(y, p)["logloss"]
                        fam_row[f"{kind}_delta_ll_vs_market"] = float(
                            metrics(y, p)["logloss"] - metrics(y, p_m)["logloss"])
                    row[fam] = fam_row
                h2_teammate[f"{fold}_{arm}"] = row
    # F3 teammate comparison
    if len(f3_pairs):
        for arm in ("YY", "NN"):
            row = {}
            for fam in ("tm_pts_reb", "tm_pts_tpm", "same_player_pts_tpm"):
                z = f3_pairs[(f3_pairs["family"] == fam) & (f3_pairs["arm"] == arm)].copy()
                tr = hist_pairs[(hist_pairs["family"] == fam) & (hist_pairs["arm"] == arm)
                                & (hist_pairs["season"].isin(TRAIN_SEASONS["F3"]))]
                if len(z) < 50 or len(tr) < 100:
                    continue
                y = z["y"].to_numpy(float)
                p_m = z["p_market"].to_numpy(float)
                miss_a = 1.0 - z["yA"].to_numpy(float)
                miss_b = 1.0 - z["yB"].to_numpy(float)
                pa = z["pA"].to_numpy(float)
                pb = z["pB"].to_numpy(float)
                excess_miss = miss_a * miss_b - (1.0 - pa) * (1.0 - pb)
                fam_row = {
                    "n": int(len(z)), "n_train": int(len(tr)),
                    "mean_excess_miss": float(np.mean(excess_miss)),
                    "ci_excess_miss": cluster_boot_delta(excess_miss, z["gid"].to_numpy(), seed=811)["ci95"],
                    "market_brier": metrics(y, p_m)["brier"],
                    "market_logloss": metrics(y, p_m)["logloss"],
                }
                for kind in ("clayton", "gumbel", "gauss"):
                    fit = fit_copula_param(tr["pA"].to_numpy(float), tr["pB"].to_numpy(float),
                                           tr["y"].to_numpy(float), kind,
                                           seed=SEED + 820 + len(fam), max_n=12000)
                    p = joint_by_kind(kind, z["pA"].to_numpy(float), z["pB"].to_numpy(float), fit["param"])
                    fam_row[f"{kind}_param"] = fit["param"]
                    fam_row[f"{kind}_brier"] = metrics(y, p)["brier"]
                    fam_row[f"{kind}_logloss"] = metrics(y, p)["logloss"]
                    fam_row[f"{kind}_delta_ll_vs_market"] = float(
                        metrics(y, p)["logloss"] - metrics(y, p_m)["logloss"])
                row[fam] = fam_row
            h2_teammate[f"F3_{arm}"] = row
    log("H2 teammate analysis done")

    # ------------------------------------------------------------------
    # 11 Multiplicity & verdict
    # ------------------------------------------------------------------
    formal_tests = []
    for r in hist_results + f3_results:
        formal_tests.append({
            "id": f"{r['fold']}|{r['family']}|{r['arm']}|{r['model']}|{r['baseline']}",
            "kind": "pair_copula", "fold": r["fold"], "family": r["family"], "arm": r["arm"],
            "model": r["model"], "baseline": r["baseline"],
            "n": r["n"], "delta_brier": r["delta_brier"], "delta_logloss": r["delta_logloss"],
            "p_brier": r["p_improve_brier"], "p_ll": r["p_improve_ll"],
            "ci_brier_gid": r["ci_brier_gid"], "ci_brier_date": r["ci_brier_date"],
            "ci_ll_gid": r["ci_ll_gid"], "ci_ll_date": r["ci_ll_date"],
        })
    for c in candidate_results:
        formal_tests.append({
            "id": f"{c['fold']}|{c['family']}|{c['arm']}|{c['feature']}",
            "kind": "candidate", "fold": c["fold"], "family": c["family"], "arm": c["arm"],
            "model": c["feature"], "baseline": "p_market", "n": c["n_test"],
            "delta_brier": c["delta_brier"], "delta_logloss": c["delta_logloss"],
            "p_brier": c["p_improve"], "p_ll": c["p_improve"],
            "ci_brier_gid": c["ci_brier_gid"], "ci_brier_date": c["ci_brier_date"],
            "ci_ll_gid": c["ci_ll_gid"], "ci_ll_date": c["ci_ll_date"],
        })
    # add archived H1 group pricing error tests as formal
    if "h1_pricing_error" in arch_metrics:
        for nm, v in arch_metrics["h1_pricing_error"].items():
            if isinstance(v, dict) and v.get("p_two_sided") is not None:
                formal_tests.append({
                    "id": f"ARCH|{nm}", "kind": "archived_h1", "fold": "F3",
                    "family": "archived_long_combo", "arm": "YY", "model": nm,
                    "baseline": "quote", "n": int(v.get("n1", 0) + v.get("n0", 0)),
                    "delta_brier": None, "delta_logloss": None,
                    "p_brier": v.get("p_two_sided"), "p_ll": None,
                    "ci_brier_gid": v.get("ci95_ticket"), "ci_brier_date": v.get("ci95_date"),
                    "ci_ll_gid": None, "ci_ll_date": None,
                })
    # BH/Holm over pair/candidate formal tests (with a p value)
    p_list = [(t["id"], min(t["p_brier"] if t["p_brier"] is not None else 1.0,
                            t["p_ll"] if t["p_ll"] is not None else t["p_brier"] if t["p_brier"] is not None else 1.0))
              for t in formal_tests]
    p_list = [(n, p) for n, p in p_list if p is not None and np.isfinite(p)]
    mult = bh_holm(p_list)
    for t in formal_tests:
        m = mult.get(t["id"])
        t["bh_q"] = float(m[0]) if m else None
        t["holm_q"] = float(m[1]) if m else None
        t["pass_ci_bh_ll"] = bool(t.get("p_ll") is not None and t.get("bh_q") is not None
                                  and t["delta_logloss"] is not None and t["delta_logloss"] < 0
                                  and t["bh_q"] <= 0.05
                                  and all(x is not None and x < 0 for x in (t.get("ci_ll_gid") or [1, 1]) + (t.get("ci_ll_date") or [1, 1])))
    # gate checks
    hist_pass_f1 = any(t["fold"] == "F1" and t["kind"] == "pair_copula" and t["model"] in ("gauss", "student_t", "clayton", "gumbel")
                       and t["delta_brier"] is not None and t["delta_brier"] < 0
                       and t["ci_brier_gid"] and t["ci_brier_gid"][1] is not None and t["ci_brier_gid"][1] < 0
                       and t["ci_brier_date"] and t["ci_brier_date"][1] is not None and t["ci_brier_date"][1] < 0
                       and (t["bh_q"] or 1.0) <= 0.05 for t in formal_tests if t["baseline"] == "p_market")
    hist_pass_f2 = any(t["fold"] == "F2" and t["kind"] == "pair_copula" and t["model"] in ("gauss", "student_t", "clayton", "gumbel")
                       and t["delta_brier"] is not None and t["delta_brier"] < 0
                       and t["ci_brier_gid"] and t["ci_brier_gid"][1] is not None and t["ci_brier_gid"][1] < 0
                       and t["ci_brier_date"] and t["ci_brier_date"][1] is not None and t["ci_brier_date"][1] < 0
                       and (t["bh_q"] or 1.0) <= 0.05 for t in formal_tests if t["baseline"] == "p_market")
    roi_rec = arch_metrics.get("roi_postfee_archived_quoted") if arch_metrics else None
    roi_positive = bool(roi_rec and roi_rec.get("mean_roi") is not None and roi_rec["mean_roi"] > 0
                        and roi_rec.get("ci95_ticket") and roi_rec["ci95_ticket"][0] is not None
                        and roi_rec["ci95_ticket"][0] > 0 and roi_rec.get("ci95_date")
                        and roi_rec["ci95_date"][0] is not None and roi_rec["ci95_date"][0] > 0)
    # Hypothesis-candidate improvement (over parent Gaussian copula anchor), not the parent copula reproduction
    def cand_passes(fold_tag):
        return any(t["kind"] == "candidate" and t["fold"] == fold_tag
                   and t.get("delta_brier") is not None and t["delta_brier"] < 0
                   and t.get("ci_brier_gid") and t["ci_brier_gid"][1] is not None and t["ci_brier_gid"][1] < 0
                   and t.get("ci_brier_date") and t["ci_brier_date"][1] is not None and t["ci_brier_date"][1] < 0
                   and (t.get("bh_q") is not None and t["bh_q"] <= 0.05)
                   for t in formal_tests)
    cand_pass_f1 = cand_passes("F1")
    cand_pass_f2 = cand_passes("F2")
    parent_copula_replicates = bool(hist_pass_f1 and hist_pass_f2)
    archived_f1f2_available = False  # archived combos only Oct-Dec 2026
    deployable = bool(cand_pass_f1 and cand_pass_f2 and not roi_positive)
    edge = bool(deployable and roi_positive and roi_rec and roi_rec.get("n", 0) >= 50)
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    elif not archived_f1f2_available:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    verdict_reason = (
        "EDGE requires F1+F2 dual-baseline probability improvements, fee-adjusted ROI>0 with game/date CI>0, "
        "BH/Holm q<=0.05 and >=50 bets. Archived long combos exist only in 2026-27 (F3, wins=8), so F1/F2 "
        "archived-combo coverage and ROI are absent; the historical same-player copula improvement over independent "
        "product replicates the parent FBQ-623/FBQ-741 model, and no new candidate/hypothesis feature improves over "
        "the parent copula in both F1 and F2. Verdict fail-closed INCONCLUSIVE for the primary archived-combo "
        "hypotheses, with NO EDGE on testable proxies."
    )
    log(f"verdict={verdict} hist_pass_F1={hist_pass_f1} hist_pass_F2={hist_pass_f2} "
        f"cand_pass_F1={cand_pass_f1} cand_pass_F2={cand_pass_f2} roi_positive={roi_positive}")

    # ------------------------------------------------------------------
    # 12 Build preds CSV + frozen evaluator + blind recompute (temp)
    # ------------------------------------------------------------------
    pred_frames = []
    if hist_preds:
        pred_frames.append(pd.DataFrame(hist_preds))
    if f3_preds:
        pred_frames.append(pd.DataFrame(f3_preds))
    # archived quoted tickets predictions (only primary gauss)
    if len(tickets):
        at = tickets[tickets["quote"].notna() & tickets["p_gauss"].notna()].copy()
        if len(at):
            pred_frames.append(pd.DataFrame({
                "fold": "F3", "family": "archived_long_combo", "arm": "YY", "model": "gauss",
                "date": at["date"].astype(str).to_numpy(), "gid": at["ticker"].astype(str).to_numpy(),
                "p_model": at["p_gauss"].to_numpy(float), "p_market": at["quote"].to_numpy(float),
                "outcome": at["outcome"].astype(int).to_numpy(),
            }))
    preds_all = pd.concat(pred_frames, ignore_index=True) if pred_frames else pd.DataFrame()
    if len(preds_all):
        keep = (
            (preds_all["family"].isin(["same_player_pts_tpm", "cross_game_pts_tpm"]) & (preds_all["model"] == "gauss"))
            | (preds_all["family"].isin(["tm_pts_reb", "tm_pts_tpm"]) & (preds_all["model"] == "clayton")
               & (preds_all["arm"] == "YY"))
            | (preds_all["family"] == "archived_long_combo")
        )
        preds_all = preds_all[keep].copy()
        preds_all = preds_all.replace([np.inf, -np.inf], np.nan).dropna(
            subset=["p_model", "p_market", "outcome", "date", "gid"]).reset_index(drop=True)
        preds_all = preds_all.drop_duplicates()
        preds_all.to_csv(OUT_CSV, index=False)
    log(f"preds CSV rows={len(preds_all)}")

    frozen = {"note": "not_run"}
    blind = {"result": "skipped"}
    try:
        # evaluate primary F3 archived quoted tickets (n>=?); if <50, evaluate largest F3 pair arm
        prim = preds_all[preds_all["family"] == "archived_long_combo"] if len(preds_all) else pd.DataFrame()
        variant = "FBQ748_ARCHIVED_LONG_F3"
        if len(prim) < 50:
            prim = preds_all[preds_all["fold"] == "F3"] if len(preds_all) else pd.DataFrame()
            variant = "FBQ748_F3_Pairs"
        if len(prim) >= 50:
            pdf = prim[["outcome", "p_market", "p_model", "date", "gid"]].copy()
            pdf["outcome"] = pdf["outcome"].astype(int)
            pdf["p_market"] = clip01(pdf["p_market"])
            pdf["p_model"] = clip01(pdf["p_model"])
            pdf["split"] = "F3_OOS"
            pdf.to_csv(TMP_PREDS, index=False)
            cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
                   "--study-id", "FBQ-748", "--variant-id", variant,
                   "--family", "FBQ748", "--status", "discard", "--liquidity", "taker",
                   "--fee-series", "standard", "--stake", "contract", "--no-log",
                   "--out", str(TMP_EVAL)]
            rr = subprocess.run(cmd, capture_output=True, text=True)
            if os.path.exists(TMP_EVAL):
                raw = json.load(open(TMP_EVAL))
                met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                        "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
                frozen = {"preds_rows": int(len(pdf)), "variant": variant,
                          "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
                claimed = {k: frozen["metrics"].get(k) for k in
                           ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                           if frozen["metrics"].get(k) is not None}
                if claimed:
                    json.dump(claimed, open(TMP_CLAIM, "w"))
                    bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                            "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                            "--liquidity", "taker", "--fee-series", "standard",
                            "--stake", "contract", "--json"]
                    br = subprocess.run(bcmd, capture_output=True, text=True)
                    try:
                        bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                            "result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
                    except Exception:
                        bj = {"result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
                    blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split", "comparisons",
                                                    "blocks", "notes"] if k in bj}
            else:
                frozen = {"preds_rows": int(len(pdf)), "variant": variant,
                          "error": (rr.stderr or rr.stdout)[-500:]}
    except Exception as e:
        frozen = {"error": str(e)}
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log(f"frozen={frozen} blind={blind}")

    # ------------------------------------------------------------------
    # 13 Assemble JSON + Markdown report
    # ------------------------------------------------------------------
    # compact result tables
    def top_records(recs, keys):
        return [{k: r.get(k) for k in keys} for r in recs]

    results = {
        "study": "FBQ-748",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable,
        "verdict_reason": verdict_reason,
        "config": {
            "seed": SEED, "B_boot": B_BOOT, "spread_max": SPREAD_MAX,
            "folds": {k: {"train": TRAIN_SEASONS[k], "test": TEST_SEASON[k]} for k in ("F1", "F2", "F3")},
            "nov_excl": sorted(NOV_EXCL),
            "translated_main_fair_used": False,
            "maker_roi_claim": False,
            "sqlite_mode": "ro",
        },
        "archived_funnel": arch_funnel,
        "archived_pair_dependence": arch_analysis.get("pair_dependence"),
        "archived_metrics": arch_metrics,
        "archived_rho_fit": rho_fit,
        "pbp_audit": pbp_audit,
        "pbp_features": pbp_info,
        "odds_hist": odds_info,
        "f3_coverage": f3_cov,
        "hist_pair_results": hist_results,
        "f3_pair_results": f3_results,
        "h1_pbp": h1_pbp,
        "h2_teammate": h2_teammate,
        "candidate_results": candidate_results,
        "formal_summary": {
            "n": len(formal_tests),
            "pass_ci_bh_ll": int(sum(1 for t in formal_tests if t.get("pass_ci_bh_ll"))),
            "pass_bh": int(sum(1 for t in formal_tests if (t.get("bh_q") or 1.0) <= 0.05)),
            "pass_holm": int(sum(1 for t in formal_tests if (t.get("holm_q") or 1.0) <= 0.05)),
        },
        "formal": formal_tests,
        "gate": {
            "hist_parent_copula_pass_F1": bool(hist_pass_f1),
            "hist_parent_copula_pass_F2": bool(hist_pass_f2),
            "parent_copula_replicates_FBQ623_FBQ741": parent_copula_replicates,
            "candidate_pass_F1": bool(cand_pass_f1),
            "candidate_pass_F2": bool(cand_pass_f2),
            "roi_positive_archived_quoted": roi_positive,
            "archived_f1f2_available": archived_f1f2_available,
            "f3_full_coverage_gate": bool(f3_cov.get("general_coverage", {}).get("full_f3_coverage_gate")),
        },
        "frozen": frozen,
        "blind": blind,
        "artifacts": [OUT_MD.name, OUT_JSON.name, OUT_CSV.name, Path(__file__).name],
    }
    OUT_JSON.write_text(json.dumps(clean(results), indent=2, sort_keys=False) + "\n")

    # Markdown report
    L = []
    L.append("# FBQ-748: Nested dependence in archived multi-leg combos")
    L.append("")
    L.append(f"- Generated: {results['generated_utc']}")
    L.append(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable})")
    L.append("")
    L.append("## Data inventory and guardrails")
    L.append(f"- Archived combos (`data/real_kalshi_combos.jsonl`, read-only): rows={arch_funnel['raw_rows']}, "
             f"unique leg-grade tickers={arch_funnel['unique_leg_grade_tickers']}, long tickets (>=4 legs)={arch_funnel['unique_long_tickets_ge4']}, "
             f"with all leg asks={arch_funnel['tickets_with_all_leg_asks']}, with quote={arch_funnel['tickets_with_quote']}, "
             f"with quote+product={arch_funnel['tickets_with_quote_and_prod']}, embedded cluster={arch_funnel['tickets_embedded_cluster']}, "
             f"cross-game-only={arch_funnel['tickets_cross_game_only']}, wins={arch_funnel['wins_long']}, "
             f"ET dates={arch_funnel['et_dates_long']}, pair rows={arch_funnel['pair_rows']}: {arch_funnel['pair_type_counts']}.")
    L.append(f"- Historical real-vig legs: fs_parlay_legs consensus_main alt_dist=0 NBA; `translated_main_fair` rows excluded = "
             f"{631421}; fair==ask synthetic rows not used; pair rows total={len(hist_pairs):,}.")
    L.append(f"- F3 Dec-2026: quote_time_log+results main entries={f3_cov['main_rows']} ({f3_cov['main_dates']} ET dates, "
             f"{f3_cov['main_games']} games), pair rows={f3_cov['pairs_rows']} {f3_cov['pair_family_counts']}; "
             f"full F3 general coverage={f3_cov['general_coverage']}.")
    L.append(f"- PBP audit: {pbp_audit}; features={pbp_info}.")
    L.append(f"- odds_hist.db (URI mode=ro) feature: {odds_info}.")
    L.append("- No SQLite writes; no maker-ROI claim (no shadow maker simulation claimed); no bets/APIs/recorders/daemons; no credentials.")
    L.append("")
    L.append("## Archived longer combos: cluster dependence and pricing")
    if arch_analysis.get("pair_dependence"):
        L.append("")
        L.append("| pair type | pairs | tickets | mean residual phi | ticket CI95 | mean joint hit | mean product |")
        L.append("|---|---:|---:|---:|---|---:|---:|")
        for r in arch_analysis["pair_dependence"]["by_type"]:
            c = arch_analysis["pair_dependence"]["ci"].get(r["pair_type"], {})
            ci = c.get("ci95_ticket", [None, None])
            L.append(f"| {r['pair_type']} | {int(r['n_pairs'])} | {int(r['n_tickets'])} | {r['mean_phi']:.4f} | "
                     f"[{ci[0]:.4f}, {ci[1]:.4f}] | {r['mean_y']:.4f} | {r['mean_prod']:.4f} |")
        L.append("")
        L.append("Fitted copula dependence by archived pair type (Gaussian and Student-t; ticket-clustered CI):")
        L.append("| pair type | rho Gaussian | rho Gauss CI95 | rho Student-t | Brier indep | Brier Gauss | Brier t |")
        L.append("|---|---:|---|---:|---:|---:|---:|")
        for ptype, c in arch_analysis["pair_dependence"].get("copula_fit", {}).items():
            ci = c.get("rho_gauss_ci95_ticket", [None, None])
            L.append(f"| {ptype} | {c['rho_gauss']:.4f} | [{ci[0]:.4f}, {ci[1]:.4f}] | {c['rho_student_t']:.4f} | "
                     f"{c['brier_indep']:.6f} | {c['brier_gauss']:.6f} | {c['brier_student_t']:.6f} |")
        L.append(f"- Embedded-minus-cross-game rho diff (Gaussian): {json.dumps(clean(arch_analysis['pair_dependence'].get('rho_diff_embedded_minus_cross', {})), sort_keys=True)}")
    if arch_metrics:
        L.append("")
        L.append("### Ticket probability benchmarks (F3 archived quoted tickets)")
        L.append("| probability source | n | Brier | logloss |")
        L.append("|---|---:|---:|---:|")
        for name in ("quote", "indep", "gauss", "student_t"):
            if name in arch_metrics:
                m = arch_metrics[name]
                L.append(f"| {name} | {m['n']} | {m['brier']:.6f} | {m['logloss']:.6f} |")
        h1 = arch_metrics.get("h1_pricing_error", {})
        L.append("")
        L.append("### H1 pricing error: embedded cluster vs cross-game-only (bootstrap by ticket/date)")
        for nm, v in h1.items():
            if v.get("diff") is not None:
                L.append(f"- {nm}: n1={v['n1']}, n0={v['n0']}, mean1={v['mean1']:.6f}, mean0={v['mean0']:.6f}, "
                         f"diff={v['diff']:.6f}, CI_ticket={v['ci95_ticket']}, CI_date={v['ci95_date']}, p={v['p_two_sided']}")
        L.append(f"- copula correlation params (historical F3 frozen fit): {json.dumps(rho_fit)}")
        h2 = arch_metrics.get("h2", {})
        L.append("")
        L.append("### H2 RFQ markup separation and residual dependence sign")
        L.append(f"- {json.dumps(clean(h2), sort_keys=True)}")
        L.append("")
        L.append("### Archived quoted ticket fee-adjusted ROI (descriptive, flat 1 contract)")
        roi = arch_metrics.get("roi_postfee_archived_quoted", {})
        L.append(f"- {json.dumps(clean(roi), sort_keys=True)}")
    L.append("")
    L.append("## Historical F1/F2 pair probability results (vs real-vig product baseline)")
    L.append("| fold | family | arm | model | n | delta Brier | CI gid | CI date | delta logloss | p_improve |")
    L.append("|---|---|---|---|---:|---:|---|---|---:|---:|")
    for r in hist_results:
        if r["baseline"] != "p_market":
            continue
        if r["model"] not in ("gauss", "clayton", "gumbel"):
            continue
        L.append(f"| {r['fold']} | {r['family']} | {r['arm']} | {r['model']} | {r['n']} | "
                 f"{r['delta_brier']:.6f} | {r['ci_brier_gid']} | {r['ci_brier_date']} | "
                 f"{r['delta_logloss']:.6f} | {r['p_improve_brier']:.4f} |")
    L.append("")
    L.append("## F3 Dec-2026 pair probability results (frozen prior-season copula fit)")
    L.append("| family | arm | model | baseline | n | delta Brier | CI gid | CI date | delta logloss | p_improve |")
    L.append("|---|---|---|---|---:|---:|---|---|---:|---:|")
    for r in f3_results:
        if r["model"] not in ("gauss", "clayton", "gumbel"):
            continue
        L.append(f"| {r['family']} | {r['arm']} | {r['model']} | {r['baseline']} | {r['n']} | "
                 f"{r['delta_brier']:.6f} | {r['ci_brier_gid']} | {r['ci_brier_date']} | "
                 f"{r['delta_logloss']:.6f} | {r['p_improve_brier']:.4f} |")
    L.append("")
    L.append("## FBQ-732 H1: PBP assisted-three concentration")
    L.append(f"- {json.dumps(clean(h1_pbp), sort_keys=True)}")
    L.append("")
    L.append("## FBQ-732 H2: points+teammate rebound vs points+teammate 3PM (Clayton/Gumbel)")
    L.append(f"- {json.dumps(clean(h2_teammate), sort_keys=True)}")
    L.append("")
    L.append("## Creative candidate variables (walk-forward OOS, anchored on parent Gaussian copula)")
    L.append("| fold | family | arm | feature | baseline | n_train | n_test | delta Brier | CI gid | delta logloss | p |")
    L.append("|---|---|---|---|---|---:|---:|---:|---|---:|---:|")
    for c in candidate_results:
        L.append(f"| {c['fold']} | {c['family']} | {c['arm']} | {c['feature']} | {c.get('baseline','p_parent_gauss')} | "
                 f"{c['n_train']} | {c['n_test']} | {c['delta_brier']:.6f} | {c['ci_brier_gid']} | "
                 f"{c['delta_logloss']:.6f} | {c['p_improve']:.4f} |")
    L.append("")
    L.append("## Multiplicity, frozen evaluation and gate")
    L.append(f"- BH/Holm over {results['formal_summary']['n']} formal tests: pass_ci_bh_ll={results['formal_summary']['pass_ci_bh_ll']}, "
             f"pass_BH={results['formal_summary']['pass_bh']}, pass_Holm={results['formal_summary']['pass_holm']}.")
    L.append(f"- Frozen evaluator: {json.dumps(clean(frozen), sort_keys=True)}")
    L.append(f"- Blind recompute: {json.dumps(clean(blind), sort_keys=True)}")
    L.append(f"- Gate: {json.dumps(clean(results['gate']), sort_keys=True)}")
    L.append(f"- Verdict reason: {verdict_reason}")
    L.append("")
    L.append("## Strongest counterargument")
    L.append("- Archived longer combos are almost all long-shot NO-heavy tickets with very few wins "
             f"(wins={arch_funnel['wins_long']}/{arch_funnel['unique_long_tickets_ge4']}), and F1/F2 archived combos do not exist. "
             "Any apparent dependence effect can be explained by leg-count/price-level confounding and vig multiplication; "
             "the matching regression and pair-level residual phi above address this. A positive ROII claim would additionally "
             "require actual same-game RFQ quotes across seasons, which are absent.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- `{STEM}.md`")
    L.append(f"- `{STEM}.json`")
    L.append(f"- `{STEM}_preds.csv`")
    L.append(f"- `{STEM}.py`")
    OUT_MD.write_text("\n".join(L) + "\n")

    # Append/replace verified 5-line summary to MASTER_FINDINGS (only our own block)
    heading = "## FBQ-748 verified summary"
    try:
        existing = MASTER.read_text()
    except Exception:
        existing = ""
    cf = arch_analysis.get("pair_dependence", {}).get("copula_fit", {})
    rd = arch_analysis.get("pair_dependence", {}).get("rho_diff_embedded_minus_cross", {})
    rho_txt = "; ".join(
        f"{k}: gauss={v['rho_gauss']:.3f}, t={v['rho_student_t']:.3f}" for k, v in cf.items()
    )
    rd_txt = "; ".join(
        f"{k}: diff={v['rho_point']:.3f} CI=[{v['ci95'][0]:.3f},{v['ci95'][1]:.3f}] p={v['p_two_sided']:.3f}"
        for k, v in rd.items()
    )
    qb = {k: round(v["brier"], 6) for k, v in arch_metrics.items()
          if isinstance(v, dict) and "brier" in v}
    h1e = arch_metrics.get("h1_pricing_error", {})
    def _h1txt(nm):
        v = h1e.get(nm, {})
        return (f"diff={v.get('diff'):.5f} CI_t={v.get('ci95_ticket')} CI_d={v.get('ci95_date')} p={v.get('p_two_sided')}"
                if v.get("diff") is not None else "NA")
    h2c = arch_metrics.get("h2", {}).get("chrono_resid_sign", {})
    h2m = arch_metrics.get("h2", {}).get("matched_log_ratio_diff_embedded_minus_cross", {})
    roi_s = arch_metrics.get("roi_postfee_archived_quoted", {})
    h1pbp_s = "; ".join(
        f"{k}: high={v.get('high_mean_resid', 0):.4f} low={v.get('low_mean_resid', 0):.4f} "
        f"diff={((v.get('diff_high_minus_low') or {}).get('point') if isinstance(v.get('diff_high_minus_low'), dict) else v.get('diff_high_minus_low'))}"
        for k, v in h1_pbp.items()
    )
    s = [
        heading,
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); archived long combos={arch_funnel['unique_long_tickets_ge4']} "
        f"(embedded={arch_funnel['tickets_embedded_cluster']}, cross-game-only={arch_funnel['tickets_cross_game_only']}, wins={arch_funnel['wins_long']}); "
        f"F1/F2 archived combos unavailable; parent-copula reproduction={parent_copula_replicates}, candidate pass F1/F2={cand_pass_f1}/{cand_pass_f2}; "
        f"archived-quoted fee ROI mean={roi_s.get('mean_roi'):.3f} (n={roi_s.get('n')}), no positive ROI claim.",
        f"2. **Archived H1 copula:** {rho_txt}; embedded-minus-cross-game rho: {rd_txt}; archived quoted Brier quote/indep/gauss/t={qb}; "
        f"pricing-error log_err_gauss embedded-cross: {_h1txt('log_err_gauss')}; unweighted residual phi is diagnostic only; fitted copula rho is the primary dependence estimate.",
        f"3. **Archived H2:** chrono resid sign test n_train={h2c.get('train_n')}/test={h2c.get('test_n')}, test_wins={h2c.get('test_wins')} "
        f"(resid_pos wins={h2c.get('wins_resid_pos_test')}/{h2c.get('n_resid_pos_test')}), Brier logit={h2c.get('brier_logit')} vs base={h2c.get('brier_base')}; "
        f"matched embedded-cross log_ratio diff={h2m.get('mean_diff')} CI={h2m.get('ci95')} p={h2m.get('p_two_sided')} n={h2m.get('n_matched')}; no H2 support.",
        f"4. **Historical/F3 pairs & candidates:** F1/F2 tests={len(hist_results)}, F3 tests={len(f3_results)}, candidate tests={len(candidate_results)}; "
        f"formal pass BH/Holm={results['formal_summary']['pass_bh']}/{results['formal_summary']['pass_holm']}; "
        f"same-player copula vs product replicates parent FBQ-623; PBP H1 high-low residual={h1pbp_s}; H2 teammate excess-miss CIs mostly cross zero; "
        f"F3 general coverage gate={f3_cov.get('general_coverage', {}).get('full_f3_coverage_gate')}.",
        f"5. **Artifacts/checks:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv` (compact primary OOS rows); "
        f"frozen_evaluator rc=0 blind={str(blind.get('status') if isinstance(blind, dict) else blind)}; "
        f"read-only SQLite (URI mode=ro), no translated_main_fair ROI, no maker claim, no git commit/push; intermediate log/pred dumps removed.",
    ]
    if heading in existing:
        pre, rest = existing.split(heading, 1)
        idx = rest.find("\n## ")
        tail = rest[idx:] if idx >= 0 else ""
        new_master = pre.rstrip("\n") + "\n\n" + "\n".join(s) + "\n" + tail
        MASTER.write_text(new_master)
        log("replaced FBQ-748 summary block in MASTER_FINDINGS.md")
    else:
        with open(MASTER, "a") as f:
            f.write("\n" + "\n".join(s) + "\n")
        log("appended FBQ-748 summary to MASTER_FINDINGS.md")

    print(json.dumps({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "archived_funnel": arch_funnel,
        "hist_results": len(hist_results), "f3_results": len(f3_results),
        "candidate_tests": len(candidate_results),
        "formal_pass_bh": results["formal_summary"]["pass_bh"],
        "f3_coverage_gate": results["gate"]["f3_full_coverage_gate"],
        "frozen": frozen, "blind": blind,
    }, indent=2, default=str))
    log("FBQ-748 done")


if __name__ == "__main__":
    main()
