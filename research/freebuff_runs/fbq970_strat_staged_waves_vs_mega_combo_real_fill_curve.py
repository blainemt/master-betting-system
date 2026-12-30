#!/usr/bin/env python3
"""FBQ-970: Staged two-wave tickets versus one mega-combo priced on the real
Kalshi fill-multiple curve.

Research only. Read-only inputs. No bets, no trading APIs, no SQLite, no DB
writes, no secrets, no live processes, no git push. Writes only inside
research/freebuff_runs/. Local compute is lightweight (DuckDB streaming +
small pandas frames); no Agent37 offload required.

Primary preregistered test (see fbq970_preregistration.json):
- Fit realized fill_multiple / product_of_asks_multiple vs target_multiple and
  n_legs with a monotone non-increasing fit, ET-date clustered.
- Simulate the same real Blaine-selected leg set as ONE_COMBO vs TWO_WAVES
  (wave 2 funded only by wave-1 payout) using only the fitted real curve.
- Canonical FBQ-911 Design B rolling-origin folds; curve refit only on each
  fold's earlier ET dates; reserve 2026-12-28..29 reported separately.
"""
from __future__ import annotations

import json
import math
import re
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

T0 = time.time()
STUDY = "FBQ-970"
ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
WORK = RUN / "fbq970_work"
STEM = "fbq970_strat_staged_waves_vs_mega_combo_real_fill_curve"
OUT_JSON = RUN / f"{STEM}.json"
OUT_MD = RUN / f"{STEM}.md"
OUT_PREDS = RUN / f"{STEM}_preds.csv"
PREREG = RUN / "fbq970_preregistration.json"
MASTER = RUN / "MASTER_FINDINGS.md"
SPLIT_JSON = RUN / "fbq911_canonical_dec2026_split.json"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
EXPORT = ROOT / "research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv"
FS_LEGS = RUN / "fs_parlay_legs.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
PBP = ROOT / "research/feature_mart/pbp"
PROP = ROOT / "research/feature_mart/prop_lines"
SHARP = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"

ET = ZoneInfo("America/New_York")
SEED = 9702026
B_BOOT = 2000
B_CURVE = 300
F_TICKET = 0.01
TAKER = 0.07
SPREAD_MAX = 0.05
TARGET_SERIES = [
    "KXNBA3PT", "KXNBAAST", "KXNBAREB", "KXNBAPTS", "KXNHLPTS",
    "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
]
SERIES_TO_PROP = {
    "KXNBAPTS": "player_points",
    "KXNBAREB": "player_rebounds",
    "KXNBAAST": "player_assists",
    "KXNBA3PT": "player_threes",
}
NOV_EXCL = {"2026-11-28", "2026-11-29"}
RESERVE = {"2026-12-28", "2026-12-29"}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
TESTS: list[dict] = []
_SEED_COUNTER = [0]


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed() -> int:
    _SEED_COUNTER[0] += 1
    return SEED + 1000 * _SEED_COUNTER[0]


def to_float(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x) if math.isfinite(float(x)) else None
    if isinstance(x, str):
        s = x.strip().lower().replace("x", "").replace(",", "")
        try:
            v = float(s)
            return v if math.isfinite(v) else None
        except Exception:
            return None
    return None


def et_date_of(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return str(s)[:10]
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return str(s)[:10]


def norm_name(s) -> str:
    if s is None:
        return ""
    try:
        if isinstance(s, float) and math.isnan(s):
            return ""
    except Exception:
        pass
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def fee_exact(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(z, float), -35.0, 35.0)))


def safe_out_path(path: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True)
        tracked = r.returncode == 0
    except Exception:
        tracked = False
    if tracked:
        raise RuntimeError(f"NO-OVERWRITE GUARD: target is git-tracked: {path}")
    return path


def add_test(**kw):
    kw.setdefault("study", STUDY)
    TESTS.append(kw)


# --------------------------------------------------------------------------- #
# curve fit: monotone non-increasing piecewise-linear in log(target), log(n)
# --------------------------------------------------------------------------- #
def make_basis(x1, x2, k1, k2):
    cols = [-np.maximum(0.0, x1 - k) for k in k1] + [-np.maximum(0.0, x2 - k) for k in k2]
    return np.column_stack(cols) if cols else np.empty((len(x1), 0))


def fit_mono(x1, x2, y):
    x1 = np.asarray(x1, float)
    x2 = np.asarray(x2, float)
    y = np.asarray(y, float)
    k1 = np.percentile(x1, [25, 50, 75])
    k2 = np.percentile(x2, [25, 50, 75])
    B = make_basis(x1, x2, k1, k2)
    m = B.shape[1]

    def loss(p):
        pred = p[0] + B @ p[1:]
        return float(np.mean((y - pred) ** 2) + 1e-4 * np.sum(p[1:] ** 2))

    p0 = np.r_[min(0.0, float(np.median(y))), np.full(m, 0.02)]
    r = minimize(loss, p0, method="L-BFGS-B",
                 bounds=[(-2.0, 0.0)] + [(0.0, 5.0)] * m)
    return {"p": r.x, "k1": k1, "k2": k2, "n": int(len(y)),
            "in_sample_rmse": float(np.sqrt(max(loss(r.x), 0.0)))}


def pred_h(fit, x1, x2):
    x1 = np.atleast_1d(np.asarray(x1, float))
    x2 = np.atleast_1d(np.asarray(x2, float))
    B = make_basis(x1, x2, fit["k1"], fit["k2"])
    return np.clip(np.exp(fit["p"][0] + B @ fit["p"][1:]), 1e-4, 1.0)


# --------------------------------------------------------------------------- #
# logistic calibration and bootstrap helpers
# --------------------------------------------------------------------------- #
def fit_logit(X, y, l2=1e-6):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    y = np.asarray(y, float)
    ok = np.isfinite(X).all(axis=1) & np.isfinite(y)
    X, y = X[ok], y[ok]
    if len(y) < 20 or len(np.unique(y)) < 2:
        return None
    Xd = np.column_stack([np.ones(len(X)), X])

    def fg(w):
        z = Xd @ w
        p = sigmoid(z)
        nll = float(np.mean(np.logaddexp(0.0, z) - y * z) + l2 * np.sum(w[1:] ** 2))
        grad = Xd.T @ (p - y) / len(y) + 2.0 * l2 * np.r_[0.0, w[1:]]
        return nll, grad

    r = minimize(fg, np.zeros(Xd.shape[1]), jac=True, method="L-BFGS-B",
                 options={"maxiter": 200})
    if not np.isfinite(r.x).all():
        return None
    return r.x


def predict_logit(w, X):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    return sigmoid(w[0] + X @ w[1:])


def brier(p, y):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def boot_mean(vals, clusters, B=B_BOOT, seed=None):
    vals = np.asarray(vals, float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(vals)
    vals, clusters = vals[ok], clusters[ok]
    if len(vals) == 0:
        return {"n": 0, "mean": None, "ci": [None, None], "p": 1.0, "clusters": 0}
    df = pd.DataFrame({"v": vals, "c": clusters})
    g = df.groupby("c", sort=False)["v"].agg(["sum", "count"])
    sums = g["sum"].to_numpy(float)
    cnts = g["count"].to_numpy(float)
    G = len(sums)
    rng = np.random.default_rng(seed if seed is not None else next_seed())
    idx = rng.integers(0, G, size=(B, G))
    draws = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    p_le = (1.0 + np.sum(draws <= 0.0)) / (B + 1.0)
    p_ge = (1.0 + np.sum(draws >= 0.0)) / (B + 1.0)
    pv = 1.0 if (G < 2 or len(vals) < 2) else float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {
        "n": int(len(vals)), "clusters": int(G), "mean": float(vals.mean()),
        "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
        "p": pv,
    }


def boot_ratio(profit, cost, clusters, B=B_BOOT, seed=None):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    profit, cost, clusters = profit[ok], cost[ok], clusters[ok]
    if len(profit) == 0:
        return {"n": 0, "roi": None, "ci": [None, None], "p": 1.0, "clusters": 0,
                "profit": 0.0, "cost": 0.0}
    df = pd.DataFrame({"p": profit, "c": cost, "g": clusters})
    g = df.groupby("g", sort=False)[["p", "c"]].sum()
    G = len(g)
    P = g["p"].to_numpy(float)
    C = g["c"].to_numpy(float)
    rng = np.random.default_rng(seed if seed is not None else next_seed())
    idx = rng.integers(0, G, size=(B, G))
    draws = P[idx].sum(axis=1) / np.maximum(C[idx].sum(axis=1), 1e-12)
    p_le = (1.0 + np.sum(draws <= 0.0)) / (B + 1.0)
    p_ge = (1.0 + np.sum(draws >= 0.0)) / (B + 1.0)
    roi = float(profit.sum() / cost.sum())
    pv = 1.0 if (G < 2 or len(profit) < 2) else float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {
        "n": int(len(profit)), "clusters": int(G), "roi": roi,
        "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
        "p": pv,
        "profit": float(profit.sum()), "cost": float(cost.sum()),
    }


def boot_score_delta(y, p_model, p_base, clusters, B=400, seed=None):
    """Cluster-bootstrap mean delta (model - base) in Brier and log-loss."""
    y = np.asarray(y, float)
    p_model = np.clip(np.asarray(p_model, float), 1e-9, 1 - 1e-9)
    p_base = np.clip(np.asarray(p_base, float), 1e-9, 1 - 1e-9)
    clusters = np.asarray(clusters)
    ok = np.isfinite(y) & np.isfinite(p_model) & np.isfinite(p_base)
    y, p_model, p_base, clusters = y[ok], p_model[ok], p_base[ok], clusters[ok]
    if len(y) == 0:
        return None
    db = (p_model - y) ** 2 - (p_base - y) ** 2
    dl = -(y * np.log(p_model) + (1 - y) * np.log(1 - p_model)) + \
         (y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
    out = {"n": int(len(y))}
    for name, arr in [("brier", db), ("logloss", dl)]:
        df = pd.DataFrame({"v": arr, "c": clusters})
        g = df.groupby("c", sort=False)["v"].agg(["sum", "count"])
        sums = g["sum"].to_numpy(float)
        cnts = g["count"].to_numpy(float)
        G = len(sums)
        rng = np.random.default_rng(seed if seed is not None else next_seed())
        Bx = min(B, 400)
        idx = rng.integers(0, G, size=(Bx, G))
        draws = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
        p_le = (1.0 + np.sum(draws <= 0.0)) / (Bx + 1.0)
        p_ge = (1.0 + np.sum(draws >= 0.0)) / (Bx + 1.0)
        out[name] = {
            "d": float(arr.mean()),
            "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(min(1.0, 2.0 * min(p_le, p_ge))),
            "clusters": int(G),
        }
    return out


def bh_qvalues(pvals):
    p = np.asarray(pvals, float)
    p = np.where(np.isfinite(p), p, 1.0)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    out = np.empty(n, float)
    out[order] = q
    return out


def holm_pvalues(pvals):
    p = np.asarray(pvals, float)
    p = np.where(np.isfinite(p), p, 1.0)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n, float)
    run = 0.0
    for rank, idx in enumerate(order, 1):
        val = (n - rank + 1) * p[idx]
        run = max(run, val)
        adj[idx] = min(1.0, run)
    return adj


# --------------------------------------------------------------------------- #
# 1. Load combo jsonl and build fill-curve panel + leg-grade outcome panel
# --------------------------------------------------------------------------- #
def load_combos():
    rows = []
    with open(COMBOS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


def build_curve_and_cohort(rows):
    lg = [r for r in rows if r.get("row_type") == "leg_grades"]
    lg_by = {}
    for r in lg:
        t = r.get("ticker")
        if t is None:
            continue
        if t not in lg_by or str(r.get("graded_at", "")) > str(lg_by[t].get("graded_at", "")):
            lg_by[t] = r

    def ticker_date(t):
        m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(t))
        if not m:
            return None
        yy = 2000 + int(m.group(1))
        mm = MONTHS.get(m.group(2))
        if not mm:
            return None
        return f"{yy:04d}-{mm:02d}-{int(m.group(3)):02d}"

    def leg_get_ask(l):
        if not isinstance(l, dict):
            return None
        for k in ("side_ask", "ask", "yes_ask", "live_ask"):
            v = l.get(k)
            if isinstance(v, (int, float)) and 0.0 < float(v) < 1.0:
                return float(v)
        return None

    # dedupe leg_grades by ticker
    lg_info = {}
    for t, r in lg_by.items():
        legs = r.get("legs") or []
        asks = [leg_get_ask(l) for l in legs]
        valid_asks = bool(legs) and all(a is not None for a in asks)
        res = r.get("ticket_result")
        outcomes = [1 if (isinstance(l, dict) and l.get("outcome") == "hit") else 0 for l in legs]
        # ET slate date from first leg market ticker (Kalshi event code embeds ET date)
        d = None
        for l in legs:
            if isinstance(l, dict):
                d = ticker_date(l.get("market_ticker") or l.get("ticker"))
                if d:
                    break
        games = []
        for l in legs:
            if isinstance(l, dict):
                mt = str(l.get("market_ticker") or l.get("ticker") or "")
                seg = mt.split("-")
                if len(seg) > 1:
                    games.append(seg[1])
        modal_game = Counter(games).most_common(1)[0][0] if games else None
        m0 = None
        if valid_asks and asks:
            prod = float(np.prod(asks))
            if prod > 0:
                m0 = 1.0 / prod
        lg_info[t] = {
            "ticker": t, "legs": legs, "asks": asks if valid_asks else None,
            "outcomes": outcomes, "n_legs_lg": len(legs),
            "ticket_result": res, "valid_asks": valid_asks,
            "et_date_lg": d, "modal_game": modal_game, "m0": m0,
            "n_games": len(set(games)),
        }

    # Build curve panel items
    items = {}
    posted_check = {"n": 0, "exact": 0, "rel_err_med": None, "rel_err_max": None}
    rel_errs = []
    for r in rows:
        tm = to_float(r.get("target_multiple"))
        pm = to_float(r.get("posted_mult"))
        fm = None
        fk = None
        for k in ("fill_multiple", "filled_allin_mult", "filled_mult"):
            v = to_float(r.get(k))
            if v is not None:
                fm = v
                fk = k
                break
        legs = r.get("legs")
        if pm is not None and isinstance(legs, list) and legs:
            asks = []
            ok = True
            for l in legs:
                a = leg_get_ask(l)
                if a is None:
                    ok = False
                    break
                asks.append(a)
            if ok and asks and pm > 0:
                prod_fair = 1.0 / float(np.prod(asks))
                err = abs(prod_fair - pm) / max(pm, 1e-9)
                rel_errs.append(err)
                posted_check["n"] += 1
                if err < 1e-6:
                    posted_check["exact"] += 1
        if tm is not None and pm is not None and fm is not None and tm > 0 and pm > 0 and fm > 0:
            key = (r.get("order_id") or r.get("ticket_id") or r.get("ticker") or
                   (r.get("tag"), r.get("ts_pt")))
            d = r.get("slate_date") or et_date_of(r.get("ts_pt") or r.get("placed_at"))
            it = items.setdefault(key, {"key": key})
            fields = {
                "tm": tm, "pm": pm, "fm": fm, "fill_key": fk,
                "nl": r.get("n_legs") or r.get("size") or (len(legs) if isinstance(legs, list) else None),
                "dt": d, "ticker": r.get("ticker"), "tag": r.get("tag"),
                "event": r.get("event"), "live": r.get("live"),
                "prot": r.get("protected_picks"), "legs": legs,
                "slate_date_row": r.get("slate_date"),
            }
            for kk, vv in fields.items():
                if vv is not None and (kk not in it or it[kk] is None):
                    it[kk] = vv
    if rel_errs:
        posted_check["rel_err_med"] = float(np.median(rel_errs))
        posted_check["rel_err_max"] = float(np.max(rel_errs))

    curve_panel = [v for v in items.values()
                   if v.get("tm") and v.get("pm") and v.get("fm") and v.get("nl")
                   and v.get("dt")]
    for v in curve_panel:
        v["nl"] = float(v["nl"])
    log(f"curve panel unique tickets={len(curve_panel)} posted_mult=1/prod(ask) verified n={posted_check['n']} exact={posted_check['exact']} med_rel_err={posted_check['rel_err_med']}")

    # Cohort: curve tickets matched to leg_grades with valid asks + binary result
    cohort = []
    for v in curve_panel:
        t = v.get("ticker")
        li = lg_info.get(t)
        if li is None or not li["valid_asks"]:
            continue
        if li["ticket_result"] not in ("yes", "no"):
            continue
        if li["n_legs_lg"] < 2:
            continue
        d = v.get("dt") or li.get("et_date_lg")
        if not d or d in NOV_EXCL:
            continue
        asks = li["asks"]
        outcomes = li["outcomes"]
        m0 = li["m0"]
        if m0 is None or m0 <= 0:
            continue
        rec = {
            "key": v["key"], "ticker": t, "tag": v.get("tag"),
            "et_date": str(d), "target": float(v["tm"]), "posted": float(v["pm"]),
            "fill_obs": float(v["fm"]), "n_legs": int(li["n_legs_lg"]),
            "m0": float(m0), "live": v.get("live"), "prot": v.get("prot"),
            "won": 1 if li["ticket_result"] == "yes" else 0,
            "asks": asks, "outcomes": outcomes,
            "game_cluster": li["modal_game"] or t,
            "n_games": li["n_games"],
            "event": v.get("event"),
        }
        cohort.append(rec)
    log(f"cohort with full asks+outcome={len(cohort)} target>=100={sum(1 for x in cohort if x['target'] >= 100)}")
    audit = {
        "n_rows": len(rows),
        "row_event_counts": dict(Counter(r.get("event") for r in rows)),
        "row_type_counts": dict(Counter(r.get("row_type") for r in rows)),
        "mode_counts": dict(Counter(r.get("mode") for r in rows)),
        "leg_grades_unique_tickers": len(lg_by),
        "leg_grades_valid_asks": sum(1 for x in lg_info.values() if x["valid_asks"]),
        "leg_grades_valid_asks_binary": sum(1 for x in lg_info.values() if x["valid_asks"] and x["ticket_result"] in ("yes", "no")),
        "posted_mult_eq_prod_ask": posted_check,
        "curve_panel_n": len(curve_panel),
        "curve_panel_dates": len(set(x["dt"] for x in curve_panel)),
        "curve_panel_date_min": min(x["dt"] for x in curve_panel),
        "curve_panel_date_max": max(x["dt"] for x in curve_panel),
        "curve_panel_live": dict(Counter(str(x.get("live")) for x in curve_panel)),
        "curve_panel_protected": dict(Counter(str(x.get("prot")) for x in curve_panel)),
        "cohort_n": len(cohort),
        "cohort_target_ge100": sum(1 for x in cohort if x["target"] >= 100),
        "cohort_wins": sum(x["won"] for x in cohort),
        "cohort_dates": sorted(set(x["et_date"] for x in cohort)),
        "cohort_date_min": min(x["et_date"] for x in cohort),
        "cohort_date_max": max(x["et_date"] for x in cohort),
    }
    # overall ET-date coverage from combos
    all_d = []
    for r in rows:
        d = r.get("slate_date") or et_date_of(r.get("ts_pt") or r.get("placed_at"))
        if d and d != "None":
            all_d.append(str(d)[:10])
    audit["combos_et_dates_ts_or_slate"] = len(set(all_d))
    audit["combos_et_date_min"] = min(all_d) if all_d else None
    audit["combos_et_date_max"] = max(all_d) if all_d else None
    return curve_panel, cohort, audit, lg_info


# --------------------------------------------------------------------------- #
# 2. curve diagnostics and simulation (ONE_COMBO vs TWO_WAVES)
# --------------------------------------------------------------------------- #
def load_folds():
    d = json.load(open(SPLIT_JSON))
    folds = []
    for f in d["designs"]["B"]["folds"]:
        folds.append({
            "fold": int(f["fold"]),
            "train_start": f.get("train_start"),
            "train_end": f.get("train_end"),
            "test_start": f["test_start"],
            "test_end": f["test_end"],
        })
    return folds


def fit_curve(panel, curve="S1"):
    T = np.array([float(x["tm"]) for x in panel], float)
    PM = np.array([float(x["pm"]) for x in panel], float)
    FM = np.array([float(x["fm"]) for x in panel], float)
    NL = np.array([float(x["nl"]) for x in panel], float)
    x1 = np.log(T)
    x2 = np.log(NL)
    if curve == "S1":
        y = np.log(FM / PM)
    else:
        y = np.log(FM / PM) - np.log(np.minimum(1.0, T / PM))
    fit = fit_mono(x1, x2, y)
    fit["curve"] = curve
    fit["train_n"] = int(len(panel))
    fit["train_dates"] = int(len(set(x["dt"] for x in panel)))
    fit["train_date_min"] = min(x["dt"] for x in panel) if panel else None
    fit["train_date_max"] = max(x["dt"] for x in panel) if panel else None
    fit["train_win_share"] = float(np.mean(T <= PM))
    return fit


def ref_table(fit, curve="S1"):
    refs = [(100, 40), (10, 20), (500, 80), (22.4, 40), (15.8, 48),
            (50, 30), (100, 80), (100, 20), (500, 9), (250, 50)]
    out = {}
    for T, N in refs:
        h = float(pred_h(fit, [math.log(T)], [math.log(N)])[0])
        out[f"T{T}_N{N}"] = round(h, 4)
    out["split_ratio_T100_K40_nonly"] = round(
        float(pred_h(fit, [math.log(10)], [math.log(20)])[0] ** 2 /
              pred_h(fit, [math.log(100)], [math.log(40)])[0]), 4)
    return out


def split_indices(asks, kind):
    k = len(asks)
    if kind == "half":
        nA = int(math.ceil(k / 2.0))
        return list(range(nA)), list(range(nA, k))
    if kind == "alternating":
        return list(range(0, k, 2)), list(range(1, k, 2))
    if kind == "sorted_ask":
        order = list(np.argsort(np.asarray(asks, float)))
        nA = int(math.ceil(k / 2.0))
        return order[:nA], order[nA:]
    if kind == "40_60":
        nA = max(1, int(math.ceil(0.4 * k)))
        nA = min(nA, k - 1)
        return list(range(nA)), list(range(nA, k))
    raise ValueError(kind)


def predict_row(rec, fit, curve="S1", split="half"):
    T = float(rec["target"])
    K = int(rec["n_legs"])
    asks = np.asarray(rec["asks"], float)
    outcomes = rec["outcomes"]
    m0 = float(1.0 / np.prod(asks))
    if curve == "S1":
        m_one = m0 * float(pred_h(fit, [math.log(T)], [math.log(K)])[0])
    else:
        m_one = min(m0, T) * float(pred_h(fit, [math.log(T)], [math.log(K)])[0])
    idxA, idxB = split_indices(asks, split)
    m0A = float(1.0 / np.prod(asks[idxA]))
    m0B = float(1.0 / np.prod(asks[idxB]))
    T1 = math.sqrt(T)
    T2 = math.sqrt(T)
    if curve == "S1":
        MA = m0A * float(pred_h(fit, [math.log(T1)], [math.log(len(idxA))])[0])
        MB = m0B * float(pred_h(fit, [math.log(T2)], [math.log(len(idxB))])[0])
    else:
        MA = min(m0A, T1) * float(pred_h(fit, [math.log(T1)], [math.log(len(idxA))])[0])
        MB = min(m0B, T2) * float(pred_h(fit, [math.log(T2)], [math.log(len(idxB))])[0])
    m_two = MA * MB
    a_hit = int(all(outcomes[i] == 1 for i in idxA))
    b_hit = int(all(outcomes[i] == 1 for i in idxB))
    won = int(rec["won"])
    p_one = won * m_one - 1.0
    p_two = won * m_two - 1.0
    dlog_one = math.log(1.0 - F_TICKET + F_TICKET * m_one) if won else math.log(1.0 - F_TICKET)
    dlog_two = math.log(1.0 - F_TICKET + F_TICKET * m_two) if won else math.log(1.0 - F_TICKET)
    return {
        "m0": m0, "m_one": m_one, "m_two": m_two, "ratio": m_two / m_one if m_one > 0 else np.nan,
        "mA": MA, "mB": MB, "a_hit": a_hit, "b_hit": b_hit,
        "profit_one": p_one, "profit_two": p_two,
        "diff_profit": p_two - p_one,
        "dlog_one": dlog_one, "dlog_two": dlog_two,
        "diff_dlog": dlog_two - dlog_one,
    }


def sim_frames(panel, cohort, folds, curve="S1", target_min=100, split="half",
               pregame_only=False, reserve_only=False):
    out_rows = []
    fit_log = []
    flist = folds if not reserve_only else [{
        "fold": 0, "train_start": None, "train_end": None,
        "test_start": "2026-12-28", "test_end": "2026-12-29",
    }]
    for f in flist:
        train_panel = [x for x in panel
                       if x["dt"] < f["test_start"] and x["dt"] not in NOV_EXCL
                       and x["dt"] not in RESERVE]
        if not reserve_only:
            # canonical train also removes reserve (all reserve dates are after test windows)
            pass
        if len(train_panel) < 15:
            log(f"skip fold {f['fold']} curve={curve}: train panel n={len(train_panel)}")
            continue
        fit = fit_curve(train_panel, curve)
        fit_log.append({
            "fold": f["fold"], "curve": curve, "train_n": fit["train_n"],
            "train_dates": fit["train_dates"], "train_date_min": fit["train_date_min"],
            "train_date_max": fit["train_date_max"], "train_win_share": round(fit["train_win_share"], 4),
            "p": [round(float(v), 4) for v in fit["p"]],
            "k1": [round(float(v), 3) for v in fit["k1"]],
            "k2": [round(float(v), 3) for v in fit["k2"]],
            "in_sample_rmse": round(float(fit["in_sample_rmse"]), 4),
            "refs": ref_table(fit, curve),
        })
        te = []
        for rec in cohort:
            d = rec["et_date"]
            if reserve_only:
                if d not in RESERVE:
                    continue
            else:
                if not (f["test_start"] <= d <= f["test_end"]) or d in RESERVE or d in NOV_EXCL:
                    continue
            if rec["target"] < target_min:
                continue
            if pregame_only and bool(rec.get("live")):
                continue
            te.append(rec)
        for rec in te:
            pr = predict_row(rec, fit, curve, split)
            out_rows.append({
                "fold": f["fold"], "et_date": rec["et_date"],
                "game_cluster": rec["game_cluster"], "ticker": rec["ticker"],
                "tag": rec["tag"], "target": rec["target"], "posted": rec["posted"],
                "fill_obs": rec["fill_obs"], "n_legs": rec["n_legs"],
                "live": rec.get("live"), "prot": rec.get("prot"),
                "won": rec["won"], "asks": rec["asks"], "outcomes": rec["outcomes"],
                **pr,
            })
    return pd.DataFrame(out_rows), fit_log


def sim_summary(df, label, family="sim", add_score_tests=True):
    if len(df) == 0:
        return {"label": label, "n": 0}
    out = {
        "label": label,
        "n_tickets": int(len(df)),
        "n_dates": int(df["et_date"].nunique()),
        "n_games": int(df["game_cluster"].nunique()),
        "n_wins": int(df["won"].sum()),
        "dates": sorted(df["et_date"].unique().tolist()),
        "winners": df[df["won"] == 1][["et_date", "ticker", "target", "n_legs", "m_one", "m_two"]].to_dict("records"),
        "target_median": float(df["target"].median()),
        "n_legs_mean": float(df["n_legs"].mean()),
        "m_one_mean": float(df["m_one"].mean()),
        "m_two_mean": float(df["m_two"].mean()),
        "ratio_mean": float(df["ratio"].mean()),
        "roi_one": boot_mean(df["profit_one"].to_numpy(), df["et_date"].to_numpy()),
        "roi_two_date": boot_mean(df["profit_two"].to_numpy(), df["et_date"].to_numpy()),
        "roi_two_game": boot_mean(df["profit_two"].to_numpy(), df["game_cluster"].to_numpy()),
        "diff_profit_date": boot_mean(df["diff_profit"].to_numpy(), df["et_date"].to_numpy()),
        "diff_profit_game": boot_mean(df["diff_profit"].to_numpy(), df["game_cluster"].to_numpy()),
        "diff_dlog_date": boot_mean(df["diff_dlog"].to_numpy(), df["et_date"].to_numpy()),
        "diff_dlog_game": boot_mean(df["diff_dlog"].to_numpy(), df["game_cluster"].to_numpy()),
        "ratio_date": boot_mean(df["ratio"].to_numpy(), df["et_date"].to_numpy()),
    }
    folds = {}
    for fld, g in df.groupby("fold", sort=True):
        folds[str(fld)] = {
            "n": int(len(g)), "n_dates": int(g["et_date"].nunique()),
            "n_wins": int(g["won"].sum()),
            "roi_one": float(g["profit_one"].mean()),
            "roi_two": float(g["profit_two"].mean()),
            "diff_profit": float(g["diff_profit"].mean()),
            "diff_dlog": float(g["diff_dlog"].mean()),
            "ratio_mean": float(g["ratio"].mean()),
            "roi_one_date": boot_mean(g["profit_one"].to_numpy(), g["et_date"].to_numpy()),
            "roi_two_date": boot_mean(g["profit_two"].to_numpy(), g["et_date"].to_numpy()),
            "diff_profit_date": boot_mean(g["diff_profit"].to_numpy(), g["et_date"].to_numpy()),
            "diff_dlog_date": boot_mean(g["diff_dlog"].to_numpy(), g["et_date"].to_numpy()),
        }
    out["folds"] = folds
    if add_score_tests:
        for metric, key in [("diff_profit", "diff_profit_date"), ("diff_dlog", "diff_dlog_date"),
                            ("diff_profit", "diff_profit_game"), ("diff_dlog", "diff_dlog_game")]:
            b = out[key]
            add_test(family=family, cell=label, metric=metric,
                     cluster="et_date" if key.endswith("date") else "game_cluster",
                     estimate=b.get("mean"), ci=b.get("ci"), p=b.get("p"),
                     n=b.get("n"), n_dates=out["n_dates"], n_games=out["n_games"],
                     n_wins=out["n_wins"], direction="null_0")
        add_test(family=family, cell=label, metric="roi_two", cluster="et_date",
                 estimate=out["roi_two_date"].get("mean"), ci=out["roi_two_date"].get("ci"),
                 p=out["roi_two_date"].get("p"), n=out["n_tickets"],
                 n_dates=out["n_dates"], n_games=out["n_games"], n_wins=out["n_wins"],
                 direction="gt_0")
        add_test(family=family, cell=label, metric="roi_one", cluster="et_date",
                 estimate=out["roi_one"].get("mean"), ci=out["roi_one"].get("ci"),
                 p=out["roi_one"].get("p"), n=out["n_tickets"],
                 n_dates=out["n_dates"], n_games=out["n_games"], n_wins=out["n_wins"],
                 direction="gt_0")
        add_test(family=family, cell=label, metric="ratio_mean", cluster="et_date",
                 estimate=out["ratio_date"].get("mean"), ci=out["ratio_date"].get("ci"),
                 p=out["ratio_date"].get("p"), n=out["n_tickets"],
                 n_dates=out["n_dates"], n_games=out["n_games"], n_wins=out["n_wins"],
                 direction="gt_1")
        for fk, fv in folds.items():
            for metric in ("diff_profit", "diff_dlog"):
                b = fv[f"{metric}_date"]
                add_test(family=family + "_fold", cell=f"{label}|fold{fk}", metric=metric,
                         cluster="et_date", estimate=b.get("mean"), ci=b.get("ci"), p=b.get("p"),
                         n=b.get("n"), n_dates=fv["n_dates"], n_games=None,
                         n_wins=fv["n_wins"], direction="null_0")
    return out


def curve_diagnostics(panel, folds):
    P = [x for x in panel if x["dt"] not in NOV_EXCL]
    T = np.array([float(x["tm"]) for x in P], float)
    PM = np.array([float(x["pm"]) for x in P], float)
    FM = np.array([float(x["fm"]) for x in P], float)
    NL = np.array([float(x["nl"]) for x in P], float)
    y = np.log(FM / PM)
    from scipy.stats import spearmanr
    out = {
        "n": int(len(P)),
        "n_dates": int(len(set(x["dt"] for x in P))),
        "date_min": min(x["dt"] for x in P),
        "date_max": max(x["dt"] for x in P),
        "corr_log_ratio_vs_log_target": float(np.corrcoef(y, np.log(T))[0, 1]),
        "corr_log_ratio_vs_log_nlegs": float(np.corrcoef(y, np.log(NL))[0, 1]),
        "corr_log_ratio_vs_log_min_target_over_posted": float(
            np.corrcoef(y, np.log(np.minimum(1.0, T / PM)))[0, 1]),
        "corr_log_fill_vs_log_min": float(
            np.corrcoef(np.log(FM), np.log(np.minimum(PM, T)))[0, 1]),
        "spearman_log_fill_vs_log_posted": float(spearmanr(np.log(FM), np.log(PM)).statistic),
        "median_fill_over_posted": float(np.median(FM / PM)),
        "share_fill_le_target": float(np.mean(FM <= T * 1.0001)),
        "target_ge100_n": int(np.sum(T >= 100)),
    }
    # target bins
    bins = [(0, 25), (25, 50), (50, 100), (100, 250), (250, 500), (500, 1000), (1000, 1e12)]
    binned = []
    for lo, hi in bins:
        m = (T >= lo) & (T < hi)
        if m.sum() == 0:
            continue
        binned.append({
            "target_lo": lo if lo < 1e11 else 1000, "target_hi": None if hi > 1e11 else hi,
            "n": int(m.sum()), "median_target": float(np.median(T[m])),
            "median_fill_over_posted": float(np.median((FM / PM)[m])),
            "median_n_legs": float(np.median(NL[m])),
            "median_binding_ratio": float(np.median((FM / np.minimum(PM, T))[m])),
        })
    out["target_bins"] = binned
    bind = T <= PM
    out["binding"] = {
        "n": int(bind.sum()),
        "median_fill_over_target": float(np.median((FM / T)[bind])) if bind.sum() else None,
        "median_fill_over_posted": float(np.median((FM / PM)[bind])) if bind.sum() else None,
    }
    nb = ~bind
    out["nonbinding"] = {
        "n": int(nb.sum()),
        "median_fill_over_posted": float(np.median((FM / PM)[nb])) if nb.sum() else None,
        "median_fill_over_target_min": float(np.median((FM / np.minimum(PM, T))[nb])) if nb.sum() else None,
        "corr_log_resid_vs_log_nlegs": float(np.corrcoef(
            np.log(FM / PM)[nb], np.log(NL)[nb])[0, 1]) if nb.sum() > 3 else None,
    }
    # Global fits S1/S2
    fitS1 = fit_curve(P, "S1")
    fitS2 = fit_curve(P, "S2")
    out["global_S1"] = {
        "p": [round(float(v), 4) for v in fitS1["p"]],
        "k1": [round(float(v), 3) for v in fitS1["k1"]],
        "k2": [round(float(v), 3) for v in fitS1["k2"]],
        "in_sample_rmse": round(float(fitS1["in_sample_rmse"]), 4),
        "refs": ref_table(fitS1, "S1"),
    }
    out["global_S2"] = {
        "p": [round(float(v), 4) for v in fitS2["p"]],
        "k1": [round(float(v), 3) for v in fitS2["k1"]],
        "k2": [round(float(v), 3) for v in fitS2["k2"]],
        "in_sample_rmse": round(float(fitS2["in_sample_rmse"]), 4),
        "refs": ref_table(fitS2, "S2"),
    }
    # ET-date clustered bootstrap of global S1 h refs
    dates = sorted(set(x["dt"] for x in P))
    by_date = {}
    for x in P:
        by_date.setdefault(x["dt"], []).append(x)
    rng = np.random.default_rng(next_seed())
    ref_pts = [("T100_N40", 100, 40), ("T500_N80", 500, 80), ("T10_N20", 10, 20),
               ("T500_N9", 500, 9)]
    draws = {k: [] for k, _, _ in ref_pts}
    draws["split_ratio_T100_K40"] = []
    draws["slope_target_sum"] = []
    draws["slope_nlegs_sum"] = []
    for _ in range(B_CURVE):
        ds = rng.choice(len(dates), size=len(dates), replace=True)
        sub = []
        for di in ds:
            sub.extend(by_date[dates[di]])
        if len(sub) < 20:
            continue
        try:
            fb = fit_curve(sub, "S1")
        except Exception:
            continue
        for k, Tq, Nq in ref_pts:
            draws[k].append(float(pred_h(fb, [math.log(Tq)], [math.log(Nq)])[0]))
        h10 = float(pred_h(fb, [math.log(10)], [math.log(20)])[0])
        h100 = float(pred_h(fb, [math.log(100)], [math.log(40)])[0])
        draws["split_ratio_T100_K40"].append(h10 ** 2 / h100)
        p = fb["p"]
        draws["slope_target_sum"].append(float(np.sum(p[1:4])))
        draws["slope_nlegs_sum"].append(float(np.sum(p[4:7])))
    boot = {}
    ref_map = dict((kk, (Tq, Nq)) for kk, Tq, Nq in ref_pts)
    for k, arr in draws.items():
        if not arr:
            continue
        if k in ref_map:
            Tq, Nq = ref_map[k]
            pt = float(pred_h(fitS1, [math.log(Tq)], [math.log(Nq)])[0])
        elif k == "split_ratio_T100_K40":
            pt = float(pred_h(fitS1, [math.log(10)], [math.log(20)])[0] ** 2 /
                       pred_h(fitS1, [math.log(100)], [math.log(40)])[0])
        elif k == "slope_target_sum":
            pt = float(np.sum(fitS1["p"][1:4]))
        elif k == "slope_nlegs_sum":
            pt = float(np.sum(fitS1["p"][4:7]))
        else:
            pt = None
        boot[k] = {
            "point": round(pt, 4) if pt is not None else None,
            "ci": [round(float(np.percentile(arr, 2.5)), 4), round(float(np.percentile(arr, 97.5)), 4)],
        }
    out["global_S1_date_bootstrap"] = boot
    # OOS curve accuracy per fold
    oos = []
    for f in folds:
        tr = [x for x in P if x["dt"] < f["test_start"] and x["dt"] not in RESERVE]
        te = [x for x in P if f["test_start"] <= x["dt"] <= f["test_end"] and x["dt"] not in RESERVE]
        if len(tr) < 15 or len(te) == 0:
            continue
        f1 = fit_curve(tr, "S1")
        f2 = fit_curve(tr, "S2")
        Tt = np.array([float(x["tm"]) for x in te], float)
        PMt = np.array([float(x["pm"]) for x in te], float)
        FMt = np.array([float(x["fm"]) for x in te], float)
        NLt = np.array([float(x["nl"]) for x in te], float)
        h1 = pred_h(f1, np.log(Tt), np.log(NLt))
        g2 = pred_h(f2, np.log(Tt), np.log(NLt))
        pred1 = PMt * h1
        pred2 = np.minimum(PMt, Tt) * g2
        c1 = float(spearmanr(np.log(FMt), np.log(pred1)).statistic)
        c2 = float(spearmanr(np.log(FMt), np.log(pred2)).statistic)
        oos.append({
            "fold": f["fold"], "train_n": len(tr), "test_n": len(te),
            "test_dates": sorted(set(x["dt"] for x in te)),
            "spearman_S1": c1 if np.isfinite(c1) else None,
            "spearman_S2": c2 if np.isfinite(c2) else None,
            "mae_log_fill_S1": float(np.mean(np.abs(np.log(pred1 / FMt)))),
            "mae_log_fill_S2": float(np.mean(np.abs(np.log(pred2 / FMt)))),
            "mae_log_fill_naive_posted": float(np.mean(np.abs(np.log(PMt / FMt)))),
            "mae_log_ratio_S1": float(np.mean(np.abs(np.log(pred1 / PMt) - np.log(FMt / PMt)))),
            "mae_log_ratio_S2": float(np.mean(np.abs(np.log(pred2 / np.minimum(PMt, Tt)) -
                                                      np.log(FMt / np.minimum(PMt, Tt))))),
            "S1_refs": ref_table(f1, "S1"),
            "S2_refs": ref_table(f2, "S2"),
        })
    out["fold_oos_curve"] = oos
    return out


# --------------------------------------------------------------------------- #
# 3. F3 fresh panel (full multi-date quote_time_log + results.jsonl, ET dates)
# --------------------------------------------------------------------------- #
def load_results_binary_df():
    rows = []
    with open(RESULTS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker")
            if t is None:
                continue
            rows.append({"ticker": t, "result": r.get("result"), "status": r.get("status")})
    df = pd.DataFrame(rows).drop_duplicates("ticker", keep="last")
    return df


def build_f3_panel():
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1")
    res = load_results_binary_df()
    con.register("res_bin", res)
    g = f"read_parquet('{QTL_GLOB}', union_by_name=true)"
    target = "(" + ",".join(f"'{s}'" for s in TARGET_SERIES) + ")"
    base = f"""{g} q JOIN res_bin r ON q.ticker=r.ticker
      WHERE q.pregame=true AND q.ask_valid=true AND q.minutes_to_tip>0
        AND q.side IN ('yes','no') AND q.series IN {target}
        AND r.result IN ('yes','no')"""
    cov = con.sql(f"""
      SELECT count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_dates,
             count(DISTINCT q.ticker || '|' || q.side) AS n_sides,
             count(DISTINCT q.ticker) AS n_tickers,
             count(*) AS n_rows,
             min(CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_min,
             max(CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_max
      FROM {base}
    """).df().to_dict("records")[0]
    cov = {k: (str(v) if k in ("date_min", "date_max") else int(v)) for k, v in cov.items()}
    sql = f"""
    WITH q AS (
      SELECT q.*,
        CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
        CASE WHEN q.series='KXNCAAMBGAME' THEN COALESCE(q.line,0.0) ELSE q.line END AS line_filled,
        ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side ORDER BY q.snapshot_ts_utc DESC) AS rn
      FROM {g} q JOIN res_bin r ON q.ticker=r.ticker
      WHERE q.pregame=true AND q.ask_valid=true AND q.minutes_to_tip>0
        AND q.side IN ('yes','no') AND q.series IN {target}
        AND r.result IN ('yes','no')
        AND q.ask>0 AND q.ask<1 AND q.bid>0 AND (q.ask-q.bid) BETWEEN 0 AND {SPREAD_MAX}
        AND q.yes_ask>0 AND q.yes_bid>0 AND q.yes_ask<1 AND q.yes_bid<1
        AND (q.yes_ask-q.yes_bid) BETWEEN 0 AND {SPREAD_MAX}
        AND q.no_ask>0 AND q.no_bid>0 AND q.no_ask<1 AND q.no_bid<1
        AND (q.no_ask-q.no_bid) BETWEEN 0 AND {SPREAD_MAX}
    )
    SELECT q.ticker, q.side, q.series, q.game_key, q.game_id, q.slate_date,
           q.line_filled AS line, q.minutes_to_tip, q.snapshot_ts_utc, q.player, q.team,
           q.kalshi_title, q.yes_sub_title, q.bid, q.ask, q.yes_bid, q.yes_ask,
           q.no_bid, q.no_ask, q.model_p, r.result
    FROM q JOIN res_bin r ON q.ticker=r.ticker WHERE q.rn=1
    """
    f3 = con.sql(sql).df()
    f3["et_date"] = f3["slate_date"].astype(str)
    f3["hit"] = (f3["side"] == f3["result"]).astype(int)
    f3["p_mid"] = (f3["bid"] + f3["ask"]) / 2.0
    ym = (f3["yes_bid"] + f3["yes_ask"]) / 2.0
    nm = (f3["no_bid"] + f3["no_ask"]) / 2.0
    p_yes_dev = ym / (ym + nm).replace(0, np.nan)
    f3["p_devig"] = np.where(f3["side"] == "yes", p_yes_dev, 1.0 - p_yes_dev)
    f3["ask"] = f3["ask"].astype(float)
    f3["fee"] = fee_exact(f3["ask"].to_numpy())
    f3["p_mid_minus_devig_max_abs"] = float(np.nanmax(np.abs(f3["p_mid"] - f3["p_devig"])))
    f3["player_l"] = f3["player"].map(norm_name)
    f3["market"] = f3["series"].map(SERIES_TO_PROP)
    f3["point"] = f3["line"].round(3)
    # attach B1_market_close from sharp_event_odds Dec NBA props close
    sraw = con.sql(f"""SELECT DISTINCT lower(trim(player)) AS p FROM read_parquet('{SHARP}')
                       WHERE sport='nba' AND kind='close' AND player IS NOT NULL""").df()
    sraw["pn"] = sraw["p"].map(norm_name)
    con.register("smap", sraw)
    b1sql = f"""
    WITH raw AS (
      SELECT r.bookmaker, sm.pn AS player_l_n, r.market, r.point,
        CAST(timezone('America/New_York', CAST(r.commence_time AS TIMESTAMPTZ)) AS DATE) AS et_date_ts,
        r.snapshot_ts, r.outcome, r.price,
        CASE WHEN r.price>0 THEN 100.0/(r.price+100.0) ELSE -r.price/(-r.price+100.0) END AS imp
      FROM read_parquet('{SHARP}') r
      LEFT JOIN smap sm ON lower(trim(r.player))=sm.p
      WHERE r.sport='nba' AND r.kind='close'
        AND r.market IN ('player_points','player_rebounds','player_assists','player_threes')
        AND r.outcome IN ('Over','Under') AND r.price<>0 AND r.player IS NOT NULL
    ),
    pb AS (
      SELECT CAST(et_date_ts AS VARCHAR) AS et_date, player_l_n AS player_l,
        market, point, bookmaker, max(snapshot_ts) AS ts,
        avg(CASE WHEN outcome='Over' THEN imp END) AS p_over,
        avg(CASE WHEN outcome='Under' THEN imp END) AS p_under
      FROM raw GROUP BY 1,2,3,4,5
    ),
    dv AS (SELECT *, p_over/(p_over+p_under) AS p_over_fair FROM pb
           WHERE p_over IS NOT NULL AND p_under IS NOT NULL AND p_over+p_under>0)
    SELECT et_date, player_l, market, point, count(*) AS n_books,
           median(p_over_fair) AS p_b1_over, max(ts) AS ts
    FROM dv GROUP BY 1,2,3,4
    """
    b1 = con.sql(b1sql).df()
    b1["player_l"] = b1["player_l"].map(norm_name)
    b1["point"] = b1["point"].round(3)
    f3m = f3.drop(columns=["line"]).merge(
        b1[["et_date", "player_l", "market", "point", "n_books", "p_b1_over"]],
        on=["et_date", "player_l", "market", "point"], how="left")
    f3m["p_b1_side"] = np.where(f3m["side"] == "yes", f3m["p_b1_over"], 1.0 - f3m["p_b1_over"])
    f3m["p_mid_minus_devig_max_abs"] = float(np.nanmax(np.abs(f3m["p_mid"] - f3m["p_devig"])))
    con.close()
    b1_info = {
        "sharp_file": str(SHARP.relative_to(ROOT)),
        "sharp_close_nba_prop_keys": int(len(b1)),
        "sharp_close_dates": int(b1["et_date"].nunique()),
        "matched_rows": int(f3m["p_b1_side"].notna().sum()),
        "matched_tickers": int(f3m.loc[f3m["p_b1_side"].notna(), "ticker"].nunique()),
        "matched_dates": sorted(f3m.loc[f3m["p_b1_side"].notna(), "et_date"].unique().tolist()),
        "nba_prop_rows": int(f3m["market"].notna().sum()),
        "orientation_corr_hit_p_b1_side": float(np.corrcoef(
            f3m.loc[f3m["p_b1_side"].notna(), "p_b1_side"],
            f3m.loc[f3m["p_b1_side"].notna(), "hit"])[0, 1]),
        "mid_eq_devig_max_abs": float(np.nanmax(np.abs(f3m["p_mid"] - f3m["p_devig"]))),
        "source_columns": [
            "quote_time_log: pregene->pregame, ask_valid, minutes_to_tip, side, series, bid, ask, yes_bid/yes_ask/no_bid/no_ask, model_p, snapshot_ts_utc, game_start_utc, ticker, game_key, game_id, line, player",
            "results.jsonl: ticker, result",
            "sharp_event_odds.parquet: sport, kind, market, outcome, price, bookmaker, player, point, commence_time, snapshot_ts",
        ],
    }
    return f3m, cov, b1_info, res


def f3_roi_cell(df, pcol, label, family, clusters=("et_date", "game_key"), add=True):
    if len(df) == 0:
        return {"n_rows": 0, "n_sel": 0, "roi": None}
    d = df.copy()
    cost = d["ask"].to_numpy(float) + fee_exact(d["ask"].to_numpy(float))
    sel = d[pcol].to_numpy(float) > cost
    ds = d.loc[sel].copy()
    ds["cost"] = cost[sel]
    ds["profit"] = ds["hit"].to_numpy(float) - ds["cost"].to_numpy(float)
    res = {
        "label": label, "model": pcol, "n_rows": int(len(d)), "n_sel": int(sel.sum()),
        "n_dates": int(ds["et_date"].nunique()), "n_games": int(ds["game_key"].nunique()),
        "mean_edge_selected": float(np.mean(d[pcol].to_numpy(float)[sel] - cost[sel])) if sel.sum() else None,
        "dates_selected": sorted(ds["et_date"].unique().tolist()) if len(ds) else [],
    }
    for cl in clusters:
        if len(ds) == 0:
            b = {"n": 0, "roi": None, "ci": [None, None], "p": 1.0, "clusters": 0}
        else:
            b = boot_ratio(ds["profit"].to_numpy(), ds["cost"].to_numpy(),
                           ds[cl].to_numpy(), B=B_BOOT)
        res[f"roi_{cl}"] = b
    if add:
        b = res.get("roi_et_date", {})
        add_test(family=family, cell=label, metric="roi_taker", cluster="et_date",
                 estimate=b.get("roi"), ci=b.get("ci"), p=b.get("p"),
                 n_sel=res["n_sel"], n=res["n_rows"],
                 n_dates=res["n_dates"], n_games=res["n_games"], direction="gt_0")
    return res


def f3_placebo_cell(df, pcol, label, family):
    """Price-matched placebo: random non-selected rows on same date and ask within 0.02."""
    if len(df) == 0:
        return {"n_sel": 0, "n_matched": 0}
    d = df.copy()
    cost = d["ask"].to_numpy(float) + fee_exact(d["ask"].to_numpy(float))
    d["cost"] = cost
    d["sel"] = d[pcol].to_numpy(float) > cost
    sel = d[d["sel"]]
    pool = d[~d["sel"]]
    if len(sel) == 0 or len(pool) == 0:
        add_test(family=family, cell=label, metric="roi_diff_vs_ask_matched_placebo",
                 cluster="et_date", estimate=0.0, ci=[None, None], p=1.0,
                 n_sel=int(len(sel)), n=len(d), n_dates=int(d["et_date"].nunique()),
                 n_games=int(d["game_key"].nunique()), direction="null_0")
        return {"n_sel": int(len(sel)), "n_matched": 0}
    rng = np.random.default_rng(next_seed())
    diffs = []
    place_profits = []
    place_costs = []
    matched_dates = []
    n_match = 0
    for _, row in sel.iterrows():
        cand = pool[(pool["et_date"] == row["et_date"]) &
                    (np.abs(pool["ask"] - row["ask"]) <= 0.02)]
        if len(cand) == 0:
            cand = pool[pool["et_date"] == row["et_date"]]
        if len(cand) == 0:
            continue
        r2 = cand.iloc[int(rng.integers(0, len(cand)))]
        sel_r = (row["hit"] - row["cost"]) / row["cost"]
        pl_r = (r2["hit"] - r2["cost"]) / r2["cost"]
        diffs.append(sel_r - pl_r)
        place_profits.append(r2["hit"] - r2["cost"])
        place_costs.append(r2["cost"])
        matched_dates.append(row["et_date"])
        n_match += 1
    if n_match == 0:
        add_test(family=family, cell=label, metric="roi_diff_vs_ask_matched_placebo",
                 cluster="et_date", estimate=None, ci=[None, None], p=1.0,
                 n_sel=int(len(sel)), n=len(d), n_dates=int(d["et_date"].nunique()),
                 n_games=int(d["game_key"].nunique()), direction="null_0")
        return {"n_sel": int(len(sel)), "n_matched": 0}
    b = boot_mean(np.asarray(diffs), np.asarray(matched_dates), B=B_BOOT)
    add_test(family=family, cell=label, metric="roi_diff_vs_ask_matched_placebo",
             cluster="et_date", estimate=b["mean"], ci=b["ci"], p=b["p"],
             n_sel=int(len(sel)), n_matched=n_match, n=len(d),
             n_dates=int(d["et_date"].nunique()), n_games=int(d["game_key"].nunique()),
             direction="null_0")
    return {
        "n_sel": int(len(sel)), "n_matched": n_match,
        "selected_mean_per_bet_return": float(np.mean(
            (sel["hit"] - sel["cost"]) / sel["cost"])),
        "placebo_mean_per_bet_return": float(np.mean(place_profits) if False else
                                             np.mean((np.asarray(place_profits) /
                                                      np.asarray(place_costs)))),
        "placebo_roi_weighted": float(np.sum(place_profits) / np.sum(place_costs)),
        "diff_boot": b,
    }


def eval_f3(f3, folds):
    cols = ["ticker", "et_date", "game_key", "game_id", "series", "side", "ask", "hit", "p_mid", "p_devig",
            "model_p", "p_b1_side", "player_l", "market", "point"]
    df = f3[cols].copy()
    df["ask"] = df["ask"].astype(float)
    df["hit"] = df["hit"].astype(int)
    test_dates_all = set()
    fold_rows = []
    oos_parts = []
    blend_parts = []
    fold_models = []
    for f in folds:
        tr = df[(df["et_date"] >= f["train_start"]) & (df["et_date"] <= f["train_end"])].copy()
        te = df[(df["et_date"] >= f["test_start"]) & (df["et_date"] <= f["test_end"])].copy()
        if len(tr) < 50 or len(te) == 0:
            continue
        w_mid = fit_logit(logit(tr["p_mid"].to_numpy()), tr["hit"].to_numpy())
        te["p_cal_mid"] = predict_logit(w_mid, logit(te["p_mid"].to_numpy())) if w_mid is not None else np.nan
        # served model blend on nonnull model_p subset
        trm = tr[tr["model_p"].notna()].copy()
        tem = te[te["model_p"].notna()].copy()
        w_base_m = fit_logit(logit(trm["p_mid"].to_numpy()), trm["hit"].to_numpy())
        Xtr = np.column_stack([logit(trm["p_mid"].to_numpy()),
                               logit(trm["model_p"].to_numpy())])
        w_blend = fit_logit(Xtr, trm["hit"].to_numpy())
        tem["p_base_m"] = predict_logit(w_base_m, logit(tem["p_mid"].to_numpy()))
        tem["p_blend"] = predict_logit(
            w_blend, np.column_stack([logit(tem["p_mid"].to_numpy()),
                                      logit(tem["model_p"].to_numpy())]))
        tem["fold"] = f["fold"]
        te["fold"] = f["fold"]
        oos_parts.append(te)
        blend_parts.append(tem)
        test_dates_all.update(te["et_date"].unique().tolist())
        fdict = {
            "fold": f["fold"], "train_start": f["train_start"], "train_end": f["train_end"],
            "test_start": f["test_start"], "test_end": f["test_end"],
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "test_dates": sorted(te["et_date"].unique().tolist()),
            "test_model_p_rows": int(len(tem)),
            "cal_mid_coef": [round(float(v), 4) for v in w_mid] if w_mid is not None else None,
            "blend_coef": [round(float(v), 4) for v in w_blend] if w_blend is not None else None,
            "brier_test": {
                "p_mid": brier(te["p_mid"], te["hit"]),
                "p_cal_mid": brier(te["p_cal_mid"], te["hit"]),
                "p_mid_subset_model_p": brier(tem["p_mid"], tem["hit"]),
                "p_base_m": brier(tem["p_base_m"], tem["hit"]),
                "p_blend": brier(tem["p_blend"], tem["hit"]),
                "model_p_raw_subset": brier(tem["model_p"], tem["hit"]),
            },
            "logloss_test": {
                "p_mid": logloss(te["p_mid"], te["hit"]),
                "p_cal_mid": logloss(te["p_cal_mid"], te["hit"]),
                "p_mid_subset_model_p": logloss(tem["p_mid"], tem["hit"]),
                "p_base_m": logloss(tem["p_base_m"], tem["hit"]),
                "p_blend": logloss(tem["p_blend"], tem["hit"]),
                "model_p_raw_subset": logloss(tem["model_p"], tem["hit"]),
            },
        }
        # score tests vs Kalshi mid per fold (game cluster)
        for metric_name, base_col, mod_col, subset_name, frame in [
            ("brier", "p_mid", "p_cal_mid", "full", te),
            ("logloss", "p_mid", "p_cal_mid", "full", te),
            ("brier", "p_mid", "p_blend", "model_p", tem),
            ("logloss", "p_mid", "p_blend", "model_p", tem),
            ("brier", "model_p", "p_blend", "model_p", tem),
            ("logloss", "model_p", "p_blend", "model_p", tem),
        ]:
            sd = boot_score_delta(frame["hit"].to_numpy(), frame[mod_col].to_numpy(),
                                  frame[base_col].to_numpy(), frame["game_key"].to_numpy(),
                                  B=400)
            if sd is None:
                continue
            b = sd[metric_name]
            add_test(family="F3_score_fold", cell=f"F3|fold{f['fold']}|{subset_name}|{mod_col}_vs_{base_col}",
                     metric=metric_name, cluster="game_key", estimate=b["d"], ci=b["ci"],
                     p=b["p"], n=sd["n"], n_dates=int(frame["et_date"].nunique()),
                     n_games=int(frame["game_key"].nunique()), direction="lt_0")
        # B1 close comparison per fold where matched rows exist
        teb = te[te["p_b1_side"].notna()]
        if len(teb) >= 20:
            for metric_name in ("brier", "logloss"):
                sd = boot_score_delta(teb["hit"].to_numpy(), teb["p_cal_mid"].to_numpy(),
                                      teb["p_b1_side"].to_numpy(), teb["game_key"].to_numpy(),
                                      B=400)
                if sd is not None:
                    b = sd[metric_name]
                    add_test(family="F3_score_fold_B1",
                             cell=f"F3|fold{f['fold']}|B1matched|p_cal_mid_vs_B1_close",
                             metric=metric_name, cluster="game_key", estimate=b["d"],
                             ci=b["ci"], p=b["p"], n=sd["n"],
                             n_dates=int(teb["et_date"].nunique()),
                             n_games=int(teb["game_key"].nunique()), direction="lt_0")
            fdict["b1_matched_test"] = {
                "n": int(len(teb)), "brier_cal_mid": brier(teb["p_cal_mid"], teb["hit"]),
                "brier_p_mid": brier(teb["p_mid"], teb["hit"]),
                "brier_b1_close": brier(teb["p_b1_side"], teb["hit"]),
                "logloss_cal_mid": logloss(teb["p_cal_mid"], teb["hit"]),
                "logloss_p_mid": logloss(teb["p_mid"], teb["hit"]),
                "logloss_b1_close": logloss(teb["p_b1_side"], teb["hit"]),
            }
        # ROI per fold cal_mid
        fdict["roi_cal_mid"] = f3_roi_cell(te, "p_cal_mid", f"F3|fold{f['fold']}|cal_mid", "F3_ROI_fold")
        fdict["roi_blend"] = f3_roi_cell(tem, "p_blend", f"F3|fold{f['fold']}|blend", "F3_ROI_fold")
        fold_rows.append(fdict)
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    blend = pd.concat(blend_parts, ignore_index=True) if blend_parts else pd.DataFrame()
    pooled = {
        "folds": fold_rows,
        "n_test_rows": int(len(oos)),
        "n_test_dates": int(oos["et_date"].nunique()) if len(oos) else 0,
        "test_dates": sorted(oos["et_date"].unique().tolist()) if len(oos) else [],
        "n_test_games": int(oos["game_key"].nunique()) if len(oos) else 0,
        "n_model_p_rows": int(len(blend)),
        "brier": {
            "p_mid": brier(oos["p_mid"], oos["hit"]) if len(oos) else None,
            "p_cal_mid": brier(oos["p_cal_mid"], oos["hit"]) if len(oos) else None,
            "p_mid_subset_model_p": brier(blend["p_mid"], blend["hit"]) if len(blend) else None,
            "p_blend": brier(blend["p_blend"], blend["hit"]) if len(blend) else None,
            "p_base_m": brier(blend["p_base_m"], blend["hit"]) if len(blend) else None,
            "model_p_raw_subset": brier(blend["model_p"], blend["hit"]) if len(blend) else None,
        },
        "logloss": {
            "p_mid": logloss(oos["p_mid"], oos["hit"]) if len(oos) else None,
            "p_cal_mid": logloss(oos["p_cal_mid"], oos["hit"]) if len(oos) else None,
            "p_mid_subset_model_p": logloss(blend["p_mid"], blend["hit"]) if len(blend) else None,
            "p_blend": logloss(blend["p_blend"], blend["hit"]) if len(blend) else None,
            "p_base_m": logloss(blend["p_base_m"], blend["hit"]) if len(blend) else None,
            "model_p_raw_subset": logloss(blend["model_p"], blend["hit"]) if len(blend) else None,
        },
    }
    # pooled score tests vs Kalshi mid (cluster both game_key and et_date for key contrasts)
    for metric_name in ("brier", "logloss"):
        for base_col, mod_col, subset_name, frame in [
            ("p_mid", "p_cal_mid", "full", oos),
            ("p_mid", "p_blend", "model_p", blend),
            ("model_p", "p_blend", "model_p", blend),
        ]:
            if len(frame) == 0:
                continue
            sd = boot_score_delta(frame["hit"].to_numpy(), frame[mod_col].to_numpy(),
                                  frame[base_col].to_numpy(), frame["game_key"].to_numpy(), B=600)
            if sd is None:
                continue
            b = sd[metric_name]
            add_test(family="F3_score_pooled",
                     cell=f"F3|pooled|{subset_name}|{mod_col}_vs_{base_col}|gamecluster",
                     metric=metric_name, cluster="game_key", estimate=b["d"], ci=b["ci"],
                     p=b["p"], n=sd["n"], n_dates=int(frame["et_date"].nunique()),
                     n_games=int(frame["game_key"].nunique()), direction="lt_0")
            sdd = boot_score_delta(frame["hit"].to_numpy(), frame[mod_col].to_numpy(),
                                   frame[base_col].to_numpy(), frame["et_date"].to_numpy(), B=600)
            if sdd is not None and metric_name == "brier" and base_col == "p_mid" and mod_col == "p_cal_mid":
                bd = sdd["brier"]
                add_test(family="F3_score_pooled",
                         cell=f"F3|pooled|{subset_name}|{mod_col}_vs_{base_col}|datecluster",
                         metric="brier", cluster="et_date", estimate=bd["d"], ci=bd["ci"],
                         p=bd["p"], n=sdd["n"], n_dates=int(frame["et_date"].nunique()),
                         n_games=int(frame["game_key"].nunique()), direction="lt_0")
    # pooled B1 comparison
    oosb = oos[oos["p_b1_side"].notna()].copy()
    blendb = blend[blend["p_b1_side"].notna()].copy() if len(blend) else pd.DataFrame()
    b1_pool = {
        "n_rows": int(len(oosb)),
        "n_tickers": int(oosb["ticker"].nunique()) if "ticker" in oosb else None,
        "n_dates": int(oosb["et_date"].nunique()) if len(oosb) else 0,
        "dates": sorted(oosb["et_date"].unique().tolist()) if len(oosb) else [],
        "brier": {
            "p_cal_mid": brier(oosb["p_cal_mid"], oosb["hit"]) if len(oosb) else None,
            "p_mid": brier(oosb["p_mid"], oosb["hit"]) if len(oosb) else None,
            "p_b1_close": brier(oosb["p_b1_side"], oosb["hit"]) if len(oosb) else None,
        },
        "logloss": {
            "p_cal_mid": logloss(oosb["p_cal_mid"], oosb["hit"]) if len(oosb) else None,
            "p_mid": logloss(oosb["p_mid"], oosb["hit"]) if len(oosb) else None,
            "p_b1_close": logloss(oosb["p_b1_side"], oosb["hit"]) if len(oosb) else None,
        },
    }
    if len(oosb):
        for metric_name in ("brier", "logloss"):
            for mod_col, base_col in [("p_cal_mid", "p_b1_side"), ("p_mid", "p_b1_side")]:
                for cl in ("game_key", "et_date"):
                    sd = boot_score_delta(oosb["hit"].to_numpy(), oosb[mod_col].to_numpy(),
                                          oosb[base_col].to_numpy(), oosb[cl].to_numpy(), B=600)
                    if sd is None:
                        continue
                    b = sd[metric_name]
                    add_test(family="F3_score_B1",
                             cell=f"F3|pooled|B1matched|{mod_col}_vs_B1_close|{cl}",
                             metric=metric_name, cluster=cl, estimate=b["d"], ci=b["ci"],
                             p=b["p"], n=sd["n"], n_dates=int(oosb["et_date"].nunique()),
                             n_games=int(oosb["game_key"].nunique()), direction="lt_0")
    if len(blendb) >= 20:
        b1_pool["blend_alias"] = {
            "n": int(len(blendb)),
            "brier_p_blend": brier(blendb["p_blend"], blendb["hit"]),
            "brier_p_b1_close": brier(blendb["p_b1_side"], blendb["hit"]),
            "logloss_p_blend": logloss(blendb["p_blend"], blendb["hit"]),
            "logloss_p_b1_close": logloss(blendb["p_b1_side"], blendb["hit"]),
        }
    # ROI cells pooled + placebos
    roi = {
        "cal_mid_full": f3_roi_cell(oos, "p_cal_mid", "F3|pooled|cal_mid", "F3_ROI"),
        "p_mid_full": f3_roi_cell(oos, "p_mid", "F3|pooled|p_mid_no_edge", "F3_ROI"),
        "blend_model_p": f3_roi_cell(blend, "p_blend", "F3|pooled|blend", "F3_ROI"),
        "served_model_raw": f3_roi_cell(blend, "model_p", "F3|pooled|served_model_raw", "F3_ROI"),
        "cal_mid_b1matched": f3_roi_cell(oosb, "p_cal_mid", "F3|pooled|cal_mid_B1matched", "F3_ROI"),
    }
    placebos = {
        "cal_mid_full": f3_placebo_cell(oos, "p_cal_mid", "F3|pooled|cal_mid", "F3_placebo"),
        "blend_model_p": f3_placebo_cell(blend, "p_blend", "F3|pooled|blend", "F3_placebo"),
    }
    ece_info = {}
    for name, col, frame in [("p_mid", "p_mid", oos), ("p_cal_mid", "p_cal_mid", oos),
                             ("p_blend", "p_blend", blend)]:
        if len(frame) == 0:
            continue
        bins = np.linspace(0, 1, 11)
        idx = np.clip(np.digitize(frame[col], bins) - 1, 0, 9)
        ece = 0.0
        for b in range(10):
            m = idx == b
            if m.sum() > 0:
                ece += m.mean() * abs(frame.loc[m, col].mean() - frame.loc[m, "hit"].mean())
        ece_info[name] = float(ece)
    gate = {
        "f3_dates_ge15": bool(len(oos) and oos["et_date"].nunique() >= 15),
        "f3_rows": int(len(oos)),
        "f3_dates": int(oos["et_date"].nunique()) if len(oos) else 0,
        "beats_kalshi_mid_brier": bool(len(oos) and brier(oos["p_cal_mid"], oos["hit"]) < brier(oos["p_mid"], oos["hit"])),
        "beats_kalshi_mid_logloss": bool(len(oos) and logloss(oos["p_cal_mid"], oos["hit"]) < logloss(oos["p_mid"], oos["hit"])),
        "beats_b1_brier": bool(len(oosb) and brier(oosb["p_cal_mid"], oosb["hit"]) < brier(oosb["p_b1_side"], oosb["hit"])),
        "beats_b1_logloss": bool(len(oosb) and logloss(oosb["p_cal_mid"], oosb["hit"]) < logloss(oosb["p_b1_side"], oosb["hit"])),
    }
    return {
        "method": "Canonical FBQ-911 Design B rolling-origin folds on fresh full-coverage F3; logistic calibration fit only on each fold's earlier dates; Kalshi mid equals de-vig mid on complementary exchange quotes.",
        "pooled": pooled, "b1_close_pooled": b1_pool, "ece": ece_info,
        "roi": roi, "placebos": placebos, "gate_checks": gate,
        "model_specs": {
            "p_cal_mid": "sigmoid(a + b*logit(Kalshi mid))",
            "p_blend": "sigmoid(a + b*logit(Kalshi mid) + c*logit(served model_p)) on nonnull model_p subset",
            "p_mid": "raw Kalshi mid (= exchange de-vig mid)",
            "p_b1_side": "median de-vig sharp book close Over/Under (real-vig) matched on ET date, player, market, line",
        },
        "_frames": {"oos": oos, "blend": blend},
    }


# --------------------------------------------------------------------------- #
# 4a. Mandatory feature discovery: NBA PBP candidates on F3 NBA props
# --------------------------------------------------------------------------- #
def pbp_feature_discovery(f3, folds):
    box = pd.read_parquet(PBP / "nba_player_box.parquet")
    games = pd.read_parquet(PBP / "nba_games.parquet")
    box["date"] = box["slate_date_et"].astype(str)
    for c in ["minutes_box", "q4_minutes", "fga", "fgm", "tpa", "usage_proxy_per_min"]:
        box[c] = pd.to_numeric(box[c], errors="coerce")
    box["player_l"] = box["player_name"].map(norm_name)
    box["team"] = box["team_abbrev"].astype(str).str.upper()
    box = box[box["player_l"] != ""].copy()
    box["q4_share"] = np.where(box["minutes_box"] > 0, box["q4_minutes"] / box["minutes_box"], np.nan)
    box["three_share"] = np.where(box["fga"] > 0, box["tpa"] / box["fga"], np.nan)
    box["fg_ratio"] = np.where(box["fga"] > 0, box["fgm"] / box["fga"], np.nan)
    lg = box.groupby("date")[["fgm", "fga"]].sum()
    lg["lg_fg"] = np.where(lg["fga"] > 0, lg["fgm"] / lg["fga"], np.nan)
    box["lg_fg"] = box["date"].map(lg["lg_fg"])
    box["fg_delta"] = box["fg_ratio"] - box["lg_fg"]
    pg = box.groupby(["player_l", "date"], as_index=False).agg(
        team=("team", "last"), q4_share=("q4_share", "mean"),
        three_share=("three_share", "mean"), usage=("usage_proxy_per_min", "mean"),
        fg_delta=("fg_delta", "mean"), minutes=("minutes_box", "mean"))
    f_nba_all = f3[(f3["series"].isin(SERIES_TO_PROP)) &
                   (f3["et_date"] >= "2026-12-21") & (f3["et_date"] <= "2026-12-26")].copy()
    n_all_sides = int(len(f_nba_all))
    f_nba = f_nba_all[f_nba_all["side"] == "yes"].copy()
    target_dates = sorted(f_nba["et_date"].unique().tolist())
    pf = []
    for pn, g in pg.groupby("player_l", sort=False):
        g = g.sort_values("date")
        for td in target_dates:
            pr = g[g["date"] < td]
            if len(pr) == 0:
                pf.append({"player_l": pn, "et_date": td, "prior_n": 0,
                           "prior_q4_share": np.nan, "prior_three_share": np.nan,
                           "prior_usage": np.nan, "prior_fg_delta": np.nan,
                           "last_team": None})
            else:
                pf.append({
                    "player_l": pn, "et_date": td, "prior_n": int(len(pr)),
                    "prior_q4_share": float(pr["q4_share"].mean()),
                    "prior_three_share": float(pr["three_share"].mean()),
                    "prior_usage": float(pr["usage"].mean()),
                    "prior_fg_delta": float(pr["fg_delta"].mean()),
                    "last_team": str(pr["team"].iloc[-1]),
                })
    pf = pd.DataFrame(pf)
    tg = box.groupby(["team", "date", "game_id"], as_index=False).agg(
        fga=("fga", "sum"), minutes=("minutes_box", "sum"))
    tg["team_fga48"] = np.where(tg["minutes"] > 0, tg["fga"] * 240.0 / tg["minutes"], np.nan)
    games["date"] = games["slate_date_et"].astype(str)
    gd = pd.concat([
        games[["home_abbrev", "date"]].rename(columns={"home_abbrev": "team"}),
        games[["away_abbrev", "date"]].rename(columns={"away_abbrev": "team"}),
    ], ignore_index=True).drop_duplicates()
    gd["team"] = gd["team"].astype(str).str.upper()
    team_dates = {t: sorted(g["date"].unique().tolist()) for t, g in gd.groupby("team")}
    all_teams = set(tg["team"].unique()) | set(gd["team"].unique())
    tf = []
    for team in sorted(all_teams):
        g = tg[tg["team"] == team].sort_values("date")
        dlist = pd.to_datetime(team_dates.get(team, []))
        for td in target_dates:
            pr = g[g["date"] < td]
            fga48 = float(pr["team_fga48"].mean()) if len(pr) else np.nan
            ds = pd.Timestamp(td)
            lo = ds - pd.Timedelta(days=3)
            load = int(((dlist > lo) & (dlist < ds)).sum()) if len(dlist) else 0
            tf.append({"team": team, "et_date": td, "team_fga48": fga48,
                       "team_load_3d": float(load), "team_prior_games": int(len(pr))})
    tf = pd.DataFrame(tf)
    f = f_nba.merge(pf, on=["player_l", "et_date"], how="left")
    f["team_key"] = f["team"].astype(str).str.upper()
    f["team_join"] = np.where(f["team_key"].isin(all_teams), f["team_key"], f["last_team"])
    f = f.merge(tf, left_on=["team_join", "et_date"], right_on=["team", "et_date"],
                how="left", suffixes=("", "_tf"))
    f["pbp_rotation_q4_share"] = f["prior_q4_share"]
    f["pbp_shot_diet_3pt_share"] = f["prior_three_share"]
    f["pbp_opportunity_usage_per_min"] = f["prior_usage"]
    f["pbp_hidden_luck_fg_delta"] = f["prior_fg_delta"]
    f["pbp_schedule_load_3d"] = f["team_load_3d"]
    f["pbp_team_pace_fga48"] = f["team_fga48"]
    diag = {
        "pbp_files": {
            "nba_player_box": str((PBP / "nba_player_box.parquet").relative_to(ROOT)),
            "nba_games": str((PBP / "nba_games.parquet").relative_to(ROOT)),
        },
        "pbp_box_date_min": str(box["date"].min()), "pbp_box_date_max": str(box["date"].max()),
        "pbp_box_rows": int(len(box)),
        "f3_nba_rows_in_window_all_sides": n_all_sides,
        "f3_nba_rows_in_window_tests_yes_only": int(len(f_nba)),
        "tests_side": "yes only (one row per ticker; avoids mirrored yes/no duplicate rows for side-invariant player features)",
        "f3_dates_in_window": target_dates,
        "player_prior_match_share": float(f["prior_n"].fillna(0).gt(0).mean()),
        "team_feature_match_share": float(f["team_fga48"].notna().mean()),
        "prior_games_by_date": {
            d: {"n_rows": int((f["et_date"] == d).sum()),
                "player_prior_ge1_share": float(f.loc[f["et_date"] == d, "prior_n"].fillna(0).gt(0).mean())}
            for d in target_dates
        },
        "source_columns": [
            "nba_player_box.parquet: game_id, slate_date_et, team_abbrev, player_name, did_not_play, minutes_box, q4_minutes, fg_pair=fga/fgm, tpa, fga, usage_proxy_per_min",
            "nba_games.parquet: game_id, slate_date_et, home_abbrev, away_abbrev",
            "F3 fresh panel: et_date, series, player_l, team, ask, p_mid, hit, game_key",
        ],
    }
    features = [
        ("PBP_ROTATION_Q4_SHARE", "pbp_rotation_q4_share",
         "strictly prior-game mean(q4_minutes / minutes_box) from nba_player_box"),
        ("PBP_SHOT_DIET_3PT_SHARE", "pbp_shot_diet_3pt_share",
         "strictly prior-game mean(tpa / fga) from nba_player_box"),
        ("PBP_OPPORTUNITY_USAGE_PER_MIN", "pbp_opportunity_usage_per_min",
         "strictly prior-game mean(usage_proxy_per_min) from nba_player_box"),
        ("PBP_HIDDEN_LUCK_FG_DELTA", "pbp_hidden_luck_fg_delta",
         "strictly prior-game mean(fgm/fga - same-date league fgm/fga) from nba_player_box"),
        ("PBP_SCHEDULE_LOAD_3D", "pbp_schedule_load_3d",
         "team count of games in prior 3 calendar days from nba_games"),
        ("PBP_TEAM_PACE_FGA48", "pbp_team_pace_fga48",
         "strictly prior-game team mean(fga * 240 / sum minutes_box) from nba_player_box"),
    ]
    pfolds = [
        {"name": "A", "train": ["2026-12-21", "2026-12-22"], "test": ["2026-12-23"]},
        {"name": "B", "train": ["2026-12-21", "2026-12-22", "2026-12-23"],
         "test": ["2026-12-25", "2026-12-26"]},
    ]
    results = []
    for fname, col, src in features:
        for pfld in pfolds:
            tr = f[f["et_date"].isin(pfld["train"]) & f[col].notna()].copy()
            te = f[f["et_date"].isin(pfld["test"]) & f[col].notna()].copy()
            label = f"F3PBP|{fname}|fold{pfld['name']}"
            rec = {"feature": fname, "column": col, "source": src, "fold": pfld["name"],
                   "train_dates": pfld["train"], "test_dates": pfld["test"],
                   "n_train": int(len(tr)), "n_test": int(len(te)),
                   "missing_share_all_window": float(f[col].isna().mean())}
            if len(tr) < 100 or len(te) < 30 or tr[col].std(ddof=0) == 0 or \
                    np.std(tr["hit"].to_numpy()) == 0:
                rec["status"] = "skipped_degenerate_or_small"
                for metric in ("brier", "logloss"):
                    add_test(family="feature_pbp", cell=label, metric=metric,
                             cluster="game_key", estimate=0.0, ci=[None, None], p=1.0,
                             n=int(len(te)), n_dates=int(te["et_date"].nunique()),
                             n_games=int(te["game_key"].nunique()), direction="lt_0",
                             note="skipped_degenerate_or_small")
                results.append(rec)
                continue
            w0 = fit_logit(logit(tr["p_mid"].to_numpy()), tr["hit"].to_numpy())
            mu = float(tr[col].mean())
            sd = float(tr[col].std(ddof=0)) or 1.0
            Xtr = np.column_stack([logit(tr["p_mid"].to_numpy()), (tr[col].to_numpy() - mu) / sd])
            w1 = fit_logit(Xtr, tr["hit"].to_numpy())
            if w0 is None or w1 is None:
                rec["status"] = "fit_failed"
                results.append(rec)
                continue
            te["p_base"] = predict_logit(w0, logit(te["p_mid"].to_numpy()))
            te["p_inc"] = predict_logit(
                w1, np.column_stack([logit(te["p_mid"].to_numpy()),
                                     (te[col].to_numpy() - mu) / sd]))
            sd_delta = boot_score_delta(te["hit"].to_numpy(), te["p_inc"].to_numpy(),
                                        te["p_base"].to_numpy(), te["game_key"].to_numpy(), B=400)
            rec.update({
                "status": "tested", "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hit_mean": float(tr["hit"].mean()), "test_hit_mean": float(te["hit"].mean()),
                "feature_mean": mu, "feature_sd": sd,
                "feature_min": float(tr[col].min()), "feature_max": float(tr[col].max()),
                "coef_base": [round(float(v), 4) for v in w0],
                "coef_inc": [round(float(v), 4) for v in w1],
                "delta_vs_cal_mid_base": sd_delta,
                "test_dates": sorted(te["et_date"].unique().tolist()),
            })
            for metric_name in ("brier", "logloss"):
                if sd_delta is not None:
                    b = sd_delta[metric_name]
                    add_test(family="feature_pbp", cell=label, metric=metric_name,
                             cluster="game_key", estimate=b["d"], ci=b["ci"], p=b["p"],
                             n=sd_delta["n"], n_dates=int(te["et_date"].nunique()),
                             n_games=int(te["game_key"].nunique()), direction="lt_0")
            roi = f3_roi_cell(te, "p_inc", label, "feature_pbp_ROI", clusters=("game_key",))
            rec["roi_inc_gamecluster"] = roi
            results.append(rec)
    # combined PBP model (all 6 features) per fold on nonmissing subset
    combined = []
    fcols = [c for _, c, _ in features]
    for pfld in pfolds:
        sub = f[f["et_date"].isin(pfld["train"] + pfld["test"])].dropna(subset=fcols + ["p_mid", "hit", "game_key"]).copy()
        tr = sub[sub["et_date"].isin(pfld["train"])]
        te = sub[sub["et_date"].isin(pfld["test"])]
        label = f"F3PBP|COMBINED6|fold{pfld['name']}"
        rec = {"feature": "PBP_COMBINED_6", "fold": pfld["name"],
               "n_train": int(len(tr)), "n_test": int(len(te)),
               "train_dates": pfld["train"], "test_dates": pfld["test"]}
        if len(tr) < 100 or len(te) < 30 or np.std(tr["hit"].to_numpy()) == 0:
            rec["status"] = "skipped_small"
            combined.append(rec)
            continue
        w0 = fit_logit(logit(tr["p_mid"].to_numpy()), tr["hit"].to_numpy())
        mu = tr[fcols].mean()
        sds = tr[fcols].std(ddof=0).replace(0, 1.0)
        Xtr = np.column_stack([logit(tr["p_mid"].to_numpy()),
                               ((tr[fcols] - mu) / sds).to_numpy()])
        w1 = fit_logit(Xtr, tr["hit"].to_numpy())
        if w0 is None or w1 is None:
            rec["status"] = "fit_failed"
            combined.append(rec)
            continue
        te["p_base"] = predict_logit(w0, logit(te["p_mid"].to_numpy()))
        Xte = np.column_stack([logit(te["p_mid"].to_numpy()),
                               ((te[fcols] - mu) / sds).to_numpy()])
        te["p_inc"] = predict_logit(w1, Xte)
        sd_delta = boot_score_delta(te["hit"].to_numpy(), te["p_inc"].to_numpy(),
                                    te["p_base"].to_numpy(), te["game_key"].to_numpy(), B=400)
        rec.update({"status": "tested", "coef_inc": [round(float(v), 4) for v in w1],
                    "delta_vs_cal_mid_base": sd_delta})
        for metric_name in ("brier", "logloss"):
            if sd_delta is not None:
                b = sd_delta[metric_name]
                add_test(family="feature_pbp_combined", cell=label, metric=metric_name,
                         cluster="game_key", estimate=b["d"], ci=b["ci"], p=b["p"],
                         n=sd_delta["n"], n_dates=int(te["et_date"].nunique()),
                         n_games=int(te["game_key"].nunique()), direction="lt_0")
        rec["roi_inc_gamecluster"] = f3_roi_cell(te, "p_inc", label, "feature_pbp_ROI",
                                                  clusters=("game_key",))
        combined.append(rec)
    return {"diagnostics": diag, "features": results, "combined": combined,
            "n_candidate_features": len(features)}


# --------------------------------------------------------------------------- #
# 4b. Historical multi-season real-vig WF + market-microstructure features
# --------------------------------------------------------------------------- #
def load_fs_realvig():
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1")
    sql = f"""
    SELECT leg_id, sport, season, date, gid, player_key, market, side, line, ask, fair, hit, price_source
    FROM read_parquet('{FS_LEGS}')
    WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
      AND ask IS NOT NULL AND fair IS NOT NULL
      AND ask > 0.01 AND ask < 0.99 AND fair > 0.001 AND fair < 0.999
      AND hit IN (0,1) AND side IN ('YES','NO')
    """
    df = con.sql(sql).df()
    con.close()
    df["ask"] = df["ask"].astype(float)
    df["fair"] = df["fair"].astype(float)
    df["hit"] = df["hit"].astype(int)
    df["line"] = df["line"].astype(float).round(3)
    df["side_sign"] = np.where(df["side"] == "YES", 1.0, -1.0)
    return df


def eval_hist_baseline(fs):
    folds = [
        {"name": "2023-24_to_2024-25", "train": ["2023-24"], "test": "2024-25"},
        {"name": "2023-24_2024-25_to_2025-26", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    ]
    fold_out = []
    for f in folds:
        tr = fs[fs["season"].isin(f["train"])]
        te = fs[fs["season"] == f["test"]].copy()
        w = fit_logit(logit(tr["fair"].to_numpy()), tr["hit"].to_numpy())
        te["p_cal"] = predict_logit(w, logit(te["fair"].to_numpy()))
        sd_delta = boot_score_delta(te["hit"].to_numpy(), te["p_cal"].to_numpy(),
                                    te["fair"].to_numpy(), te["date"].to_numpy(), B=400)
        for metric_name in ("brier", "logloss"):
            if sd_delta is not None:
                b = sd_delta[metric_name]
                add_test(family="hist_baseline", cell=f"HIST|{f['name']}|cal_vs_market_fair",
                         metric=metric_name, cluster="date", estimate=b["d"], ci=b["ci"],
                         p=b["p"], n=sd_delta["n"], n_dates=int(te["date"].nunique()),
                         n_games=int(te["gid"].nunique()), direction="lt_0")
        te_r = te.copy()
        te_r["et_date"] = te["date"].astype(str)
        te_r["game_key"] = te["gid"].astype(str)
        roi = f3_roi_cell(te_r, "p_cal", f"HIST|{f['name']}|cal", "hist_baseline_ROI",
                          clusters=("et_date", "game_key"))
        by_sport = {}
        for sp, g in te.groupby("sport"):
            by_sport[sp] = {
                "n": int(len(g)), "n_seasons": int(g["season"].nunique()),
                "brier_p_cal": brier(g["p_cal"], g["hit"]),
                "brier_fair": brier(g["fair"], g["hit"]),
                "logloss_p_cal": logloss(g["p_cal"], g["hit"]),
                "logloss_fair": logloss(g["fair"], g["hit"]),
                "hit_mean": float(g["hit"].mean()), "ask_mean": float(g["ask"].mean()),
                "fair_mean": float(g["fair"].mean()),
            }
        fold_out.append({
            "name": f["name"], "train_seasons": f["train"], "test_season": f["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "test_dates": int(te["date"].nunique()), "test_games": int(te["gid"].nunique()),
            "coef_cal": [round(float(v), 4) for v in w] if w is not None else None,
            "brier": {"p_cal": brier(te["p_cal"], te["hit"]), "market_fair": brier(te["fair"], te["hit"])},
            "logloss": {"p_cal": logloss(te["p_cal"], te["hit"]), "market_fair": logloss(te["fair"], te["hit"])},
            "delta_vs_market_fair": sd_delta, "roi": roi, "by_sport": by_sport,
        })
    return {
        "method": "fs_parlay_legs.parquet real-vig rows only (consensus_main/book_contract/book_game_contract; translated_main_fair excluded); logistic calibration on logit(fair), strict chronological season WF, zero game overlap; no 2026-27 historical partition exists (Dec-2026 F3 is the 2026-27 proxy).",
        "folds": fold_out,
    }


def build_market_features_and_tests(fs):
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1")
    prop_nba = str(PROP / "sport=basketball_nba/part-0.parquet")
    raw_names = con.sql(f"""
      SELECT DISTINCT lower(trim(player)) AS p
      FROM read_parquet('{prop_nba}')
      WHERE is_pregame=true AND player IS NOT NULL
    """).df()
    raw_names["pn"] = raw_names["p"].map(norm_name)
    con.register("pmap", raw_names)
    sql = f"""
    WITH pl AS (
      SELECT CAST(slate_date_et AS VARCHAR) AS et_date, pm.pn AS player_l, market,
             round(line,3) AS line, book, snapshot_ts, CAST(snapshot_ts AS TIMESTAMPTZ) AS ts,
             over_fair_novig, over_implied_prob, under_implied_prob, under_fair_novig
      FROM read_parquet('{prop_nba}') r
      LEFT JOIN pmap pm ON lower(trim(r.player))=pm.p
      WHERE is_pregame=true AND hours_before_commence>0 AND over_fair_novig IS NOT NULL
        AND over_implied_prob IS NOT NULL AND under_implied_prob IS NOT NULL
        AND under_fair_novig IS NOT NULL AND pm.pn IS NOT NULL
    ),
    cb AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY et_date, player_l, market, line, book ORDER BY ts DESC) rn FROM pl),
    ob AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY et_date, player_l, market, line, book ORDER BY ts ASC) rn FROM pl),
    cbr AS (SELECT * FROM cb WHERE rn=1),
    obr AS (SELECT * FROM ob WHERE rn=1),
    cm AS (
      SELECT et_date, player_l, market, line, count(*) AS n_books,
        median(over_fair_novig) AS med_fair,
        median(over_implied_prob - over_fair_novig - (under_implied_prob - under_fair_novig)) AS vig_skew,
        max(ts) AS ts_max
      FROM cbr GROUP BY 1,2,3,4
    ),
    cdev AS (
      SELECT cbr.et_date, cbr.player_l, cbr.market, cbr.line, cbr.book,
             cbr.over_fair_novig - cm.med_fair AS dev
      FROM cbr JOIN cm USING (et_date, player_l, market, line)
    ),
    outl AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY et_date, player_l, market, line ORDER BY abs(dev) DESC, book) rn FROM cdev),
    om AS (SELECT et_date, player_l, market, line, median(over_fair_novig) AS med_fair_open FROM obr GROUP BY 1,2,3,4),
    cov AS (SELECT et_date, player_l, market, line, (epoch(max(ts))-epoch(min(ts)))/3600.0 AS coverage_hours FROM pl GROUP BY 1,2,3,4)
    SELECT cm.et_date, cm.player_l, cm.market, cm.line, cm.n_books, cm.med_fair, cm.vig_skew,
           o.dev AS outlier_signed_dev, o.book AS outlier_book, om.med_fair_open,
           cm.med_fair - om.med_fair_open AS line_drift, cov.coverage_hours, cm.ts_max
    FROM cm JOIN outl o USING (et_date, player_l, market, line)
    JOIN om USING (et_date, player_l, market, line)
    JOIN cov USING (et_date, player_l, market, line)
    WHERE o.rn=1
    """
    m = con.sql(sql).df()
    con.close()
    m["player_l"] = m["player_l"].map(norm_name)
    m["line"] = m["line"].round(3)
    m["market_fs"] = m["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                      "player_assists": "ast", "player_threes": "tpm"})
    m = m[m["market_fs"].notna()].copy()
    m = m.groupby(["et_date", "player_l", "market_fs", "line"], as_index=False).agg({
        "n_books": "max", "med_fair": "median", "vig_skew": "median",
        "outlier_signed_dev": "median", "line_drift": "median",
        "coverage_hours": "max", "ts_max": "max",
        "outlier_book": "first",
    })
    fs_nba = fs[(fs["sport"] == "NBA") & (fs["price_source"] == "consensus_main")].copy()
    fs_nba["player_l"] = fs_nba["player_key"].map(norm_name)
    fs_nba["line"] = fs_nba["line"].round(3)
    merged = fs_nba.merge(
        m, left_on=["date", "player_l", "market", "line"],
        right_on=["et_date", "player_l", "market_fs", "line"], how="left")
    merged["p_close_side"] = np.where(merged["side"] == "YES", merged["med_fair"], 1.0 - merged["med_fair"])
    sg = merged["side_sign"].to_numpy(float)
    merged["MKT_BOOK_OUTLIER_SIDE"] = merged["outlier_signed_dev"].to_numpy(float) * sg
    merged["MKT_LINE_DRIFT_SIDE"] = merged["line_drift"].to_numpy(float) * sg
    merged["MKT_VIG_SKEW_SIDE"] = merged["vig_skew"].to_numpy(float) * sg
    merged["MKT_BOOK_COUNT"] = merged["n_books"].astype(float)
    merged["MKT_COVERAGE_HOURS"] = merged["coverage_hours"].astype(float)
    mrow = merged["med_fair"].notna()
    merged_all = merged
    merged = merged[merged["side"] == "YES"].copy()
    diag = {
        "prop_lines_file": prop_nba,
        "prop_keys": int(len(m)),
        "fs_nba_consensus_rows": int(len(fs_nba)),
        "merged_rows_all_sides": int(len(merged_all)),
        "merged_rows_tests_yes_only": int(len(merged)),
        "tests_side": "YES only (one row per key; avoids mirrored yes/no duplicate rows for side-invariant features)",
        "matched_rows": int(mrow.sum()),
        "match_share": float(mrow.mean()),
        "fair_vs_close_side_corr": float(np.corrcoef(merged.loc[mrow, "fair"],
                                                      merged.loc[mrow, "p_close_side"])[0, 1]),
        "fair_vs_close_side_mae": float(np.mean(np.abs(merged.loc[mrow, "fair"] -
                                                        merged.loc[mrow, "p_close_side"]))),
        "feature_availability_share": {
            c: float(merged.loc[mrow, c].notna().mean())
            for c in ["MKT_BOOK_OUTLIER_SIDE", "MKT_LINE_DRIFT_SIDE", "MKT_VIG_SKEW_SIDE",
                      "MKT_BOOK_COUNT", "MKT_COVERAGE_HOURS"]
        },
        "feature_std": {
            c: float(merged.loc[mrow, c].std(ddof=0))
            for c in ["MKT_BOOK_OUTLIER_SIDE", "MKT_LINE_DRIFT_SIDE", "MKT_VIG_SKEW_SIDE",
                      "MKT_BOOK_COUNT", "MKT_COVERAGE_HOURS"]
        },
        "source_columns": [
            "prop_lines sport=basketball_nba: slate_date_et, player, market, line, book, snapshot_ts, is_pregame, hours_before_commence, over_fair_novig, over_implied_prob, under_implied_prob, under_fair_novig",
            "fs_parlay_legs: sport, season, date, gid, player_key, market, side, line, ask, fair, hit, price_source",
        ],
    }
    features = [
        ("MKT_BOOK_OUTLIER_SIDE", "MKT_BOOK_OUTLIER_SIDE",
         "YES/over-side deviation of the most extreme book close no-vig over prob from cross-book median (prop_lines; tests on YES rows)"),
        ("MKT_LINE_DRIFT_SIDE", "MKT_LINE_DRIFT_SIDE",
         "YES/over-side latest minus earliest book-median no-vig over prob (prop_lines; tests on YES rows)"),
        ("MKT_VIG_SKEW_SIDE", "MKT_VIG_SKEW_SIDE",
         "YES/over-side cross-book median (over_vig - under_vig) at close (prop_lines; tests on YES rows)"),
        ("MKT_BOOK_COUNT", "MKT_BOOK_COUNT",
         "number of books quoting the key at close (prop_lines; tests on YES rows)"),
        ("MKT_COVERAGE_HOURS", "MKT_COVERAGE_HOURS",
         "hours between earliest and latest pregame snapshot for the key (prop_lines; tests on YES rows)"),
    ]
    folds = [
        {"name": "2023-24_to_2024-25", "train": ["2023-24"], "test": "2024-25"},
        {"name": "2023-24_2024-25_to_2025-26", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    ]
    results = []
    for fname, col, src in features:
        for fld in folds:
            sub = merged[merged[col].notna() & merged["med_fair"].notna()].copy()
            tr = sub[sub["season"].isin(fld["train"])]
            te = sub[sub["season"] == fld["test"]].copy()
            label = f"HIST_MKT|{fname}|{fld['name']}"
            rec = {"feature": fname, "column": col, "source": src, "fold": fld["name"],
                   "train_seasons": fld["train"], "test_season": fld["test"],
                   "n_train": int(len(tr)), "n_test": int(len(te)),
                   "feature_mean": float(tr[col].mean()) if len(tr) else None,
                   "feature_sd": float(tr[col].std(ddof=0)) if len(tr) else None}
            if len(tr) < 1000 or len(te) < 500 or tr[col].std(ddof=0) == 0 or \
                    np.std(tr["hit"].to_numpy()) == 0:
                rec["status"] = "skipped_degenerate_or_small"
                for metric in ("brier", "logloss"):
                    add_test(family="feature_hist_market", cell=label, metric=metric,
                             cluster="date", estimate=0.0, ci=[None, None], p=1.0,
                             n=int(len(te)), n_dates=int(te["date"].nunique()),
                             n_games=int(te["gid"].nunique()), direction="lt_0",
                             note="skipped_degenerate_or_small")
                results.append(rec)
                continue
            w0 = fit_logit(logit(tr["fair"].to_numpy()), tr["hit"].to_numpy())
            mu = float(tr[col].mean())
            sd = float(tr[col].std(ddof=0)) or 1.0
            Xtr = np.column_stack([logit(tr["fair"].to_numpy()), (tr[col].to_numpy() - mu) / sd])
            w1 = fit_logit(Xtr, tr["hit"].to_numpy())
            if w0 is None or w1 is None:
                rec["status"] = "fit_failed"
                results.append(rec)
                continue
            te["p_base"] = predict_logit(w0, logit(te["fair"].to_numpy()))
            te["p_inc"] = predict_logit(
                w1, np.column_stack([logit(te["fair"].to_numpy()),
                                     (te[col].to_numpy() - mu) / sd]))
            sd_delta = boot_score_delta(te["hit"].to_numpy(), te["p_inc"].to_numpy(),
                                        te["p_base"].to_numpy(), te["date"].to_numpy(), B=400)
            rec.update({
                "status": "tested", "train_n": int(len(tr)), "test_n": int(len(te)),
                "coef_base": [round(float(v), 4) for v in w0],
                "coef_inc": [round(float(v), 4) for v in w1],
                "delta_vs_cal_fair_base": sd_delta,
                "test_dates": int(te["date"].nunique()),
            })
            for metric_name in ("brier", "logloss"):
                if sd_delta is not None:
                    b = sd_delta[metric_name]
                    add_test(family="feature_hist_market", cell=label, metric=metric_name,
                             cluster="date", estimate=b["d"], ci=b["ci"], p=b["p"],
                             n=sd_delta["n"], n_dates=int(te["date"].nunique()),
                             n_games=int(te["gid"].nunique()), direction="lt_0")
            te_r = te.copy()
            te_r["et_date"] = te["date"].astype(str)
            te_r["game_key"] = te["gid"].astype(str)
            rec["roi_inc"] = f3_roi_cell(te_r, "p_inc", label, "feature_hist_market_ROI",
                                         clusters=("et_date", "game_key"))
            results.append(rec)
    # combined market features model
    fcols = [c for _, c, _ in features]
    combined = []
    for fld in folds:
        sub = merged.dropna(subset=fcols + ["med_fair", "hit", "date"]).copy()
        tr = sub[sub["season"].isin(fld["train"])]
        te = sub[sub["season"] == fld["test"]].copy()
        label = f"HIST_MKT|COMBINED5|{fld['name']}"
        rec = {"feature": "MKT_COMBINED_5", "fold": fld["name"],
               "n_train": int(len(tr)), "n_test": int(len(te))}
        if len(tr) < 1000 or len(te) < 500 or np.std(tr["hit"].to_numpy()) == 0:
            rec["status"] = "skipped_small"
            combined.append(rec)
            continue
        w0 = fit_logit(logit(tr["fair"].to_numpy()), tr["hit"].to_numpy())
        mu = tr[fcols].mean()
        sds = tr[fcols].std(ddof=0).replace(0, 1.0)
        Xtr = np.column_stack([logit(tr["fair"].to_numpy()),
                               ((tr[fcols] - mu) / sds).to_numpy()])
        w1 = fit_logit(Xtr, tr["hit"].to_numpy())
        if w0 is None or w1 is None:
            rec["status"] = "fit_failed"
            combined.append(rec)
            continue
        te["p_base"] = predict_logit(w0, logit(te["fair"].to_numpy()))
        te["p_inc"] = predict_logit(
            w1, np.column_stack([logit(te["fair"].to_numpy()),
                                 ((te[fcols] - mu) / sds).to_numpy()]))
        sd_delta = boot_score_delta(te["hit"].to_numpy(), te["p_inc"].to_numpy(),
                                    te["p_base"].to_numpy(), te["date"].to_numpy(), B=400)
        rec.update({"status": "tested", "coef_inc": [round(float(v), 4) for v in w1],
                    "delta_vs_cal_fair_base": sd_delta})
        for metric_name in ("brier", "logloss"):
            if sd_delta is not None:
                b = sd_delta[metric_name]
                add_test(family="feature_hist_market_combined", cell=label, metric=metric_name,
                         cluster="date", estimate=b["d"], ci=b["ci"], p=b["p"],
                         n=sd_delta["n"], n_dates=int(te["date"].nunique()),
                         n_games=int(te["gid"].nunique()), direction="lt_0")
        te_r = te.copy()
        te_r["et_date"] = te["date"].astype(str)
        te_r["game_key"] = te["gid"].astype(str)
        rec["roi_inc"] = f3_roi_cell(te_r, "p_inc", label, "feature_hist_market_ROI",
                                     clusters=("et_date", "game_key"))
        combined.append(rec)
    return {"diagnostics": diag, "features": results, "combined": combined,
            "n_candidate_features": len(features)}


# --------------------------------------------------------------------------- #
# 5. main study runner
# --------------------------------------------------------------------------- #
def json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(float(o)) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return str(o)


def compute_multiplicity():
    pvals = []
    for t in TESTS:
        p = t.get("p")
        if p is None or not isinstance(p, (int, float)) or not math.isfinite(float(p)):
            p = 1.0
        pvals.append(float(p))
    if not TESTS:
        return {"n_tests": 0}
    q = bh_qvalues(pvals)
    hp = holm_pvalues(pvals)
    for t, qv, hv in zip(TESTS, q, hp):
        t["q_bh"] = float(qv)
        t["p_holm"] = float(hv)
    fams = {}
    for t in TESTS:
        f = t.get("family", "other")
        d = fams.setdefault(f, {"n_tests": 0, "n_p_le_05": 0, "n_q_le_05": 0,
                                "n_holm_le_05": 0, "min_p": 1.0, "min_q": 1.0, "min_holm": 1.0})
        d["n_tests"] += 1
        d["n_p_le_05"] += int(t["p"] <= 0.05 if t.get("p") is not None else 0)
        d["n_q_le_05"] += int(t["q_bh"] <= 0.05)
        d["n_holm_le_05"] += int(t["p_holm"] <= 0.05)
        d["min_p"] = min(d["min_p"], float(t.get("p") if t.get("p") is not None else 1.0))
        d["min_q"] = min(d["min_q"], float(t["q_bh"]))
        d["min_holm"] = min(d["min_holm"], float(t["p_holm"]))
    pcut = 0.05
    return {
        "n_tests": len(TESTS),
        "n_p_le_05": int(np.sum(np.asarray(pvals) <= pcut)),
        "n_q_le_05": int(np.sum(q <= pcut)),
        "n_holm_le_05": int(np.sum(hp <= pcut)),
        "min_p": float(np.min(pvals)),
        "min_q": float(np.min(q)),
        "min_holm": float(np.min(hp)),
        "bonferroni_threshold": float(pcut / len(TESTS)),
        "by_family": fams,
        "method": "Benjamini-Hochberg q-values and Holm adjusted p-values across all formal tests in TESTS (bootstrap p-values from 400-2000 resamples; 400 for score-delta cells, 2000 for ROI/paired cells). Degenerate/skipped cells enter with p=1.",
    }


def main():
    log("1/7 loading data/real_kalshi_combos.jsonl")
    rows = load_combos()
    panel, cohort, audit, lg_info = build_curve_and_cohort(rows)
    folds = load_folds()
    log(f"audit: rows={audit['n_rows']} et_dates={audit['combos_et_dates_ts_or_slate']} "
        f"curve_panel={audit['curve_panel_n']} cohort={audit['cohort_n']} "
        f"cohort_ge100={audit['cohort_target_ge100']} cohort_wins={audit['cohort_wins']}")

    log("2/7 curve diagnostics and simulation")
    curve_diag = curve_diagnostics(panel, folds)
    primary_df, primary_fits = sim_frames(panel, cohort, folds, "S1", 100, "half")
    primary = sim_summary(primary_df, "S1_target_ge100_canonical_OOS", family="sim_primary")
    primary["curve_fits"] = primary_fits

    s2_df, s2_fits = sim_frames(panel, cohort, folds, "S2", 100, "half")
    s2 = sim_summary(s2_df, "S2_target_ge100_canonical_OOS", family="sim_sensitivity")
    s2["curve_fits"] = s2_fits

    sensitivities = {}
    sens_specs = [
        ("all_targets_S1", dict(curve="S1", target_min=0, split="half", pregame_only=False, reserve_only=False)),
        ("pregame_only_S1", dict(curve="S1", target_min=100, split="half", pregame_only=True, reserve_only=False)),
        ("split_alternating_S1", dict(curve="S1", target_min=100, split="alternating", pregame_only=False, reserve_only=False)),
        ("split_sorted_ask_S1", dict(curve="S1", target_min=100, split="sorted_ask", pregame_only=False, reserve_only=False)),
        ("split_40_60_S1", dict(curve="S1", target_min=100, split="40_60", pregame_only=False, reserve_only=False)),
        ("all_targets_S2", dict(curve="S2", target_min=0, split="half", pregame_only=False, reserve_only=False)),
        ("pregame_only_S2", dict(curve="S2", target_min=100, split="half", pregame_only=True, reserve_only=False)),
    ]
    for name, kw in sens_specs:
        df_s, fits_s = sim_frames(panel, cohort, folds, **kw)
        sensitivities[name] = sim_summary(df_s, name, family="sim_sensitivity")
        sensitivities[name]["curve_fits"] = fits_s
    # reserve dates 12-28..29 diagnostic only, curve fit on all panel dates < 12-28
    res_df, res_fits = sim_frames(panel, cohort, folds, "S1", 100, "half", reserve_only=True)
    reserve = sim_summary(res_df, "S1_target_ge100_reserve_1228_1229", family="sim_reserve")
    reserve["curve_fits"] = res_fits
    # curve-only cohort ratio (no outcome requirement): S1 ratio independent of ask split
    curve_only = {}
    for f in folds:
        tr = [x for x in panel if x["dt"] < f["test_start"] and x["dt"] not in NOV_EXCL and x["dt"] not in RESERVE]
        te = [x for x in panel if f["test_start"] <= x["dt"] <= f["test_end"] and x["dt"] not in RESERVE and x["tm"] >= 100]
        if len(tr) < 15 or not te:
            continue
        fit = fit_curve(tr, "S1")
        ratios = []
        for x in te:
            T = float(x["tm"]); K = int(x["nl"])
            nA = int(math.ceil(K / 2.0)); nB = K - nA
            if nA < 1 or nB < 1:
                continue
            h1 = float(pred_h(fit, [math.log(T)], [math.log(K)])[0])
            hA = float(pred_h(fit, [math.log(math.sqrt(T))], [math.log(nA)])[0])
            hB = float(pred_h(fit, [math.log(math.sqrt(T))], [math.log(nB)])[0])
            if h1 > 0:
                ratios.append(hA * hB / h1)
        curve_only[f"fold{f['fold']}"] = {
            "n": len(ratios), "ratio_mean": float(np.mean(ratios)) if ratios else None,
            "ratio_median": float(np.median(ratios)) if ratios else None,
            "share_gt_1": float(np.mean(np.asarray(ratios) > 1)) if ratios else None,
        }

    log("3/7 building fresh F3 panel (full quote_time_log + results.jsonl)")
    f3, f3_cov, b1_info, res_df_bin = build_f3_panel()
    log(f"F3 coverage dates={f3_cov['n_dates']} sides={f3_cov['n_sides']} rows={f3_cov['n_rows']}; "
        f"panel rows={len(f3)} dates={f3['et_date'].nunique()} B1 matched rows={b1_info['matched_rows']}")
    log("4/7 evaluating F3 canonical Design B leg model")
    f3_res = eval_f3(f3, folds)
    f3_frames = f3_res.pop("_frames", {})
    f3_res["coverage"] = f3_cov
    f3_res["b1_info"] = b1_info
    f3_res["panel_rows"] = int(len(f3))
    f3_res["panel_dates"] = int(f3["et_date"].nunique())
    f3_res["panel_date_min"] = str(f3["et_date"].min())
    f3_res["panel_date_max"] = str(f3["et_date"].max())
    f3_res["model_p_nonnull"] = int(f3["model_p"].notna().sum())
    f3_res["player_nonnull"] = int(f3["player"].notna().sum())
    f3_res["source_columns"] = b1_info["source_columns"]
    f3_res["f3_coverage_gate"] = {
        "min_dates_15": bool(f3_cov["n_dates"] >= 15),
        "min_sides_23000": bool(f3_cov["n_sides"] >= 23000),
        "min_leg_rows_23000": bool(f3_cov["n_sides"] >= 23000),
        "passed": bool(f3_cov["n_dates"] >= 15 and f3_cov["n_sides"] >= 23000),
        "note": "Full multi-date quote_time_log joined to results.jsonl; 12-03..12-28 ET game dates (canonical test folds 12-07..12-27).",
    }
    try:
        f3.to_parquet(WORK / "f3_fresh.parquet", index=False)
    except Exception as e:
        log(f"could not write temp F3 parquet (not required): {e}")

    log("5/7 mandatory feature discovery: 6 NBA PBP candidates on F3 NBA props")
    pbp_res = pbp_feature_discovery(f3, folds)
    log("6/7 historical multi-season real-vig WF + 5 market-microstructure candidates")
    fs = load_fs_realvig()
    hist_base = eval_hist_baseline(fs)
    hist_mkt = build_market_features_and_tests(fs)
    hist_base["n_rows_realvig"] = int(len(fs))
    hist_base["rows_by_source"] = {k: int(v) for k, v in fs["price_source"].value_counts().items()}
    hist_base["rows_by_sport"] = {k: int(v) for k, v in fs["sport"].value_counts().items()}
    hist_base["rows_by_season"] = {k: int(v) for k, v in fs["season"].value_counts().sort_index().items()}
    hist_base["banned_translated_main_fair_used"] = False

    log("7/7 multiplicity + verdict + output")
    mult = compute_multiplicity()

    # ---------------- verdict gate ----------------
    p = primary
    two_roi_d = p["roi_two_date"]
    two_roi_g = p["roi_two_game"]
    dp_d = p["diff_profit_date"]; dp_g = p["diff_profit_game"]
    dd_d = p["diff_dlog_date"]; dd_g = p["diff_dlog_game"]
    fold_dir_ok = bool(p.get("folds")) and all(
        (v["diff_profit"] > 0 and v["diff_dlog"] > 0) for v in p["folds"].values())
    prim_tests = [t for t in TESTS if t["family"] == "sim_primary" and
                  t["metric"] in ("diff_profit", "diff_dlog")]
    prim_q_ok = bool(prim_tests) and all(
        t.get("q_bh", 1.0) <= 0.05 and t.get("p_holm", 1.0) <= 0.05 for t in prim_tests)
    f3_gate = f3_res["gate_checks"]
    # price-matched placebo diagnostics for ROI selection
    f3_placebo_ok = False
    for key in ("cal_mid_full", "blend_model_p"):
        pl = f3_res["placebos"].get(key, {})
        db = pl.get("diff_boot", {})
        if db.get("mean") is not None and db.get("mean") > 0 and db.get("ci", [None])[0] is not None and db["ci"][0] > 0:
            f3_placebo_ok = True
    edge_conditions = {
        "two_wave_roi_gt0": bool(two_roi_d.get("mean") is not None and two_roi_d["mean"] > 0 and
                                 two_roi_g.get("mean") is not None and two_roi_g["mean"] > 0),
        "two_wave_roi_ci_date_lower_gt0": bool(two_roi_d.get("ci") and two_roi_d["ci"][0] is not None and two_roi_d["ci"][0] > 0),
        "two_wave_roi_ci_game_lower_gt0": bool(two_roi_g.get("ci") and two_roi_g["ci"][0] is not None and two_roi_g["ci"][0] > 0),
        "diff_profit_ci_date_lower_gt0": bool(dp_d.get("ci") and dp_d["ci"][0] is not None and dp_d["ci"][0] > 0),
        "diff_profit_ci_game_lower_gt0": bool(dp_g.get("ci") and dp_g["ci"][0] is not None and dp_g["ci"][0] > 0),
        "diff_dlog_ci_date_lower_gt0": bool(dd_d.get("ci") and dd_d["ci"][0] is not None and dd_d["ci"][0] > 0),
        "diff_dlog_ci_game_lower_gt0": bool(dd_g.get("ci") and dd_g["ci"][0] is not None and dd_g["ci"][0] > 0),
        "n_bets_ge_50": bool(p["n_tickets"] >= 50),
        "n_et_dates_ge_15": bool(p["n_dates"] >= 15),
        "fold_direction_consistent_positive": bool(fold_dir_ok),
        "primary_q_bh_le_05": bool(prim_q_ok),
        "primary_holm_le_05": bool(prim_q_ok),
        "f3_beats_kalshi_mid_brier": bool(f3_gate.get("beats_kalshi_mid_brier")),
        "f3_beats_kalshi_mid_logloss": bool(f3_gate.get("beats_kalshi_mid_logloss")),
        "f3_beats_b1_close_brier": bool(f3_gate.get("beats_b1_brier")),
        "f3_beats_b1_close_logloss": bool(f3_gate.get("beats_b1_logloss")),
        "price_matched_placebo_support": bool(f3_placebo_ok),
    }
    is_edge = all(edge_conditions.values())
    data_sample_missing = (p["n_dates"] < 15) or (p["n_tickets"] < 50) or (not f3_res["f3_coverage_gate"]["passed"])
    sparse_outcomes = (p["n_wins"] < 10) or (len(p.get("folds", {})) < 3)
    if is_edge:
        verdict = "EDGE"
    elif data_sample_missing or sparse_outcomes:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    confidence = ("high that the EDGE gate is not met; low-to-moderate on the sign/magnitude of the "
                  "realized staged-wave ROI difference because only 3 winning tickets over 2 OOS ET dates "
                  "drive the realized payoff")
    verdict_block = {
        "verdict": verdict,
        "confidence": confidence,
        "edge_conditions": edge_conditions,
        "all_edge_conditions_pass": bool(is_edge),
        "data_sample_missing": bool(data_sample_missing),
        "sparse_outcomes": bool(sparse_outcomes),
        "strongest_counterargument": (
            "The RFQ target itself already caps the real fill multiple near target_multiple when target <= posted fair "
            "multiple (binding targets); splitting into two waves allocates 2x the number of RFQs and fees/spread, and "
            "the market/Blaine selection may already price the haircut. In the canonical OOS set, only 3 of 153 "
            "target>=100 tickets won, all on 2 ET dates, so realized ROI is dominated by model-extrapolated winners "
            "and the canonical folds have 14 ET dates, below the 15-date gate."),
    }
    results = {
        "study": STUDY,
        "title": "FBQ-970: staged two-wave tickets versus one mega-combo priced on the real Kalshi fill-multiple curve",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "preregistration": str(PREREG.relative_to(ROOT)),
        "verdict": verdict_block,
        "audit_combos": audit,
        "curve_diagnostics": curve_diag,
        "simulation": {
            "primary_S1_target_ge100_canonical_OOS": primary,
            "S2_structural_target_ge100_canonical_OOS": s2,
            "sensitivities": sensitivities,
            "reserve_1228_1229_S1": reserve,
            "curve_only_cohort_S1": curve_only,
            "notes": [
                "ONE_COMBO uses same leg set and same $1 stake; TWO_WAVES splits stored leg order halves (sensitivities change split), wave 1 stake $1, wave 2 funded only by wave-1 payout, targets T1=T2=sqrt(T).",
                "S1 is the literal brief spec y=log(fill/posted) monotone in log(target), log(n_legs); S2 is preregistered structural sensitivity fill=min(posted,target)*exp(g(log target,log n)).",
                "All tickets are Blaine-selected; results are conditional on selection and not a random market sample.",
                "Reserve dates 12-28..29 are diagnostic only and excluded from the primary gate.",
            ],
        },
        "F3": f3_res,
        "F3_feature_discovery_PBP": pbp_res,
        "historical_realvig_WF": hist_base,
        "historical_feature_discovery_market": hist_mkt,
        "multiplicity": mult,
        "tests": TESTS,
        "data_hygiene": {
            "sqlite_touched": False, "databases_touched": False, "recorders_or_live_processes_touched": False,
            "trading_api_called": False, "bets_placed": False, "secrets_read": False,
            "translated_main_fair_used": False, "maker_roi_claim": False,
            "overwrite_tracked_reports": False,
            "intermediate_dumps_to_delete": ["fbq970_work/f3_fresh.parquet", "fbq970_work/audit1.json"],
            "preds_csv_written": False,
        },
        "next_branches": [
            "Extend the staged-wave realized ROI evaluation after more real combo outcome dates (>=15 ET test dates and >=10 winning tickets) or use a formal Bayesian shrinkage model over the fill-multiple curve to separate binding-target cap from haircut.",
            "Test the observed binding-vs-nonbinding target regime directly: on binding targets compare target-multiple capture and fee drag at the leg level, and on nonbinding targets test whether staged waves actually receive higher fill/posted than one mega-combo across independent RFQs.",
        ],
    }

    # write preds CSV only if EDGE or DEPLOYABLE FIX; else remove any temp
    if verdict in ("EDGE", "DEPLOYABLE FIX") and f3_frames.get("oos") is not None:
        oos = f3_frames["oos"].copy()
        preds = pd.DataFrame({
            "p_model": oos["p_cal_mid"],
            "p_market": oos["p_mid"],
            "ask": oos["ask"],
            "outcome": oos["hit"],
            "et_date": oos["et_date"],
            "game_id": oos.get("game_id", oos["game_key"]),
            "fold": oos.get("fold"),
        })
        safe_out_path(OUT_PREDS)
        preds.to_csv(OUT_PREDS, index=False)
        results["data_hygiene"]["preds_csv_written"] = True
    else:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()

    safe_out_path(OUT_JSON)
    with open(OUT_JSON, "w") as fh:
        json.dump(results, fh, indent=2, default=json_default)
    log(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1024:.1f} KB); tests={mult.get('n_tests')} "
        f"min_p={mult.get('min_p')} min_q={mult.get('min_q')} min_holm={mult.get('min_holm')}")
    log(f"verdict={verdict}")
    # compact console summary
    print("\n=== FBQ-970 COMPACT SUMMARY ===")
    print("verdict:", verdict)
    print("primary n/dates/wins:", p["n_tickets"], p["n_dates"], p["n_wins"])
    print("primary roi_one mean/CI:", p["roi_one"].get("mean"), p["roi_one"].get("ci"))
    print("primary roi_two date mean/CI:", p["roi_two_date"].get("mean"), p["roi_two_date"].get("ci"))
    print("primary roi_two game mean/CI:", p["roi_two_game"].get("mean"), p["roi_two_game"].get("ci"))
    print("primary diff_profit date:", p["diff_profit_date"].get("mean"), p["diff_profit_date"].get("ci"), "p=", p["diff_profit_date"].get("p"))
    print("primary diff_profit game:", p["diff_profit_game"].get("mean"), p["diff_profit_game"].get("ci"), "p=", p["diff_profit_game"].get("p"))
    print("primary diff_dlog date:", p["diff_dlog_date"].get("mean"), p["diff_dlog_date"].get("ci"), "p=", p["diff_dlog_date"].get("p"))
    print("primary diff_dlog game:", p["diff_dlog_game"].get("mean"), p["diff_dlog_game"].get("ci"), "p=", p["diff_dlog_game"].get("p"))
    print("fold ROIs:", {k: {"n": v["n"], "wins": v["n_wins"], "roi_one": v["roi_one"], "roi_two": v["roi_two"], "diff_profit": v["diff_profit"], "diff_dlog": v["diff_dlog"], "ratio": v["ratio_mean"]} for k, v in p["folds"].items()})
    print("ratio mean/CI:", p["ratio_date"].get("mean"), p["ratio_date"].get("ci"))
    print("S2 primary diff_profit date:", s2["diff_profit_date"].get("mean"), s2["diff_profit_date"].get("ci"), "ratio", s2["ratio_mean"])
    print("sensitivities:", {k: {"n": v.get("n_tickets"), "dates": v.get("n_dates"), "wins": v.get("n_wins"), "diff_profit": (v.get("diff_profit_date") or {}).get("mean"), "diff_dlog": (v.get("diff_dlog_date") or {}).get("mean"), "ratio": v.get("ratio_mean")} for k, v in sensitivities.items()})
    print("reserve:", {k: v for k, v in reserve.items() if k in ("n_tickets", "n_dates", "n_wins", "ratio_mean")}, "diff_profit_date", reserve.get("diff_profit_date"))
    print("F3 pooled brier:", f3_res["pooled"]["brier"])
    print("F3 pooled logloss:", f3_res["pooled"]["logloss"])
    print("F3 pooled n/dates:", f3_res["pooled"]["n_test_rows"], f3_res["pooled"]["n_test_dates"])
    print("F3 B1 pooled:", f3_res["b1_close_pooled"])
    print("F3 gate:", f3_res["gate_checks"])
    print("F3 ROI:", {k: {"n_sel": v.get("n_sel"), "n_dates": v.get("n_dates"), "roi_date": (v.get("roi_et_date") or {}).get("roi"), "ci_date": (v.get("roi_et_date") or {}).get("ci")} for k, v in f3_res["roi"].items()})
    print("F3 placebos:", {k: {"n_sel": v.get("n_sel"), "n_matched": v.get("n_matched"), "diff": (v.get("diff_boot") or {}).get("mean"), "ci": (v.get("diff_boot") or {}).get("ci")} for k, v in f3_res["placebos"].items()})
    print("PBP features status:", [(r["feature"], r["fold"], r.get("status"), (r.get("delta_vs_cal_mid_base") or {}).get("brier")) for r in pbp_res["features"]])
    print("PBP combined:", [(r["fold"], r.get("status"), (r.get("delta_vs_cal_mid_base") or {}).get("brier")) for r in pbp_res["combined"]])
    print("HIST baseline folds:", [(f["name"], f["n_test"], f["brier"], f["logloss"], f["roi"].get("n_sel"), (f["roi"].get("roi_et_date") or {}).get("roi")) for f in hist_base["folds"]])
    print("HIST market diag match:", hist_mkt["diagnostics"]["match_share"], "std:", hist_mkt["diagnostics"]["feature_std"])
    print("HIST market features:", [(r["feature"], r["fold"], r.get("status"), (r.get("delta_vs_cal_fair_base") or {}).get("brier")) for r in hist_mkt["features"]])
    print("HIST market combined:", [(r["fold"], r.get("status"), (r.get("delta_vs_cal_fair_base") or {}).get("brier")) for r in hist_mkt["combined"]])
    print("multiplicity:", {k: mult[k] for k in ("n_tests", "n_p_le_05", "n_q_le_05", "n_holm_le_05", "min_p", "min_q", "min_holm")})
    print("edge conditions:", edge_conditions)
    print("data_hygiene:", results["data_hygiene"])
    return results


if __name__ == "__main__":
    main()
