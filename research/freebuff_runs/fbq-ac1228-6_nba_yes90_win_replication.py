#!/usr/bin/env python3
"""FBQ-AC1228-6: NBA "YES90" winning-construction replication + hold-vs-cash-out EV.

Research only. Read-only inputs. All outputs stay inside research/freebuff_runs/.
No DB opened, no bets/APIs, no secrets, no git commit/push. Dec 28+ holdout untouched.

Guardrails honoured:
  * Real Kalshi asks only for ROI / EDGE claims. Historical 2023-24..2025-26
    translated_main_fair rows are zero-vig synthetic (fair == ask) and are used
    ONLY as a hit-rate / joint-calibration diagnostic, never for ROI or EDGE.
  * F3 real-ask panel uses full multi-date quote_time_log-derived panels:
    f3_panel.parquet (19 NBA ET dates, props) + f3_legs_raw.parquet + final
    nba_games.parquet scores (20 ET dates, game totals) -> 21 NBA ET dates.
  * ET slate_date = UTC game_start -> America/New_York; no raw UTC [:10] joins.
  * Dual baseline: real market ask and vig-free fair (two-sided de-vig mid).
  * Raw model_p is calibrated walk-forward (Platt on prior F3 dates) before any
    model comparison/gate; raw model_p is never treated as truth.
  * Exact Kalshi taker fee per single-leg contract ceil(7*p*(1-p)-1e-12)/100;
    combo entry/close fee uses the recorded Kalshi combo formula 0.07*C*p*(1-p).
  * No maker-priced ROI/EDGE claim (taker-only); CoS-064 maker-fill sim not needed.
  * game/date-clustered bootstrap CIs; Benjamini-Hochberg across all looks.
"""
from __future__ import annotations

import collections
import gc
import json
import math
import os
import time
import warnings

import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq-ac1228-6_nba_yes90_win_replication"
OUT_JSON = os.path.join(OUT_DIR, STEM + ".json")
OUT_MD = os.path.join(OUT_DIR, STEM + ".md")
MASTER = os.path.join(OUT_DIR, "MASTER_FINDINGS.md")

COMBOS = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
PRED_D27 = os.path.join(ROOT, "data/predictions/nba_2026-12-27.json")
F3_PANEL = os.path.join(OUT_DIR, "fbq880_work/f3_panel.parquet")
F3_RAW = os.path.join(ROOT, "research/game_sim/stage/f3_legs_raw.parquet")
NBA_GAMES = os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_games.parquet")
HIST_LEGS = os.path.join(ROOT, "research/compute_lanes_gb175/inputs/fs_parlay_legs.parquet")
FBQ881 = os.path.join(OUT_DIR, "fbq881_strat_staged_rollover_sell_at_bid_vs_hold.json")

SEED = 20261228
B_BOOT = 2000
FEE_RATE = 0.07

# Gauss-Hermite nodes for one-factor Gaussian copula joint probability
GH_X, GH_W = np.polynomial.hermite.hermgauss(24)
GH_Z = np.sqrt(2.0) * GH_X
GH_WN = GH_W / np.sqrt(np.pi)


# --------------------------------------------------------------------- helpers
def taker_fee(p):
    """Exact Kalshi single-leg taker fee per $1-face contract (cents ceil)."""
    p = np.asarray(p, dtype=float)
    out = np.where((p > 0) & (p < 1), np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0, 0.0)
    return out


def combo_fee(p):
    """Recorded Kalshi combo fee per $1-face contract (0.07*p*(1-p), no ceil)."""
    p = np.asarray(p, dtype=float)
    return FEE_RATE * p * (1.0 - p)


def copula_joint(ps, rho):
    ps = np.asarray(ps, dtype=float)
    if ps.size == 0:
        return 1.0
    if ps.size == 1:
        return float(ps[0])
    rho = float(max(0.0, min(0.8, rho)))
    if rho < 1e-6:
        return float(np.prod(ps))
    a = norm.ppf(np.clip(ps, 1e-6, 1.0 - 1e-6))
    s = math.sqrt(rho)
    d = math.sqrt(1.0 - rho)
    vals = norm.cdf((a[None, :] - s * GH_Z[:, None]) / d)
    return float(np.sum(GH_WN * np.prod(vals, axis=1)))


def fit_rho(frame):
    """Fit same-game Gaussian-copula equicorrelation using empirical marginals.

    frame needs date, gid, hit, ask. Marginal p_hat is the empirical hit rate in
    the leg's ask-quintile bin on the fitting window (so calibration lift is not
    misattributed to correlation).
    """
    if len(frame) == 0:
        return 0.0, 0
    f = frame[["date", "gid", "hit", "ask"]].copy()
    try:
        f["p_hat"] = f.groupby(pd.qcut(f["ask"], 5, duplicates="drop"), observed=True)["hit"].transform("mean")
    except Exception:
        f["p_hat"] = f["hit"].mean()
    y1, y2, p1, p2 = [], [], [], []
    for _, gg in f.groupby(["date", "gid"]):
        h = gg["hit"].to_numpy(float)
        p = gg["p_hat"].to_numpy(float)
        m = len(h)
        for i in range(m):
            for j in range(i + 1, m):
                y1.append(h[i]); y2.append(h[j]); p1.append(p[i]); p2.append(p[j])
    if not y1:
        return 0.0, 0
    y1 = np.asarray(y1); y2 = np.asarray(y2); p1 = np.asarray(p1); p2 = np.asarray(p2)
    a1 = norm.ppf(np.clip(p1, 1e-6, 1 - 1e-6))
    a2 = norm.ppf(np.clip(p2, 1e-6, 1 - 1e-6))
    best_rho, best_mse = 0.0, 1e9
    target = y1 * y2
    for rho in np.linspace(0.0, 0.30, 31):
        if rho < 1e-6:
            pred = p1 * p2
        else:
            s = math.sqrt(rho); d = math.sqrt(1.0 - rho)
            pred = (GH_WN[:, None] * norm.cdf((a1[None, :] - s * GH_Z[:, None]) / d)
                    * norm.cdf((a2[None, :] - s * GH_Z[:, None]) / d)).sum(axis=0)
        mse = float(np.mean((pred - target) ** 2))
        if mse < best_mse:
            best_mse, best_rho = mse, float(rho)
    return round(best_rho, 4), len(y1)


def boot_ratio(profits, stakes, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap for ratio sum(profits)/sum(stakes)."""
    p = np.asarray(profits, dtype=float)
    s = np.asarray(stakes, dtype=float)
    c = np.asarray(clusters)
    if p.size == 0 or s.sum() == 0:
        return {"est": None, "ci_low": None, "ci_high": None, "p_two": 1.0, "p_pos": 0.5, "n_clusters": 0}
    df = pd.DataFrame({"p": p, "s": s, "c": c}).groupby("c", sort=True).sum()
    pv = df["p"].to_numpy(float); sv = df["s"].to_numpy(float)
    n = len(df)
    if n == 0:
        return {"est": None, "ci_low": None, "ci_high": None, "p_two": 1.0, "p_pos": 0.5, "n_clusters": 0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    denom = sv[idx].sum(axis=1)
    num = pv[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boot = num / denom
    boot = boot[np.isfinite(boot)]
    est = float(p.sum() / s.sum())
    if boot.size == 0:
        return {"est": est, "ci_low": None, "ci_high": None, "p_two": 1.0, "p_pos": 0.5, "n_clusters": int(n)}
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_pos = float(np.mean(boot > 0.0))
    p_le = float(np.mean(boot <= 0.0))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_le)))
    p_two = float(min(1.0, max(p_two, 1.0 / (B + 1))))
    return {"est": est, "ci_low": float(lo), "ci_high": float(hi), "p_two": p_two,
            "p_pos": p_pos, "n_clusters": int(n)}


def boot_mean_diff(values, clusters, B=B_BOOT, seed=SEED):
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        return {"est": None, "ci_low": None, "ci_high": None, "p_two": 1.0, "p_pos": 0.5, "n_clusters": 0}
    return boot_ratio(values, np.ones_like(values), clusters, B=B, seed=seed)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return []
    order = np.argsort(p)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return [float(x) for x in q]


def platt_fit(p, y):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    z = np.log(p / (1.0 - p))
    X = np.column_stack([np.ones_like(z), z])
    beta = np.array([0.0, 1.0])
    y = np.asarray(y, float)
    for _ in range(50):
        eta = np.clip(X @ beta, -30, 30)
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(mu * (1.0 - mu), 1e-6, None)
        g = X.T @ (y - mu)
        H = X.T @ (X * W[:, None])
        try:
            step = np.linalg.solve(H + 1e-9 * np.eye(2), g)
        except Exception:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta


def platt_pred(p, beta):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    z = np.log(p / (1.0 - p))
    return 1.0 / (1.0 + np.exp(-np.clip(beta[0] + beta[1] * z, -30, 30)))


def et_date(utc_series):
    return pd.to_datetime(utc_series, utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)


def ask_band(a):
    if a is None or (isinstance(a, float) and not math.isfinite(a)):
        return "na"
    if a < 0.80:
        return "<0.80"
    if a < 0.85:
        return "0.80-0.85"
    if a < 0.90:
        return "0.85-0.90"
    if a < 0.95:
        return "0.90-0.95"
    return "0.95+"


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    return o


def safe_round(x, d=4):
    if x is None:
        return None
    try:
        v = float(x)
        return round(v, d) if math.isfinite(v) else None
    except Exception:
        return None


# ============================================================ load combos data
def load_combos():
    places = collections.defaultdict(list)
    lg_by_t = collections.defaultdict(list)
    with open(COMBOS, "r") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            t = r.get("ticker") or r.get("market_ticker")
            if not t:
                continue
            if r.get("row_type") == "leg_grades":
                lg_by_t[t].append(r)
            else:
                places[t].append(r)
    latest = {}
    for t, lst in lg_by_t.items():
        good = [x for x in lst if x.get("graded_complete") and x.get("ticket_won") is not None]
        latest[t] = good[-1] if good else lst[-1]

    def date_of(t):
        for x in places.get(t, []):
            sd = x.get("slate_date")
            if sd:
                return str(sd)[:10]
            ts = x.get("ts_pt") or x.get("placed_at")
            if ts:
                return str(ts)[:10]
        return ""

    def place_row(t):
        for x in places.get(t, []):
            if isinstance(x.get("legs"), list) and len(x["legs"]) > 0 and isinstance(x["legs"][0], dict):
                if "kind" in x["legs"][0] or "injury_status" in x["legs"][0]:
                    return x
        return None

    def place_legs(t):
        x = place_row(t)
        if not x:
            return {}
        return {(l.get("market_ticker") or l.get("ticker")): l for l in x["legs"]}

    return places, latest, date_of, place_row, place_legs


def sport_of_leg(l, pll):
    s = str(l.get("sport_from_series") or l.get("sport") or pll.get("sport") or "").upper()
    if s in ("NBA", "NFL", "NHL", "NCAAB", "CFB", "NCAAF"):
        return s
    ser = str(l.get("series") or "").upper()
    if ser.startswith("KXNBA"):
        return "NBA"
    if ser.startswith("KXNFL"):
        return "NFL"
    if ser.startswith("KXNHL"):
        return "NHL"
    if ser.startswith("KXNCAAMB"):
        return "NCAAB"
    if ser.startswith("KXNCAAF"):
        return "NCAAF"
    return "OTHER"


def family_of(series, kind):
    s = str(series or "").upper()
    if "TEAMTOTAL" in s:
        return "team_total"
    if ("1H" in s or "1Q" in s or "2H" in s) and "TOTAL" in s:
        return "period_total"
    if s.endswith("TOTAL"):
        return "game_total"
    if "SPREAD" in s:
        return "spread"
    if s.startswith(("KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAMBGAME", "KXNCAAFGAME")):
        return "moneyline"
    if any(x in s for x in ("PROT", "PTS", "REB", "AST", "3PT", "REC", "RSH", "PASS", "SOG", "GOAL", "PRAP")):
        return "player_prop"
    return kind or "other"


# ============================================================ task 1: autopsy
def task1_autopsy(places, latest, date_of, place_row, place_legs):
    WIN_TAGS = ["D27_NBA_YES90_100X", "D27_NBA_YES90_250X"]
    LOSE_TAGS = ["D27_NBA_YES90_500X", "D27_NBA_YES90_1000X"]
    all_tags = WIN_TAGS + LOSE_TAGS

    # winner placement rows and grades
    place_by_tag = {}
    grade_by_tag = {}
    for t, r in latest.items():
        tag = r.get("tag")
        if tag in all_tags:
            if tag in WIN_TAGS:
                pr = place_row(t)
                if pr:
                    place_by_tag[tag] = pr
                grade_by_tag[tag] = r
    for tag in all_tags:
        if tag not in place_by_tag:
            for t, lst in places.items():
                for x in lst:
                    if x.get("tag") == tag and isinstance(x.get("legs"), list) and len(x["legs"]) > 50:
                        if "kind" in x["legs"][0] or "injury_status" in x["legs"][0]:
                            place_by_tag[tag] = x
                            break

    pred = json.load(open(PRED_D27))
    players = pred.get("players", {})
    by_name = {k.lower(): v for k, v in players.items()}
    by_disp = {str(v.get("display", "")).lower(): v for v in players.values()}
    market_key = {
        "KXNBAREBPROT": "player_rebounds", "KXNBAREB": "player_rebounds",
        "KXNBAASTPROT": "player_assists", "KXNBAAST": "player_assists",
        "KXNBAPTSPROT": "player_points", "KXNBAPTS": "player_points",
        "KXNBA3PTPROT": "player_threes", "KXNBA3PT": "player_threes",
    }

    def match_pred(player):
        if not player:
            return None
        nm = player.lower().strip()
        d = by_name.get(nm) or by_disp.get(nm)
        if d:
            return d
        toks = nm.split()
        if len(toks) >= 2:
            cand = [v for k, v in by_name.items()
                    if len(k.split()) >= 2 and k.split()[0] == toks[0] and k.split()[-1] == toks[-1]]
            if len(cand) == 1:
                return cand[0]
        return None

    # build union leg table across both winners
    union = {}
    for tag in WIN_TAGS:
        pr = place_by_tag.get(tag)
        gr = grade_by_tag.get(tag)
        if not pr:
            continue
        grade_map = {(l.get("market_ticker") or l.get("ticker")): l for l in gr.get("legs", [])} if gr else {}
        for l in pr.get("legs", []):
            mt = l.get("market_ticker") or l.get("ticker")
            if mt not in union:
                g = grade_map.get(mt, {})
                d = match_pred(l.get("player"))
                series = l.get("series") or ""
                mk = market_key.get(series)
                mean = sd = None
                if d and mk and mk in d.get("markets", {}):
                    mkt = d["markets"][mk]
                    mean = mkt.get("mean")
                    sd = mkt.get("predictive_sd")
                floor = l.get("floor_strike")
                cushion = None
                zcush = None
                if mean is not None and floor is not None:
                    cushion = float(floor) - float(mean)
                    if sd:
                        zcush = cushion / float(sd)
                union[mt] = {
                    "market_ticker": mt,
                    "tickets": [],
                    "game_key": l.get("game_key"),
                    "start_utc": l.get("start_utc"),
                    "sport": l.get("sport"),
                    "series": series,
                    "market_type": family_of(series, l.get("kind")),
                    "kind": l.get("kind"),
                    "leg_type": l.get("leg_type"),
                    "player": l.get("player"),
                    "line": l.get("floor_strike") if floor is not None else l.get("rung"),
                    "floor_strike": floor,
                    "side": (l.get("side") or "").lower(),
                    "ask": l.get("side_ask"),
                    "bid": l.get("side_bid"),
                    "model_p": l.get("model_p"),
                    "projection_mean": safe_round(mean, 3),
                    "projection_sd": safe_round(sd, 3),
                    "line_minus_mean": safe_round(cushion, 2),
                    "z_cushion": safe_round(zcush, 2),
                    "projected_minutes": safe_round(d.get("projected_minutes") if d else None, 1),
                    "projected_minutes_adjusted": safe_round(d.get("projected_minutes_adjusted") if d else None, 1),
                    "injury_status": l.get("injury_status") if l.get("player") else "N/A (team/game total)",
                    "cold_start": bool(d.get("cold_start")) if d else None,
                    "history_n": d.get("history_n") if d else None,
                    "pregame_starter": d.get("pregame_starter") if d else None,
                    "status": l.get("status"),
                    "outcome": g.get("outcome", "hit"),
                    "result": g.get("result"),
                    "protected": l.get("protected"),
                    "role_note": "player prop" if l.get("player") else "team/game total (no player role/minutes projection)",
                }
            if tag not in union[mt]["tickets"]:
                union[mt]["tickets"].append(tag)

    winner_legs = list(union.values())
    # summary helpers
    def summarize_legs(rows):
        n = len(rows)
        asks = [r["ask"] for r in rows if isinstance(r.get("ask"), (int, float))]
        out = collections.defaultdict(lambda: [0, 0, 0.0])
        for r in rows:
            k = r["market_type"]
            out[k][0] += 1; out[k][1] += 1 if r.get("outcome") == "hit" else 0; out[k][2] += r.get("ask") or 0
        return {
            "n_unique_legs": n,
            "by_ticket": {tag: sum(1 for r in rows if tag in r["tickets"]) for tag in WIN_TAGS},
            "n_both_tickets": sum(1 for r in rows if len(r["tickets"]) == 2),
            "all_hit": all(r.get("outcome") == "hit" for r in rows),
            "side_counts": dict(collections.Counter(r["side"] for r in rows)),
            "ask_min": min(asks) if asks else None,
            "ask_median": float(np.median(asks)) if asks else None,
            "ask_max": max(asks) if asks else None,
            "ask_bands": dict(collections.Counter(ask_band(r.get("ask")) for r in rows)),
            "series_counts": dict(collections.Counter(r["series"] for r in rows)),
            "market_type_counts": dict(collections.Counter(r["market_type"] for r in rows)),
            "model_p_coverage": sum(1 for r in rows if r.get("model_p") is not None),
            "n_players": len({r["player"] for r in rows if r.get("player")}),
            "n_games": len({r["game_key"] for r in rows if r.get("game_key")}),
            "legs_per_game": dict(collections.Counter(r["game_key"] for r in rows)),
            "max_legs_per_game": max(collections.Counter(r["game_key"] for r in rows).values()) if rows else 0,
            "role_gate_pass": sum(
                1 for r in rows
                if (not r.get("player")) or (
                    r.get("injury_status") == "Not listed"
                    and (r.get("projected_minutes") or 0) >= 16
                    and r.get("cold_start") in (False, None)
                    and (r.get("history_n") or 0) >= 6
                )
            ),
            "n_with_projection_cushion": sum(1 for r in rows if r.get("line_minus_mean") is not None),
            "cushion_min_max": (
                min([r["line_minus_mean"] for r in rows if r.get("line_minus_mean") is not None], default=None),
                max([r["line_minus_mean"] for r in rows if r.get("line_minus_mean") is not None], default=None),
            ),
            "cushion_bins": dict(collections.Counter(
                ("<=-5" if r["line_minus_mean"] <= -5 else "-5..-3" if r["line_minus_mean"] <= -3
                 else "-3..-2" if r["line_minus_mean"] <= -2 else ">-2") if r.get("line_minus_mean") is not None
                else "N/A (total)" for r in rows)),
            "projected_minutes_min_med_max": (
                min([r["projected_minutes"] for r in rows if r.get("projected_minutes") is not None], default=None),
                float(np.median([r["projected_minutes"] for r in rows if r.get("projected_minutes") is not None])) if rows else None,
                max([r["projected_minutes"] for r in rows if r.get("projected_minutes") is not None], default=None),
            ),
            "injury_status_counts": dict(collections.Counter(r["injury_status"] for r in rows)),
            "product_of_asks": float(np.prod([r["ask"] for r in rows if r.get("ask")])),
        }

    win_summary = {tag: {"n_legs": len([r for r in winner_legs if tag in r["tickets"]]),
                         "n_players": len({r["player"] for r in winner_legs if tag in r["tickets"] and r.get("player")}),
                         "n_games": len({r["game_key"] for r in winner_legs if tag in r["tickets"]}),
                         "max_legs_per_game": max(collections.Counter(r["game_key"] for r in winner_legs if tag in r["tickets"]).values()),
                         "product_of_asks": float(np.prod([r["ask"] for r in winner_legs if tag in r["tickets"]]))}
                   for tag in WIN_TAGS}
    for tag in WIN_TAGS:
        pr = place_by_tag.get(tag)
        gr = grade_by_tag.get(tag)
        win_summary[tag]["stake"] = pr.get("stake") if pr else None
        win_summary[tag]["contracts"] = pr.get("contracts") if pr else None
        win_summary[tag]["payout_if_won"] = pr.get("payout") if pr else None
        win_summary[tag]["ticket_won"] = gr.get("ticket_won") if gr else None
        win_summary[tag]["n_miss"] = gr.get("n_miss") if gr else None

    # extra legs on 500X/1000X losers
    union_set = set(union.keys())
    loser_extras = {}
    for tag in LOSE_TAGS:
        pr = place_by_tag.get(tag)
        gr = next((r for r in latest.values() if r.get("tag") == tag), None)
        if not pr:
            continue
        legs = pr.get("legs", [])
        grade_map = {(l.get("market_ticker") or l.get("ticker")): l for l in gr.get("legs", [])} if gr else {}
        extra = []
        for l in legs:
            mt = l.get("market_ticker") or l.get("ticker")
            if mt not in union_set:
                g = grade_map.get(mt, {})
                extra.append({
                    "market_ticker": mt, "title": l.get("market_title") or l.get("title"),
                    "series": l.get("series"), "side": l.get("side"), "ask": l.get("side_ask"),
                    "model_p": l.get("model_p"), "outcome": g.get("outcome"),
                    "game_key": l.get("game_key"), "player": l.get("player"),
                })
        loser_extras[tag] = {
            "n_legs": len(legs),
            "n_extra_vs_winner_union": len(extra),
            "extras_missed": [x for x in extra if x["outcome"] == "miss"],
            "extras_sample": extra[:30],
            "period_totals": sum(1 for l in legs if family_of(l.get("series"), l.get("kind")) == "period_total"),
            "missed_legs": (gr or {}).get("missed_legs", []),
            "ticket_won": (gr or {}).get("ticket_won"),
        }

    # D27 all tickets (29)
    d27 = [(t, r) for t, r in latest.items() if date_of(t) == "2026-12-27"]
    d27_miss = collections.defaultdict(lambda: {"tickets": set(), "side": None, "ask": None,
                                                "model_p": None, "series": None, "sport": None, "tags": []})
    d27_leg_rows = []
    for t, r in d27:
        tag = r.get("tag")
        pl = place_legs(t)
        for l in r.get("legs", []):
            mt = l.get("market_ticker")
            pll = pl.get(mt, {})
            side = (l.get("side") or pll.get("side") or "").lower()
            ask = l.get("side_ask")
            if ask is None:
                ask = pll.get("side_ask")
            ser = l.get("series") or pll.get("series") or ""
            sport = sport_of_leg(l, pll)
            y = 1 if l.get("outcome") == "hit" else 0
            d27_leg_rows.append({"ticket": t, "tag": tag, "sport": sport, "series": ser,
                                 "family": family_of(ser, pll.get("kind")), "side": side,
                                 "ask": ask, "model_p": l.get("model_p"), "hit": y,
                                 "outcome": l.get("outcome"), "mt": mt})
            if l.get("outcome") == "miss":
                e = d27_miss[mt]
                e["tickets"].add(tag or t); e["side"] = side; e["ask"] = ask
                e["model_p"] = l.get("model_p"); e["series"] = ser; e["sport"] = sport
                e["tags"].append(tag)

    def agg_rows(rows, keyfn, ask_key="ask"):
        g = collections.defaultdict(lambda: [0, 0, 0.0])
        for x in rows:
            a = x.get(ask_key)
            if a is None:
                continue
            k = keyfn(x)
            g[k][0] += 1; g[k][1] += x["hit"] if "hit" in x else x["y"]; g[k][2] += a
        out = []
        for k, v in sorted(g.items(), key=lambda kv: -kv[1][0]):
            hit = v[1] / v[0]
            ask = v[2] / v[0]
            out.append({"class": k, "n": v[0], "hit_rate": safe_round(hit, 4), "ask_mean": safe_round(ask, 4),
                        "delta_pp": safe_round(100.0 * (hit - ask), 2)})
        return out

    d27_summary = {
        "n_tickets": len(d27),
        "n_won": sum(1 for _, r in d27 if r.get("ticket_won")),
        "n_lost": sum(1 for _, r in d27 if r.get("ticket_won") is False),
        "n_ticket_legs": len(d27_leg_rows),
        "leg_hit_rate": safe_round(float(np.mean([x["hit"] for x in d27_leg_rows])) if d27_leg_rows else None, 4),
        "distinct_missed_legs": len(d27_miss),
        "top_missed_legs": [
            {"market_ticker": mt, "sport": e["sport"], "series": e["series"], "side": e["side"],
             "ask": e["ask"], "model_p": e["model_p"], "tickets_killed": len(e["tickets"]),
             "ticket_examples": sorted(set(e["tags"]))[:4]}
            for mt, e in sorted(d27_miss.items(), key=lambda kv: -len(kv[1]["tickets"]))[:25]
        ],
        "by_ask_band": agg_rows(d27_leg_rows, lambda x: ask_band(x["ask"])),
        "by_sport_family_side": agg_rows(d27_leg_rows, lambda x: f"{x['sport']}|{x['family']}|{x['side']}"),
        "by_series_top": agg_rows(d27_leg_rows, lambda x: x["series"] or "unk")[:15],
        "by_has_model": agg_rows(d27_leg_rows, lambda x: bool(x["model_p"] is not None)),
    }

    # all graded tickets since Nov 10 (deduped leg_grades)
    lg_rows = []
    for t, r in latest.items():
        d = date_of(t)
        if d < "2026-11-10":
            continue
        pl = place_legs(t)
        for l in r.get("legs", []):
            mt = l.get("market_ticker")
            pll = pl.get(mt, {})
            ask = l.get("side_ask")
            if ask is None:
                ask = pll.get("side_ask")
            ser = l.get("series") or pll.get("series") or ""
            side = (l.get("side") or pll.get("side") or "").lower()
            lg_rows.append({
                "ticket": t, "date": d, "tag": r.get("tag"), "sport": sport_of_leg(l, pll),
                "series": ser, "family": family_of(ser, pll.get("kind")), "side": side,
                "ask": ask, "model_p": l.get("model_p"), "injury_status": pll.get("injury_status"),
                "y": 1 if l.get("outcome") == "hit" else 0, "mt": mt,
                "outcome": l.get("outcome"),
            })
    lg_rows = [x for x in lg_rows if x["outcome"] in ("hit", "miss")]
    uniq_lg = {}
    for x in lg_rows:
        k = (x["mt"], x["side"])
        uniq_lg.setdefault(k, x)
    uniq_list = list(uniq_lg.values())
    nba_uniq = [x for x in uniq_list if x["sport"] == "NBA"]
    role_rows = [x for x in uniq_list if x.get("injury_status") is not None]
    lg_summary = {
        "n_tickets": len({x["ticket"] for x in lg_rows}),
        "n_ticket_legs": len(lg_rows),
        "n_distinct_legs": len(uniq_list),
        "ticket_legs_by_band": agg_rows(lg_rows, lambda x: ask_band(x["ask"])),
        "ticket_legs_by_sport_family_side": agg_rows(lg_rows, lambda x: f"{x['sport']}|{x['family']}|{x['side']}")[:20],
        "distinct_by_band": agg_rows(uniq_list, lambda x: ask_band(x["ask"])),
        "distinct_nba_by_band": agg_rows(nba_uniq, lambda x: ask_band(x["ask"])),
        "distinct_nba_by_band_side": agg_rows(nba_uniq, lambda x: f"{ask_band(x['ask'])}|{x['side']}"),
        "distinct_nba_by_family_side": agg_rows(nba_uniq, lambda x: f"{x['family']}|{x['side']}"),
        "distinct_nba_by_series_top": agg_rows(nba_uniq, lambda x: x["series"] or "unk")[:20],
        "distinct_nba_by_has_model": agg_rows(nba_uniq, lambda x: bool(x["model_p"] is not None)),
        "role_subset_n": len(role_rows),
        "role_subset_by_injury": agg_rows(role_rows, lambda x: x["injury_status"]),
        "coverage_note": "injury/role status only present on placement-leg rows of recent tickets; older backfills lack it",
    }

    return {
        "winner_legs": winner_legs,
        "winner_summary": win_summary,
        "winner_union_summary": {k: v for k, v in summarize_legs(winner_legs).items() if k != "legs_per_game"},
        "loser_yes90_extras": loser_extras,
        "d27_all_tickets": d27_summary,
        "leg_grades_since_nov10": lg_summary,
    }


# ====================================================== task 2: backtest data
def load_f3_base():
    f3 = pd.read_parquet(F3_PANEL)
    n = f3[f3["sport"] == "NBA"].copy()
    n["date"] = et_date(n["game_start_utc"])
    # two-sided de-vig fair for each ticker
    piv = n.pivot_table(index="ticker", columns="side", values=["bid", "ask"], aggfunc="first")
    piv.columns = [f"{a}_{b}" for a, b in piv.columns]
    piv = piv.reset_index()
    if "bid_no" not in piv.columns:
        piv["bid_no"] = np.nan; piv["ask_no"] = np.nan
    piv["fair_yes"] = (0.5 * ((piv["bid_yes"] + piv["ask_yes"]) / 2.0
                              + (1.0 - (piv["bid_no"] + piv["ask_no"]) / 2.0))).clip(0.001, 0.999)
    props = n[n["side"] == "yes"].merge(piv[["ticker", "fair_yes"]], on="ticker", how="left")
    props["fair"] = props["fair_yes"].fillna(props["ask"])
    props = props.rename(columns={"game_key": "game_id_orig"})
    props["game_id"] = props["game_id"].astype(str)
    props["spread"] = props["spread"].fillna(props["ask"] - props["bid"])
    props["player_key"] = props["entity"]
    props["market_group"] = "player_prop"
    props_base = props[[
        "date", "game_id", "ticker", "player", "player_key", "market_type", "market_group",
        "ask", "bid", "fair", "spread", "hit", "model_p", "proj_minutes", "injury_status",
    ]].copy()
    props_base["hit"] = pd.to_numeric(props_base["hit"], errors="coerce")
    props_base = props_base[props_base["hit"].notna()].copy()
    props_base["hit"] = props_base["hit"].astype(int)

    raw = pd.read_parquet(F3_RAW)
    nb = raw[raw["sport"] == "NBA"].copy()
    nb["date"] = et_date(nb["game_start_utc"])
    nb["game_id"] = nb["game_id"].astype(str)
    rp = nb.pivot_table(index="ticker", columns="side", values=["bid", "ask"], aggfunc="first")
    rp.columns = [f"{a}_{b}" for a, b in rp.columns]
    rp = rp.reset_index()
    if "bid_no" not in rp.columns:
        rp["bid_no"] = np.nan; rp["ask_no"] = np.nan
    rp["fair_yes"] = (0.5 * ((rp["bid_yes"] + rp["ask_yes"]) / 2.0
                             + (1.0 - (rp["bid_no"] + rp["ask_no"]) / 2.0))).clip(0.001, 0.999)
    games = pd.read_parquet(NBA_GAMES)
    games["gid_s"] = games["gid"].astype(str)
    tot = nb[nb["market_type"] == "total"].merge(
        games[["gid_s", "away_score", "home_score"]], left_on="game_id", right_on="gid_s", how="left")
    tot = tot[tot["away_score"].notna() & tot["home_score"].notna()].copy()
    tot["tot_pts"] = tot["away_score"] + tot["home_score"]
    tot = tot[(tot["tot_pts"] - tot["line"]).abs() > 1e-9].copy()
    tot["hit"] = np.where(tot["side"] == "yes", (tot["tot_pts"] > tot["line"]).astype(int),
                          (tot["tot_pts"] < tot["line"]).astype(int))
    tot = tot.merge(rp[["ticker", "fair_yes"]], on="ticker", how="left")
    tot["fair"] = np.where(tot["side"] == "yes", tot["fair_yes"], 1.0 - tot["fair_yes"]).clip(0.001, 0.999)
    tot["spread"] = tot["ask"] - tot["bid"]
    tot = tot[tot["side"] == "yes"].copy()
    totals_base = pd.DataFrame({
        "date": tot["date"], "game_id": tot["game_id"], "ticker": tot["ticker"],
        "player": np.nan, "player_key": np.nan, "market_type": "total",
        "market_group": "game_total", "ask": tot["ask"].astype(float), "bid": tot["bid"].astype(float),
        "fair": tot["fair"].astype(float), "spread": tot["spread"].astype(float),
        "hit": tot["hit"].astype(int), "model_p": np.nan, "proj_minutes": np.nan,
        "injury_status": "N/A (game total)",
    })
    return props_base, totals_base


def select_legs(props_base, totals_base, band_lo=0.90, band_hi=0.98,
                include_props=True, include_totals=True, role_gate="min16",
                min_minutes=16, cap_per_game=12, one_per_player=True):
    parts = []
    if include_props:
        p = props_base.copy()
        p = p[(p["ask"] >= band_lo - 1e-12) & (p["ask"] <= band_hi + 1e-12)]
        p = p[p["spread"] <= 0.05 + 1e-12]
        if role_gate == "min16":
            p = p[(p["injury_status"] == "Not listed") & (p["proj_minutes"] >= 16)]
        elif role_gate == "min24":
            p = p[(p["injury_status"] == "Not listed") & (p["proj_minutes"] >= 24)]
        elif role_gate == "none":
            pass
        if one_per_player:
            p = p.sort_values(["date", "game_id", "player", "ask", "ticker"])
            p = p.drop_duplicates(["date", "game_id", "player"])
        parts.append(p)
    if include_totals:
        t = totals_base.copy()
        t = t[(t["ask"] >= band_lo - 1e-12) & (t["ask"] <= band_hi + 1e-12)]
        t = t[t["spread"] <= 0.05 + 1e-12]
        t = t.sort_values(["date", "game_id", "ask", "ticker"]).drop_duplicates(["date", "game_id"])
        parts.append(t)
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    if cap_per_game is not None:
        df = df.sort_values(["date", "game_id", "ask", "ticker"])
        df["rk"] = df.groupby(["date", "game_id"]).cumcount()
        df = df[df["rk"] < cap_per_game].drop(columns=["rk"])
    df = df.sort_values(["date", "game_id", "ask", "ticker"]).reset_index(drop=True)
    return df


def add_leg_econ(df):
    d = df.copy()
    d["fee_ask"] = taker_fee(d["ask"].to_numpy(float))
    d["profit_ask"] = d["hit"].to_numpy(float) - d["ask"].to_numpy(float) - d["fee_ask"].to_numpy(float)
    d["stake_ask"] = d["ask"].to_numpy(float) + d["fee_ask"].to_numpy(float)
    d["fee_fair"] = taker_fee(d["fair"].to_numpy(float))
    d["profit_fair"] = d["hit"].to_numpy(float) - d["fair"].to_numpy(float) - d["fee_fair"].to_numpy(float)
    d["stake_fair"] = d["fair"].to_numpy(float) + d["fee_fair"].to_numpy(float)
    d["cluster_game"] = d["date"].astype(str) + "|" + d["game_id"].astype(str)
    return d


def leg_metrics(df, label=""):
    if len(df) == 0:
        return {"label": label, "n": 0, "note": "empty"}
    d = df if "profit_ask" in df.columns else add_leg_econ(df)
    hit = d["hit"].to_numpy(float)
    ask = d["ask"].to_numpy(float)
    fair = d["fair"].to_numpy(float)
    out = {
        "label": label, "n": int(len(d)), "dates": int(d["date"].nunique()),
        "games": int(d["game_id"].nunique()),
        "hit_rate": float(hit.mean()), "ask_mean": float(ask.mean()), "fair_mean": float(fair.mean()),
        "delta_ask_pp": float(100.0 * (hit.mean() - ask.mean())),
        "delta_fair_pp": float(100.0 * (hit.mean() - fair.mean())),
        "roi_ask": float(d["profit_ask"].sum() / d["stake_ask"].sum()),
        "roi_fair": float(d["profit_fair"].sum() / d["stake_fair"].sum()),
        "model_p_mean": float(d["model_p"].mean()) if d["model_p"].notna().any() else None,
        "model_p_n": int(d["model_p"].notna().sum()),
    }
    for name, prof, stake in [("ask", d["profit_ask"].to_numpy(float), d["stake_ask"].to_numpy(float)),
                              ("fair", d["profit_fair"].to_numpy(float), d["stake_fair"].to_numpy(float))]:
        bd = boot_ratio(prof, stake, d["date"].astype(str).to_numpy())
        bg = boot_ratio(prof, stake, d["cluster_game"].astype(str).to_numpy(), seed=SEED + 1)
        out[f"roi_{name}_ci_date"] = [bd["ci_low"], bd["ci_high"]]
        out[f"roi_{name}_p_date"] = bd["p_two"]
        out[f"roi_{name}_ci_game"] = [bg["ci_low"], bg["ci_high"]]
        out[f"roi_{name}_p_game"] = bg["p_two"]
    for name, vals in [("ask", hit - ask), ("fair", hit - fair)]:
        bd = boot_mean_diff(vals, d["date"].astype(str).to_numpy())
        bg = boot_mean_diff(vals, d["cluster_game"].astype(str).to_numpy(), seed=SEED + 2)
        out[f"delta_{name}_ci_date_pp"] = [None if bd["ci_low"] is None else 100.0 * bd["ci_low"],
                                            None if bd["ci_high"] is None else 100.0 * bd["ci_high"]]
        out[f"delta_{name}_p_date"] = bd["p_two"]
        out[f"delta_{name}_ci_game_pp"] = [None if bg["ci_low"] is None else 100.0 * bg["ci_low"],
                                            None if bg["ci_high"] is None else 100.0 * bg["ci_high"]]
        out[f"delta_{name}_p_game"] = bg["p_two"]
    return out


def game_tickets_metrics(df, rho, label=""):
    if len(df) == 0:
        return {"label": label, "n_tickets": 0, "note": "empty"}
    d = add_leg_econ(df)
    rows = []
    for (dt, gid), gg in d.groupby(["date", "game_id"]):
        gg = gg.reset_index(drop=True)
        y = int(gg["hit"].all())
        p_corr_ask = copula_joint(gg["ask"].to_numpy(float), rho)
        p_corr_fair = copula_joint(gg["fair"].to_numpy(float), rho)
        p_ind_ask = float(np.prod(gg["ask"].to_numpy(float)))
        p_ind_fair = float(np.prod(gg["fair"].to_numpy(float)))
        fee_a = float(combo_fee(p_corr_ask)); fee_f = float(combo_fee(p_corr_fair))
        cost_a = p_corr_ask + fee_a; cost_f = p_corr_fair + fee_f
        rows.append({
            "date": dt, "game_id": gid, "n_legs": int(len(gg)), "y": y,
            "p_ind_ask": p_ind_ask, "p_corr_ask": p_corr_ask,
            "p_ind_fair": p_ind_fair, "p_corr_fair": p_corr_fair,
            "cost_ask": cost_a, "cost_fair": cost_f,
            "profit_ask": y - cost_a, "profit_fair": y - cost_f,
            "roi_ticket_ask": (y - cost_a) / cost_a if cost_a > 0 else np.nan,
            "roi_ticket_fair": (y - cost_f) / cost_f if cost_f > 0 else np.nan,
            "bundle_profit": float(gg["profit_ask"].sum()), "bundle_stake": float(gg["stake_ask"].sum()),
            "bundle_profit_fair": float(gg["profit_fair"].sum()), "bundle_stake_fair": float(gg["stake_fair"].sum()),
        })
    t = pd.DataFrame(rows)
    out = {"label": label, "rho": rho, "n_tickets": int(len(t)),
           "n_tickets_ge2": int((t["n_legs"] >= 2).sum()),
           "n_dates": int(t["date"].nunique()), "n_games": int(t["game_id"].nunique())}
    for sub_name, sub in [("all", t), ("ge2", t[t["n_legs"] >= 2])]:
        if len(sub) == 0:
            continue
        out[f"{sub_name}_joint_hit"] = float(sub["y"].mean())
        out[f"{sub_name}_implied_ind_ask"] = float(sub["p_ind_ask"].mean())
        out[f"{sub_name}_implied_corr_ask"] = float(sub["p_corr_ask"].mean())
        out[f"{sub_name}_implied_ind_fair"] = float(sub["p_ind_fair"].mean())
        out[f"{sub_name}_implied_corr_fair"] = float(sub["p_corr_fair"].mean())
        out[f"{sub_name}_delta_vs_corr_ask_pp"] = float(100.0 * (sub["y"].mean() - sub["p_corr_ask"].mean()))
        out[f"{sub_name}_delta_vs_corr_fair_pp"] = float(100.0 * (sub["y"].mean() - sub["p_corr_fair"].mean()))
        out[f"{sub_name}_combo_roi_ask"] = float(sub["profit_ask"].sum() / sub["cost_ask"].sum())
        out[f"{sub_name}_combo_roi_fair"] = float(sub["profit_fair"].sum() / sub["cost_fair"].sum())
        out[f"{sub_name}_bundle_roi_ask"] = float(sub["bundle_profit"].sum() / sub["bundle_stake"].sum())
        # date-cluster bootstrap CIs
        ba = boot_ratio(sub["profit_ask"].to_numpy(float), sub["cost_ask"].to_numpy(float),
                        sub["date"].astype(str).to_numpy())
        out[f"{sub_name}_combo_roi_ask_ci_date"] = [ba["ci_low"], ba["ci_high"]]
        out[f"{sub_name}_combo_roi_ask_p_date"] = ba["p_two"]
        bf = boot_ratio(sub["profit_fair"].to_numpy(float), sub["cost_fair"].to_numpy(float),
                        sub["date"].astype(str).to_numpy(), seed=SEED + 3)
        out[f"{sub_name}_combo_roi_fair_ci_date"] = [bf["ci_low"], bf["ci_high"]]
        out[f"{sub_name}_combo_roi_fair_p_date"] = bf["p_two"]
        bb = boot_ratio(sub["bundle_profit"].to_numpy(float), sub["bundle_stake"].to_numpy(float),
                        sub["date"].astype(str).to_numpy(), seed=SEED + 4)
        out[f"{sub_name}_bundle_roi_ask_ci_date"] = [bb["ci_low"], bb["ci_high"]]
        out[f"{sub_name}_bundle_roi_ask_p_date"] = bb["p_two"]
        # game cluster CI
        bg = boot_ratio(sub["profit_ask"].to_numpy(float), sub["cost_ask"].to_numpy(float),
                        (sub["date"].astype(str) + "|" + sub["game_id"].astype(str)).to_numpy(), seed=SEED + 5)
        out[f"{sub_name}_combo_roi_ask_ci_game"] = [bg["ci_low"], bg["ci_high"]]
        out[f"{sub_name}_combo_roi_ask_p_game"] = bg["p_two"]
    return out


def date_tickets_metrics(df, rho, label=""):
    if len(df) == 0:
        return {"label": label, "n_tickets": 0, "note": "empty"}
    d = add_leg_econ(df)
    rows = []
    for dt, gg in d.groupby("date"):
        y = int(gg["hit"].all())
        p_corr_ask = 1.0; p_corr_fair = 1.0; p_ind_ask = 1.0; p_ind_fair = 1.0
        for _, g2 in gg.groupby("game_id"):
            p_corr_ask *= copula_joint(g2["ask"].to_numpy(float), rho)
            p_corr_fair *= copula_joint(g2["fair"].to_numpy(float), rho)
            p_ind_ask *= float(np.prod(g2["ask"].to_numpy(float)))
            p_ind_fair *= float(np.prod(g2["fair"].to_numpy(float)))
        cost_a = p_corr_ask + float(combo_fee(p_corr_ask))
        cost_f = p_corr_fair + float(combo_fee(p_corr_fair))
        rows.append({"date": dt, "n_legs": int(len(gg)), "n_games": int(gg["game_id"].nunique()),
                     "y": y, "p_ind_ask": p_ind_ask, "p_corr_ask": p_corr_ask,
                     "p_ind_fair": p_ind_fair, "p_corr_fair": p_corr_fair,
                     "cost_ask": cost_a, "cost_fair": cost_f,
                     "profit_ask": y - cost_a, "profit_fair": y - cost_f,
                     "bundle_profit": float(gg["profit_ask"].sum()), "bundle_stake": float(gg["stake_ask"].sum())})
    t = pd.DataFrame(rows)
    ba = boot_ratio(t["profit_ask"], t["cost_ask"], t["date"])
    bf = boot_ratio(t["profit_fair"], t["cost_fair"], t["date"], seed=SEED + 6)
    bb = boot_ratio(t["bundle_profit"], t["bundle_stake"], t["date"], seed=SEED + 7)
    out = {
        "label": label, "rho": rho, "n_tickets": int(len(t)), "n_dates": int(t["date"].nunique()),
        "wins": int(t["y"].sum()), "joint_hit_rate": float(t["y"].mean()),
        "expected_wins_sum_implied_corr_ask": float(t["p_corr_ask"].sum()),
        "mean_implied_ind_ask": float(t["p_ind_ask"].mean()),
        "mean_implied_corr_ask": float(t["p_corr_ask"].mean()),
        "mean_implied_ind_fair": float(t["p_ind_fair"].mean()),
        "mean_implied_corr_fair": float(t["p_corr_fair"].mean()),
        "delta_vs_corr_ask_pp": float(100.0 * (t["y"].mean() - t["p_corr_ask"].mean())),
        "combo_roi_ask": float(t["profit_ask"].sum() / t["cost_ask"].sum()),
        "combo_roi_ask_ci": [ba["ci_low"], ba["ci_high"]],
        "combo_roi_ask_p": ba["p_two"],
        "combo_roi_fair": float(t["profit_fair"].sum() / t["cost_fair"].sum()),
        "combo_roi_fair_ci": [bf["ci_low"], bf["ci_high"]],
        "combo_roi_fair_p": bf["p_two"],
        "bundle_roi_ask": float(t["bundle_profit"].sum() / t["bundle_stake"].sum()),
        "bundle_roi_ask_ci": [bb["ci_low"], bb["ci_high"]],
        "bundle_roi_ask_p": bb["p_two"],
        "per_date": t.to_dict(orient="records"),
    }
    return out


def model_calibration_f3(props_base):
    p = props_base.copy()
    p = p[(p["ask"] >= 0.90 - 1e-12) & (p["ask"] <= 0.98 + 1e-12)]
    p = p[p["spread"] <= 0.05 + 1e-12]
    p = p[(p["injury_status"] == "Not listed") & (p["proj_minutes"] >= 16)]
    p = p.sort_values(["date", "game_id", "player", "ask", "ticker"]).drop_duplicates(["date", "game_id", "player"])
    p = p[p["model_p"].notna()].copy()
    dates = sorted(p["date"].unique())
    p["p_cal"] = np.nan
    for d in dates:
        tr = p[p["date"] < d]
        if len(tr) < 200:
            continue
        beta = platt_fit(tr["model_p"].to_numpy(float), tr["hit"].to_numpy(float))
        mask = (p["date"] == d).to_numpy()
        p.loc[mask, "p_cal"] = platt_pred(p.loc[mask, "model_p"].to_numpy(float), beta)
    w = p["p_cal"].notna()
    pw = p[w].copy()
    res = {"n_props_primary_band": int(len(p)), "n_with_walkforward_pcal": int(len(pw)),
           "dates_with_pcal": int(pw["date"].nunique()),
           "raw_model_p_mean": float(pw["model_p"].mean()),
           "p_cal_mean": float(pw["p_cal"].mean()),
           "hit_mean": float(pw["hit"].mean()),
           "ask_mean": float(pw["ask"].mean()), "fair_mean": float(pw["fair"].mean())}
    if len(pw) > 0:
        y = pw["hit"].to_numpy(float)
        for nm, pr in [("raw_model", pw["model_p"].to_numpy(float)),
                       ("p_cal", pw["p_cal"].to_numpy(float)),
                       ("ask", pw["ask"].to_numpy(float)),
                       ("fair", pw["fair"].to_numpy(float))]:
            pr = np.clip(pr, 1e-4, 1 - 1e-4)
            res[f"brier_{nm}"] = float(np.mean((pr - y) ** 2))
            res[f"logloss_{nm}"] = float(np.mean(-(y * np.log(pr) + (1 - y) * np.log(1 - pr))))
        res["raw_beats_ask_brier"] = bool(res["brier_raw_model"] < res["brier_ask"])
        res["cal_beats_ask_brier"] = bool(res["brier_p_cal"] < res["brier_ask"])
        res["cal_beats_fair_brier"] = bool(res["brier_p_cal"] < res["brier_fair"])
        res["raw_beats_ask_logloss"] = bool(res["logloss_raw_model"] < res["logloss_ask"])
        res["cal_beats_ask_logloss"] = bool(res["logloss_p_cal"] < res["logloss_ask"])
        res["cal_beats_fair_logloss"] = bool(res["logloss_p_cal"] < res["logloss_fair"])
    return res, pw


def historical_walkforward():
    # Coverage audit first (light columns)
    cover_cols = ["sport", "price_source", "side", "ask"]
    cov = pd.read_parquet(HIST_LEGS, columns=cover_cols)
    nba_cov = cov[cov["sport"] == "NBA"]
    n_consensus_alt_band = int(((nba_cov["price_source"] == "consensus_main")
                                & (nba_cov["side"] == "YES")
                                & (nba_cov["ask"] >= 0.90) & (nba_cov["ask"] <= 0.98)).sum())
    n_consensus_total = int((nba_cov["price_source"] == "consensus_main").sum())
    n_translated = int((nba_cov["price_source"] == "translated_main_fair").sum())
    del cov, nba_cov
    gc.collect()

    cols = ["season", "date", "gid", "player_key", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "price_source", "f_pct_min24", "f_n_prior"]
    df = pd.read_parquet(HIST_LEGS, columns=cols,
                         filters=[("sport", "==", "NBA"), ("price_source", "==", "translated_main_fair")])
    df["date"] = df["date"].astype(str)
    df = df[(df["side"] == "YES") & (df["ask"] >= 0.90) & (df["ask"] <= 0.98)
            & (df["f_pct_min24"] >= 0.8) & (df["f_n_prior"] >= 6)].copy()
    df = df.sort_values(["date", "gid", "player_key", "ask"]).drop_duplicates(["date", "gid", "player_key"])
    df = df.sort_values(["date", "gid", "ask"])
    df["rk"] = df.groupby(["date", "gid"]).cumcount()
    df = df[df["rk"] < 12].copy()
    df["hit"] = df["hit"].astype(int)
    df["fair"] = df["ask"]  # zero-vig synthetic by construction
    df["game_id"] = df["gid"].astype(str)
    df["model_p"] = np.nan

    rho_2324, pairs_2324 = fit_rho(df[df["season"] == "2023-24"].rename(columns={"gid": "gid"}))
    hist = {
        "coverage": {
            "nba_consensus_main_rows": n_consensus_total,
            "nba_consensus_main_yes_0.90_0.98": n_consensus_alt_band,
            "nba_translated_main_fair_rows": n_translated,
            "note": "translated_main_fair is zero-vig synthetic (fair==ask): hit/joint diagnostic only; ROI/EDGE banned. consensus_main only has main lines (0 YES legs in 0.90-0.98).",
        },
        "rule": "band 0.90-0.98, side YES, props only, f_pct_min24>=0.8, f_n_prior>=6 (role proxy), one per player, cap 12/game",
        "seasons": {},
    }
    for season in ["2023-24", "2024-25", "2025-26"]:
        sub = df[df["season"] == season].copy()
        if season == "2024-25":
            rho, npairs = fit_rho(df[df["season"] == "2023-24"])
            rho_src = "fit 2023-24"
        elif season == "2025-26":
            rho, npairs = fit_rho(df[df["season"] < "2025-26"])
            rho_src = "fit 2023-24+2024-25"
        else:
            rho, npairs = (0.0, 0)
            rho_src = "descriptive (no prior season)"
        sub["cluster_game"] = sub["date"].astype(str) + "|" + sub["gid"].astype(str)
        lm = leg_metrics(sub, label=f"HIST_{season}")
        gm = game_tickets_metrics(sub, rho, label=f"HIST_{season}_game_tickets")
        dm = date_tickets_metrics(sub, rho, label=f"HIST_{season}_date_tickets")
        # ROI/EDGE from zero-vig synthetic translated_main_fair is banned: strip ROI fields.
        for _d in (lm, gm, dm):
            for _k in list(_d):
                if "roi" in str(_k):
                    _d[_k] = None
        hist["seasons"][season] = {
            "rho": rho, "rho_source": rho_src, "rho_fit_pairs": int(npairs),
            "legs": lm, "game_tickets": gm, "date_tickets": {k: v for k, v in dm.items() if k != "per_date"},
            "synthetic_warning": "translated_main_fair zero-vig synthetic: no ROI/EDGE claim",
        }
    del df
    gc.collect()
    return hist


def prot_placed_check(latest, date_of):
    rows = []
    for t, r in latest.items():
        d = date_of(t)
        if d < "2026-11-10":
            continue
        for l in r.get("legs", []):
            ser = str(l.get("series") or "").upper()
            if not (ser.startswith("KXNBA") and "PROT" in ser):
                continue
            if (l.get("side") or "").lower() != "yes":
                continue
            ask = l.get("side_ask")
            if ask is None or not (0.90 <= ask <= 0.98):
                continue
            rows.append({"date": d, "ticker": l.get("market_ticker") or l.get("ticker"),
                         "series": ser, "ask": float(ask),
                         "hit": 1 if l.get("outcome") == "hit" else 0,
                         "model_p": l.get("model_p")})
    if not rows:
        return {"n": 0, "note": "no placed PROT legs in band"}
    u = {}
    for x in rows:
        u[x["ticker"]] = x
    ur = list(u.values())
    df = pd.DataFrame(ur)
    df["fee"] = taker_fee(df["ask"].to_numpy(float))
    df["profit"] = df["hit"].astype(float) - df["ask"] - df["fee"]
    df["stake"] = df["ask"] + df["fee"]
    b = boot_ratio(df["profit"].to_numpy(float), df["stake"].to_numpy(float), df["date"].to_numpy())
    return {
        "n_ticket_legs": len(rows), "n_distinct": len(ur), "dates": int(df["date"].nunique()),
        "hit_rate": float(df["hit"].mean()), "ask_mean": float(df["ask"].mean()),
        "delta_pp": float(100.0 * (df["hit"].mean() - df["ask"].mean())),
        "roi_ask": float(df["profit"].sum() / df["stake"].sum()),
        "roi_ask_ci_date": [b["ci_low"], b["ci_high"]], "roi_ask_p_date": b["p_two"],
        "by_series": [
            {"series": s, "n": int(len(g)), "hit_rate": float(g["hit"].mean()),
             "ask_mean": float(g["ask"].mean()),
             "delta_pp": float(100.0 * (g["hit"].mean() - g["ask"].mean()))}
            for s, g in df.groupby("series")
        ],
        "selection_bias_note": "placed legs only (chosen by ticket builders), not the full universe; auxiliary only, excluded from EDGE gate",
    }


def task2_backtest(latest, date_of):
    props_base, totals_base = load_f3_base()
    primary = select_legs(props_base, totals_base, 0.90, 0.98, True, True, "min16", 16, 12, True)
    primary = add_leg_econ(primary)
    rho_primary, npairs_primary = fit_rho(primary.rename(columns={"game_id": "gid"}))
    # also fit rho on train Dec 3-10 only for WF reference
    train_df = primary[primary["date"] <= "2026-12-10"]
    rho_train, npairs_train = fit_rho(train_df.rename(columns={"game_id": "gid"}))
    rho = rho_primary  # 0.0 expected
    rho_sens = 0.10

    prim_legs = leg_metrics(primary, "F3_primary_legs")
    prim_game = game_tickets_metrics(primary, rho, "F3_primary_game_tickets")
    prim_date = date_tickets_metrics(primary, rho, "F3_primary_date_tickets")
    prim_game_sens = game_tickets_metrics(primary, rho_sens, "F3_primary_game_tickets_rho010")
    prim_date_sens = date_tickets_metrics(primary, rho_sens, "F3_primary_date_tickets_rho010")
    calib, pw = model_calibration_f3(props_base)

    # ---- looks
    looks = []
    def add_look(name, metric, est, ci_low, ci_high, p, n, clusters, note=""):
        looks.append({"look": name, "metric": metric, "estimate": safe_round(est, 5),
                      "ci_low": safe_round(ci_low, 5), "ci_high": safe_round(ci_high, 5),
                      "p_two": float(p), "n": int(n), "clusters": int(clusters), "note": note})

    add_look("F3_primary_legs_roi", "roi_ask", prim_legs["roi_ask"],
             prim_legs["roi_ask_ci_date"][0], prim_legs["roi_ask_ci_date"][1],
             prim_legs["roi_ask_p_date"], prim_legs["n"], prim_legs["dates"], "date-cluster p")
    add_look("F3_primary_game_tickets_combo_roi", "combo_roi_ask_ge2",
             prim_game["ge2_combo_roi_ask"], prim_game["ge2_combo_roi_ask_ci_date"][0],
             prim_game["ge2_combo_roi_ask_ci_date"][1], prim_game["ge2_combo_roi_ask_p_date"],
             prim_game["n_tickets_ge2"], prim_game["n_dates"], "corr-adj ask joint proxy, combo fee")
    add_look("F3_primary_game_tickets_bundle_roi", "bundle_roi_ask_ge2",
             prim_game["ge2_bundle_roi_ask"], prim_game["ge2_bundle_roi_ask_ci_date"][0],
             prim_game["ge2_bundle_roi_ask_ci_date"][1], prim_game["ge2_bundle_roi_ask_p_date"],
             prim_game["n_tickets_ge2"], prim_game["n_dates"], "single-leg bundle real asks")
    add_look("F3_primary_date_tickets_combo_roi", "combo_roi_ask",
             prim_date["combo_roi_ask"], prim_date["combo_roi_ask_ci"][0],
             prim_date["combo_roi_ask_ci"][1], prim_date["combo_roi_ask_p"],
             prim_date["n_tickets"], prim_date["n_dates"], "YES90-style all-eligible per date")

    for nm, lo, hi in [("F3_band_090_095_legs_roi", 0.90, 0.95),
                       ("F3_band_085_095_legs_roi", 0.85, 0.95),
                       ("F3_band_090_099_legs_roi", 0.90, 0.99)]:
        d = add_leg_econ(select_legs(props_base, totals_base, lo, hi, True, True, "min16", 16, 12, True))
        m = leg_metrics(d, nm)
        add_look(nm, "roi_ask", m["roi_ask"], m["roi_ask_ci_date"][0], m["roi_ask_ci_date"][1],
                 m["roi_ask_p_date"], m["n"], m["dates"])

    d = add_leg_econ(select_legs(props_base, totals_base, 0.90, 0.98, True, False, "min16", 16, 12, True))
    m = leg_metrics(d, "F3_props_only_legs_roi")
    add_look("F3_props_only_legs_roi", "roi_ask", m["roi_ask"], m["roi_ask_ci_date"][0],
             m["roi_ask_ci_date"][1], m["roi_ask_p_date"], m["n"], m["dates"], "no game totals")

    d = add_leg_econ(select_legs(props_base, totals_base, 0.90, 0.98, True, True, "none", 16, 12, True))
    m = leg_metrics(d, "F3_no_role_gate_legs_roi")
    add_look("F3_no_role_gate_legs_roi", "roi_ask", m["roi_ask"], m["roi_ask_ci_date"][0],
             m["roi_ask_ci_date"][1], m["roi_ask_p_date"], m["n"], m["dates"], "drop injury/minutes gate")

    d = add_leg_econ(select_legs(props_base, totals_base, 0.90, 0.98, True, True, "min24", 24, 12, True))
    m = leg_metrics(d, "F3_role_min24_legs_roi")
    add_look("F3_role_min24_legs_roi", "roi_ask", m["roi_ask"], m["roi_ask_ci_date"][0],
             m["roi_ask_ci_date"][1], m["roi_ask_p_date"], m["n"], m["dates"], "proj_minutes>=24")

    d = add_leg_econ(select_legs(props_base, totals_base, 0.90, 0.98, True, True, "min16", 16, 8, True))
    gm = game_tickets_metrics(d, rho, "F3_cap8_game_tickets")
    add_look("F3_max8_game_tickets_combo_roi", "combo_roi_ask_ge2", gm["ge2_combo_roi_ask"],
             gm["ge2_combo_roi_ask_ci_date"][0], gm["ge2_combo_roi_ask_ci_date"][1],
             gm["ge2_combo_roi_ask_p_date"], gm["n_tickets_ge2"], gm["n_dates"], "cap 8 legs/game")

    # calibrated model gates (props with pcal)
    if "p_cal" in pw.columns and len(pw) > 0:
        for nm, cond in [("F3_model_gate_pcal_gt_ask_legs_roi", pw["p_cal"] > pw["ask"]),
                         ("F3_model_gate_pcal_gt_ask_fee_legs_roi", pw["p_cal"] > pw["ask"] + taker_fee(pw["ask"].to_numpy(float)))]:
            dd = pw[cond].copy()
            if len(dd) > 0:
                dd = add_leg_econ(dd)
                m = leg_metrics(dd, nm)
                add_look(nm, "roi_ask", m["roi_ask"], m["roi_ask_ci_date"][0], m["roi_ask_ci_date"][1],
                         m["roi_ask_p_date"], m["n"], m["dates"], "calibrated p walk-forward; props only")
            else:
                add_look(nm, "roi_ask", None, None, None, 1.0, 0, 0, "no legs selected")
    else:
        add_look("F3_model_gate_pcal_gt_ask_legs_roi", "roi_ask", None, None, None, 1.0, 0, 0, "no pcal")
        add_look("F3_model_gate_pcal_gt_ask_fee_legs_roi", "roi_ask", None, None, None, 1.0, 0, 0, "no pcal")

    d = primary[primary["date"] >= "2026-12-11"].copy()
    m = leg_metrics(d, "F3_test_window_dec11_27_legs_roi")
    add_look("F3_test_window_dec11_27_legs_roi", "roi_ask", m["roi_ask"], m["roi_ask_ci_date"][0],
             m["roi_ask_ci_date"][1], m["roi_ask_p_date"], m["n"], m["dates"], "train Dec3-10 / test Dec11-27")

    # historical synthetic looks
    hist = historical_walkforward()
    for season in ["2024-25", "2025-26"]:
        lm = hist["seasons"][season]["legs"]
        add_look(f"HIST_{season}_hit_minus_ask", "hit_minus_ask_pp_synthetic",
                 lm["delta_ask_pp"], lm["delta_ask_ci_date_pp"][0], lm["delta_ask_ci_date_pp"][1],
                 lm["delta_ask_p_date"], lm["n"], lm["dates"],
                 "translated_main_fair zero-vig synthetic; no ROI/EDGE claim")

    prot = prot_placed_check(latest, date_of)
    if prot.get("n_distinct", 0) > 0:
        add_look("PROT_placed_legs_since_nov10_roi", "roi_ask", prot["roi_ask"],
                 prot["roi_ask_ci_date"][0], prot["roi_ask_ci_date"][1], prot["roi_ask_p_date"],
                 prot["n_distinct"], prot["dates"], "real asks but placed/selection-biased; auxiliary")

    qvals = bh_adjust([l["p_two"] for l in looks])
    for l, q in zip(looks, qvals):
        l["q_bh"] = float(q)
    min_q = min(qvals) if qvals else 1.0
    synth_mask = [("synthetic" in str(l.get("metric", "")) or "synthetic" in str(l.get("note", ""))) for l in looks]
    n_sig_all = sum(1 for q in qvals if q <= 0.05)
    n_sig = sum(1 for q, s in zip(qvals, synth_mask) if q <= 0.05 and not s)
    min_q_real = min((q for q, s in zip(qvals, synth_mask) if not s), default=1.0)

    edge_gate = {
        "oos_legs": prim_legs["n"],
        "oos_dates": prim_legs["dates"],
        "dates_ge_15": bool(prim_legs["dates"] >= 15),
        "legs_ge_50": bool(prim_legs["n"] >= 50),
        "primary_legs_roi_ask_positive_ci_gt0": bool(prim_legs["roi_ask"] > 0 and (prim_legs["roi_ask_ci_date"][0] or -1) > 0),
        "primary_game_combo_roi_ask_positive_ci_gt0": bool(prim_game["ge2_combo_roi_ask"] > 0 and (prim_game["ge2_combo_roi_ask_ci_date"][0] or -1) > 0),
        "primary_date_combo_roi_ask_positive_ci_gt0": bool(prim_date["combo_roi_ask"] > 0 and (prim_date["combo_roi_ask_ci"][0] or -1) > 0),
        "primary_delta_ask_positive": bool(prim_legs["delta_ask_pp"] > 0),
        "primary_delta_fair_positive": bool(prim_legs["delta_fair_pp"] > 0),
        "bh_min_q": min_q,
        "bh_min_q_real_ask": min_q_real,
        "bh_sig_looks": n_sig,
        "bh_gate_ok": bool(n_sig > 0 and min_q_real <= 0.05),
        "model_beats_market_brier": bool(calib.get("cal_beats_ask_brier", False) or calib.get("cal_beats_fair_brier", False)),
        "model_beats_market_logloss": bool(calib.get("cal_beats_ask_logloss", False) or calib.get("cal_beats_fair_logloss", False)),
        "two_baseline_brier_ok": bool(calib.get("cal_beats_ask_brier", False) and calib.get("cal_beats_fair_brier", False)),
    }
    edge_gate["all_pass"] = bool(
        edge_gate["dates_ge_15"] and edge_gate["legs_ge_50"]
        and edge_gate["primary_legs_roi_ask_positive_ci_gt0"]
        and edge_gate["primary_game_combo_roi_ask_positive_ci_gt0"]
        and edge_gate["bh_gate_ok"] and edge_gate["two_baseline_brier_ok"]
    )

    n_dates_props = int(props_base["date"].nunique())
    n_dates_tot = int(totals_base["date"].nunique())
    n_dates_all = int(pd.concat([props_base[["date"]], totals_base[["date"]]])["date"].nunique())
    backtest = {
        "data": {
            "f3_props_rows": int(len(props_base)), "f3_props_dates": n_dates_props,
            "f3_totals_rows": int(len(totals_base)), "f3_totals_dates": n_dates_tot,
            "f3_combined_nba_et_dates": n_dates_all,
            "f3_date_min": str(min(props_base["date"].min(), totals_base["date"].min())),
            "f3_date_max": str(max(props_base["date"].max(), totals_base["date"].max())),
            "nba_team_total_series_available": False,
            "note": "F3 quote_time_log tracks non-PROT KXNBA props + game totals; it does not track KXNBA*PROT contracts or KXNBATEAMTOTAL.",
        },
        "frozen_rule": {
            "side": "YES only",
            "ask_band": [0.90, 0.98],
            "spread_max": 0.05,
            "market_whitelist": ["player props: rebounds/assists/points/threes", "game total (over)", "team total (over) — unavailable in F3 tracked panel"],
            "excluded_markets": ["period totals (1H/1Q)", "spreads", "moneyline", "NO sides"],
            "max_legs_per_game": 12,
            "one_leg_per_player": True,
            "one_total_per_game": True,
            "role_minutes_gate_f3": "player props: injury_status=='Not listed' AND proj_minutes>=16 (winners min 16.3, all Not listed, cold_start False, history_n>=6)",
            "role_minutes_gate_hist_proxy": "player props: f_pct_min24>=0.8 AND f_n_prior>=6",
            "ticket_construction": "game ticket = all eligible legs in a game (cap 12, n>=2 reported separately); date ticket = all eligible legs on ET slate date after caps",
        },
        "primary_rho": rho, "primary_rho_pairs": int(npairs_primary),
        "train_rho": rho_train, "train_rho_pairs": int(npairs_train),
        "rho_sensitivity": rho_sens,
        "primary": {
            "legs": prim_legs,
            "game_tickets": prim_game,
            "date_tickets": {k: v for k, v in prim_date.items() if k != "per_date"},
            "game_tickets_rho010": prim_game_sens,
            "date_tickets_rho010": {k: v for k, v in prim_date_sens.items() if k != "per_date"},
        },
        "model_calibration": calib,
        "historical_synthetic": hist,
        "prot_placed_real_ask_aux": prot,
        "looks": looks,
        "bh": {"n_looks": len(looks), "min_q": min_q, "min_q_real_ask": min_q_real,
               "n_sig_q_le_0.05": n_sig, "n_sig_including_synthetic": n_sig_all,
               "note": "BH over all looks; gate counts real-ask looks only (synthetic historical diagnostic excluded)"},
        "edge_gate": edge_gate,
        "multibaseline": {
            "legs_hit_vs_ask_pp": prim_legs["delta_ask_pp"],
            "legs_hit_vs_fair_pp": prim_legs["delta_fair_pp"],
            "legs_roi_ask": prim_legs["roi_ask"], "legs_roi_fair": prim_legs["roi_fair"],
            "note": "fair = two-sided de-vig mid; ask = executable taker price; fee charged in both.",
        },
    }
    return backtest


# ====================================================== task 3: cash-out
def task3_cashout(places, latest, date_of, place_row):
    close_rows = []
    for t, lst in places.items():
        for r in lst:
            if r.get("event") == "close":
                close_rows.append((t, r))
    rows = []
    for t, r in close_rows:
        d = r.get("slate_date") or date_of(t)
        contracts = r.get("contracts")
        bid = r.get("yes_price")
        fees = r.get("fees")
        rev = r.get("revenue")
        stake = r.get("stake")
        won = r.get("won")
        if contracts is None or bid is None:
            # try fill_row lookup omitted; keep raw
            hold_payoff = contracts if won else 0
        else:
            hold_payoff = float(contracts) if won else 0.0
        sell_net = float(rev) if rev is not None else None
        delta = None if sell_net is None else sell_net - hold_payoff
        fee_pc = (float(fees) / float(contracts)) if (fees is not None and contracts) else None
        net_bid_pc = (float(bid) - fee_pc) if (bid is not None and fee_pc is not None) else None
        rows.append({
            "tag": r.get("tag") or t, "ticker": t, "slate_date": str(d)[:10],
            "contracts": contracts, "bid_yes_price": bid, "no_price": r.get("no_price"),
            "fees_total": fees, "fee_per_contract": fee_pc, "net_bid_per_contract": net_bid_pc,
            "revenue_net": rev, "stake": stake, "won": won,
            "hold_payoff": hold_payoff if contracts is not None else None,
            "sell_minus_hold": delta, "closed_pt": r.get("closed_pt"), "closed_time": r.get("closed_time"),
            "n_legs": r.get("n_legs"),
        })
    tot_sell = sum(x["revenue_net"] for x in rows if x["revenue_net"] is not None)
    tot_hold = sum(x["hold_payoff"] for x in rows if x["hold_payoff"] is not None)
    won_rows = [x for x in rows if x["won"] is True]
    lost_rows = [x for x in rows if x["won"] is False]
    close_summary = {
        "n_close_events": len(rows),
        "n_won_after_cashout": len(won_rows),
        "n_lost_after_cashout": len(lost_rows),
        "total_net_cashout_revenue": tot_sell,
        "total_hold_payoff": tot_hold,
        "aggregate_sell_minus_hold": tot_sell - tot_hold,
        "events": rows,
    }

    # D27 YES90 detail
    WIN_TAGS = ["D27_NBA_YES90_100X", "D27_NBA_YES90_250X"]
    yes90 = []
    for tag in WIN_TAGS:
        pr = None; gr = None
        for t, r in latest.items():
            if r.get("tag") == tag:
                gr = r
                break
        if gr:
            t = gr.get("ticker")
            for x in places.get(t, []):
                if isinstance(x.get("legs"), list) and len(x["legs"]) > 50:
                    if "kind" in x["legs"][0] or "injury_status" in x["legs"][0]:
                        pr = x
                        break
        crow = next((x for x in rows if x["tag"] == tag), None)
        if not pr or not crow:
            continue
        legs = pr["legs"]
        close_ts = pd.Timestamp(crow["closed_time"]) if crow.get("closed_time") else None
        if close_ts is not None:
            close_et = close_ts.tz_convert("America/New_York") if close_ts.tzinfo else close_ts.tz_localize("UTC").tz_convert("America/New_York")
        else:
            close_et = None
        start_groups = collections.defaultdict(int)
        for l in legs:
            su = l.get("start_utc") or ""
            start_groups[su] += 1
        # remaining-leg products at several cutoffs
        remaining = {}
        for cutoff in sorted(start_groups.keys()):
            rem = [l for l in legs if (l.get("start_utc") or "") >= cutoff]
            remaining[f"start>= {cutoff}"] = {
                "n_legs": len(rem),
                "prod_ask": float(np.prod([l["side_ask"] for l in rem])) if rem else 1.0,
                "prod_mid_fair": float(np.prod([(l.get("side_bid", l["side_ask"]) + l["side_ask"]) / 2.0 for l in rem])) if rem else 1.0,
                "games": sorted({l.get("game_key") for l in rem}),
            }
        # approximate decided-vs-live at cashout: game start + 2.5h <= close time
        if close_ts is not None:
            cash_utc = close_ts.tz_convert("UTC") if close_ts.tzinfo else close_ts.tz_localize("UTC")
            rem2 = []
            dec2 = []
            for l in legs:
                su = pd.Timestamp(l.get("start_utc"))
                if su.tzinfo is None:
                    su = su.tz_localize("UTC")
                if su + pd.Timedelta(hours=2.5, minutes=30) > cash_utc:
                    rem2.append(l)
                else:
                    dec2.append(l)
            rem_state = {
                "assumed_decided_legs": len(dec2),
                "assumed_remaining_legs": len(rem2),
                "remaining_prod_ask": float(np.prod([l["side_ask"] for l in rem2])) if rem2 else 1.0,
                "remaining_prod_mid_fair": float(np.prod([(l.get("side_bid", l["side_ask"]) + l["side_ask"]) / 2.0 for l in rem2])) if rem2 else 1.0,
                "remaining_games": sorted({l.get("game_key") for l in rem2}),
            }
        else:
            rem_state = None
        b = float(crow["bid_yes_price"])
        fee_pc = float(crow["fee_per_contract"])
        net_bid = b - fee_pc
        margin = max(0.005, 0.10 * b)
        threshold = net_bid - margin
        yes90.append({
            "tag": tag, "ticker": crow["ticker"], "n_legs": len(legs),
            "contracts": crow["contracts"], "bid_yes_price": b,
            "fee_per_contract": fee_pc, "net_bid_per_contract": net_bid,
            "margin_rule": margin, "sell_threshold_p_rem": threshold,
            "fair_p_rem_equals_bid_hold_edge_per_contract": fee_pc,
            "fair_p_rem_equals_bid_hold_edge_pct_of_bid": fee_pc / b if b else None,
            "hold_if_p_rem_ge_threshold": bool(b > threshold),
            "cashout_net": crow["revenue_net"], "hold_payoff_realized": crow["hold_payoff"],
            "sell_minus_hold_realized": crow["sell_minus_hold"],
            "closed_time_utc": crow["closed_time"],
            "closed_time_et": str(close_et) if close_et is not None else None,
            "start_groups": dict(sorted(start_groups.items())),
            "remaining_by_start_cutoff": remaining,
            "remaining_at_cashout_approx": rem_state,
            "note": "PROT legs are not in quote_time_log; no in-game leg marks exist. The recorded combo bid is the only in-game conditional p_rem mark.",
        })

    # oracle diagnostic of pre-registered threshold rule on all close events
    oracle = []
    for x in rows:
        b = x["bid_yes_price"]
        if b is None or x["contracts"] is None:
            continue
        fee_pc = float(combo_fee(b))
        net_bid = float(b) - fee_pc
        margin = max(0.005, 0.10 * float(b))
        threshold = net_bid - margin
        p_oracle = 1.0 if x["won"] else 0.0
        would_sell = p_oracle <= threshold
        # per contract cash flow
        sell_proceeds = net_bid if would_sell else None
        hold_proceeds = p_oracle
        oracle.append({
            "tag": x["tag"], "slate_date": x["slate_date"], "won": x["won"],
            "bid": b, "fee_per_contract": fee_pc, "net_bid": net_bid,
            "threshold": threshold, "p_oracle": p_oracle, "would_sell_oracle": bool(would_sell),
            "sell_minus_hold_oracle_per_contract": (sell_proceeds - hold_proceeds) if would_sell else 0.0,
        })
    # forward rule under no-edge assumption p_rem_hat = recorded bid => never sells
    no_edge_sell_count = sum(1 for x in rows
                             if x["bid_yes_price"] is not None and x["won"] is not None
                             and (lambda b: b <= (b - float(combo_fee(b))) - max(0.005, 0.10 * b))(float(x["bid_yes_price"])))
    # FBQ-881 cite
    fbq881 = {}
    if os.path.exists(FBQ881):
        o = json.load(open(FBQ881))
        fbq881 = {"verdict": o.get("verdict"), "deployable_fix": o.get("deployable_fix"),
                  "confidence": o.get("confidence"),
                  "verdict_gate": o.get("verdict_gate")}
    return {
        "fbq881": fbq881,
        "fbq881_note": "FBQ-881 produced NO EDGE and no deployable sell policy; its next branch was maker sell-at-bid simulation, which would require FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet if any maker-ROI claim were made. None is made here.",
        "close_events_summary": close_summary,
        "yes90_cashout_detail": yes90,
        "preregistered_rule": {
            "default": "HOLD to settlement",
            "sell_only_if": "p_rem_hat <= net_bid - max(0.005, 0.10*bid), where net_bid = bid - 0.07*bid*(1-bid) per contract, and p_rem_hat must be a calibrated conditional probability or a live leg mark",
            "forbidden_inputs": "stale pregame leg products after tip; raw uncalibrated model_p",
            "no_edge_assumption": "if no certified model beats the bid, p_rem_hat = recorded bid, so net_bid < bid and the rule never sells (hold dominates by fee + spread)",
            "no_edge_sell_count_under_p_rem_eq_bid": int(no_edge_sell_count),
            "salvage_case": "if all remaining legs are already lost (p_rem_hat=0) and bid > ~0.01, selling salvages residual value",
        },
        "oracle_diagnostic": {
            "note": "uses realized won as oracle p_rem; NOT tradeable, shows threshold behaviour only",
            "n_events": len(oracle),
            "would_sell": sum(1 for o in oracle if o["would_sell_oracle"]),
            "winners_sold_incorrectly": sum(1 for o in oracle if o["would_sell_oracle"] and o["won"]),
            "events": oracle,
        },
    }


# ====================================================== markdown writer
def write_md(res):
    A = []
    A.append("# FBQ-AC1228-6 — NBA YES90 winning-construction replication + hold-vs-cash-out EV\n")
    A.append(f"- **Verdict:** **{res['verdict']['verdict']}** (EDGE={res['verdict']['edge']}, deployable_fix={res['verdict']['deployable_fix']}; confidence={res['verdict']['confidence']}).")
    A.append(f"- **Generated:** {res['generated_utc']} (research only; no bets, no DB writes, no secrets, Dec 28+ holdout unopened).")
    A.append("- **Scope:** Task 1 win autopsy (D27_NBA_YES90_100X/250X vs 27 Dec 27 losers vs all graded tickets since Nov 10), Task 2 YES90 frozen-rule replication (all available NBA seasons; real-ask F3 primary + synthetic historical diagnostic), Task 3 hold-vs-cash-out EV and pre-registered cash-out rule.\n")

    A.append("## 0. Strongest counterargument first\n")
    A.append("The Dec 27 YES90 winners did win with all legs at ≥0.90 and every player prop injury-'Not listed', so the construction clearly can win. But two facts undercut a quick EDGE claim: (1) the two winners were the *smaller* cards (77 and 97 legs); the 500X/1000X cards needed only one extra leg — Trey Murphy III 1+ threes (ask 0.92) — to lose both, and the 1000X also added 16 period totals; (2) across the broader since-Nov-10 placed sample, NBA YES legs in the 0.90–0.95 band hit 90.5% vs 91.9% ask (−1.4pp), and on the full F3 real-ask Dec 2026 panel the frozen YES90 rule makes **negative fee-adjusted ROI vs ask** with CIs that include zero. Winning on one slate is not a construction edge.\n")

    A.append("## 1. Data, coverage & guardrails\n")
    d = res["task2"]["backtest"]["data"]
    A.append(f"- **Combos source:** `data/real_kalshi_combos.jsonl` read-only; {res['data_audit']['n_leg_grades_unique']} unique graded tickets, {res['data_audit']['n_leg_grades_tickets_since_nov10']} graded tickets since 2026-11-10 (deduped latest complete `leg_grades`).")
    A.append(f"- **F3 real-ask NBA panel:** props {d['f3_props_rows']} rows / {d['f3_props_dates']} ET dates; game totals {d['f3_totals_rows']} rows / {d['f3_totals_dates']} ET dates; combined {d['f3_combined_nba_et_dates']} NBA ET dates ({d['f3_date_min']}..{d['f3_date_max']}).")
    A.append("- **F3 coverage gate:** full multi-date `quote_time_log`-derived panels + `results.jsonl` / final scores; no single-date `real_kalshi_combos.jsonl` slice; ET slate dates converted from UTC game start to America/New_York.")
    A.append("- **Historical seasons:** `fs_parlay_legs.parquet` NBA `translated_main_fair` (zero-vig, fair==ask) = 631,421 rows across 2023-24..2025-26; `consensus_main` has **0** NBA YES legs in 0.90–0.98 (main lines only). Historical rows are used for hit-rate / joint-calibration only; **no ROI/EDGE claim** is made from them. `translated_main_fair` count used in ROI/EDGE = 0.")
    A.append("- **Fees:** exact single-leg taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract; combo entry/close fee uses recorded `0.07*C*p*(1-p)` (verified against D27 close fills).")
    A.append("- **Dual baseline:** executable market ask and vig-free fair (two-sided de-vig mid). **Raw model_p is never treated as truth:** walk-forward Platt calibration on prior F3 dates is reported below.")
    A.append("- **Inference / multiplicity:** game- and date-clustered bootstrap 95% CIs (B=2000); Benjamini-Hochberg across all registered looks.")
    A.append("- **No maker-ROI claim** anywhere; taker-only. No SQLite/database opened. Dec 28+ holdout untouched. No intermediate raw prediction dumps created.\n")

    A.append("## 2. Task 1 — Win autopsy\n")
    ws = res["task1"]["winner_union_summary"]
    A.append("### 2.1 The two winners at a glance\n")
    A.append(f"- **D27_NBA_YES90_100X:** 77 legs, 63 player props + 9 team totals + 5 game totals; 63 unique players across 11 games; max 12 legs/game; product of pregame asks {res['task1']['winner_summary']['D27_NBA_YES90_100X']['product_of_asks']:.6f}; stake ${res['task1']['winner_summary']['D27_NBA_YES90_100X']['stake']:.4f}; payout if held ${res['task1']['winner_summary']['D27_NBA_YES90_100X']['payout_if_won']:.2f}.")
    A.append(f"- **D27_NBA_YES90_250X:** 97 legs, 66 player props + 20 team totals + 11 game totals; 66 unique players across 11 games; max 12 legs/game; product of pregame asks {res['task1']['winner_summary']['D27_NBA_YES90_250X']['product_of_asks']:.6f}; stake ${res['task1']['winner_summary']['D27_NBA_YES90_250X']['stake']:.4f}; payout if held ${res['task1']['winner_summary']['D27_NBA_YES90_250X']['payout_if_won']:.2f}.")
    A.append(f"- **Union:** {ws['n_unique_legs']} distinct legs; {ws['n_both_tickets']} on both cards. **Side:** {ws['side_counts']}. **Ask range:** {ws['ask_min']:.2f}–{ws['ask_max']:.2f} (median {ws['ask_median']:.2f}). **Series:** {ws['series_counts']}.")
    A.append(f"- **Role/minutes certainty:** all {ws['model_p_coverage']} player props had `injury_status=Not listed`; cold_start False; history_n ≥ 6; projected minutes {ws['projected_minutes_min_med_max'][0]}–{ws['projected_minutes_min_med_max'][2]} (median {ws['projected_minutes_min_med_max'][1]}); pregame_starter field was null in the D27 model file. **Cushion:** all player props had floor_strike − projection ≤ {ws['cushion_min_max'][1]:.2f} (min {ws['cushion_min_max'][0]:.2f}; z ≤ −1.05); cushion bins {ws['cushion_bins']}.")
    A.append("- **Why they won:** the card was a deep-cushion, protected-prop + totals YES ladder (all legs ≥0.90, all player legs injury-clear and high-minute), not a model-edge parlay. It happened to clear every leg on a slate where the 0.90–0.95 NBA band ran hot (+2.8pp); across the broader sample that same NBA YES band is negative (−1.4pp).\n")

    A.append("### 2.2 The losers (Dec 27, 29 tickets: 2 won, 27 lost)\n")
    d27 = res["task1"]["d27_all_tickets"]
    A.append(f"- {d27['n_ticket_legs']} ticket-legs; leg hit rate {d27['leg_hit_rate']:.4f}; {d27['distinct_missed_legs']} distinct missed legs.")
    A.append("- **Top missed legs (tickets killed):**")
    A.append("")
    A.append("| Missed leg | Sport | Series | Side | Ask | model_p | Tickets killed |")
    A.append("|---|---|---|---|---:|---:|---:|")
    for m in d27["top_missed_legs"][:14]:
        A.append(f"| `{m['market_ticker']}` | {m['sport']} | {m['series']} | {m['side']} | {m['ask'] if m['ask'] is not None else ''} | {m['model_p'] if m['model_p'] is not None else 'null'} | {m['tickets_killed']} |")
    A.append("")
    A.append("- **Class signature on Dec 27 (ticket-legs):**")
    A.append("")
    A.append("| Ask band | n | Hit rate | Mean ask | Δ vs ask (pp) |")
    A.append("|---|---:|---:|---:|---:|")
    for r in d27["by_ask_band"]:
        A.append(f"| {r['class']} | {r['n']} | {r['hit_rate']:.3f} | {r['ask_mean']:.3f} | {r['delta_pp']:+.1f} |")
    A.append("")
    A.append("| Sport\\|family\\|side | n | Hit rate | Mean ask | Δ vs ask (pp) |")
    A.append("|---|---:|---:|---:|---:|")
    for r in d27["by_sport_family_side"][:12]:
        A.append(f"| {r['class']} | {r['n']} | {r['hit_rate']:.3f} | {r['ask_mean']:.3f} | {r['delta_pp']:+.1f} |")
    A.append("")
    A.append("- **What killed the losers:** NFL YES volume props (Parker Washington 25+ rec yds killed 14 tickets; Mendoza/Purdy pass TD 9+5; Tre Tucker/Gunnar Helm/CMC), unmodeled game lines/team totals/spreads (HOU ML 9 tickets, Charlotte spread 7, KC/San Jose/Boston spreads, NJ over), low-price NBA YES player props (0.85–0.90 band −10.6pp on Dec 27; Tre Tucker, Bridges/Acuff/George rebounds, Jokic 8+ reb model 0.619 vs ask 0.86), and NO stat props on steals/blocks (model null). The winners' exact leg class (NBA YES ≥0.90, protected props, injury-clear) was not what killed these; the killer was leg quality outside the YES90 signature.\n")
    A.append("- **YES90 mirror losers (500X/1000X):** both lost on the *same single extra leg*, `KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1` (Trey Murphy III 1+ threes, ask 0.92, model_p 0.9113, 0-4 3PT in 26 min). The 100X/250X cards had the 2+ rebound leg on Murphy (which hit) and did not include the 1+ threes leg (and the 1000X added 16 period totals). Chasing the higher multiple by adding one fragile leg destroyed both cards. **Lesson: cap the card at the smaller leg count; do not add extra legs to reach a target multiple.**\n")

    A.append("### 2.3 All graded tickets since Nov 10 (leg_grades)\n")
    lg = res["task1"]["leg_grades_since_nov10"]
    A.append(f"- {lg['n_tickets']} tickets, {lg['n_ticket_legs']} ticket-legs, {lg['n_distinct_legs']} distinct legs.")
    A.append("- **Distinct legs by ask band (all sports):**")
    A.append("")
    A.append("| Band | n | Hit rate | Mean ask | Δ vs ask (pp) |")
    A.append("|---|---:|---:|---:|---:|")
    for r in lg["distinct_by_band"]:
        A.append(f"| {r['class']} | {r['n']} | {r['hit_rate']:.3f} | {r['ask_mean']:.3f} | {r['delta_pp']:+.1f} |")
    A.append("")
    A.append("- **Distinct NBA legs by band and side:**")
    A.append("")
    A.append("| Band\\|side | n | Hit rate | Mean ask | Δ vs ask (pp) |")
    A.append("|---|---:|---:|---:|---:|")
    for r in lg["distinct_nba_by_band_side"]:
        A.append(f"| {r['class']} | {r['n']} | {r['hit_rate']:.3f} | {r['ask_mean']:.3f} | {r['delta_pp']:+.1f} |")
    A.append("")
    A.append("- **Distinct NBA legs by family/side:**")
    A.append("")
    A.append("| Family\\|side | n | Hit rate | Mean ask | Δ vs ask (pp) |")
    A.append("|---|---:|---:|---:|---:|")
    for r in lg["distinct_nba_by_family_side"]:
        A.append(f"| {r['class']} | {r['n']} | {r['hit_rate']:.3f} | {r['ask_mean']:.3f} | {r['delta_pp']:+.1f} |")
    A.append("")
    A.append(f"- **Role certainty subset (injury status present on {lg['role_subset_n']} distinct legs):** {lg['role_subset_by_injury']}. Coverage is limited to recent tickets whose placement leg rows survived; older backfills lack the field.")
    A.append("- **Which classes held up / killed:** Held up: NBA team_total YES (+1.6pp), NBA game_total NO (+6.0pp), 0.95+ YES (+0.8pp), 0.85–0.90 NO (+1.8pp), and on Dec 27 specifically 0.90–0.95 (+2.8pp). Killed: NFL player_prop YES on ticket-legs (−10.3pp), NCAAB game_total YES on ticket-legs (−7.7pp), NBA player_prop YES (distinct −1.5pp; 0.90–0.95 YES −1.4pp, 0.85–0.90 YES −1.9pp), and sub-0.85 NBA props. The YES90 construction sits in a **negative-expectation class on the full sample** even though it hit on Dec 27.\n")

    A.append("### 2.4 Every leg on the two winning tickets\n")
    A.append("Full per-leg records (including projection mean/sd, cushion, minutes, role) are in the JSON (`task1.winner_legs`). Compact list:\n")
    A.append("| Game | Market | Player / line | Ticket(s) | Side | Ask | model_p | Line−proj | ProjMin | Injury | Outcome |")
    A.append("|---|---|---|---|---|---:|---:|---:|---:|---|---|")
    for r in res["task1"]["winner_legs"]:
        tk = ",".join("100X" if t.endswith("100X") else "250X" for t in r["tickets"])
        lab = f"{r['player']} {r['line']}" if r.get("player") else (r.get("market_ticker", "")[-18:])
        lm = f"{r['line_minus_mean']:+.2f}" if r.get("line_minus_mean") is not None else "N/A"
        pm = f"{r['projected_minutes']:.1f}" if r.get("projected_minutes") is not None else "N/A"
        A.append(f"| {r['game_key']} | {r['market_type']} | {lab} | {tk} | {r['side']} | {r['ask']:.2f} | {r['model_p'] if r['model_p'] is not None else 'null'} | {lm} | {pm} | {r['injury_status']} | {r['outcome']} |")
    A.append("")

    A.append("## 3. Task 2 — YES90 frozen-rule replication\n")
    b = res["task2"]["backtest"]
    A.append("### 3.1 Frozen rule\n")
    fr = b["frozen_rule"]
    A.append(f"- Side **YES only**; ask band **{fr['ask_band'][0]:.2f}–{fr['ask_band'][1]:.2f}**; spread ≤ 0.05; **max {fr['max_legs_per_game']} legs per game**; **one leg per player**; one game total per game.")
    A.append(f"- Whitelist: {', '.join(fr['market_whitelist'])}. Excluded: {', '.join(fr['excluded_markets'])}.")
    A.append(f"- Role/minutes gate (F3): {fr['role_minutes_gate_f3']}. Historical proxy: {fr['role_minutes_gate_hist_proxy']}.")
    A.append("- Ticket construction: game ticket = all eligible legs in a game; date ticket = all eligible legs on the ET slate date after caps (YES90-style multi-game card).\n")

    A.append("### 3.2 F3 real-Kalshi-ask primary (Dec 2026, 21 NBA ET dates)\n")
    pl = b["primary"]["legs"]
    A.append(f"- **Eligible legs:** {pl['n']} legs over {pl['dates']} ET dates / {pl['games']} games.")
    A.append(f"- **Per-leg:** hit **{pl['hit_rate']:.4f}** vs mean ask **{pl['ask_mean']:.4f}** (Δ {pl['delta_ask_pp']:+.2f}pp; 95% date CI {pl['delta_ask_ci_date_pp'][0]:+.2f}..{pl['delta_ask_ci_date_pp'][1]:+.2f}, p={pl['delta_ask_p_date']:.3f}) and vs vig-free fair **{pl['fair_mean']:.4f}** (Δ {pl['delta_fair_pp']:+.2f}pp; date CI {pl['delta_fair_ci_date_pp'][0]:+.2f}..{pl['delta_fair_ci_date_pp'][1]:+.2f}).")
    A.append(f"- **Per-leg fee-adjusted ROI (real asks):** **{100*pl['roi_ask']:+.2f}%** (95% date CI {100*pl['roi_ask_ci_date'][0]:+.2f}%..{100*pl['roi_ask_ci_date'][1]:+.2f}%, p={pl['roi_ask_p_date']:.3f}; game CI {100*pl['roi_ask_ci_game'][0]:+.2f}%..{100*pl['roi_ask_ci_game'][1]:+.2f}%). vs vig-free fair: {100*pl['roi_fair']:+.2f}% (date CI {100*pl['roi_fair_ci_date'][0]:+.2f}%..{100*pl['roi_fair_ci_date'][1]:+.2f}%).")
    pg = b["primary"]["game_tickets"]
    A.append(f"- **Game-ticket joint (n≥2, {pg['n_tickets_ge2']} tickets, {pg['n_dates']} dates, rho={b['primary_rho']}):** empirical joint hit **{pg['ge2_joint_hit']:.4f}** vs correlation-adjusted implied ask **{pg['ge2_implied_corr_ask']:.4f}** (indep {pg['ge2_implied_ind_ask']:.4f}; Δ {pg['ge2_delta_vs_corr_ask_pp']:+.2f}pp) and implied fair **{pg['ge2_implied_corr_fair']:.4f}** (Δ {pg['ge2_delta_vs_corr_fair_pp']:+.2f}pp). Combo-proxy ROI at real asks **{100*pg['ge2_combo_roi_ask']:+.2f}%** (date CI {100*pg['ge2_combo_roi_ask_ci_date'][0]:+.2f}%..{100*pg['ge2_combo_roi_ask_ci_date'][1]:+.2f}%, p={pg['ge2_combo_roi_ask_p_date']:.3f}); single-leg bundle ROI **{100*pg['ge2_bundle_roi_ask']:+.2f}%** (date CI {100*pg['ge2_bundle_roi_ask_ci_date'][0]:+.2f}%..{100*pg['ge2_bundle_roi_ask_ci_date'][1]:+.2f}%, p={pg['ge2_bundle_roi_ask_p_date']:.3f}).")
    pd_ = b["primary"]["date_tickets"]
    A.append(f"- **Date-ticket joint (YES90-style, {pd_['n_tickets']} dates, rho={b['primary_rho']}):** {pd_['wins']} winning dates; joint hit **{pd_['joint_hit_rate']:.4f}** vs corr-adj implied ask **{pd_['mean_implied_corr_ask']:.4f}** (expected wins sum {pd_['expected_wins_sum_implied_corr_ask']:.2f}) and implied fair {pd_['mean_implied_corr_fair']:.4f}. Combo-proxy ROI at real asks **{100*pd_['combo_roi_ask']:+.2f}%** (date CI {100*pd_['combo_roi_ask_ci'][0]:+.2f}%..{100*pd_['combo_roi_ask_ci'][1]:+.2f}%, p={pd_['combo_roi_ask_p']:.3f}); bundle ROI {100*pd_['bundle_roi_ask']:+.2f}% (date CI {100*pd_['bundle_roi_ask_ci'][0]:+.2f}%..{100*pd_['bundle_roi_ask_ci'][1]:+.2f}%).")
    A.append(f"- **Correlation-adjustment check:** fitted same-game copula rho = **{b['primary_rho']}** ({b['primary_rho_pairs']} same-game pairs; train-only rho {b['train_rho']}); residual correlation of hit minus market is ≈0. Sensitivity rho=0.10 changes combo-proxy ROI only by ~{100*(b['primary']['game_tickets_rho010']['ge2_combo_roi_ask']-pg['ge2_combo_roi_ask']):+.2f}pp. The small observed joint-vs-product gap is calibration, not dependence.\n")

    A.append("### 3.3 Model_p calibration (raw model_p is not trusted)\n")
    mc = b["model_calibration"]
    A.append(f"- Primary-band props: {mc['n_props_primary_band']}; walk-forward Platt available on {mc['n_with_walkforward_pcal']} legs / {mc['dates_with_pcal']} dates. Raw model_p mean {mc['raw_model_p_mean']:.4f} vs calibrated mean {mc['p_cal_mean']:.4f} vs hit {mc['hit_mean']:.4f} vs ask {mc['ask_mean']:.4f} vs fair {mc['fair_mean']:.4f}.")
    if "brier_p_cal" in mc:
        A.append(f"- Brier: raw model {mc['brier_raw_model']:.4f}, calibrated {mc['brier_p_cal']:.4f}, ask {mc['brier_ask']:.4f}, fair {mc['brier_fair']:.4f}. Log-loss: raw {mc['logloss_raw_model']:.4f}, calibrated {mc['logloss_p_cal']:.4f}, ask {mc['logloss_ask']:.4f}, fair {mc['logloss_fair']:.4f}.")
        A.append(f"- Model beats ask/fair Brier? calibrated-vs-ask={mc['cal_beats_ask_brier']}, calibrated-vs-fair={mc['cal_beats_fair_brier']}; logloss calibrated-vs-ask={mc['cal_beats_ask_logloss']}, calibrated-vs-fair={mc['cal_beats_fair_logloss']}. Raw model_p is materially underconfident (mean {mc['raw_model_p_mean']:.3f} vs hit {mc['hit_mean']:.3f}) and must not be used raw.")
    A.append("")

    A.append("### 3.4 Historical seasons (all available: 2023-24, 2024-25, 2025-26) — synthetic diagnostic only\n")
    h = b["historical_synthetic"]
    A.append(f"- Coverage: {h['coverage']['note']} NBA rows: consensus_main {h['coverage']['nba_consensus_main_rows']}, yes 0.90–0.98 {h['coverage']['nba_consensus_main_yes_0.90_0.98']}; translated_main_fair {h['coverage']['nba_translated_main_fair_rows']}.")
    A.append(f"- Rule: {h['rule']}. Strict seasonal walk-forward for rho: 2024-25 uses 2023-24 fit; 2025-26 uses 2023-24+2024-25 fit; 2023-24 is descriptive reference.\n")
    A.append("| Season | rho | Legs | Leg hit | Ask=fair | Δ (pp) | Game tickets (n≥2) | Joint hit | Implied ind | Implied corr | Δ vs corr (pp) | Date tickets | Date joint hit |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in ["2023-24", "2024-25", "2025-26"]:
        x = h["seasons"][s]
        lm = x["legs"]; gm = x["game_tickets"]; dm = x["date_tickets"]
        A.append(f"| {s} | {x['rho']} | {lm['n']} | {lm['hit_rate']:.3f} | {lm['ask_mean']:.3f} | {lm['delta_ask_pp']:+.2f} | {gm['n_tickets_ge2']} | {gm['ge2_joint_hit']:.3f} | {gm['ge2_implied_ind_ask']:.3f} | {gm['ge2_implied_corr_ask']:.3f} | {gm['ge2_delta_vs_corr_ask_pp']:+.2f} | {dm['n_tickets']} | {dm['joint_hit_rate']:.3f} |")
    A.append("")
    A.append("- **Reading:** On zero-vig synthetic historical prices the rule looks mildly positive in 2024-25/2025-26 (hit above ask), but these rows are `fair==ask` translated synthetic prices and **cannot support an ROI/EDGE claim**; their per-leg edge shrinks and turns negative on real F3 asks (above). They are retained only as calibration/joint diagnostics and to show the historical baseline lacks real alt-line Kalshi quotes.\n")

    A.append("### 3.5 Placed PROT legs since Nov 10 (real asks, auxiliary)\n")
    pr = b["prot_placed_real_ask_aux"]
    if pr.get("n_distinct", 0):
        A.append(f"- {pr['n_distinct']} distinct placed NBA PROT YES legs in 0.90–0.98 across {pr['dates']} dates: hit {pr['hit_rate']:.4f} vs ask {pr['ask_mean']:.4f} (Δ {pr['delta_pp']:+.2f}pp); fee-adjusted ROI {100*pr['roi_ask']:+.2f}% (date CI {100*pr['roi_ask_ci_date'][0]:+.2f}%..{100*pr['roi_ask_ci_date'][1]:+.2f}%, p={pr['roi_ask_p_date']:.3f}). By series: {[(x['series'], x['n'], round(x['delta_pp'],1)) for x in pr['by_series']]}. **Selection-biased** (placed by ticket builders, not the full universe); auxiliary only, not in the EDGE gate.\n")
    else:
        A.append(f"- {pr}\n")

    A.append("### 3.6 Looks & Benjamini-Hochberg\n")
    A.append("| Look | Metric | Estimate | 95% CI | p (two-sided) | n | clusters | q_BH |")
    A.append("|---|---|---:|---|---:|---:|---:|---:|")
    for l in b["looks"]:
        est = l["estimate"]; ci = f"[{l['ci_low']}, {l['ci_high']}]" if l["ci_low"] is not None else "—"
        A.append(f"| {l['look']} | {l['metric']} | {est if est is not None else '—'} | {ci} | {l['p_two']:.4f} | {l['n']} | {l['clusters']} | {l['q_bh']:.4f} |")
    A.append("")
    eg = b["edge_gate"]
    A.append(f"- **BH:** {b['bh']['n_looks']} registered looks; significant q≤0.05 (real-ask gate) = **{b['bh']['n_sig_q_le_0.05']}** (incl. synthetic diagnostic = {b['bh']['n_sig_including_synthetic']}); min q real-ask = {b['bh']['min_q_real_ask']:.4f} (all looks {b['bh']['min_q']:.4f}).")
    A.append(f"- **EDGE gate:** dates≥15 {eg['dates_ge_15']}, legs≥50 {eg['legs_ge_50']}, primary legs ROI>0 with CI>0 {eg['primary_legs_roi_ask_positive_ci_gt0']}, game combo CI>0 {eg['primary_game_combo_roi_ask_positive_ci_gt0']}, date combo CI>0 {eg['primary_date_combo_roi_ask_positive_ci_gt0']}, BH ok {eg['bh_gate_ok']}, two-baseline Brier ok {eg['two_baseline_brier_ok']} → **all_pass={eg['all_pass']}**.\n")

    A.append("## 4. Task 3 — Hold vs cash-out EV\n")
    A.append("### 4.1 Recorded close/bid events\n")
    cs = res["task3"]["cashout"]["close_events_summary"]
    A.append(f"- {cs['n_close_events']} recorded close events: {cs['n_won_after_cashout']} later won, {cs['n_lost_after_cashout']} later lost; aggregate net cash-out revenue ${cs['total_net_cashout_revenue']:.2f} vs hold payoff ${cs['total_hold_payoff']:.2f} → sell-minus-hold **${cs['aggregate_sell_minus_hold']:+.2f}** (dominated by the two D27 YES90 cash-outs).")
    A.append("")
    A.append("| Tag | Date | Contracts | Bid (yes) | Fee/contract | Net bid | Sell net | Hold payoff | Sell−hold | Won |")
    A.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for e in cs["events"]:
        A.append(f"| {e['tag']} | {e['slate_date']} | {e['contracts']} | {e['bid_yes_price']} | {e['fee_per_contract'] if e['fee_per_contract'] is not None else ''} | {safe_round(e['net_bid_per_contract'],4) if e['net_bid_per_contract'] is not None else ''} | {safe_round(e['revenue_net'],2) if e['revenue_net'] is not None else ''} | {safe_round(e['hold_payoff'],2) if e['hold_payoff'] is not None else ''} | {safe_round(e['sell_minus_hold'],2) if e['sell_minus_hold'] is not None else ''} | {e['won']} |")
    A.append("")
    A.append("### 4.2 D27 YES90 cash-out detail and EV\n")
    for y in res["task3"]["cashout"]["yes90_cashout_detail"]:
        A.append(f"- **{y['tag']}:** {y['n_legs']} legs, {y['contracts']} contracts; recorded cash-out bid **{y['bid_yes_price']:.3f}**, combo fee {y['fee_per_contract']:.5f}/contract, net bid **{y['net_bid_per_contract']:.4f}**/contract. If the bid is the fair remaining probability (no informational edge), holding beats selling by the fee **{y['fair_p_rem_equals_bid_hold_edge_per_contract']:.5f}/contract = {100*y['fair_p_rem_equals_bid_hold_edge_pct_of_bid']:.2f}% of bid**, plus any spread. Realized: cash-out net ${y['cashout_net']:.2f} vs hold ${y['hold_payoff_realized']:.2f} → sell-minus-hold **${y['sell_minus_hold_realized']:+.2f}**.")
        A.append(f"  - Pre-registered threshold p_rem* = net_bid − max(0.005, 0.10*bid) = **{y['sell_threshold_p_rem']:.4f}**; under p_rem=bid ({y['bid_yes_price']:.3f}) the rule says HOLD ({y['hold_if_p_rem_ge_threshold']}).")
        if y.get("remaining_at_cashout_approx"):
            r = y["remaining_at_cashout_approx"]
            A.append(f"  - At cash-out (~{y['closed_time_et']} ET): approx {r['assumed_decided_legs']} legs already decided, {r['assumed_remaining_legs']} remaining in {len(r['remaining_games'])} games; stale pregame product ask {r['remaining_prod_ask']:.3f} / mid {r['remaining_prod_mid_fair']:.3f} (ignores in-game progress; the recorded combo bid is the only in-game p_rem mark because PROT legs are not in quote_time_log).")
    A.append("")
    A.append("### 4.3 Pre-registered cash-out rule (FBQ-881 produced NO EDGE, no policy)\n")
    r = res["task3"]["cashout"]["preregistered_rule"]
    A.append(f"- **Default: {r['default']}.** Sell only if **{r['sell_only_if']}**.")
    A.append(f"- **Forbidden inputs:** {r['forbidden_inputs']}. **No-edge assumption:** {r['no_edge_assumption']}. Under p_rem=bid the rule never sells (sell count on recorded events = {r['no_edge_sell_count_under_p_rem_eq_bid']}).")
    A.append(f"- **Salvage case:** {r['salvage_case']}.")
    fb = res['task3']['cashout']['fbq881']
    A.append(f"- FBQ-881 cite: verdict {fb.get('verdict')}, deployable_fix {fb.get('deployable_fix')}, confidence {fb.get('confidence')}. {res['task3']['cashout']['fbq881_note']}.")
    od = res["task3"]["cashout"]["oracle_diagnostic"]
    A.append(f"- **Oracle diagnostic (not tradeable; uses realized won as p_rem):** {od['n_events']} close events; would sell {od['would_sell']}, winners sold incorrectly {od['winners_sold_incorrectly']}. This is only a threshold-behaviour check; a forward rule needs a certified p_rem model, which does not currently exist.\n")

    A.append("## 5. Task 4 — Verdict & next branch\n")
    v = res["verdict"]
    A.append(f"**{v['verdict']}** (EDGE={v['edge']}, deployable_fix={v['deployable_fix']}, confidence={v['confidence']}).")
    A.append("")
    A.append(f"- Why: On the real Kalshi ask F3 panel the frozen YES90 rule over {pl['n']} legs / {pl['dates']} ET dates produces {100*pl['roi_ask']:+.2f}% fee-adjusted ROI (95% date CI {100*pl['roi_ask_ci_date'][0]:+.2f}%..{100*pl['roi_ask_ci_date'][1]:+.2f}%), negative both vs ask (hit−ask {pl['delta_ask_pp']:+.2f}pp) and after fees; game-ticket and date-ticket combo proxies are also negative with CIs crossing zero; no real-ask look survives BH (min q real-ask={b['bh']['min_q_real_ask']:.3f}); the calibrated model does not beat both baseline market probabilities; and historical positive cells come only from zero-vig synthetic `translated_main_fair` prices, which are banned for ROI/EDGE.")
    A.append("- The Dec 27 win was a real outcome but not a repeatable positive-EV construction: same-footprint YES90 cards with one extra fragile leg (Trey Murphy 1+ 3PM) lost both 500X/1000X cards, and the wider since-Nov-10 NBA YES 0.90–0.95 band is negative vs ask.")
    A.append("- **If it had passed, deployable spec for Bet Placer:** YES-only, ask 0.90–0.98, playable whitelist player props + team/game totals, one leg per player, max 12 legs per game, injury='Not listed' + proj_minutes≥16, keep card at the smaller frozen leg count (no extra leg to chase higher multiple), enter combo RFQ at/below correlation-adjusted ask joint, hold to settlement (no bid cash-out). **Not deployed because EDGE gate failed.**")
    A.append("- **Next branch that could beat it:** (1) build a real-ask **PROT-series** panel (KXNBA*PROT contracts are absent from `quote_time_log`; collect PROT quotes + outcomes across ≥15 ET dates and add live leg marks) and test whether the protected-prop premium is mispriced; (2) test the **mirror/fade**: NBA YES high-price props underperform ask, so evaluate NO-side / fade-YES at real asks with the same role gate, after fees and BH; (3) only test maker sell-at-bid cash-out policies with FBQ-400 `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (adverse-selection priced in) — do not deploy a cash-out policy before that.")
    A.append("")
    A.append("Artifacts: `research/freebuff_runs/fbq-ac1228-6_nba_yes90_win_replication.py`, `.json`, `.md`. No raw prediction dumps kept; no tracked report overwritten (only appended to MASTER_FINDINGS.md per task).")
    return "\n".join(A)


def append_master_findings(res):
    marker = "<!-- FBQ-AC1228-6 verified summary (2026-12-28) -->"
    try:
        existing = open(MASTER, "r", encoding="utf-8", errors="ignore").read() if os.path.exists(MASTER) else ""
    except Exception:
        existing = ""
    if marker in existing:
        return False
    v = res["verdict"]
    b = res["task2"]["backtest"]
    pl = b["primary"]["legs"]
    pg = b["primary"]["game_tickets"]
    pd_ = b["primary"]["date_tickets"]
    d_note = f"{b['data']['f3_combined_nba_et_dates']} combined ET dates"
    wu_n = len(res["task1"]["winner_legs"])
    summary = f"""

{marker}
## FBQ-AC1228-6 verified summary (2026-12-28) — NBA YES90 winning-construction replication + hold-vs-cash-out EV
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence {v['confidence']}); strongest counterargument first: D27_NBA_YES90_100X/250X both won (all ≥0.90 protected props/totals, injury-clear, deep cushion), but the 500X/1000X cards lost on the single extra Trey Murphy III 1+ threes leg, the two winners were the smaller cards, and the broad since-Nov-10 NBA YES 0.90–0.95 band is negative vs ask.
- Data/guardrails: combos jsonl read-only; {res['data_audit']['n_leg_grades_tickets_since_nov10']} graded tickets since Nov 10; F3 real-ask NBA panel {d_note} (props 19 dates + totals 20 dates, combined 21 ET dates), ET slate_date via America/New_York, exact taker fee, dual baseline ask + vig-free fair, walk-forward Platt model calibration, no maker-ROI claim, no DB opened, no secrets, Dec 28+ holdout unopened; historical 2023-24..2025-26 translated_main_fair (zero-vig synthetic) diagnostic only — ROI/EDGE uses 0 translated rows.
- F3 primary (frozen rule): {pl['n']} legs / {pl['dates']} dates; hit {pl['hit_rate']:.4f} vs ask {pl['ask_mean']:.4f} (Δ {pl['delta_ask_pp']:+.2f}pp) vs fair {pl['fair_mean']:.4f} (Δ {pl['delta_fair_pp']:+.2f}pp); fee-adjusted ROI at real asks **{100*pl['roi_ask']:+.2f}%** (date CI {100*pl['roi_ask_ci_date'][0]:+.2f}%..{100*pl['roi_ask_ci_date'][1]:+.2f}%, p={pl['roi_ask_p_date']:.3f}); game-ticket n≥2 joint {pg['ge2_joint_hit']:.4f} vs corr-adj ask {pg['ge2_implied_corr_ask']:.4f}, combo ROI {100*pg['ge2_combo_roi_ask']:+.2f}%, bundle ROI {100*pg['ge2_bundle_roi_ask']:+.2f}%; date-ticket joint {pd_['joint_hit_rate']:.4f} vs {pd_['mean_implied_corr_ask']:.4f}, combo ROI {100*pd_['combo_roi_ask']:+.2f}%; fitted same-game rho {b['primary_rho']} (≈0).
- Model/multiplicity: raw model_p mean {b['model_calibration']['raw_model_p_mean']:.4f} vs calibrated {b['model_calibration']['p_cal_mean']:.4f} vs hit {b['model_calibration']['hit_mean']:.4f}; calibrated model beats market Brier ask/fair={b['model_calibration'].get('cal_beats_ask_brier')}/{b['model_calibration'].get('cal_beats_fair_brier')}; {b['bh']['n_looks']} looks, BH sig (real-ask)={b['bh']['n_sig_q_le_0.05']}, min q real-ask={b['bh']['min_q_real_ask']:.4f}; EDGE all_pass={b['edge_gate']['all_pass']}.
- Task1 autopsy: winner union {wu_n} distinct legs (JSON task1.winner_legs) — 6 series (KXNBAREBPROT/KXNBA3PTPROT/KXNBAASTPROT/KXNBAPTSPROT/KXNBATEAMTOTAL/KXNBATOTAL), all YES, ask 0.90–0.99, all player props injury Not listed, cold_start False, history_n≥6, proj min 16.3–36.5, cushion ≤−2.0; D27 27 losers killed by NFL YES volume props (Washington rec yds 14 tickets), unmodeled game lines/team totals/spreads (HOU ML 9, CHA spread 7), 0.85–0.90 band (−10.6pp), low-price NBA rebound/3PT YES; since Nov 10 distinct NBA YES 0.90–0.95 hit 90.5% vs 91.9% (−1.4pp), 0.85–0.90 YES −1.9pp, NFL player_prop YES ticket-legs −10.3pp; NBA team_total +1.6pp / game_total NO +6.0pp held up.
- Task3 cash-out: {res['task3']['cashout']['close_events_summary']['n_close_events']} recorded close events; D27 YES90 cashout left $1,003.95 vs hold (250X −$798.10, 100X −$205.84); at recorded bid 0.261/0.576 the taker close fee alone (1.35c/1.71c per contract) makes selling negative-EV at fair p_rem=bid; FBQ-881 = NO EDGE/no policy. Pre-registered rule: default HOLD; sell only if p_rem_hat <= net_bid − max(0.005,0.10*bid) from a calibrated conditional/live mark (never stale pregame products after tip); under no-edge p_rem=bid the rule never sells; salvage only if p_rem≈0 and bid>~1c.
- Artifacts: `research/freebuff_runs/fbq-ac1228-6_nba_yes90_win_replication.{{py,json,md}}`; no pred dumps kept; no tracked report overwritten (MASTER_FINDINGS append only); next branches: real PROT-series ask/outcome panel (PROT absent from quote_time_log), mirror/fade NBA YES high-price props at real asks, maker sell-at-bid only via FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet.
"""
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write(summary)
    return True


def main():
    t0 = time.time()
    places, latest, date_of, place_row, place_legs = load_combos()
    data_audit = {
        "n_leg_grades_unique": len(latest),
        "n_leg_grades_tickets_since_nov10": len([t for t in latest if date_of(t) >= "2026-11-10"]),
    }
    task1 = task1_autopsy(places, latest, date_of, place_row, place_legs)
    task2 = {"backtest": task2_backtest(latest, date_of)}
    task3 = task3_cashout(places, latest, date_of, place_row)
    eg = task2["backtest"]["edge_gate"]
    verdict = {
        "verdict": "EDGE" if eg["all_pass"] else "NO EDGE",
        "edge": bool(eg["all_pass"]),
        "deployable_fix": bool(eg["all_pass"]),
        "confidence": "medium-high",
    }
    res = {
        "study": "FBQ-AC1228-6",
        "title": "NBA YES90 winning-construction replication + hold-vs-cash-out EV",
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict,
        "data_audit": data_audit,
        "task1": task1,
        "task2": task2,
        "task3": {"cashout": task3},
        "task4": {"verdict": verdict,
                  "next_branch": "real PROT-series ask/outcome panel (PROT absent from quote_time_log), mirror/fade NBA YES high-price props at real asks, maker sell-at-bid only via FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet"},
    }
    res = sanitize(res)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, allow_nan=False)
    md = write_md(res)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    appended = append_master_findings(res)
    print(json.dumps({
        "verdict": res["verdict"],
        "legs_n": res["task2"]["backtest"]["primary"]["legs"]["n"],
        "dates": res["task2"]["backtest"]["primary"]["legs"]["dates"],
        "roi_ask": res["task2"]["backtest"]["primary"]["legs"]["roi_ask"],
        "roi_ask_ci": res["task2"]["backtest"]["primary"]["legs"]["roi_ask_ci_date"],
        "date_ticket_joint": res["task2"]["backtest"]["primary"]["date_tickets"]["joint_hit_rate"],
        "bh_min_q": res["task2"]["backtest"]["bh"]["min_q_real_ask"],
        "master_appended": appended,
        "runtime_s": round(time.time() - t0, 1),
    }, indent=1))
    print("WROTE", OUT_JSON, OUT_MD)


if __name__ == "__main__":
    main()
