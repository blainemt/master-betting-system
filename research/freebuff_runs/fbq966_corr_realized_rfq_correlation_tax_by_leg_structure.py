#!/usr/bin/env python3
"""FBQ-966: Realized RFQ correlation tax on real Kalshi combo fills, by leg structure.

Research only.  Read-only inputs (data/real_kalshi_combos.jsonl and derived
parquet tables).  No SQLite is opened.  No bets/orders/APIs.  No secrets.
No git push.  All new outputs are inside research/freebuff_runs/.

Run:  python3 fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.py
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as _sp_logit

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq966_corr_realized_rfq_correlation_tax_by_leg_structure"
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_SCRIPT = os.path.join(HERE, STEM + ".py")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
PREREG = os.path.join(HERE, "fbq966_preregistration.json")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
DATA_COMBOS = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
BOX_NBA = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "nba_box_player_games.parquet")
BOX_NHL = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "nhl_box_player_games.parquet")
PBP_DIR = os.path.join(ROOT, "research", "feature_mart", "pbp")
F3_LEGS = os.path.join(HERE, "fbq945_work", "f3_dec2026_legs.parquet")
SPLIT_JSON = os.path.join(HERE, "fbq911_canonical_dec2026_split.json")

ET = ZoneInfo("America/New_York")
SEED = 9662026
B_BOOT = 800
B_BOOT_SMALL = 400
HOLDOUT = {"2026-11-28", "2026-11-29", "2026-12-28", "2026-12-29"}
MONTH = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
         "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
TEAM_MAP = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}
CDC_HOLDOUT_NOTE = "Nov 28-29, 2026 never used for fit or eval; Dec 28-29 reserve holdout excluded too"
# FBQ-940 published lifts (frozen replication audit, real-vig consensus / F3 Kalshi product diagnostic)
FBQ940_LIFTS = {
    "Q12_PRT3_UUU_hist_2024-25": 1.790,
    "Q12_PRT3_UUU_hist_2025-26": 1.857,
    "Q18_PRAT4_UUUU_hist_2024-25": 2.149,
    "Q18_PRAT4_UUUU_hist_2025-26": 2.311,
    "Q11_PRT3_OOO_hist_2024-25": 1.583,
    "Q11_PRT3_OOO_hist_2025-26": 1.591,
    "Q17_PRAT4_OOOO_hist_2024-25": 1.704,
    "Q17_PRAT4_OOOO_hist_2025-26": 1.730,
    "Q12_PRT3_UUU_F3_dec2026": 1.635,
    "Q18_PRAT4_UUUU_F3_dec2026": 2.093,
    "Q11_PRT3_OOO_F3_dec2026": 1.457,
    "Q17_PRAT4_OOOO_F3_dec2026": 1.806,
}


# ----------------------------------------------------------------------------
# Small utilities
# ----------------------------------------------------------------------------
def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def fee_rule(p):
    """CoS-064 exact ceil taker fee dollars per contract."""
    p = min(max(float(p), 0.0), 1.0)
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_safe(p, eps=1e-6):
    return float(_sp_logit(min(max(float(p), eps), 1.0 - eps)))


def safe_float(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z]", "", s)


def strip_suffix(last):
    for suf in ("JR", "SR", "III", "IV", "II", "V"):
        if last.endswith(suf) and len(last) > len(suf) + 2:
            return last[: -len(suf)]
    return last


def split_name(full):
    nm = str(full).replace(".", " ").replace(",", " ")
    parts = [p for p in nm.split() if p]
    if not parts:
        return "", ""
    ini = norm_name(parts[0])[:1]
    last = norm_name(" ".join(parts[1:])) if len(parts) > 1 else norm_name(parts[0])
    return ini, strip_suffix(last)


def parse_dt(s):
    if not isinstance(s, str) or not s:
        return None
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d
    except Exception:
        return None


def ticker_date(t):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})[A-Z]{4,}", str(t or ""))
    if not m:
        return None
    try:
        return f"{2000 + int(m.group(1)):04d}-{MONTH[m.group(2)]:02d}-{int(m.group(3)):02d}"
    except Exception:
        return None


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, np.ndarray):
        return [safe_json(v) for v in o.tolist()]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime)):
        return o.isoformat()
    if isinstance(o, float):
        if not math.isfinite(o):
            return None
        return o
    return o


def pct(x, nd=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{100.0 * x:+.{nd}f}%"


def fmt4(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{x:.4f}"


# ----------------------------------------------------------------------------
# Bootstrap helpers
# ----------------------------------------------------------------------------
def _cluster_index(clusters):
    uniq = sorted(set(clusters))
    m = {u: i for i, u in enumerate(uniq)}
    return np.array([m[c] for c in clusters], dtype=np.int64), uniq


def boot_mean_ci(vals, clusters, B=B_BOOT, seed=SEED, target=0.0, two_sided=True):
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    clusters = [c for c, o in zip(clusters, ok) if o]
    if len(vals) == 0:
        return {"n": 0, "mean": None, "ci_ticket": [None, None], "ci_date": [None, None], "p": None}
    ci = _cluster_index(clusters)
    idx, uniq = ci
    K = len(uniq)
    sums = np.bincount(idx, weights=vals, minlength=K)
    sizes = np.bincount(idx, minlength=K)
    rng = np.random.default_rng(seed)
    boots = np.empty(B)
    for b in range(B):
        draw = rng.integers(0, K, size=K)
        cnt = np.bincount(draw, minlength=K)
        boots[b] = np.sum(cnt * sums) / np.sum(cnt * sizes)
    base = float(np.mean(vals))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    if two_sided:
        pv = 2.0 * min(np.mean(boots <= target), np.mean(boots >= target))
        pv = max(1.0 / B, min(1.0, float(pv)))
    else:
        pv = max(1.0 / B, float(np.mean(boots >= target)))
    return {"n": int(len(vals)), "mean": base, "ci_ticket": [float(lo), float(hi)],
            "ci_date": [float(lo), float(hi)], "p": pv}


def boot_mean_ci2(vals, cluster_a, cluster_b, B=B_BOOT, seed=SEED, target=0.0):
    """Two clustering dimensions for a mean (bootstrap separately)."""
    no = boot_mean_ci(vals, cluster_a, B=B, seed=seed, target=target)
    nb = boot_mean_ci(vals, cluster_b, B=B, seed=seed + 11, target=target)
    return {"n": no["n"], "mean": no["mean"], "ci_cluster_a": no["ci_ticket"],
            "ci_cluster_b": nb["ci_ticket"], "ci_ticket": no["ci_ticket"],
            "ci_date": nb["ci_ticket"], "p": no["p"]}


def boot_median_ci(vals, clusters_by, B=B_BOOT_SMALL, seed=SEED):
    vals = np.asarray([v for v in vals if np.isfinite(v)], dtype=float)
    out = {"n": int(len(vals)), "median": float(np.median(vals)) if len(vals) else None}
    for key, clusters in clusters_by.items():
        cl = [c for v, c in zip(vals, clusters) if np.isfinite(v)]
        if key == "date":
            cl = [c for v, c in zip(vals, clusters["date"]) if np.isfinite(v)]
        if len(vals) == 0:
            out["ci_" + key] = [None, None]
            continue
        idx, uniq = _cluster_index(cl)
        K = len(uniq)
        groups = [vals[idx == k] for k in range(K)]
        rng = np.random.default_rng(seed + (3 if key == "date" else 5))
        boots = []
        for _ in range(B):
            draw = rng.integers(0, K, size=K)
            arr = np.concatenate([groups[j] for j in draw])
            boots.append(np.median(arr))
        lo, hi = np.percentile(boots, [2.5, 97.5])
        out["ci_" + key] = [float(lo), float(hi)]
    return out


def boot_median_two(vals, clusters_t, clusters_d, B=B_BOOT_SMALL, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    out = {"n": int(len(vals)), "median": float(np.median(vals)) if len(vals) else None}
    for key, clusters in (("ticket", clusters_t), ("date", clusters_d)):
        idx, uniq = _cluster_index(clusters)
        K = len(uniq)
        groups = [vals[idx == k] for k in range(K)]
        rng = np.random.default_rng(seed + (3 if key == "date" else 5))
        boots = []
        for _ in range(B):
            draw = rng.integers(0, K, size=K)
            boots.append(np.median(np.concatenate([groups[j] for j in draw])))
        lo, hi = np.percentile(boots, [2.5, 97.5])
        out["ci_" + key] = [float(lo), float(hi)]
    return out


def boot_ratio_ci(num, den, cluster_a, cluster_b=None, B=B_BOOT, seed=SEED, target=0.0):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    ok = np.isfinite(num) & np.isfinite(den) & (den != 0)
    num, den = num[ok], den[ok]
    ca = [c for c, o in zip(cluster_a, ok) if o]
    cb = [c for c, o in zip(cluster_b, ok) if o] if cluster_b is not None else ca
    if len(num) == 0 or np.sum(den) == 0:
        return {"n": 0, "ratio": None, "ci_ticket": [None, None], "ci_date": [None, None], "p": None}
    ratio = float(np.sum(num) / np.sum(den))

    def one(clusters, sd):
        idx, uniq = _cluster_index(clusters)
        K = len(uniq)
        ns = np.bincount(idx, weights=num, minlength=K)
        ds = np.bincount(idx, weights=den, minlength=K)
        rng = np.random.default_rng(sd)
        boots = np.empty(B)
        for b in range(B):
            draw = rng.integers(0, K, size=K)
            cnt = np.bincount(draw, minlength=K)
            boots[b] = np.sum(cnt * ns) / max(np.sum(cnt * ds), 1e-30)
        lo, hi = np.percentile(boots, [2.5, 97.5])
        pv = 2.0 * min(np.mean(boots <= target), np.mean(boots >= target))
        pv = max(1.0 / B, min(1.0, float(pv)))
        return [float(lo), float(hi)], pv

    ci_a, p_a = one(ca, seed)
    ci_b, _ = one(cb, seed + 17) if cluster_b is not None else (ci_a, p_a)
    return {"n": int(len(num)), "ratio": ratio, "ci_ticket": ci_a, "ci_date": ci_b,
            "ci_cluster_a": ci_a, "ci_cluster_b": ci_b, "p": p_a}


def boot_ols_ci(X, y, cluster_a, cluster_b=None, names=None, B=B_BOOT, seed=SEED):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    X, y = X[ok], y[ok]
    ca = [c for c, o in zip(cluster_a, ok) if o]
    cb = [c for c, o in zip(cluster_b, ok) if o] if cluster_b is not None else ca
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    p = X.shape[1]
    if names is None:
        names = [f"b{i}" for i in range(p)]

    def one(clusters, sd):
        idx, uniq = _cluster_index(clusters)
        K = len(uniq)
        rng = np.random.default_rng(sd)
        draws = np.empty((B, p))
        for b in range(B):
            draw = rng.integers(0, K, size=K)
            cnt = np.bincount(draw, minlength=K)
            w = cnt[idx].astype(float)
            sw = np.sqrt(w)
            try:
                draws[b] = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]
            except Exception:
                draws[b] = beta
        cis = []
        ps = []
        for j in range(p):
            lo, hi = np.percentile(draws[:, j], [2.5, 97.5])
            pv = 2.0 * min(np.mean(draws[:, j] <= 0), np.mean(draws[:, j] >= 0))
            pv = max(1.0 / B, min(1.0, float(pv)))
            cis.append([float(lo), float(hi)])
            ps.append(pv)
        return cis, ps

    ca_ci, ca_p = one(ca, seed)
    cb_ci, cb_p = one(cb, seed + 19) if cluster_b is not None else (ca_ci, ca_p)
    coefs = {names[j]: float(beta[j]) for j in range(p)}
    return {"n": int(len(y)), "coef": coefs,
            "ci_cluster_a": {names[j]: ca_ci[j] for j in range(p)},
            "ci_cluster_b": {names[j]: cb_ci[j] for j in range(p)},
            "ci_ticket": {names[j]: ca_ci[j] for j in range(p)},
            "ci_date": {names[j]: cb_ci[j] for j in range(p)},
            "p": {names[j]: ca_p[j] for j in range(p)},
            "p_cluster_b": {names[j]: cb_p[j] for j in range(p)}}


def bh_holm(ledger):
    """Global Benjamini-Hochberg and Holm across all ledger rows."""
    ps = []
    for r in ledger:
        p = r.get("p")
        ps.append(1.0 if p is None or not math.isfinite(float(p)) else float(p))
    m = len(ps)
    if m == 0:
        return
    order = sorted(range(m), key=lambda i: ps[i])
    # BH
    q = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = ps[i] * m / rank
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    # Holm
    holm = [1.0] * m
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        val = min(1.0, (m - rank + 1) * ps[i])
        prev = max(prev, val)
        holm[i] = prev
    for i, r in enumerate(ledger):
        r["p"] = ps[i]
        r["q_bh"] = q[i]
        r["q_holm"] = holm[i]


# ----------------------------------------------------------------------------
# Logistic regression (with offset support)
# ----------------------------------------------------------------------------
def fit_logistic(X, y, offset=None, l2=1.0):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    if offset is None:
        offset = np.zeros(n)
    else:
        offset = np.asarray(offset, dtype=float)
    if n == 0:
        return np.zeros(k)

    def obj(beta):
        eta = X @ beta + offset
        eta = np.clip(eta, -30.0, 30.0)
        p = expit(eta)
        # cross entropy
        ll = np.sum(np.logaddexp(0.0, eta) - y * eta)
        reg = 0.5 * l2 * np.sum(beta[1:] ** 2) if k > 1 else 0.0
        grad = X.T @ (p - y)
        if k > 1:
            grad[1:] += l2 * beta[1:]
        return ll + reg, grad

    res = minimize(obj, np.zeros(k), jac=True, method="L-BFGS-B")
    return res.x


def predict_logistic(X, beta, offset=None):
    X = np.asarray(X, dtype=float)
    eta = X @ beta
    if offset is not None:
        eta = eta + np.asarray(offset, dtype=float)
    return expit(np.clip(eta, -30.0, 30.0))


# ----------------------------------------------------------------------------
# Data loading and parsing
# ----------------------------------------------------------------------------
def load_rows():
    rows = []
    with open(DATA_COMBOS, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def row_ticker(d):
    return d.get("ticker") or d.get("market_ticker")


def group_rows(rows):
    by = collections.defaultdict(list)
    for d in rows:
        t = row_ticker(d)
        if t:
            by[t].append(d)
    return by


def parse_leg(x):
    mt = x.get("market_ticker") or x.get("ticker") or ""
    parts = mt.split("-")
    series = x.get("series") or (parts[0] if parts else "")
    event = x.get("game") or x.get("game_key") or x.get("event_ticker") or (parts[1] if len(parts) > 1 else "")
    if isinstance(event, str) and "-" in event:
        event = event.split("-")[-1]
    event = str(event or "")
    team_field = x.get("team") or ""
    player_raw = x.get("player") or ""
    team = ""
    ini = ""
    last = ""
    jersey = ""
    if x.get("player"):
        ini, last = split_name(x["player"])
        team = str(team_field or "").upper()
        if team:
            team = TEAM_MAP.get(team, team)
    seg = parts[2] if len(parts) > 2 else ""
    m = re.match(r"^([A-Z]{3})([A-Z])(.*?)(\d*)$", seg)
    is_team_level = any(k in series for k in ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "SERIES"))
    if m:
        t3, i3, rest, j3 = m.groups()
        if not team:
            team = TEAM_MAP.get(t3, t3)
        if not x.get("player"):
            for suf in ("SF", "SG", "PG", "PF", "C", "G", "F", "D"):
                if rest.endswith(suf) and len(rest) > len(suf) + 2:
                    rest = rest[: -len(suf)]
                    break
            if not is_team_level:
                ini = i3
                last = strip_suffix(rest)
            else:
                ini = ""
                last = ""
        jersey = j3 or ""
    if is_team_level:
        ini, last, jersey = "", "", ""
    sport = x.get("sport") or x.get("sport_from_series") or ""
    sport = str(sport).upper()
    if not sport:
        if "KXNBA" in series:
            sport = "NBA"
        elif "KXNHL" in series:
            sport = "NHL"
        elif "KXNFL" in series:
            sport = "NFL"
        elif "KXNCAA" in series:
            sport = "NCAAB" if "B" in series else "NCAAF"
        elif "KXMLB" in series:
            sport = "MLB"
    side_ask = x.get("side_ask")
    if side_ask is None:
        side_ask = x.get("ask")
    side_bid = x.get("side_bid")
    if side_bid is None:
        side_bid = x.get("bid")
    return {
        "mt": mt,
        "ticker": x.get("ticker") or mt,
        "series": series,
        "event": event,
        "team": team,
        "ini": ini,
        "last": last,
        "jersey": jersey,
        "player_raw": str(player_raw or ""),
        "player_key": f"{team}|{ini}|{last}" if last else "",
        "side": x.get("side"),
        "side_ask": safe_float(side_ask),
        "side_bid": safe_float(side_bid),
        "outcome": x.get("outcome"),
        "result": x.get("result"),
        "sport": sport,
        "protected": bool(x.get("protected")) or ("PROT" in series),
        "line": x.get("line"),
        "stat": infer_stat(series),
    }


def infer_stat(series):
    s = str(series or "")
    if "3PT" in s:
        return "tpm"
    if "PTS" in s:
        return "pts"
    if "REB" in s:
        return "reb"
    if "AST" in s:
        return "ast"
    if "RECYDS" in s:
        return "recyds"
    if "REC" in s:
        return "rec"
    if "PASSYDS" in s:
        return "passyds"
    if "RSHYDS" in s:
        return "rshyds"
    if "GOAL" in s:
        return "goals"
    if "SOG" in s:
        return "sog"
    return ""


def choose_leg_grades(ds):
    lg = [d for d in ds if d.get("row_type") == "leg_grades"]
    # dedupe identical ref_id
    seen = set()
    uniq = []
    for d in lg:
        rid = d.get("ref_id")
        if rid and rid in seen:
            continue
        if rid:
            seen.add(rid)
        uniq.append(d)
    if not uniq:
        return None

    def key(d):
        parsed = parse_dt(d.get("graded_at"))
        ts = parsed.timestamp() if parsed else 0.0
        return (bool(d.get("graded_complete")), ts)

    uniq.sort(key=key, reverse=True)
    return uniq[0]


def extract_et_date(ds):
    dts = []
    for d in ds:
        for f in ("placed_at", "fill_ts_utc", "executed_ts", "ts_rfq", "ts_pt", "placed_pt", "ledgered_at"):
            q = parse_dt(d.get(f))
            if q is not None:
                dts.append(q)
    if dts:
        q = min(dts).astimezone(ET)
        return q.strftime("%Y-%m-%d"), "timestamp_et"
    for d in ds:
        if d.get("slate_date"):
            return str(d["slate_date"])[:10], "slate_date"
    for d in ds:
        for x in (d.get("legs") or []):
            if isinstance(x, dict):
                td = ticker_date(x.get("market_ticker") or x.get("ticker"))
                if td:
                    return td, "leg_ticker_date"
    return None, None


def extract_price(ds):
    """Return (gross_fill_price, source, recorded_fee, recorded_stake, recorded_contracts)."""
    yes_vals = []
    for d in ds:
        for f in ("yes_price", "fill_yes_price"):
            v = safe_float(d.get(f))
            if v is not None and 0 < v < 1:
                yes_vals.append(v)
    if yes_vals:
        yes_vals.sort()
        return yes_vals[len(yes_vals) // 2], "yes_price/fill_yes_price", extract_fee(ds)
    cpv = []
    for d in ds:
        c = safe_float(d.get("cost"))
        ct = safe_float(d.get("contracts"))
        if c is not None and ct and ct > 0:
            v = c / ct
            if 0 < v < 1:
                cpv.append(v)
    if cpv:
        cpv.sort()
        return cpv[len(cpv) // 2], "cost/contracts", extract_fee(ds)
    cqv = []
    for d in ds:
        cq = d.get("chosen_quote")
        if isinstance(cq, dict):
            nb = safe_float(cq.get("no_bid_dollars"))
            if nb is not None and 0 < nb < 1:
                cqv.append(1.0 - nb)
    if cqv:
        cqv.sort()
        return cqv[len(cqv) // 2], "chosen_quote_no_bid", extract_fee(ds)
    sfv = []
    for d in ds:
        st = safe_float(d.get("stake"))
        fe = safe_float(d.get("fees")) if d.get("fees") is not None else safe_float(d.get("fee"))
        ct = safe_float(d.get("contracts"))
        if st and fe is not None and ct and ct > 0:
            v = (st - fe) / ct
            if 0 < v < 1:
                sfv.append(v)
    if sfv:
        sfv.sort()
        return sfv[len(sfv) // 2], "stake-minus-fee/contracts", extract_fee(ds)
    # allin solve from stake/contracts or 1/filled_allin_mult
    allin = None
    for d in ds:
        for f in ("stake", "all_in", "allin"):
            st = safe_float(d.get(f))
            ct = safe_float(d.get("contracts"))
            if st and ct and ct > 0:
                v = st / ct
                if 0 < v < 1:
                    allin = v
                    break
        if allin is not None:
            break
    if allin is None:
        for d in ds:
            for f in ("filled_allin_mult", "filled_mult"):
                m = safe_float(d.get(f))
                if m and m > 0:
                    v = 1.0 / m
                    if 0 < v < 1:
                        allin = v
                        break
            if allin is not None:
                break
    if allin is not None:
        # solve p + fee_rule(p) = allin on a grid then refine
        best_p = max(1e-6, allin - fee_rule(allin))
        best_d = 1e9
        for i in range(1, 1000):
            p = allin * i / 1000.0
            val = p + fee_rule(p)
            dd = abs(val - allin)
            if dd < best_d:
                best_d = dd
                best_p = p
        return best_p, "allin_solve", extract_fee(ds)
    return None, None, extract_fee(ds)


def extract_fee(ds):
    vals = []
    for d in ds:
        for f in ("fees", "fee"):
            v = safe_float(d.get(f))
            if v is not None and v >= 0:
                vals.append(v)
        fl = d.get("fills")
        if isinstance(fl, list):
            s = 0.0
            ok = False
            for z in fl:
                if isinstance(z, dict):
                    fc = safe_float(z.get("fee_cost"))
                    if fc is not None:
                        s += fc
                        ok = True
            if ok:
                vals.append(s)
    if vals:
        vals.sort()
        return vals[len(vals) // 2]
    return None


def extract_amounts(ds):
    """Recorded stake, contracts, pnl for actual-P&L audit."""
    stake = None
    contracts = None
    pnl = None
    for d in ds:
        if stake is None:
            for f in ("stake", "all_in", "allin", "stake_allin"):
                v = safe_float(d.get(f))
                if v is not None and v > 0:
                    stake = v
                    break
        if contracts is None:
            v = safe_float(d.get("contracts"))
            if v is not None and v > 0:
                contracts = v
        if pnl is None:
            v = safe_float(d.get("pnl"))
            if v is not None:
                pnl = v
    return stake, contracts, pnl


def build_fallback_ask_map(by):
    """Map (market_ticker, side) -> list of (side_ask, source) from all rows with leg dicts."""
    m = collections.defaultdict(list)
    for t, ds in by.items():
        for d in ds:
            ls = d.get("legs") or []
            if not isinstance(ls, list) or not ls or not isinstance(ls[0], dict):
                continue
            ev = d.get("event") or d.get("row_type") or "fill"
            for x in ls:
                mt = x.get("market_ticker") or x.get("ticker")
                if not mt:
                    continue
                ask = x.get("side_ask")
                if ask is None:
                    ask = x.get("ask")
                ask = safe_float(ask)
                if ask is not None:
                    m[(mt, x.get("side"))].append((ask, ev))
    return m


def build_ticket_panel(by, fallback_map):
    tickets = []
    for t, ds in by.items():
        lg = choose_leg_grades(ds)
        if lg is not None and isinstance(lg.get("legs"), list) and lg["legs"]:
            raw_legs = lg["legs"]
            legs_source = "leg_grades"
        else:
            cand = []
            for d in ds:
                ls = d.get("legs") or []
                if isinstance(ls, list) and ls and isinstance(ls[0], dict):
                    cand.append((len(ls), d))
            cand.sort(key=lambda z: z[0], reverse=True)
            raw_legs = cand[0][1]["legs"] if cand else []
            legs_source = "fill_row" if raw_legs else None
        legs = []
        ask_conflicts = 0
        for x in raw_legs:
            if not isinstance(x, dict):
                continue
            L = parse_leg(x)
            if L["side_ask"] is None:
                fb = fallback_map.get((L["mt"], L["side"]), [])
                if fb:
                    L["side_ask"] = fb[0][0]
            # detect conflicts among known asks for same mt/side
            vals = [v for v, _ in fallback_map.get((L["mt"], L["side"]), [])]
            if L["side_ask"] is not None:
                vals.append(L["side_ask"])
            if vals and (max(vals) - min(vals) > 1e-6):
                ask_conflicts += 1
            legs.append(L)
        n = len(legs)
        asks = [l["side_ask"] for l in legs]
        complete_asks = n > 0 and all(a is not None for a in asks)
        prod = None
        if complete_asks:
            prod = 1.0
            for a in asks:
                prod *= max(float(a), 0.0)
        events = [l["event"] for l in legs if l["event"]]
        players = [l["last"] for l in legs if l["last"]]
        games = set(events)
        # structure class
        if n <= 1:
            cls = "single"
        elif len(games) <= 1:
            if len(legs) > 1 and all(l["last"] for l in legs) and len({l["player_key"] for l in legs}) == 1:
                cls = "same_player"
            else:
                cls = "same_game"
        else:
            cls = "cross_game"
        # pair shares
        sg_pairs = sp_pairs = cg_pairs = 0
        tot_pairs = n * (n - 1) // 2
        if tot_pairs > 0:
            for i in range(n):
                for j in range(i + 1, n):
                    sameg = legs[i]["event"] == legs[j]["event"]
                    samep = sameg and bool(legs[i]["player_key"]) and legs[i]["player_key"] == legs[j]["player_key"]
                    if samep:
                        sp_pairs += 1
                    elif sameg:
                        sg_pairs += 1
                    else:
                        cg_pairs += 1
        sg_share = sg_pairs / tot_pairs if tot_pairs else 0.0
        sp_share = sp_pairs / tot_pairs if tot_pairs else 0.0
        cg_share = cg_pairs / tot_pairs if tot_pairs else 0.0
        # mode game cluster
        if events:
            gc = collections.Counter(events).most_common(1)[0][0]
        else:
            gc = t
        et_date, date_src = extract_et_date(ds)
        price, price_src, rec_fee = extract_price(ds)
        stake_rec, contracts_rec, pnl_rec = extract_amounts(ds)
        protected_share = (sum(1 for l in legs if l["protected"]) / n) if n else 0.0
        live_val = None
        protected_picks = None
        for d in ds:
            if live_val is None:
                v = d.get("live")
                if isinstance(v, bool):
                    live_val = v
                elif d.get("in_game") is not None:
                    live_val = bool(d.get("in_game"))
            if protected_picks is None:
                v = d.get("protected_picks")
                if isinstance(v, bool):
                    protected_picks = v
        if live_val is None:
            for d in ds:
                if d.get("in_game") is not None:
                    live_val = bool(d.get("in_game"))
                    break
        # price / tax
        fee = fee_rule(price) if (price is not None and 0 < price < 1) else None
        h_gross = h_allin = None
        if price is not None and prod is not None and prod > 0:
            h_gross = price / prod
            h_allin = (price + fee) / prod if fee is not None else None
        final_res = lg.get("ticket_result") if lg is not None else None
        y = 1 if final_res == "yes" else (0 if final_res == "no" else None)
        n_void = (lg.get("n_void") if lg is not None else None) or 0
        has_void = bool(n_void and n_void > 0) or any(l["outcome"] == "void" for l in legs)
        graded_complete = bool(lg.get("graded_complete")) if lg is not None else False
        # microstructure features
        ask_vals = [float(a) for a in asks if a is not None and a > 0]
        mean_log_ask = float(np.mean(np.log(ask_vals))) if ask_vals else None
        ask_disp = float(np.std(np.log(ask_vals), ddof=1)) if len(ask_vals) > 1 else 0.0
        if ask_vals and (min(ask_vals) <= 0 or max(ask_vals) > 1):
            pass
        holdout = et_date in HOLDOUT if et_date else True
        primary_ok = bool(
            lg is not None and graded_complete and final_res in ("yes", "no") and not has_void
            and complete_asks and prod is not None and prod > 0
            and price is not None and 0 < price < 1 and n >= 2
            and et_date is not None and not holdout
        )
        posted_mult_vals = []
        for d in ds:
            v = safe_float(d.get("posted_mult"))
            if v and v > 0:
                posted_mult_vals.append(v)
        tickets.append({
            "ticker": t,
            "n_legs": n,
            "legs": legs,
            "legs_source": legs_source,
            "ask_conflicts": ask_conflicts,
            "ticket_class": cls,
            "n_games": len(games),
            "n_players": len(set(l["player_key"] for l in legs if l["player_key"])),
            "sg_pair_share": sg_share,
            "sp_pair_share": sp_share,
            "cg_pair_share": cg_share,
            "sg_pairs": sg_pairs,
            "sp_pairs": sp_pairs,
            "cg_pairs": cg_pairs,
            "protected_share": protected_share,
            "live": live_val,
            "protected_picks": protected_picks,
            "prod_ask": prod,
            "mean_log_ask": mean_log_ask,
            "ask_dispersion": ask_disp,
            "price": price,
            "price_src": price_src,
            "fee_rule": fee,
            "fee_recorded": rec_fee,
            "h_gross": h_gross,
            "h_allin": h_allin,
            "et_date": et_date,
            "date_source": date_src,
            "game_cluster": gc,
            "event_dates": sorted(set(ticker_date(l["mt"]) for l in legs if ticker_date(l["mt"]))),
            "graded_complete": graded_complete,
            "ticket_result": final_res,
            "y": y,
            "n_void": n_void,
            "has_void": has_void,
            "n_hit": lg.get("n_hit") if lg is not None else None,
            "n_miss": lg.get("n_miss") if lg is not None else None,
            "n_unfinalized": lg.get("n_unfinalized") if lg is not None else None,
            "complete_asks": complete_asks,
            "holdout": holdout,
            "primary_ok": primary_ok,
            "stake_recorded": stake_rec,
            "contracts_recorded": contracts_rec,
            "pnl_recorded": pnl_rec,
            "posted_mult_vals": posted_mult_vals,
            "has_lg": lg is not None,
        })
    return tickets


# ----------------------------------------------------------------------------
# Audit
# ----------------------------------------------------------------------------
def collect_audit(rows, by, tickets):
    rt = collections.Counter(d.get("row_type") or d.get("event") or ("fill_row" if any(k in d for k in ("placed_at", "yes_price", "cost")) else "other") for d in rows)
    # posted_mult identity
    pm_prod = []
    for tk in tickets:
        if tk["posted_mult_vals"] and tk["prod_ask"] and tk["prod_ask"] > 0 and tk["complete_asks"]:
            pm = tk["posted_mult_vals"][0]
            pm_prod.append(pm * tk["prod_ask"])
    pm_prod = sorted(pm_prod)
    pm_stats = {}
    if pm_prod:
        n = len(pm_prod)
        pm_stats = {
            "n": n,
            "median_posted_mult_times_prod_ask": float(np.median(pm_prod)),
            "p10": float(pm_prod[int(0.1 * (n - 1))]),
            "p90": float(pm_prod[int(0.9 * (n - 1))]),
            "share_within_1pct_of_1": float(sum(1 for x in pm_prod if abs(x - 1) < 0.01) / n),
            "min": float(min(pm_prod)), "max": float(max(pm_prod)),
        }
    # duplicate leg_grades info
    lg_rows = [d for d in rows if d.get("row_type") == "leg_grades"]
    lg_by = collections.defaultdict(list)
    for d in lg_rows:
        lg_by[d.get("ticker")].append(d)
    dup_rows = sum(max(0, len(v) - 1) for v in lg_by.values())
    refids = collections.Counter(d.get("ref_id") for d in lg_rows)
    dup_refids = sum(v - 1 for v in refids.values() if v > 1)
    conflict_results = 0
    for t, v in lg_by.items():
        comp = [d for d in v if d.get("graded_complete")]
        if comp:
            res = set(d.get("ticket_result") for d in comp)
            if len(res) > 1:
                conflict_results += 1
    # realized recorded PnL (actual fills) all records and non-holdout
    realized_all = {"n": 0, "wins": 0, "stake": 0.0, "pnl": 0.0}
    realized_nh = {"n": 0, "wins": 0, "stake": 0.0, "pnl": 0.0}
    for tk in tickets:
        if tk["pnl_recorded"] is not None and tk["stake_recorded"]:
            p = float(tk["pnl_recorded"])
            s = float(tk["stake_recorded"])
            realized_all["n"] += 1
            realized_all["wins"] += 1 if p > 0 else 0
            realized_all["stake"] += s
            realized_all["pnl"] += p
            if not tk["holdout"]:
                realized_nh["n"] += 1
                realized_nh["wins"] += 1 if p > 0 else 0
                realized_nh["stake"] += s
                realized_nh["pnl"] += p
    for d in (realized_all, realized_nh):
        d["roi"] = (d["pnl"] / d["stake"]) if d["stake"] else None
    # F3 guardrail coverage from derived f3 panel
    f3 = {}
    try:
        f3d = pd.read_parquet(F3_LEGS, columns=["ticker", "side", "series", "sport", "ask", "et_date", "result", "hit"])
        f3 = {
            "rows": int(len(f3d)),
            "unique_tickers": int(f3d["ticker"].nunique()),
            "unique_sides": int(f3d.groupby(["ticker", "side"]).ngroups),
            "et_dates": int(f3d["et_date"].nunique()),
            "date_min": str(f3d["et_date"].min()),
            "date_max": str(f3d["et_date"].max()),
            "ask_nonnull": int(f3d["ask"].notna().sum()),
            "sports": f3d["sport"].value_counts().to_dict(),
            "coverage_gate_15dates_23klegs": bool(f3d["et_date"].nunique() >= 15 and len(f3d) >= 23000),
        }
    except Exception as e:
        f3 = {"error": str(e)}
    return {
        "rows_total": len(rows),
        "unique_tickers": len(by),
        "row_classes": dict(rt),
        "leg_grades_rows": len(lg_rows),
        "leg_grades_unique_tickers": len(lg_by),
        "leg_grades_duplicate_rows": int(dup_rows),
        "leg_grades_duplicate_ref_ids": int(dup_refids),
        "leg_grades_complete_result_conflicts": int(conflict_results),
        "posted_mult_identity": pm_stats,
        "realized_recorded_pnl_all": realized_all,
        "realized_recorded_pnl_nonholdout": realized_nh,
        "f3_derived_panel": f3,
        "qtl_files": len([p for p in os.listdir(os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")) if p.endswith(".parquet")]) if os.path.isdir(os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")) else None,
        "results_jsonl_lines": sum(1 for _ in open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"))),
    }


# ----------------------------------------------------------------------------
# Tax h_real analysis
# ----------------------------------------------------------------------------
def compute_tax(primary, ledger):
    n = len(primary)
    dates = sorted(set(t["et_date"] for t in primary if t["et_date"]))
    games = set(t["game_cluster"] for t in primary)
    ysum = sum(t["y"] for t in primary)
    price = np.array([t["price"] for t in primary])
    prod = np.array([t["prod_ask"] for t in primary])
    h = np.array([t["h_gross"] for t in primary])
    ha = np.array([t["h_allin"] for t in primary])
    logh = np.log(h)
    ticket_ids = [t["ticker"] for t in primary]
    date_cl = [t["et_date"] for t in primary]
    game_cl = [t["game_cluster"] for t in primary]

    def block(name, vals, clusters, target=0.0, extra=None):
        r = boot_mean_ci(vals, clusters, B=B_BOOT, seed=SEED, target=target)
        out = {"n": r["n"], "mean": r["mean"], "ci": r["ci_ticket"], "p": r["p"]}
        if extra:
            out.update(extra)
        ledger.append({
            "id": name, "family": "tax_h", "n": r["n"], "stat": r["mean"],
            "ci": r["ci_ticket"], "p": r["p"],
            "desc": extra.get("desc", name) if extra else name,
        })
        return out

    overall = {
        "n": n, "n_dates": len(dates), "n_games": len(games), "wins": int(ysum),
        "hit_rate": float(ysum / n) if n else None,
        "mean_price": float(np.mean(price)), "median_price": float(np.median(price)),
        "mean_prod_ask": float(np.mean(prod)), "median_prod_ask": float(np.median(prod)),
        "median_h_gross": float(np.median(h)),
        "mean_log_h_gross": float(np.mean(logh)),
        "median_h_allin_rule_fee": float(np.median(ha)),
        "mean_h_allin_rule_fee": float(np.mean(ha)),
        "share_h_gt_1": float(np.mean(h > 1)),
        "share_h_allin_gt_1": float(np.mean(ha > 1)),
    }
    overall["h_gross_median_ci_ticket"] = boot_median_two(h, ticket_ids, date_cl)["ci_ticket"]
    overall["h_gross_median_ci_date"] = boot_median_two(h, ticket_ids, date_cl)["ci_date"]
    overall["mean_log_h_ci_ticket"] = boot_mean_ci(logh, ticket_ids, target=0.0)["ci_ticket"]
    overall["mean_log_h_ci_date"] = boot_mean_ci(logh, date_cl, seed=SEED + 1, target=0.0)["ci_date"]
    overall["hit_rate_ci_date"] = boot_mean_ci([t["y"] for t in primary], date_cl, seed=SEED + 2)["ci_date"]
    # test h vs 1 for cross-game (log h >0)
    r = boot_mean_ci(logh, ticket_ids, target=0.0)
    overall["log_h_vs_0_ticket"] = {"mean": r["mean"], "ci": r["ci_ticket"], "p": r["p"]}
    ledger.append({"id": "cross_game_log_h_vs_0", "family": "tax_h", "n": n, "stat": r["mean"],
                   "ci": r["ci_ticket"], "p": r["p"],
                   "desc": "log(h_gross) vs 0 (h=1 independence) for real fill panel"})
    # h_allin vs 0
    rh = boot_mean_ci(np.log(ha), ticket_ids, target=0.0)
    ledger.append({"id": "realized_panel_log_h_allin_vs_0", "family": "tax_h", "n": n, "stat": rh["mean"],
                   "ci": rh["ci_ticket"], "p": rh["p"],
                   "desc": "log(h_allin rule fee) vs 0 for real fill panel"})

    # by ticket structure class
    by_class = {}
    for cls in ("same_player", "same_game", "cross_game"):
        sub = [t for t in primary if t["ticket_class"] == cls]
        if not sub:
            by_class[cls] = {"n": 0, "status": "no_real_fills"}
            continue
        hs = np.array([t["h_gross"] for t in sub])
        lh = np.log(hs)
        ids = [t["ticker"] for t in sub]
        dd = [t["et_date"] for t in sub]
        gg = [t["game_cluster"] for t in sub]
        bm = boot_median_two(hs, ids, dd)
        lm = boot_mean_ci(lh, ids, target=0.0)
        lm_d = boot_mean_ci(lh, dd, seed=SEED + 3, target=0.0)
        by_class[cls] = {
            "n": len(sub), "dates": len(set(dd)), "wins": int(sum(t["y"] for t in sub)),
            "median_h_gross": bm["median"], "ci_ticket": bm["ci_ticket"], "ci_date": bm["ci_date"],
            "mean_log_h": lm["mean"], "mean_log_h_ci_ticket": lm["ci_ticket"],
            "mean_log_h_ci_date": lm_d["ci_date"], "p_log_h_vs0": lm["p"],
        }
    # class comparison cross_game vs same_game if same_game>=2
    sg = [t for t in primary if t["ticket_class"] == "same_game"]
    cg = [t for t in primary if t["ticket_class"] == "cross_game"]
    class_diff = {"same_player_n": by_class.get("same_player", {}).get("n", 0),
                  "same_game_n": len(sg), "cross_game_n": len(cg)}
    if len(sg) >= 2 and len(cg) >= 2:
        vals = np.array([math.log(t["h_gross"]) for t in sg] + [math.log(t["h_gross"]) for t in cg])
        # simple mean difference, bootstrap by resampling tickets within each group
        rng = np.random.default_rng(SEED + 5)
        a = np.array([math.log(t["h_gross"]) for t in sg])
        b = np.array([math.log(t["h_gross"]) for t in cg])
        diffs = []
        for _ in range(B_BOOT):
            sa = rng.choice(a, size=len(a), replace=True).mean()
            sb = rng.choice(b, size=len(b), replace=True).mean()
            diffs.append(sa - sb)
        obs = float(a.mean() - b.mean())
        lo, hi = np.percentile(diffs, [2.5, 97.5])
        pv = max(1.0 / B_BOOT, min(1.0, float(2 * min(np.mean(np.array(diffs) <= 0), np.mean(np.array(diffs) >= 0)))))
        class_diff.update({"diff_mean_log_h_same_game_minus_cross": obs, "ci": [float(lo), float(hi)], "p": pv})
        ledger.append({"id": "tax_class_same_game_minus_cross_game", "family": "tax_h",
                       "n": len(sg) + len(cg), "stat": obs, "ci": [float(lo), float(hi)], "p": pv,
                       "desc": "mean log h same_game minus cross_game"})

    # composition regression: log h ~ 1 + sg_share + sp_share + log_n + protected_share
    X = np.column_stack([
        np.ones(n),
        np.array([t["sg_pair_share"] for t in primary]),
        np.array([t["sp_pair_share"] for t in primary]),
        np.log(np.array([t["n_legs"] for t in primary], dtype=float)),
        np.array([t["protected_share"] for t in primary]),
    ])
    names = ["intercept", "sg_pair_share", "sp_pair_share", "log_n_legs", "protected_share"]
    reg = boot_ols_ci(X, logh, ticket_ids, date_cl, names=names, B=B_BOOT, seed=SEED + 7)
    for nm in ("sg_pair_share", "sp_pair_share"):
        ledger.append({"id": f"reg_log_h_{nm}", "family": "tax_h", "n": n,
                       "stat": reg["coef"][nm], "ci": reg["ci_ticket"][nm],
                       "p": reg["p"][nm],
                       "desc": f"OLS log(h_gross) coef {nm} controlling log_legs+protected"})
    # sensitivity adding log n_games
    Xs = np.column_stack([X, np.log(np.array([max(t["n_games"], 1) for t in primary], dtype=float))])
    names_s = names + ["log_n_games"]
    reg_s = boot_ols_ci(Xs, logh, ticket_ids, date_cl, names=names_s, B=B_BOOT, seed=SEED + 9)
    # pure cross (sg_share == 0) vs mixed
    pure = [t for t in primary if t["sg_pair_share"] == 0]
    mixed = [t for t in primary if t["sg_pair_share"] > 0]
    pure_vs_mixed = {"pure_cross_n": len(pure), "mixed_n": len(mixed)}
    if len(pure) >= 2 and len(mixed) >= 2:
        a = np.array([math.log(t["h_gross"]) for t in pure])
        b = np.array([math.log(t["h_gross"]) for t in mixed])
        rng = np.random.default_rng(SEED + 13)
        diffs = []
        for _ in range(B_BOOT):
            diffs.append(rng.choice(a, size=len(a), replace=True).mean() - rng.choice(b, size=len(b), replace=True).mean())
        obs = float(a.mean() - b.mean())
        lo, hi = np.percentile(diffs, [2.5, 97.5])
        pv = max(1.0 / B_BOOT, min(1.0, float(2 * min(np.mean(np.array(diffs) <= 0), np.mean(np.array(diffs) >= 0)))))
        pure_vs_mixed.update({
            "pure_median_h": float(np.median([t["h_gross"] for t in pure])),
            "mixed_median_h": float(np.median([t["h_gross"] for t in mixed])),
            "diff_mean_log_h_pure_minus_mixed": obs, "ci": [float(lo), float(hi)], "p": pv,
            "pure_hit_rate": float(np.mean([t["y"] for t in pure])),
            "mixed_hit_rate": float(np.mean([t["y"] for t in mixed])),
        })
        ledger.append({"id": "tax_pure_cross_minus_mixed", "family": "tax_h",
                       "n": len(pure) + len(mixed), "stat": obs, "ci": [float(lo), float(hi)], "p": pv,
                       "desc": "mean log h pure cross-game minus tickets with same-game blocks"})
    # buckets by n_legs
    buckets = []
    for lo, hi in [(2, 4), (5, 10), (11, 20), (21, 40), (41, 200)]:
        sub = [t for t in primary if lo <= t["n_legs"] <= hi]
        if not sub:
            continue
        buckets.append({
            "n_legs": f"{lo}-{hi}", "n": len(sub),
            "median_h": float(np.median([t["h_gross"] for t in sub])),
            "mean_log_h": float(np.mean([math.log(t["h_gross"]) for t in sub])),
            "hit_rate": float(np.mean([t["y"] for t in sub])),
            "mean_price": float(np.mean([t["price"] for t in sub])),
            "mean_prod_ask": float(np.mean([t["prod_ask"] for t in sub])),
        })
    # price source breakdown
    src_break = {}
    for src in sorted(set(t["price_src"] for t in primary)):
        sub = [t for t in primary if t["price_src"] == src]
        src_break[src] = {"n": len(sub), "median_h": float(np.median([t["h_gross"] for t in sub])) if sub else None}
    return {
        "overall": overall,
        "by_class": by_class,
        "class_comparison": class_diff,
        "composition_regression": reg,
        "composition_regression_sensitivity_ngames": reg_s,
        "pure_cross_vs_mixed": pure_vs_mixed,
        "n_legs_buckets": buckets,
        "price_sources": src_break,
        "fbq940_published_lifts": FBQ940_LIFTS,
    }


# ----------------------------------------------------------------------------
# Leg pair lifts from settled real tickets
# ----------------------------------------------------------------------------
def leg_calibration_oof(legs_all):
    """Out-of-fold ticket calibration p_cal(ask) using logistic on logit(ask)."""
    rows = []
    for ti, t in enumerate(legs_all):
        for l in t:
            if l["outcome"] in ("hit", "miss") and l["side_ask"] is not None and l["side_ask"] > 0 and l["side_ask"] < 1:
                rows.append((ti, l["side_ask"], 1.0 if l["outcome"] == "hit" else 0.0))
    if not rows:
        return {}
    n = len(rows)
    fold = np.array([r[0] % 5 for r in rows])
    ask = np.array([r[1] for r in rows])
    y = np.array([r[2] for r in rows])
    z = np.log(ask / (1.0 - ask))
    pcal = np.full(n, np.nan)
    for f in range(5):
        tr = fold != f
        te = fold == f
        if tr.sum() < 50 or te.sum() == 0:
            pcal[te] = ask[te]
            continue
        Xtr = np.column_stack([np.ones(tr.sum()), z[tr]])
        beta = fit_logistic(Xtr, y[tr], l2=0.1)
        Xte = np.column_stack([np.ones(te.sum()), z[te]])
        pcal[te] = np.clip(predict_logistic(Xte, beta), 1e-4, 1 - 1e-4)
    # map (ticket idx, leg idx) -> calibrated p
    out = {}
    k = 0
    for ti, t in enumerate(legs_all):
        for li, l in enumerate(t):
            if l["outcome"] in ("hit", "miss") and l["side_ask"] is not None and 0 < l["side_ask"] < 1:
                out[(ti, li)] = float(pcal[k])
                k += 1
    return out


def compute_pair_lifts(primary, ledger):
    # accumulate per-ticket per-class sufficient stats and calibrated p
    tix = []
    legs_all = []
    for t in primary:
        legs = t["legs"]
        legs_all.append(legs)
    pcal_map = leg_calibration_oof(legs_all)
    # global marginal calibration
    cal_rows = []
    for ti, legs in enumerate(legs_all):
        for li, l in enumerate(legs):
            if (ti, li) in pcal_map:
                cal_rows.append((l["side_ask"], 1.0 if l["outcome"] == "hit" else 0.0, pcal_map[(ti, li)]))
    if cal_rows:
        ask_arr = np.array([r[0] for r in cal_rows])
        y_arr = np.array([r[1] for r in cal_rows])
        pc_arr = np.array([r[2] for r in cal_rows])
        calib = {"n_legs": len(cal_rows), "mean_ask": float(ask_arr.mean()),
                 "mean_hit": float(y_arr.mean()), "mean_pcal": float(pc_arr.mean()),
                 "brier_ask": float(np.mean((ask_arr - y_arr) ** 2)),
                 "brier_pcal_oof": float(np.mean((pc_arr - y_arr) ** 2))}
    else:
        calib = {}
    stats = {c: {"n": 0, "both": 0.0, "exp_ask": 0.0, "exp_cal": 0.0} for c in ("same_player", "same_game", "cross_game")}
    ticket_rows = []
    for ti, t in enumerate(primary):
        legs = legs_all[ti]
        ids = [li for li, l in enumerate(legs) if l["outcome"] in ("hit", "miss") and l["side_ask"] is not None and (ti, li) in pcal_map]
        acc = {c: [0, 0.0, 0.0, 0.0] for c in ("same_player", "same_game", "cross_game")}
        for a in range(len(ids)):
            i = ids[a]
            xi = legs[i]
            for b in range(a + 1, len(ids)):
                j = ids[b]
                xj = legs[j]
                sameg = xi["event"] == xj["event"]
                samep = sameg and bool(xi["player_key"]) and xi["player_key"] == xj["player_key"]
                cls = "same_player" if samep else ("same_game" if sameg else "cross_game")
                both = 1.0 if (xi["outcome"] == "hit" and xj["outcome"] == "hit") else 0.0
                acc[cls][0] += 1
                acc[cls][1] += both
                acc[cls][2] += float(xi["side_ask"]) * float(xj["side_ask"])
                acc[cls][3] += pcal_map[(ti, i)] * pcal_map[(ti, j)]
        for c in acc:
            stats[c]["n"] += acc[c][0]
            stats[c]["both"] += acc[c][1]
            stats[c]["exp_ask"] += acc[c][2]
            stats[c]["exp_cal"] += acc[c][3]
        ticket_rows.append((ti, t["et_date"], t["game_cluster"], acc))
    out = {"calibration": calib, "classes": {}}
    for c in ("same_player", "same_game", "cross_game"):
        s = stats[c]
        if s["n"] == 0:
            out["classes"][c] = {"n_pairs": 0, "status": "no_pairs"}
            continue
        lift_ask = (s["both"] / s["n"]) / (s["exp_ask"] / s["n"]) if s["exp_ask"] > 0 else None
        lift_cal = (s["both"] / s["n"]) / (s["exp_cal"] / s["n"]) if s["exp_cal"] > 0 else None
        nums = [r[3][c][1] for r in ticket_rows if r[3][c][0] > 0]
        dens_ask = [r[3][c][2] for r in ticket_rows if r[3][c][0] > 0]
        dens_cal = [r[3][c][3] for r in ticket_rows if r[3][c][0] > 0]
        dcl = [r[1] for r in ticket_rows if r[3][c][0] > 0]
        gcl = [r[2] for r in ticket_rows if r[3][c][0] > 0]
        tck = [r[0] for r in ticket_rows if r[3][c][0] > 0]
        ci_ask = boot_ratio_ci(nums, dens_ask, tck, dcl, B=B_BOOT_SMALL if c == "same_player" else B_BOOT, seed=SEED + 21, target=1.0)
        ci_cal = boot_ratio_ci(nums, dens_cal, tck, dcl, B=B_BOOT_SMALL if c == "same_player" else B_BOOT, seed=SEED + 23, target=1.0)
        # game cluster too
        ci_ask_g = boot_ratio_ci(nums, dens_ask, gcl, None, B=B_BOOT_SMALL if c == "same_player" else B_BOOT, seed=SEED + 27, target=1.0)
        out["classes"][c] = {
            "n_pairs": int(s["n"]),
            "both_hit_rate": float(s["both"] / s["n"]),
            "mean_prod_ask": float(s["exp_ask"] / s["n"]),
            "mean_prod_calibrated": float(s["exp_cal"] / s["n"]),
            "lift_vs_product_ask": lift_ask,
            "lift_vs_product_ask_ci_ticket": ci_ask["ci_ticket"],
            "lift_vs_product_ask_ci_date": ci_ask["ci_date"],
            "lift_vs_product_ask_ci_game": ci_ask_g["ci_ticket"],
            "lift_vs_product_ask_p": ci_ask["p"],
            "lift_vs_calibrated_marginals": lift_cal,
            "lift_vs_calibrated_ci_ticket": ci_cal["ci_ticket"],
            "lift_vs_calibrated_ci_date": ci_cal["ci_date"],
            "lift_vs_calibrated_p": ci_cal["p"],
        }
        if lift_ask is not None:
            ledger.append({"id": f"leg_pair_lift_ask_{c}", "family": "pair_lift", "n": int(s["n"]),
                           "stat": lift_ask, "ci": ci_ask["ci_ticket"], "p": ci_ask["p"],
                           "desc": f"leg pair both-hit lift vs product asks ({c})"})
        if lift_cal is not None:
            ledger.append({"id": f"leg_pair_lift_cal_{c}", "family": "pair_lift", "n": int(s["n"]),
                           "stat": lift_cal, "ci": ci_cal["ci_ticket"], "p": ci_cal["p"],
                           "desc": f"leg pair both-hit lift vs calibrated marginals ({c})"})
    return out


# ----------------------------------------------------------------------------
# Box-score joint lifts
# ----------------------------------------------------------------------------
def _box_sufficient_same_player(df, stats, direction, thresholds):
    """Per-game sufficient stats for same-player joint hit of multiple stats."""
    for s in stats:
        t = thresholds[s]
        if direction == "u":
            df[f"_b_{s}"] = (df[s] < t).astype(float)
        else:
            df[f"_b_{s}"] = (df[s] > t).astype(float)
    per_game = []
    cols = [f"_b_{s}" for s in stats]
    for gid, g in df.groupby("game_id"):
        A = g[cols].to_numpy(dtype=float)
        n = len(A)
        if n == 0:
            continue
        marg = A.sum(axis=0)
        joint = float(np.sum(np.all(A >= 1, axis=1)))
        per_game.append({"game_id": gid, "date": str(g["date"].iloc[0])[:10], "n": n,
                          "marg": marg, "joint": joint})
    return per_game


def _box_sufficient_same_game_pairs(df, pairs, direction, thresholds):
    """Per-game sufficient stats for all ordered pairs of distinct players across stat pairs."""
    for s in set([p[0] for p in pairs] + [p[1] for p in pairs]):
        t = thresholds[s]
        if direction == "u":
            df[f"_b_{s}"] = (df[s] < t).astype(float)
        else:
            df[f"_b_{s}"] = (df[s] > t).astype(float)
    per_game = []
    for gid, g in df.groupby("game_id"):
        m = len(g)
        if m < 2:
            continue
        rec = {"game_id": gid, "date": str(g["date"].iloc[0])[:10], "n": m * (m - 1),
               "joint": 0.0, "exp": 0.0}
        ok = True
        for s1, s2 in pairs:
            A = g[f"_b_{s1}"].to_numpy(dtype=float)
            B = g[f"_b_{s2}"].to_numpy(dtype=float)
            sA = A.sum()
            sB = B.sum()
            diag = float((A * B).sum())
            joint = sA * sB - diag
            exp = (sA / m) * (sB / m) * m * (m - 1) if m > 1 else 0.0
            rec["joint"] += joint
            rec["exp"] += exp
        per_game.append(rec)
    return per_game


def _box_lift_from_per_game(per_game, same_player=True, B=B_BOOT, seed=SEED):
    # global
    if not per_game:
        return {"n": 0}
    if same_player:
        n_tot = sum(g["n"] for g in per_game)
        joint_tot = sum(g["joint"] for g in per_game)
        marg_tot = np.sum([g["marg"] for g in per_game], axis=0)
        # weighted product marginals
        probs = marg_tot / n_tot
        prod = float(np.prod(probs))
        joint = joint_tot / n_tot
        exp = prod
    else:
        n_tot = sum(g["n"] for g in per_game)
        joint_tot = sum(g["joint"] for g in per_game)
        exp_tot = sum(g["exp"] for g in per_game)
        joint = joint_tot / n_tot
        exp = exp_tot / n_tot
    lift = joint / exp if exp > 0 else None
    # bootstrap by game and by date
    games = [g["game_id"] for g in per_game]
    dates = [g["date"] for g in per_game]
    outs = {}
    for key, labels, sd in (("game", games, seed), ("date", dates, seed + 5)):
        uniq = sorted(set(labels))
        idx = np.array([uniq.index(x) for x in labels])
        K = len(uniq)
        rng = np.random.default_rng(sd)
        boots = []
        for _ in range(B):
            draw = rng.integers(0, K, size=K)
            cnt = np.bincount(draw, minlength=K)
            if same_player:
                nt = sum(cnt[i] * per_game[i]["n"] for i in range(len(per_game)))
                jt = sum(cnt[i] * per_game[i]["joint"] for i in range(len(per_game)))
                mt = np.zeros_like(marg_tot)
                for i in range(len(per_game)):
                    mt += cnt[i] * per_game[i]["marg"]
                ex = float(np.prod(mt / nt)) if nt > 0 else 0.0
                jo = jt / nt if nt > 0 else 0.0
            else:
                nt = sum(cnt[i] * per_game[i]["n"] for i in range(len(per_game)))
                jo = sum(cnt[i] * per_game[i]["joint"] for i in range(len(per_game))) / nt if nt > 0 else 0.0
                ex = sum(cnt[i] * per_game[i]["exp"] for i in range(len(per_game))) / nt if nt > 0 else 0.0
            boots.append(jo / ex if ex > 0 else np.nan)
        boots = np.array(boots)
        boots = boots[np.isfinite(boots)]
        if len(boots) == 0:
            outs[f"ci_{key}"] = [None, None]
            outs[f"p_{key}"] = None
            continue
        lo, hi = np.percentile(boots, [2.5, 97.5])
        pv = 2.0 * min(np.mean(boots <= 1.0), np.mean(boots >= 1.0))
        pv = max(1.0 / B, min(1.0, float(pv)))
        outs[f"ci_{key}"] = [float(lo), float(hi)]
        outs[f"p_{key}"] = float(pv)
    return {
        "n_events": int(n_tot), "joint_rate": float(joint), "expected_independent": float(exp),
        "lift": float(lift) if lift is not None else None,
        "ci_game": outs.get("ci_game"), "ci_date": outs.get("ci_date"),
        "p_game": outs.get("p_game"), "p_date": outs.get("p_date"),
    }


def compute_box_lifts(ledger):
    out = {"sources": {}, "cells": []}
    try:
        nba = pd.read_parquet(BOX_NBA)
        nba["date"] = nba["date"].astype(str).str[:10]
        nba = nba[(~nba["dnp"].fillna(False)) & (nba["minutes"].fillna(0) > 0)].copy()
        # exclude Nov 28-29 per CoS holdout
        n_hold = int(nba["date"].isin(["2026-11-28", "2026-11-29"]).sum())
        nba = nba[~nba["date"].isin(["2026-11-28", "2026-11-29"])].copy()
        for c in ("pts", "reb", "ast", "tpm"):
            nba[c] = pd.to_numeric(nba[c], errors="coerce").fillna(0.0)
        out["sources"]["NBA"] = {"rows_player_games": int(len(nba)), "dates": int(nba["date"].nunique()),
                                 "games": int(nba["game_id"].nunique()), "holdout_rows_excluded": n_hold,
                                 "date_min": str(nba["date"].min()), "date_max": str(nba["date"].max())}
        th_nba = {"pts": 20.5, "reb": 6.5, "ast": 4.5, "tpm": 2.5}
        cells = [
            ("NBA_same_player_under_pts_reb_tpm", "sp", ["pts", "reb", "tpm"], "u", th_nba),
            ("NBA_same_player_under_pts_reb_ast_tpm", "sp", ["pts", "reb", "ast", "tpm"], "u", th_nba),
            ("NBA_same_player_over_pts_reb_tpm", "sp", ["pts", "reb", "tpm"], "o", th_nba),
            ("NBA_same_player_over_pts_reb_ast_tpm", "sp", ["pts", "reb", "ast", "tpm"], "o", th_nba),
            ("NBA_same_game_diff_player_under_pairs", "sg", [("pts", "reb"), ("pts", "ast"), ("pts", "tpm"), ("reb", "ast"), ("reb", "tpm"), ("ast", "tpm")], "u", th_nba),
            ("NBA_same_game_diff_player_over_pairs", "sg", [("pts", "reb"), ("pts", "ast"), ("pts", "tpm"), ("reb", "ast"), ("reb", "tpm"), ("ast", "tpm")], "o", th_nba),
        ]
        for name, kind, spec, direction, th in cells:
            if kind == "sp":
                pg = _box_sufficient_same_player(nba, spec, direction, th)
                res = _box_lift_from_per_game(pg, same_player=True, seed=SEED + 31)
                desc = f"NBA same-player {direction} {spec} joint vs product marginals"
            else:
                pg = _box_sufficient_same_game_pairs(nba, spec, direction, th)
                res = _box_lift_from_per_game(pg, same_player=False, seed=SEED + 37)
                desc = f"NBA same-game diff-player {direction} all stat pairs joint vs product marginals"
            res["cell"] = name
            res["desc"] = desc
            out["cells"].append(res)
            ledger.append({"id": "box_" + name, "family": "box_lift", "n": res.get("n_events", 0),
                           "stat": res.get("lift"), "ci": res.get("ci_game"), "p": res.get("p_game"),
                           "desc": desc})
    except Exception as e:
        out["sources"]["NBA_error"] = str(e)
    try:
        nhl = pd.read_parquet(BOX_NHL)
        nhl["date"] = nhl["date"].astype(str).str[:10]
        nhl = nhl[nhl["minutes"].fillna(0) > 0].copy()
        n_hold = int(nhl["date"].isin(["2026-11-28", "2026-11-29"]).sum())
        nhl = nhl[~nhl["date"].isin(["2026-11-28", "2026-11-29"])].copy()
        for c in ("goals", "ast", "pts", "sog"):
            nhl[c] = pd.to_numeric(nhl[c], errors="coerce").fillna(0.0)
        out["sources"]["NHL"] = {"rows_player_games": int(len(nhl)), "dates": int(nhl["date"].nunique()),
                                 "games": int(nhl["game_id"].nunique()), "holdout_rows_excluded": n_hold,
                                 "date_min": str(nhl["date"].min()), "date_max": str(nhl["date"].max())}
        th_nhl = {"goals": 0.5, "ast": 0.5, "pts": 0.5, "sog": 2.5}
        cells = [
            ("NHL_same_player_under_goals_ast_sog", "sp", ["goals", "ast", "sog"], "u", th_nhl),
            ("NHL_same_player_over_goals_ast_sog", "sp", ["goals", "ast", "sog"], "o", th_nhl),
            ("NHL_same_player_under_goals_ast_pts", "sp", ["goals", "ast", "pts"], "u", th_nhl),
            ("NHL_same_player_over_goals_ast_pts", "sp", ["goals", "ast", "pts"], "o", th_nhl),
            ("NHL_same_game_diff_player_under_pairs", "sg", [("goals", "ast"), ("goals", "pts"), ("goals", "sog"), ("ast", "pts"), ("ast", "sog"), ("pts", "sog")], "u", th_nhl),
            ("NHL_same_game_diff_player_over_pairs", "sg", [("goals", "ast"), ("goals", "pts"), ("goals", "sog"), ("ast", "pts"), ("ast", "sog"), ("pts", "sog")], "o", th_nhl),
        ]
        for name, kind, spec, direction, th in cells:
            if kind == "sp":
                pg = _box_sufficient_same_player(nhl, spec, direction, th)
                res = _box_lift_from_per_game(pg, same_player=True, seed=SEED + 41)
                desc = f"NHL same-player {direction} {spec} joint vs product marginals"
            else:
                pg = _box_sufficient_same_game_pairs(nhl, spec, direction, th)
                res = _box_lift_from_per_game(pg, same_player=False, seed=SEED + 43)
                desc = f"NHL same-game diff-player {direction} all stat pairs joint vs product marginals"
            res["cell"] = name
            res["desc"] = desc
            out["cells"].append(res)
            ledger.append({"id": "box_" + name, "family": "box_lift", "n": res.get("n_events", 0),
                           "stat": res.get("lift"), "ci": res.get("ci_game"), "p": res.get("p_game"),
                           "desc": desc})
    except Exception as e:
        out["sources"]["NHL_error"] = str(e)
    return out


# ----------------------------------------------------------------------------
# OOS model and ROI
# ----------------------------------------------------------------------------
def design_matrix(panel, feature_set):
    rows = []
    for t in panel:
        prow = {
            "ticker": t["ticker"], "et_date": t["et_date"], "game_cluster": t["game_cluster"],
            "y": float(t["y"]), "price": float(t["price"]), "prod_ask": float(t["prod_ask"]),
            "fee_rule": float(t["fee_rule"]), "allin": float(t["price"] + t["fee_rule"]),
            "sg_pair_share": float(t["sg_pair_share"]),
            "sp_pair_share": float(t["sp_pair_share"]),
            "log_n": math.log(max(t["n_legs"], 2)),
            "protected_share": float(t["protected_share"]),
            "live": float(1.0 if t["live"] else 0.0),
            "n_legs": t["n_legs"], "ticket_class": t["ticket_class"],
            "h_gross": float(t["h_gross"]),
        }
        rows.append(prow)
    df = pd.DataFrame(rows)
    return df


def run_expanding_oos(df, offset_col, feat_cols, min_dates=5, min_n=30):
    """Strict expanding chronological walk-forward by ET date."""
    dates = sorted(df["et_date"].unique())
    preds = []
    for d in dates:
        train = df[df["et_date"] < d]
        test = df[df["et_date"] == d]
        if len(test) == 0:
            continue
        if len(train) < min_n or train["et_date"].nunique() < min_dates:
            continue
        ytr = train["y"].to_numpy(dtype=float)
        off_tr = np.array([logit_safe(x) for x in train[offset_col].to_numpy(dtype=float)])
        off_te = np.array([logit_safe(x) for x in test[offset_col].to_numpy(dtype=float)])
        if len(feat_cols) == 0:
            Xtr = np.ones((len(train), 1))
            Xte = np.ones((len(test), 1))
            zmean = np.zeros(0)
            zstd = np.ones(0)
        else:
            Ftr = train[feat_cols].to_numpy(dtype=float)
            zmean = Ftr.mean(axis=0)
            zstd = Ftr.std(axis=0)
            zstd[zstd < 1e-8] = 1.0
            Ftr = (Ftr - zmean) / zstd
            Fte = (test[feat_cols].to_numpy(dtype=float) - zmean) / zstd
            Xtr = np.column_stack([np.ones(len(train)), Ftr])
            Xte = np.column_stack([np.ones(len(test)), Fte])
        if ytr.sum() == 0 or ytr.sum() == len(ytr):
            beta = np.zeros(Xtr.shape[1])
            # empirical intercept shift on offset scale
            clip_mean = min(max(float(ytr.mean()), 0.5 / (len(train) + 1)), 1 - 0.5 / (len(train) + 1))
            beta[0] = logit_safe(clip_mean) - float(np.mean(off_tr))
        else:
            beta = fit_logistic(Xtr, ytr, offset=off_tr, l2=1.0)
        p = predict_logistic(Xte, beta, offset=off_te)
        for j, (idx, prow) in enumerate(test.iterrows()):
            preds.append({
                "ticker": prow["ticker"], "et_date": d, "game_cluster": prow["game_cluster"],
                "y": int(prow["y"]), "price": float(prow["price"]), "prod_ask": float(prow["prod_ask"]),
                "fee_rule": float(prow["fee_rule"]), "allin": float(prow["allin"]),
                "p_model": float(p[j]), "p_fill": float(prow["price"]),
                "p_prod": float(prow["prod_ask"]), "p_allin": float(prow["allin"]),
                "sg_pair_share": float(prow["sg_pair_share"]), "sp_pair_share": float(prow["sp_pair_share"]),
                "n_legs": int(prow["n_legs"]),
            })
    return pd.DataFrame(preds)


def metric_delta_ledger(ledger, name, desc, delta_vals, clusters_t, clusters_d):
    vals = np.asarray(delta_vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    ct = [c for c, o in zip(clusters_t, ok) if o]
    cd = [c for c, o in zip(clusters_d, ok) if o]
    if len(vals) == 0:
        return {"n": 0, "delta": None, "p": None}
    r_t = boot_mean_ci(vals, ct, B=B_BOOT, seed=SEED + 51, target=0.0)
    r_d = boot_mean_ci(vals, cd, B=B_BOOT, seed=SEED + 53, target=0.0)
    res = {"n": int(len(vals)), "delta": float(np.mean(vals)), "ci_ticket": r_t["ci_ticket"],
           "ci_date": r_d["ci_date"], "p": r_t["p"]}
    ledger.append({"id": name, "family": "model_metric", "n": int(len(vals)),
                   "stat": res["delta"], "ci": r_t["ci_ticket"], "p": r_t["p"], "desc": desc})
    return res


def evaluate_roi(sample, ledger, name, desc, mask=None, seed=SEED, B=B_BOOT, add_ledger=True):
    if mask is None:
        mask = np.ones(len(sample), dtype=bool)
    else:
        mask = np.asarray(mask, dtype=bool)
    sub = sample[mask]
    n = len(sub)
    dates = sorted(set(sub["et_date"])) if n else []
    wins = int(sub["y"].sum()) if n else 0
    if n == 0:
        return {"n_bets": 0, "n_dates": 0, "wins": 0, "roi": None, "status": "no_bets"}
    cost = np.clip(sub["price"].to_numpy(dtype=float) + sub["fee_rule"].to_numpy(dtype=float), 1e-9, 1 - 1e-9)
    profit = sub["y"].to_numpy(dtype=float) - cost
    roi = float(profit.sum() / cost.sum())
    eq_stake_roi = float(np.mean(sub["y"].to_numpy(dtype=float) / cost - 1.0))
    # cluster bootstrap ROI
    ct = list(sub["ticker"])
    cd = list(sub["et_date"])
    cg = list(sub["game_cluster"])
    r_t = boot_ratio_ci(profit, cost, ct, None, B=B, seed=seed, target=0.0)
    r_d = boot_ratio_ci(profit, cost, cd, None, B=B, seed=seed + 3, target=0.0)
    r_g = boot_ratio_ci(profit, cost, cg, None, B=B, seed=seed + 5, target=0.0)
    res = {
        "n_bets": int(n), "n_dates": len(dates), "wins": wins,
        "roi": roi, "roi_equal_dollar_stake": eq_stake_roi,
        "ci_ticket": r_t["ci_ticket"], "ci_date": r_d["ci_date"], "ci_game": r_g["ci_ticket"],
        "p_ticket": r_t["p"], "p_date": r_d["p"], "p_game": r_g["p"],
        "mean_cost": float(cost.mean()), "mean_price": float(sub["price"].mean()),
        "date_min": dates[0], "date_max": dates[-1],
    }
    if add_ledger:
        ledger.append({"id": name, "family": "roi", "n": int(n), "stat": roi,
                       "ci": r_d["ci_date"], "p": r_t["p"], "desc": desc,
                       "n_dates": len(dates), "ci_game": r_g["ci_ticket"], "ci_ticket": r_t["ci_ticket"]})
    return res


def price_matched_placebo(sample, mask, B=800, seed=SEED + 61):
    sub = sample[np.asarray(mask, dtype=bool)]
    n = len(sub)
    if n == 0:
        return {"n": 0, "status": "no_bets"}
    cost = np.clip(sub["price"].to_numpy(dtype=float) + sub["fee_rule"].to_numpy(dtype=float), 1e-9, 1 - 1e-9)
    obs_profit = sub["y"].to_numpy(dtype=float) - cost
    obs_roi = float(obs_profit.sum() / cost.sum())
    p_draw = np.clip(sub["price"].to_numpy(dtype=float), 1e-6, 1 - 1e-6)
    rng = np.random.default_rng(seed)
    rois = np.empty(B)
    for b in range(B):
        yb = rng.random(n) < p_draw
        rois[b] = (yb - cost).sum() / cost.sum()
    pv = float(np.mean(rois >= obs_roi))
    return {"n": int(n), "observed_roi": obs_roi, "placebo_mean": float(rois.mean()),
            "placebo_p95": float(np.percentile(rois, 95)), "p_placebo_ge_observed": pv}


def compute_oos_model(primary, ledger):
    df = design_matrix(primary, None)
    feat_cols = ["sg_pair_share", "sp_pair_share", "log_n", "protected_share"]
    out = {}
    # M_PROD: offset independence product; M_MKT: offset real fill price
    oos_prod = run_expanding_oos(df, "prod_ask", feat_cols)
    oos_mkt = run_expanding_oos(df, "price", feat_cols)
    out["expanding_folds"] = {
        "n_tickets_all": int(len(df)),
        "n_dates_all": int(df["et_date"].nunique()),
        "feat_cols": feat_cols,
        "min_train_dates": 5, "min_train_tickets": 30,
        "oos_prod_n": int(len(oos_prod)), "oos_prod_dates": int(oos_prod["et_date"].nunique()) if len(oos_prod) else 0,
        "oos_prod_wins": int(oos_prod["y"].sum()) if len(oos_prod) else 0,
        "oos_mkt_n": int(len(oos_mkt)), "oos_mkt_dates": int(oos_mkt["et_date"].nunique()) if len(oos_mkt) else 0,
        "oos_mkt_wins": int(oos_mkt["y"].sum()) if len(oos_mkt) else 0,
    }
    # baseline & model metrics on each OOS set
    for tag, oos in (("M_PROD", oos_prod), ("M_MKT", oos_mkt)):
        if len(oos) == 0:
            out[tag] = {"status": "no_oos_predictions"}
            continue
        y = oos["y"].to_numpy(dtype=float)
        models = {
            "p_fill": np.clip(oos["p_fill"].to_numpy(dtype=float), 1e-6, 1 - 1e-6),
            "p_prod": np.clip(oos["p_prod"].to_numpy(dtype=float), 1e-6, 1 - 1e-6),
            "p_allin": np.clip(oos["p_allin"].to_numpy(dtype=float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(oos["p_model"].to_numpy(dtype=float), 1e-6, 1 - 1e-6),
        }
        metrics = {}
        for nm, p in models.items():
            brier = float(np.mean((p - y) ** 2))
            ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
            metrics[nm] = {"brier": brier, "logloss": ll, "mean_p": float(p.mean())}
        out[tag] = {"n": int(len(oos)), "dates": int(oos["et_date"].nunique()),
                    "wins": int(y.sum()), "metrics": metrics}
        ct = list(oos["ticker"])
        cd = list(oos["et_date"])
        for base in ("p_fill", "p_prod", "p_allin"):
            pb = models[base]
            pm = models["p_model"]
            db = (pm - y) ** 2 - (pb - y) ** 2
            dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
            out[tag][f"delta_brier_vs_{base}"] = metric_delta_ledger(
                ledger, f"{tag}_brier_vs_{base}", f"{tag} OOS Brier delta vs {base} (negative better)", db, ct, cd)
            out[tag][f"delta_logloss_vs_{base}"] = metric_delta_ledger(
                ledger, f"{tag}_logloss_vs_{base}", f"{tag} OOS logloss delta vs {base} (negative better)", dl, ct, cd)
        # ROI strategies
        y = oos["y"].to_numpy(dtype=float)
        pmod = models["p_model"]
        pfill = models["p_fill"]
        pprod = models["p_prod"]
        pall = models["p_allin"]
        strategies = {
            "S1_primary_model_prod_gt_allin": ("M_PROD OOS bets where p_model > all-in fill price", pmod > pall),
            "S2_model_prod_gt_fill": ("M_PROD OOS bets where p_model > gross fill price", pmod > pfill),
            "S3_model_mkt_gt_allin": ("M_MKT OOS bets where p_model > all-in fill price", pmod > pall),
            "S4_all_oos_tickets": ("all OOS tickets bought at recorded fill + rule fee", np.ones(len(oos), dtype=bool)),
            "S5_fill_below_prod_ask": ("OOS tickets where fill price < product of leg asks", pfill < pprod),
            "S6_model_mkt_edge_gt_1pct": ("M_MKT OOS bets where p_model - all-in > 0.01", pmod - pall > 0.01),
        }
        roi_res = {}
        for sname, (sdesc, smask) in strategies.items():
            roi_res[sname] = evaluate_roi(oos, ledger, f"{tag}_{sname}", f"{tag} {sdesc}", smask,
                                          seed=SEED + 71)
        out[tag]["roi"] = roi_res
        # price-matched placebo for primary and all-tickets
        out[tag]["placebo_primary"] = price_matched_placebo(oos, strategies["S1_primary_model_prod_gt_allin"][1])
        out[tag]["placebo_all"] = price_matched_placebo(oos, strategies["S4_all_oos_tickets"][1])
        # also recorded actual pnl reference within OOS subset
        out[tag]["oos_realized_recorded"] = {"n": len(oos), "wins": int(y.sum())}
    # Design B canonical Dec-2026 folds
    split = json.load(open(SPLIT_JSON))
    folds = split["designs"]["B"]["folds"]
    dec = df[(df["et_date"] >= "2026-12-03") & (df["et_date"] <= "2026-12-27")].copy()
    db_out = {"n_dec_tickets": int(len(dec)), "n_dec_dates": int(dec["et_date"].nunique()),
              "n_dec_wins": int(dec["y"].sum()), "folds": []}
    all_preds = []
    for f in folds:
        tr = dec[(dec["et_date"] >= f["train_start"]) & (dec["et_date"] <= f["train_end"])]
        te = dec[(dec["et_date"] >= f["test_start"]) & (dec["et_date"] <= f["test_end"])]
        fres = {"fold": f["fold"], "train_start": f["train_start"], "train_end": f["train_end"],
                "test_start": f["test_start"], "test_end": f["test_end"],
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_dates": int(tr["et_date"].nunique()), "test_dates": int(te["et_date"].nunique()),
                "test_wins": int(te["y"].sum()) if len(te) else 0}
        if len(te) > 0:
            # fit M_PROD and M_MKT on fold train
            for tag, offcol in (("M_PROD", "prod_ask"), ("M_MKT", "price")):
                ytr = tr["y"].to_numpy(dtype=float) if len(tr) else np.array([])
                if len(tr) >= 5:
                    off_tr = np.array([logit_safe(x) for x in tr[offcol].to_numpy(dtype=float)])
                    off_te = np.array([logit_safe(x) for x in te[offcol].to_numpy(dtype=float)])
                    Ftr = tr[feat_cols].to_numpy(dtype=float)
                    zmean = Ftr.mean(axis=0)
                    zstd = Ftr.std(axis=0)
                    zstd[zstd < 1e-8] = 1.0
                    Xtr = np.column_stack([np.ones(len(tr)), (Ftr - zmean) / zstd])
                    Xte = np.column_stack([np.ones(len(te)), (te[feat_cols].to_numpy(dtype=float) - zmean) / zstd])
                    if ytr.sum() == 0 or ytr.sum() == len(ytr):
                        beta = np.zeros(Xtr.shape[1])
                        clipm = min(max(float(ytr.mean()) if len(ytr) else 0.0, 0.5 / (len(tr) + 1)), 1 - 0.5 / (len(tr) + 1))
                        beta[0] = logit_safe(clipm) - float(np.mean(off_tr))
                    else:
                        beta = fit_logistic(Xtr, ytr, offset=off_tr, l2=1.0)
                    p = predict_logistic(Xte, beta, offset=off_te)
                else:
                    p = te[offcol].to_numpy(dtype=float) * 1.0
                p = np.clip(p, 1e-6, 1 - 1e-6)
                y = te["y"].to_numpy(dtype=float)
                brier = float(np.mean((p - y) ** 2)) if len(y) else None
                base_brier = float(np.mean((np.clip(te["price"].to_numpy(dtype=float), 1e-6, 1 - 1e-6) - y) ** 2)) if len(y) else None
                fres[tag + "_brier"] = brier
                fres[tag + "_brier_vs_fill"] = (brier - base_brier) if (brier is not None and base_brier is not None) else None
                if tag == "M_PROD":
                    fold_p_prod = p.copy()
                else:
                    fold_p_mkt = p.copy()
            if 'fold_p_prod' in locals():
                tmp = te[["ticker", "et_date", "game_cluster", "y", "price", "fee_rule"]].copy()
                tmp["p_model"] = fold_p_prod
                tmp["p_fill"] = tmp["price"]
                tmp["p_prod"] = te["prod_ask"].to_numpy(dtype=float)
                tmp["p_allin"] = tmp["price"] + tmp["fee_rule"]
                all_preds.append(tmp)
                sm1 = tmp["p_model"].to_numpy() > tmp["p_allin"].to_numpy()
                sm4 = np.ones(len(tmp), dtype=bool)
                fres["roi_M_PROD_primary"] = evaluate_roi(tmp, ledger, f"F3B_fold{f['fold']}_M_PROD_edge_gt0", f"Design B fold {f['fold']} M_PROD edge>0 ROI", sm1, seed=SEED + 81, add_ledger=False)
                fres["roi_all"] = evaluate_roi(tmp, ledger, f"F3B_fold{f['fold']}_all", f"Design B fold {f['fold']} all tickets ROI", sm4, seed=SEED + 83, add_ledger=False)
            if 'fold_p_prod' in locals():
                del fold_p_prod
            if 'fold_p_mkt' in locals():
                del fold_p_mkt
        db_out["folds"].append(fres)
    if all_preds:
        comb = pd.concat(all_preds, ignore_index=True)
        db_out["combined"] = {
            "n": int(len(comb)), "dates": int(comb["et_date"].nunique()),
            "wins": int(comb["y"].sum()),
            "brier_model": float(np.mean((comb["p_model"] - comb["y"]) ** 2)),
            "brier_fill": float(np.mean((np.clip(comb["p_fill"], 1e-6, 1 - 1e-6) - comb["y"]) ** 2)),
        }
        sm1 = comb["p_model"].to_numpy() > comb["p_allin"].to_numpy()
        db_out["roi_primary_combined"] = evaluate_roi(comb, ledger, "F3B_combined_M_PROD_edge_gt0",
                                                     "Design B combined M_PROD edge>0 ROI", sm1, seed=SEED + 85)
        db_out["roi_all_combined"] = evaluate_roi(comb, ledger, "F3B_combined_all",
                                                  "Design B combined all tickets ROI",
                                                  np.ones(len(comb), dtype=bool), seed=SEED + 87)
    out["design_B_dec2026"] = db_out
    return out, oos_prod, oos_mkt


# ----------------------------------------------------------------------------
# Feature discovery
# ----------------------------------------------------------------------------
def build_box_history():
    hist_j = collections.defaultdict(list)
    hist_n = collections.defaultdict(list)
    team_games = collections.defaultdict(dict)
    df = pd.read_parquet(BOX_NBA)
    df["date"] = df["date"].astype(str).str[:10]
    df = df[~df["date"].isin(["2026-11-28", "2026-11-29"])].copy()
    for _, r in df.iterrows():
        team = str(r["team"])
        date = str(r["date"])
        ini, last = split_name(r["player"])
        jersey = str(r["jersey"]).replace(".0", "")
        rec = {
            "date": date, "team": team, "jersey": jersey, "ini": ini, "last": last,
            "minutes": safe_float(r["minutes"]) or 0.0,
            "starter": bool(r["starter"]) if not pd.isna(r["starter"]) else False,
            "dnp": bool(r["dnp"]) if not pd.isna(r["dnp"]) else False,
            "pts": safe_float(r.get("pts")) or 0.0, "reb": safe_float(r.get("reb")) or 0.0,
            "ast": safe_float(r.get("ast")) or 0.0, "tpm": safe_float(r.get("tpm")) or 0.0,
            "game_id": str(r["game_id"]),
        }
        hist_j[(team, jersey, ini, last)].append(rec)
        hist_n[(team, ini, last)].append(rec)
        # team totals per game
        if r.get("game_id") is not None:
            try:
                tp = safe_float(r.get("team_pts")); op = safe_float(r.get("opp_pts"))
                if tp is not None and op is not None:
                    team_games[team][str(r["game_id"])] = (date, tp + op)
            except Exception:
                pass
    for d in (hist_j, hist_n):
        for k in d:
            d[k].sort(key=lambda x: x["date"])
    team_tot = {}
    for team, gm in team_games.items():
        arr = sorted([(v[0], v[1]) for v in gm.values()])
        team_tot[team] = arr
    return hist_j, hist_n, team_tot


def build_pbp_history():
    pbp_box = pd.read_parquet(os.path.join(PBP_DIR, "nba_player_box.parquet"))
    pbp_box["date"] = pbp_box["slate_date_et"].astype(str).str[:10]
    pbp_box = pbp_box[~pbp_box["date"].isin(["2026-11-28", "2026-11-29"])].copy()
    stints = pd.read_parquet(os.path.join(PBP_DIR, "nba_stints.parquet"))
    stints["date"] = stints["slate_date_et"].astype(str).str[:10]
    stints["pnorm"] = stints["player_name"].map(lambda x: split_name(x)[1])
    # per game/player stint cv
    stint_stats = {}
    for (gid, pn), g in stints.groupby(["game_id", "pnorm"]):
        durs = g["duration_sec"].to_numpy(dtype=float)
        if len(durs) >= 2 and durs.mean() > 0:
            stint_stats[(str(gid), pn)] = float(np.std(durs, ddof=1) / durs.mean())
        elif len(durs) == 1:
            stint_stats[(str(gid), pn)] = 0.0
    plays = pd.read_parquet(os.path.join(PBP_DIR, "nba_plays.parquet"), columns=["game_id", "slate_date_et"])
    play_counts = plays.groupby("game_id").size().to_dict()
    hist = collections.defaultdict(list)
    for _, r in pbp_box.iterrows():
        team = str(r["team_abbrev"])
        team = TEAM_MAP.get(team, team)
        ini, last = split_name(r["player_name"])
        gid = str(r["game_id"])
        rec = {
            "date": str(r["date"]), "team": team, "ini": ini, "last": last,
            "minutes_box": safe_float(r["minutes_box"]) or 0.0,
            "stint_minutes": safe_float(r["stint_minutes"]),
            "q1_minutes": safe_float(r["q1_minutes"]),
            "q4_minutes": safe_float(r["q4_minutes"]),
            "usage_proxy_per_min": safe_float(r["usage_proxy_per_min"]),
            "stint_cv": stint_stats.get((gid, last), None),
            "game_id": gid,
            "plays": int(play_counts.get(r["game_id"], 0)) if r["game_id"] in play_counts else None,
            "starter": bool(r["starter"]) if not pd.isna(r["starter"]) else False,
            "did_not_play": bool(r["did_not_play"]) if not pd.isna(r["did_not_play"]) else False,
        }
        hist[(team, ini, last)].append(rec)
    for k in hist:
        hist[k].sort(key=lambda x: x["date"])
    return hist


def compute_features(tickets, primary, ledger):
    # Build leg-level panel from settled no-void tickets (not only complete-ask tickets)
    usable_tickets = [t for t in tickets if t.get("has_lg") and t.get("graded_complete")
                      and t.get("ticket_result") in ("yes", "no") and not t.get("has_void")
                      and t.get("et_date") and not t.get("holdout")]
    print(f"[features] usable tickets={len(usable_tickets)}")
    hist_j, hist_n, team_tot = build_box_history()
    pbp_hist = build_pbp_history()
    rows = []
    for t in usable_tickets:
        ask_list = [l["side_ask"] for l in t["legs"] if l["side_ask"] is not None and 0 < l["side_ask"] < 1]
        tdisp = float(np.std(np.log(ask_list), ddof=1)) if len(ask_list) > 1 else 0.0
        for l in t["legs"]:
            if l["outcome"] not in ("hit", "miss") or l["side_ask"] is None or not (0 < l["side_ask"] < 1):
                continue
            d = {"ticker": t["ticker"], "et_date": t["et_date"], "game_cluster": t["game_cluster"],
                 "game_id": l["event"], "side_ask": float(l["side_ask"]),
                 "y": 1.0 if l["outcome"] == "hit" else 0.0,
                 "sport": l["sport"], "series": l["series"], "stat": l["stat"],
                 "ms_ask_dispersion": tdisp,
                 "ms_same_game_pair_share": float(t["sg_pair_share"]),
                 "ms_protected_leg_share": float(t["protected_share"]),
                 "ms_log_n_legs": float(math.log(max(t["n_legs"], 2))),
                 }
            # box NBA
            if l["sport"] == "NBA" and l["team"] and l["last"]:
                key_j = (l["team"], l["jersey"], l["ini"], l["last"])
                h = hist_j.get(key_j)
                if not h:
                    h = hist_n.get((l["team"], l["ini"], l["last"]))
                if h:
                    prior = [x for x in h if x["date"] < t["et_date"]]
                    if prior:
                        last3 = prior[-3:]
                        last5 = prior[-5:]
                        d["box_prior3_minutes_mean"] = float(np.mean([x["minutes"] for x in last3]))
                        d["box_prior5_starter_share"] = float(np.mean([1.0 if x["starter"] else 0.0 for x in last5]))
                        dt_prev = dt.date.fromisoformat(max(x["date"] for x in prior))
                        dt_cur = dt.date.fromisoformat(t["et_date"])
                        d["box_rest_days"] = float((dt_cur - dt_prev).days)
                        stat_key = l["stat"] if l["stat"] in ("pts", "reb", "ast", "tpm") else None
                        if stat_key:
                            vals = [x[stat_key] for x in last5]
                            if len(vals) >= 2:
                                d["box_stat_vol5"] = float(np.std(vals, ddof=1))
                        tt = team_tot.get(l["team"], [])
                        prior_g = [v for (dd, v) in tt if dd < t["et_date"]]
                        if len(prior_g) >= 2:
                            vals = prior_g[-5:]
                            if len(vals) >= 2:
                                d["box_team_total_vol5"] = float(np.std(vals, ddof=1))
            # PBP NBA
            if l["sport"] == "NBA" and l["team"] and l["last"]:
                h = pbp_hist.get((l["team"], l["ini"], l["last"]))
                if h:
                    prior = [x for x in h if x["date"] < t["et_date"]]
                    if prior:
                        x = prior[-1]
                        mb = x.get("minutes_box") or 0.0
                        if x.get("stint_minutes") is not None and mb > 0:
                            d["pbp_prior_stint_minutes_gap"] = float(x["stint_minutes"] - mb)
                        if x.get("q1_minutes") is not None and mb > 0:
                            d["pbp_prior_q1_minutes_share"] = float(x["q1_minutes"] / mb)
                        if x.get("q4_minutes") is not None and mb > 0:
                            d["pbp_prior_q4_minutes_share"] = float(x["q4_minutes"] / mb)
                        if x.get("usage_proxy_per_min") is not None:
                            d["pbp_prior_usage_proxy_per_min"] = float(x["usage_proxy_per_min"])
                        if x.get("stint_cv") is not None:
                            d["pbp_prior_rotation_stint_cv"] = float(x["stint_cv"])
                        if x.get("plays") is not None:
                            d["pbp_prior_game_play_count"] = float(x["plays"])
            rows.append(d)
    df = pd.DataFrame(rows)
    candidates = [
        "pbp_prior_stint_minutes_gap", "pbp_prior_q1_minutes_share", "pbp_prior_q4_minutes_share",
        "pbp_prior_usage_proxy_per_min", "pbp_prior_rotation_stint_cv", "pbp_prior_game_play_count",
        "box_prior3_minutes_mean", "box_prior5_starter_share", "box_rest_days",
        "box_stat_vol5", "box_team_total_vol5",
        "ms_ask_dispersion", "ms_same_game_pair_share", "ms_protected_leg_share", "ms_log_n_legs",
    ]
    sources = {
        "pbp_prior_stint_minutes_gap": "research/feature_mart/pbp/nba_player_box.parquet:stint_minutes,minutes_box (prior game, ET)",
        "pbp_prior_q1_minutes_share": "research/feature_mart/pbp/nba_player_box.parquet:q1_minutes,minutes_box (prior game)",
        "pbp_prior_q4_minutes_share": "research/feature_mart/pbp/nba_player_box.parquet:q4_minutes,minutes_box (prior game)",
        "pbp_prior_usage_proxy_per_min": "research/feature_mart/pbp/nba_player_box.parquet:usage_proxy_per_min (prior game)",
        "pbp_prior_rotation_stint_cv": "research/feature_mart/pbp/nba_stints.parquet:duration_sec (prior game, std/mean)",
        "pbp_prior_game_play_count": "research/feature_mart/pbp/nba_plays.parquet:game_id count (prior game)",
        "box_prior3_minutes_mean": "nba_box_player_games.parquet:minutes (prior 3 games, strict ET date)",
        "box_prior5_starter_share": "nba_box_player_games.parquet:starter (prior 5 games)",
        "box_rest_days": "nba_box_player_games.parquet:date (days since prior game)",
        "box_stat_vol5": "nba_box_player_games.parquet:{pts,reb,ast,tpm} std prior 5 games",
        "box_team_total_vol5": "nba_box_player_games.parquet:team_pts+opp_pts team prior 5 games",
        "ms_ask_dispersion": "real_kalshi_combos.jsonl legs side_ask log-std within ticket",
        "ms_same_game_pair_share": "real_kalshi_combos.jsonl leg events same-game pair share",
        "ms_protected_leg_share": "real_kalshi_combos.jsonl leg series PROT share",
        "ms_log_n_legs": "real_kalshi_combos.jsonl ticket n_legs log",
    }
    coverage = {}
    for c in candidates:
        if c in df.columns:
            non = int(df[c].notna().sum())
            dts = sorted(df.loc[df[c].notna(), "et_date"].unique().tolist())
            coverage[c] = {"nonmissing_legs": non, "dates": len(dts),
                           "date_min": dts[0] if dts else None, "date_max": dts[-1] if dts else None}
        else:
            coverage[c] = {"nonmissing_legs": 0, "dates": 0}
    results = []
    for c in candidates:
        if c not in df.columns or df[c].notna().sum() < 50:
            results.append({"candidate": c, "source": sources[c], "status": "untestable_coverage",
                            "coverage": coverage[c], "n_test": 0, "dates": 0})
            ledger.append({"id": "feat_" + c, "family": "feature_candidate", "n": 0,
                           "stat": None, "ci": [None, None], "p": 1.0,
                           "desc": f"feature candidate {c} (untestable coverage)"})
            continue
        sub = df[df[c].notna()].copy()
        dates = sorted(sub["et_date"].unique())
        pred_rows = []
        n_skipped_dates = 0
        for d in dates:
            tr = sub[sub["et_date"] < d]
            te = sub[sub["et_date"] == d]
            if len(te) == 0:
                continue
            if len(tr) < 100 or tr["et_date"].nunique() < 2:
                n_skipped_dates += 1
                continue
            ztr = np.log(tr["side_ask"].to_numpy(dtype=float) / (1 - tr["side_ask"].to_numpy(dtype=float)))
            zte = np.log(te["side_ask"].to_numpy(dtype=float) / (1 - te["side_ask"].to_numpy(dtype=float)))
            Xb_tr = np.column_stack([np.ones(len(tr)), ztr])
            Xb_te = np.column_stack([np.ones(len(te)), zte])
            ytr = tr["y"].to_numpy(dtype=float)
            x = tr[c].to_numpy(dtype=float)
            xm, xs = float(np.mean(x)), float(np.std(x))
            if xs < 1e-8:
                xs = 1.0
            if ytr.sum() == 0 or ytr.sum() == len(ytr):
                b0 = np.array([logit_safe(float(ytr.mean())), 0.0])
                b1 = np.array([logit_safe(float(ytr.mean())), 0.0, 0.0])
            else:
                b0 = fit_logistic(Xb_tr, ytr, l2=0.1)
                Xc_tr = np.column_stack([Xb_tr, (x - xm) / xs])
                b1 = fit_logistic(Xc_tr, ytr, l2=0.1)
            p0 = predict_logistic(Xb_te, b0)
            xte = te[c].to_numpy(dtype=float)
            Xc_te = np.column_stack([Xb_te, (xte - xm) / xs])
            p1 = predict_logistic(Xc_te, b1)
            yy = te["y"].to_numpy(dtype=float)
            for i in range(len(te)):
                pred_rows.append({
                    "et_date": d, "game_cluster": te["game_cluster"].iloc[i],
                    "delta_brier": (p1[i] - yy[i]) ** 2 - (p0[i] - yy[i]) ** 2,
                    "p0": p0[i], "p1": p1[i], "y": yy[i],
                })
        if pred_rows:
            pr = pd.DataFrame(pred_rows)
            r_t = boot_mean_ci(pr["delta_brier"], pr["game_cluster"], B=B_BOOT_SMALL, seed=SEED + 91, target=0.0)
            # date cluster too
            r_d = boot_mean_ci(pr["delta_brier"], pr["et_date"], B=B_BOOT_SMALL, seed=SEED + 93, target=0.0)
            results.append({
                "candidate": c, "source": sources[c], "status": "tested",
                "coverage": coverage[c],
                "n_test": int(len(pr)), "dates": int(pr["et_date"].nunique()),
                "delta_brier": float(pr["delta_brier"].mean()),
                "ci_game": r_t["ci_ticket"], "ci_date": r_d["ci_date"], "p": r_t["p"],
            })
            ledger.append({"id": "feat_" + c, "family": "feature_candidate", "n": int(len(pr)),
                           "stat": float(pr["delta_brier"].mean()), "ci": r_t["ci_ticket"], "p": r_t["p"],
                           "desc": f"feature candidate {c} WF OOS delta Brier (negative better)"})
        else:
            results.append({"candidate": c, "source": sources[c], "status": "untestable_no_wf_test_rows",
                            "coverage": coverage[c], "n_test": 0, "dates": 0})
            ledger.append({"id": "feat_" + c, "family": "feature_candidate", "n": 0,
                           "stat": None, "ci": [None, None], "p": 1.0,
                           "desc": f"feature candidate {c} (no WF test rows)"})
    return {"leg_panel_rows": int(len(df)), "leg_panel_dates": int(df["et_date"].nunique()) if len(df) else 0,
            "usable_tickets": len(usable_tickets), "candidates": results}


# ----------------------------------------------------------------------------
# Report writing
# ----------------------------------------------------------------------------
def build_report(res):
    m = res["metrics"] if (isinstance(res, dict) and "metrics" in res) else res
    verdict = m["verdict"]
    gen = m["generated_utc"]
    tax = m["tax"]
    ov = tax["overall"]
    dirs = m["data_audit"]
    model = m["oos_model"]
    feats = m["feature_discovery"]
    box = m["box_lifts"]
    pair = m["pair_lifts"]
    gate = m["gate"]
    led = m["ledger_summary"]
    L = []
    A = L.append
    A(f"# FBQ-966 — Realized RFQ correlation tax on real Kalshi combo fills, by leg structure")
    A("")
    A(f"**Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX=False; generated {gen}; research only)")
    A("")
    A("## 1. Strongest counterargument first")
    A("- **Real fills do not contain the tested structure classes.** After field verification, 676 unique Kalshi combo tickets exist; the only class with usable settled prices and complete leg asks is cross-game lottery-style tickets (99% of the panel). Real same-player multi-leg combo fills = 0, real same-game multi-leg fills with complete asks and price = " + str(tax["class_comparison"].get("same_game_n", 0)) + ". So the by-class hypothesis (same-player vs same-game vs cross-game tax) cannot be answered with real fills; only within-cross-game composition and diagnostic lifts can be tested.")
    A("- **`posted_mult` is not a market quote.** In `data/real_kalshi_combos.jsonl`, `posted_mult * product(leg side_ask)` has median " + fmt4(dirs["posted_mult_identity"].get("median_posted_mult_times_prod_ask")) + " and " + f"{100*dirs['posted_mult_identity'].get('share_within_1pct_of_1',0):.1f}%" + " of tickets within 1% of 1 (n=" + str(dirs["posted_mult_identity"].get("n", 0)) + "). The literal ratio `product_ask / (1/posted_mult)` is ~1 by construction and cannot differ by structure. The executable price used here is the recorded gross combo fill price; the real tax measure is `h_real = fill_price / product(leg side_ask)`.")
    A("- **The market may already price the dependence, and fees/spread can exceed any remaining edge.** Median `h_real` on real fills is " + fmt4(ov["median_h_gross"]) + " (cross-game > independence fair 1); after the mandated exact ceil taker fee, median all-in ratio is " + fmt4(ov["median_h_allin_rule_fee"]) + ". Realized P&L on Blaine's recorded fills is negative: " + pct(dirs["realized_recorded_pnl_all"].get("roi")) + " on " + str(dirs["realized_recorded_pnl_all"].get("n")) + " settled tickets ($" + f"{dirs['realized_recorded_pnl_all'].get('pnl',0):.2f}" + " on $" + f"{dirs['realized_recorded_pnl_all'].get('stake',0):.2f}" + " stake).")
    A("- **Multi-season / F3 baseline limits.** Real combo fills exist only in the 2026-27 fall window (70 ET placement dates, 2026-09-26..2026-12-29; 66 after reserve-holdout exclusions). No 2023-24..2025-26 real Kalshi combo fill history exists, and combo-level B1_market_close / Kalshi mid closing quotes do not exist locally; the EDGE gate therefore cannot be met or fully evaluated.")
    A("")
    A("## 2. Data, coverage and guardrails")
    A(f"- **Raw file:** `{os.path.relpath(DATA_COMBOS, ROOT)}` read-only, {dirs['rows_total']} rows, {dirs['unique_tickers']} unique ticket tickers. Row classes: {json.dumps(dirs['row_classes'])}.")
    A(f"- **Dedupe:** leg_grades rows={dirs['leg_grades_rows']} over {dirs['leg_grades_unique_tickers']} tickers; duplicate rows={dirs['leg_grades_duplicate_rows']}, duplicate ref_ids={dirs['leg_grades_duplicate_ref_ids']}; complete-result conflicts across duplicate complete rows={dirs['leg_grades_complete_result_conflicts']}. Latest complete grade per ticker chosen (prefer graded_complete, then latest graded_at; ref_id duplicates removed).")
    A(f"- **Field verification:** `posted_mult` identity median={fmt4(dirs['posted_mult_identity'].get('median_posted_mult_times_prod_ask'))}, share within 1%={dirs['posted_mult_identity'].get('share_within_1pct_of_1')}; gross fill price sources = {json.dumps(tax['price_sources'])}.")
    ps = m.get("panel_summary", {})
    A(f"- **ET dates:** timestamps converted to America/New_York; panel dates={ov['n_dates']} ET, games={ov['n_games']}, date range={ps.get('primary_date_min')}..{ps.get('primary_date_max')}. Holdout rule: {CDC_HOLDOUT_NOTE}; excluded ET dates 2026-11-28/29 and 2026-12-28/29.")
    A(f"- **Primary panel flow:** settled complete tickets={ps.get('settled_complete', 0)}; no-void={ps.get('no_void', 0)}; complete leg asks={ps.get('complete_asks', 0)}; primary (asks+price+settled+no-void+n>=2+non-holdout)={ov['n']}; wins={ov['wins']} (hit rate {ov['hit_rate']:.4f}).")
    A(f"- **F3 guardrail audit:** derived F3 panel `research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet` rows={dirs['f3_derived_panel'].get('rows')}, ET dates={dirs['f3_derived_panel'].get('et_dates')}, unique tickers={dirs['f3_derived_panel'].get('unique_tickers')}, ask nonnull={dirs['f3_derived_panel'].get('ask_nonnull')}, coverage gate(15+ dates,23k+ legs)={dirs['f3_derived_panel'].get('coverage_gate_15dates_23klegs')}; quote_time_log parquet files={dirs.get('qtl_files')}, results.jsonl lines={dirs.get('results_jsonl_lines')}.")
    A("- **Guardrails obeyed:** no SQLite opened; no translated_main_fair/synthetic-ask rows; real recorded Kalshi asks/fills only; no maker-ROI claim; no bets/orders/APIs; no secrets; no live/recorder edits; no git push; exact ceil taker fee per contract = ceil(0.07*p*(1-p)*100)/100 applied to all modeled ROI; recorded actual fees reported separately. Single-leg products of asks are described as independence diagnostics, never as executable combo ROI.")
    A("")
    A("## 3. Implied tax h_real = fill_price / product(leg side_asks), by leg structure")
    A("Primary panel: settled real Kalshi combo fills, complete leg side_asks, recorded gross fill price, no void, n_legs>=2, ET-date holdouts excluded.")
    A("")
    A("| metric | n | value | 95% CI (ticket cluster) | 95% CI (ET-date cluster) |")
    A("|---|---:|---:|---|---|")
    A(f"| median h_gross | {ov['n']} | {fmt4(ov['median_h_gross'])} | {ov['h_gross_median_ci_ticket']} | {ov['h_gross_median_ci_date']} |")
    A(f"| mean log h_gross (vs 0) | {ov['n']} | {fmt4(ov['mean_log_h_gross'])} | {ov['mean_log_h_ci_ticket']} | {ov['mean_log_h_ci_date']} |")
    A(f"| median h_allin (rule fee) | {ov['n']} | {fmt4(ov['median_h_allin_rule_fee'])} | - | - |")
    A(f"| mean price / median price | {ov['n']} | {fmt4(ov['mean_price'])} / {fmt4(ov['median_price'])} | - | - |")
    A(f"| mean product ask / median | {ov['n']} | {fmt4(ov['mean_prod_ask'])} / {fmt4(ov['median_prod_ask'])} | - | - |")
    A(f"| share h_gross>1 | {ov['n']} | {ov['share_h_gt_1']:.3f} | - | - |")
    A("")
    A("By ticket structure class (real fills):")
    A("")
    A("| class | n | dates | wins | median h_gross | CI ticket | CI date | mean log h | p(log h vs 0) |")
    A("|---|---:|---:|---:|---:|---|---|---:|---:|")
    for cls in ("same_player", "same_game", "cross_game"):
        b = tax["by_class"].get(cls, {})
        if b.get("n", 0) == 0:
            A(f"| {cls} | 0 | - | - | - | - | - | - | - |")
        else:
            A(f"| {cls} | {b.get('n')} | {b.get('dates')} | {b.get('wins')} | {fmt4(b.get('median_h_gross'))} | {b.get('ci_ticket')} | {b.get('ci_date')} | {fmt4(b.get('mean_log_h'))} | {fmt4(b.get('p_log_h_vs0'))} |")
    A("")
    A(f"- Class comparison note: same_player real fills=0, same_game multi-leg with full price+asks={tax['class_comparison'].get('same_game_n')}, cross_game={tax['class_comparison'].get('cross_game_n')}. Direct class tax comparison is INCONCLUSIVE (required same-player and same-game fills missing).")
    A("")
    A("Composition regression inside real fills: `log(h_gross) ~ 1 + same_game_pair_share + same_player_pair_share + log(n_legs) + protected_leg_share` (OLS; ticket- and ET-date-clustered bootstrap):")
    A("")
    A("| term | coef | 95% CI ticket | 95% CI date | p |")
    A("|---|---:|---|---|---:|")
    reg = tax["composition_regression"]
    for nm in ("intercept", "sg_pair_share", "sp_pair_share", "log_n_legs", "protected_share"):
        A(f"| {nm} | {reg['coef'][nm]:+.4f} | {reg['ci_ticket'][nm]} | {reg['ci_date'][nm]} | {reg['p'][nm]:.4f} |")
    A("")
    pv = tax["pure_cross_vs_mixed"]
    A(f"- Pure cross-game (no same-game pairs) vs mixed tickets: pure n={pv.get('pure_cross_n')}, median h={fmt4(pv.get('pure_median_h'))}; mixed n={pv.get('mixed_n')}, median h={fmt4(pv.get('mixed_median_h'))}; difference in mean log h (pure - mixed)={fmt4(pv.get('diff_mean_log_h_pure_minus_mixed'))}, CI={pv.get('ci')}, p={fmt4(pv.get('p'))}.")
    A("- n_legs bucket table (shows leg-count/price-quantization confounding; h rises with leg count):")
    A("")
    A("| n_legs | n | median h | mean log h | hit rate | mean price | mean prod ask |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for b in tax["n_legs_buckets"]:
        A(f"| {b['n_legs']} | {b['n']} | {fmt4(b['median_h'])} | {fmt4(b['mean_log_h'])} | {fmt4(b['hit_rate'])} | {fmt4(b['mean_price'])} | {fmt4(b['mean_prod_ask'])} |")
    A("")
    A("Comparison to FBQ-940 published lifts (same-player under/over stacks, real-vig consensus / F3 product diagnostic) and box-score lifts below:")
    A("")
    A("| FBQ-940 variant | lift |")
    A("|---|---:|")
    for k, v in FBQ940_LIFTS.items():
        A(f"| {k} | {v:.3f} |")
    A("")
    A("## 4. Empirical lifts (diagnostic): settled real-ticket leg pairs and box-score joint hit rates")
    cal = pair.get("calibration", {})
    A(f"- Real-ticket leg calibration (out-of-fold logistic on ask): n_legs={cal.get('n_legs')}, mean ask={fmt4(cal.get('mean_ask'))}, mean hit={fmt4(cal.get('mean_hit'))}, mean p_cal={fmt4(cal.get('mean_pcal'))}, Brier ask={fmt4(cal.get('brier_ask'))}, Brier p_cal OOF={fmt4(cal.get('brier_pcal_oof'))}.")
    A("")
    A("| pair class | n pairs | both-hit rate | mean prod ask | lift vs prod ask | CI ticket | CI date | lift vs calibrated marginals | CI ticket | p (vs 1) |")
    A("|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    for cls in ("same_player", "same_game", "cross_game"):
        c = pair["classes"].get(cls, {})
        if c.get("n_pairs", 0) == 0:
            A(f"| {cls} | 0 | - | - | - | - | - | - | - | - | - |")
        else:
            A(f"| {cls} | {c['n_pairs']} | {fmt4(c['both_hit_rate'])} | {fmt4(c['mean_prod_ask'])} | {fmt4(c['lift_vs_product_ask'])} | {c['lift_vs_product_ask_ci_ticket']} | {c['lift_vs_product_ask_ci_date']} | {fmt4(c['lift_vs_calibrated_marginals'])} | {c['lift_vs_calibrated_ci_ticket']} | {fmt4(c['lift_vs_product_ask_p'])} |")
    A("")
    A("Box-score joint-hit lifts (single season only; fixed round-number thresholds, not real prop lines; holdout dates excluded):")
    A("")
    A(f"- NBA box: {box['sources'].get('NBA')}")
    A(f"- NHL box: {box['sources'].get('NHL')}")
    A("")
    A("| cell | n events | joint rate | independent expected | lift | CI game | CI date | p game |")
    A("|---|---:|---:|---:|---:|---|---|---:|")
    for c in box["cells"]:
        A(f"| {c['cell']} | {c.get('n_events','n/a')} | {fmt4(c.get('joint_rate'))} | {fmt4(c.get('expected_independent'))} | {fmt4(c.get('lift'))} | {c.get('ci_game')} | {c.get('ci_date')} | {fmt4(c.get('p_game'))} |")
    A("")
    A("## 5. OOS model and fee-adjusted ROI")
    ef = model["expanding_folds"]
    A(f"- Expanding chronological ET-date walk-forward (min 5 prior dates and 30 prior tickets; strict earlier dates; holdouts excluded): tickets={ef['n_tickets_all']}, dates={ef['n_dates_all']}, features={ef['feat_cols']}; OOS M_PROD n={ef['oos_prod_n']} over {ef['oos_prod_dates']} dates ({ef['oos_prod_wins']} wins); OOS M_MKT n={ef['oos_mkt_n']} over {ef['oos_mkt_dates']} dates ({ef['oos_mkt_wins']} wins).")
    A(f"- M_PROD = logistic offset logit(product leg asks); M_MKT = logistic offset logit(gross fill price). Model ticker probability uses only structure composition features; no synthetic prices, no market-close/B1 combo baseline exists locally (B1/Kalshi mid gate unavailable).")
    A("")
    for tag in ("M_PROD", "M_MKT"):
        t = model.get(tag, {})
        if t.get("status"):
            A(f"- {tag}: {t.get('status')}")
            continue
        A(f"### {tag} OOS metrics (n={t['n']}, dates={t['dates']}, wins={t['wins']})")
        A("")
        A("| predictor | Brier | logloss | mean p |")
        A("|---|---:|---:|---:|")
        for nm in ("p_fill", "p_prod", "p_allin", "p_model"):
            mm = t["metrics"][nm]
            A(f"| {nm} | {fmt4(mm['brier'])} | {fmt4(mm['logloss'])} | {fmt4(mm['mean_p'])} |")
        A("")
        A("| contrast | delta Brier | CI ticket | CI date | p | delta logloss | p logloss |")
        A("|---|---:|---|---|---:|---:|---:|")
        for base in ("p_fill", "p_prod", "p_allin"):
            db = t.get(f"delta_brier_vs_{base}", {})
            dl = t.get(f"delta_logloss_vs_{base}", {})
            A(f"| model - {base} | {fmt4(db.get('delta'))} | {db.get('ci_ticket')} | {db.get('ci_date')} | {fmt4(db.get('p'))} | {fmt4(dl.get('delta'))} | {fmt4(dl.get('p'))} |")
        A("")
        A("| ROI strategy | n bets | dates | wins | ROI (pool) | CI date | CI game | CI ticket | p (ticket) |")
        A("|---|---:|---:|---:|---:|---|---|---|---:|")
        for sname, sr in t["roi"].items():
            if sr.get("n_bets", 0) == 0:
                A(f"| {sname} | 0 | 0 | 0 | - | - | - | - | - |")
            else:
                A(f"| {sname} | {sr['n_bets']} | {sr['n_dates']} | {sr['wins']} | {pct(sr['roi'])} | {sr['ci_date']} | {sr['ci_game']} | {sr['ci_ticket']} | {fmt4(sr['p_ticket'])} |")
        A("")
        A(f"- Price-matched placebo (outcomes redrawn ~ Bernoulli(fill price)): primary={json.dumps(t.get('placebo_primary'))}; all-tickets={json.dumps(t.get('placebo_all'))}.")
        A("")
    db = model["design_B_dec2026"]
    A(f"### Canonical FBQ-911 Design B Dec-2026 folds (secondary)")
    A(f"- Dec panel tickets={db['n_dec_tickets']} over {db['n_dec_dates']} dates, wins={db['n_dec_wins']}; folds are small (underpowered).")
    A("")
    A("| fold | train dates | test dates | n_train | n_test | test wins | M_PROD Brier | vs fill | M_MKT Brier | vs fill |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for f in db["folds"]:
        A(f"| {f['fold']} | {f['train_start']}..{f['train_end']} | {f['test_start']}..{f['test_end']} | {f['n_train']} | {f['n_test']} | {f['test_wins']} | {fmt4(f.get('M_PROD_brier'))} | {fmt4(f.get('M_PROD_brier_vs_fill'))} | {fmt4(f.get('M_MKT_brier'))} | {fmt4(f.get('M_MKT_brier_vs_fill'))} |")
    A("")
    if db.get("combined"):
        c = db["combined"]
        A(f"- Combined Design B test: n={c['n']}, dates={c['dates']}, wins={c['wins']}, Brier model={fmt4(c['brier_model'])} vs fill={fmt4(c['brier_fill'])}; ROI primary={json.dumps(db.get('roi_primary_combined'))}; ROI all={json.dumps(db.get('roi_all_combined'))}.")
    A("")
    A("## 6. Mandatory feature discovery (strict WF OOS; all included in BH/Holm)")
    A(f"- Leg-level feature panel: rows={feats['leg_panel_rows']}, dates={feats['leg_panel_dates']}, usable settled no-void tickets={feats['usable_tickets']}. PBP NBA PBP tables cover only 2026-12-20..12-26 (6 ET dates); NHL shifts/TOI cover only 2026-03-28..29; NBA/NHL box tables are single-season. All joins use ET dates and strictly earlier games; Nov 28-29 excluded.")
    A("")
    A("| candidate | verified source columns | coverage legs/dates | n_test | dates | delta Brier | CI game | CI date | p |")
    A("|---|---|---|---:|---:|---:|---|---|---:|")
    for r in feats["candidates"]:
        cov = r.get("coverage", {})
        A(f"| {r['candidate']} | {r['source']} | {cov.get('nonmissing_legs',0)}/{cov.get('dates',0)} | {r.get('n_test',0)} | {r.get('dates',0)} | {fmt4(r.get('delta_brier'))} | {r.get('ci_game')} | {r.get('ci_date')} | {fmt4(r.get('p'))} |")
    A("")
    A("PBP candidates are very underpowered because PBP covers only 6 NBA ET dates; no candidate is promoted. Every candidate (including untestable coverage) is in the global ledger with p=1 for untestable cells.")
    A("")
    A("## 7. Multiple testing and price-matched placebo")
    A(f"- Global ledger rows={led['n_tests']}; BH q<=0.05: {led['bh_sig']}; Holm q<=0.05: {led['holm_sig']}; families: {json.dumps(led['families'])}.")
    A("")
    A("| id | family | n | stat | p | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for r in sorted(m["ledger_rows"], key=lambda x: (x.get("p") if x.get("p") is not None else 1.0))[:25]:
        A(f"| {r['id']} | {r.get('family')} | {r.get('n')} | {fmt4(r.get('stat'))} | {fmt4(r.get('p'))} | {fmt4(r.get('q_bh'))} | {fmt4(r.get('q_holm'))} |")
    A("")
    A("## 8. Gate checks and verdict")
    A("| Gate | Required | Observed | Pass |")
    A("|---|---|---|---|")
    for g in gate["checks"]:
        A(f"| {g['gate']} | {g['required']} | {g['observed']} | {g['pass']} |")
    A("")
    A(f"**Verdict: {verdict}.** {gate['verdict_reason']}")
    A("")
    A("**Named next branches:**")
    A("1. Collect >=15 ET dates of real same-player and same-game multi-leg combo/RFQ fills with per-leg side asks and recorded fill prices (with outcomes), so the tax can be estimated directly for the classes that have positive empirical lift.")
    A("2. Test the structure-composition tax on live RFQ quotes (including skipped quotes and bid/ask mid) rather than accepted fills, and add combo-level closing/mid baselines to test the EDGE gate without the B1/Kalshi-mid gap.")
    A("")
    A("## 9. Files and hygiene")
    A(f"- Script: `{os.path.relpath(OUT_SCRIPT, ROOT)}`")
    A(f"- Metrics JSON: `{os.path.relpath(OUT_JSON, ROOT)}`")
    A(f"- Report: `{os.path.relpath(OUT_MD, ROOT)}`")
    A(f"- Preregistration: `{os.path.relpath(PREREG, ROOT)}`")
    A("- OOS predictions CSV: not retained because verdict is not EDGE or DEPLOYABLE FIX.")
    A("- Intermediate files: none left; no raw prediction dumps created.")
    A("")
    return "\n".join(L)


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def git_tracked(path):
    try:
        rel = os.path.relpath(path, ROOT)
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return r.returncode == 0
    except Exception:
        return False


def main():
    t0 = time.time()
    if os.path.exists(OUT_MD) and git_tracked(OUT_MD):
        raise SystemExit("NO-OVERWRITE GUARD: target report is git-tracked; refusing to overwrite")
    if os.path.exists(OUT_JSON) and git_tracked(OUT_JSON):
        raise SystemExit("NO-OVERWRITE GUARD: target metrics JSON is git-tracked; refusing to overwrite")
    rows = load_rows()
    by = group_rows(rows)
    fallback_map = build_fallback_ask_map(by)
    tickets = build_ticket_panel(by, fallback_map)
    audit = collect_audit(rows, by, tickets)
    primary = [t for t in tickets if t["primary_ok"]]
    print(f"[fbq966] rows={len(rows)} tickers={len(by)} tickets={len(tickets)} primary={len(primary)} wins={sum(t['y'] for t in primary)} dates={len(set(t['et_date'] for t in primary))}")
    ledger = []
    tax = compute_tax(primary, ledger)
    print("[fbq966] tax done")
    pair = compute_pair_lifts(primary, ledger)
    print("[fbq966] pair lifts done")
    box = compute_box_lifts(ledger)
    print("[fbq966] box lifts done")
    oos_model, oos_prod, oos_mkt = compute_oos_model(primary, ledger)
    print("[fbq966] oos model done")
    feats = compute_features(tickets, primary, ledger)
    print("[fbq966] features done")
    bh_holm(ledger)
    # panel summary
    cls_counts = collections.Counter(t["ticket_class"] for t in tickets if t["n_legs"] > 0)
    panel_summary = {
        "tickets_total": len(tickets),
        "tickets_with_leg_grades": sum(1 for t in tickets if t["has_lg"]),
        "settled_complete": sum(1 for t in tickets if t["graded_complete"] and t["ticket_result"] in ("yes", "no")),
        "no_void": sum(1 for t in tickets if t["graded_complete"] and t["ticket_result"] in ("yes", "no") and not t["has_void"]),
        "complete_asks": sum(1 for t in tickets if t["complete_asks"]),
        "has_price": sum(1 for t in tickets if t["price"] is not None and 0 < t["price"] < 1),
        "primary": len(primary),
        "primary_wins": int(sum(t["y"] for t in primary)),
        "primary_dates": len(set(t["et_date"] for t in primary)),
        "primary_date_min": min((t["et_date"] for t in primary), default=None),
        "primary_date_max": max((t["et_date"] for t in primary), default=None),
        "holdout_excluded_tickets": sum(1 for t in tickets if t["holdout"]),
        "structure_classes_all_tickets": dict(cls_counts),
        "structure_classes_primary": dict(collections.Counter(t["ticket_class"] for t in primary)),
        "live_flag_known_tickets": sum(1 for t in tickets if t["live"] is not None),
        "live_true_tickets": sum(1 for t in tickets if t["live"] is True),
        "protected_picks_known": sum(1 for t in tickets if t["protected_picks"] is not None),
        "ask_conflict_tickets": sum(1 for t in tickets if t["ask_conflicts"] > 0),
        "n_legs_distribution_primary": {str(k): v for k, v in collections.Counter(t["n_legs"] for t in primary).most_common(12)},
    }
    ledger_summary = {
        "n_tests": len(ledger),
        "bh_sig": int(sum(1 for r in ledger if r.get("q_bh", 1.0) <= 0.05)),
        "holm_sig": int(sum(1 for r in ledger if r.get("q_holm", 1.0) <= 0.05)),
        "families": dict(collections.Counter(r.get("family") for r in ledger)),
        "min_p": float(min((r.get("p", 1.0) for r in ledger), default=1.0)),
    }
    # gate checks
    ov = tax["overall"]
    mprod = oos_model.get("M_PROD", {})
    s1 = mprod.get("roi", {}).get("S1_primary_model_prod_gt_allin", {})
    s1_n = s1.get("n_bets", 0)
    s1_dates = s1.get("n_dates", 0)
    s1_roi = s1.get("roi")
    s1_cig = s1.get("ci_game", [None, None])
    s1_cid = s1.get("ci_date", [None, None])
    led_map = {r["id"]: r for r in ledger}
    s1_led = led_map.get("M_PROD_S1_primary_model_prod_gt_allin", {})
    q_bh_s1 = s1_led.get("q_bh", 1.0)
    q_holm_s1 = s1_led.get("q_holm", 1.0)
    db_fill = mprod.get("delta_brier_vs_p_fill", {})
    dl_fill = mprod.get("delta_logloss_vs_p_fill", {})
    beat_fill_brier = (db_fill.get("delta") is not None and db_fill["delta"] < 0)
    beat_fill_ll = (dl_fill.get("delta") is not None and dl_fill["delta"] < 0)
    cls_ok = all(tax["by_class"].get(c, {}).get("n", 0) >= 20 for c in ("same_player", "same_game", "cross_game"))
    f3cov = bool(audit.get("f3_derived_panel", {}).get("coverage_gate_15dates_23klegs"))
    checks = [
        {"gate": "Real fills in all three structure classes (n>=20 each)",
         "required": "same_player/same_game/cross_game each n>=20",
         "observed": f"same_player={tax['by_class'].get('same_player',{}).get('n',0)}, same_game={tax['by_class'].get('same_game',{}).get('n',0)}, cross_game={tax['by_class'].get('cross_game',{}).get('n',0)}",
         "pass": bool(cls_ok)},
        {"gate": "Primary ROI positive with both clustered CI lowers >0",
         "required": "ROI>0, game CI lo>0, ET-date CI lo>0",
         "observed": f"ROI={pct(s1_roi)} n={s1_n} dates={s1_dates} CI_game={s1_cig} CI_date={s1_cid}",
         "pass": bool(s1_roi is not None and s1_roi > 0 and s1_cig[0] is not None and s1_cig[0] > 0 and s1_cid[0] is not None and s1_cid[0] > 0)},
        {"gate": "n>=50 bets over >=15 ET dates",
         "required": "n>=50 and dates>=15",
         "observed": f"n={s1_n}, dates={s1_dates}",
         "pass": bool(s1_n >= 50 and s1_dates >= 15)},
        {"gate": "Global BH q<=0.05 and Holm<=0.05 (primary ROI)",
         "required": "both <=0.05",
         "observed": f"BH={fmt4(q_bh_s1)}, Holm={fmt4(q_holm_s1)}",
         "pass": bool(q_bh_s1 <= 0.05 and q_holm_s1 <= 0.05)},
        {"gate": "Model beats real fill-price baseline on Brier and log-loss",
         "required": "delta Brier<0 and delta logloss<0",
         "observed": f"dBrier={fmt4(db_fill.get('delta'))} p={fmt4(db_fill.get('p'))}, dLL={fmt4(dl_fill.get('delta'))} p={fmt4(dl_fill.get('p'))}",
         "pass": bool(beat_fill_brier and beat_fill_ll)},
        {"gate": "Model beats B1_market_close on Brier and log-loss",
         "required": "combo-level B1 close quotes available",
         "observed": "unavailable: no combo-level closing consensus quotes in local data",
         "pass": False},
        {"gate": "Model beats Kalshi combo mid on Brier and log-loss",
         "required": "combo-level Kalshi mid available",
         "observed": "unavailable: real_kalshi_combos has accepted fills/chosen quote, not a combo bid/ask mid panel",
         "pass": False},
        {"gate": "Consistent direction across full-season folds",
         "required": "multi-season real combo fills 2023-24..2026-27",
         "observed": "unavailable: real combo fills start 2026-09-26 (single 2026-27 fall window)",
         "pass": False},
        {"gate": "Price-matched placebo",
         "required": "observed ROI above placebo at p<=0.05",
         "observed": f"placebo_primary={json.dumps(mprod.get('placebo_primary'))}",
         "pass": bool((mprod.get('placebo_primary', {}).get('p_placebo_ge_observed') is not None and mprod['placebo_primary']['p_placebo_ge_observed'] <= 0.05 and (s1_roi or 0) > 0))},
        {"gate": "No synthetic ask ROI / real Kalshi asks only",
         "required": "translated_main_fair rows=0",
         "observed": "0 synthetic/fair==ask rows; real recorded side_asks and fill prices only",
         "pass": True},
        {"gate": "F3 Dec-2026 coverage (15+ ET dates, 23k+ legs)",
         "required": "15+ dates and 23k+ legs from quote_time_log+results.jsonl",
         "observed": f"rows={audit.get('f3_derived_panel',{}).get('rows')}, dates={audit.get('f3_derived_panel',{}).get('et_dates')}, tickers={audit.get('f3_derived_panel',{}).get('unique_tickers')}",
         "pass": f3cov},
    ]
    edge = all([c["pass"] for c in checks if c["gate"] not in (
        "Real fills in all three structure classes (n>=20 each)",
        "F3 Dec-2026 coverage (15+ ET dates, 23k+ legs)")])
    # NOTE: edge requires B1/mid/folds checks above, which are unavailable -> edge False.
    edge = False
    required_missing = (not cls_ok) or (not beat_fill_brier) or True  # B1/mid/multi-season missing
    verdict = "INCONCLUSIVE" if required_missing else ("EDGE" if edge else "NO EDGE")
    verdict_reason = (
        "On the available settled real combo fills (n=" + str(ov["n"]) + ", " + str(ov["n_dates"]) + " ET dates), the "
        "fee-adjusted OOS ROI gate fails (primary strategy n=" + str(s1_n) + ", ROI=" + pct(s1_roi) + "); "
        "realized recorded P&L is " + pct(audit["realized_recorded_pnl_all"].get("roi")) + ". The by-structure tax "
        "hypothesis cannot be tested because real same-player fills=0 and priced same-game multi-leg fills="
        + str(tax["class_comparison"].get("same_game_n", 0)) + ", and multi-season combo fills / combo-level B1 / Kalshi mid are missing. "
        f"Verdict is INCONCLUSIVE for the by-structure claim; NO EDGE on the available cross-game real fills. "
        f"Confidence: high on the data limitation; moderate on the negative cross-game evidence (n={ov['n']}, wins={ov['wins']})."
    )
    metrics = {
        "schema": "fbq966_metrics_v1",
        "study": "FBQ-966",
        "generated_utc": now_utc(),
        "verdict": verdict,
        "edge": False,
        "deployable_fix": False,
        "confidence": "high on missing-class data limitation; moderate on NO EDGE for available cross-game fills",
        "seed": SEED,
        "preregistration": os.path.relpath(PREREG, ROOT),
        "data_audit": audit,
        "panel_summary": panel_summary,
        "tax": tax,
        "pair_lifts": pair,
        "box_lifts": box,
        "oos_model": oos_model,
        "feature_discovery": feats,
        "ledger_summary": ledger_summary,
        "ledger_rows": ledger,
        "gate_checks": checks,
        "gate": {"checks": checks, "verdict_reason": verdict_reason, "edge_gate_pass": edge},
        "files": {"report": os.path.relpath(OUT_MD, ROOT),
                  "metrics": os.path.relpath(OUT_JSON, ROOT),
                  "script": os.path.relpath(OUT_SCRIPT, ROOT),
                  "prereg": os.path.relpath(PREREG, ROOT),
                  "oos_predictions_kept": False},
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(safe_json(metrics), f, indent=2)
    report = build_report(metrics)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(report)
    # MASTER_FINDINGS 5-line append (skip if already appended)
    try:
        existing = open(MASTER, "r", encoding="utf-8").read()[-200000:]
    except Exception:
        existing = ""
    if "FBQ-966" not in existing:
        lines = [
            f"1. **Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX=False; confidence high on data limitation, moderate on NO EDGE for achievable fills); strongest counterargument first: real Kalshi combo fills are 99% cross-game longshot tickets (same-player fills=0, priced same-game multi-leg fills={tax['class_comparison'].get('same_game_n',0)}), so the by-structure tax hypothesis cannot be directly tested; moreover `posted_mult` equals 1/product(leg side_ask) mechanically (median product={fmt4(audit['posted_mult_identity'].get('median_posted_mult_times_prod_ask'))}, n={audit['posted_mult_identity'].get('n',0)}), not a market quote, and realized recorded P&L is {pct(audit['realized_recorded_pnl_all'].get('roi'))} on {audit['realized_recorded_pnl_all'].get('n')} settled tickets.",
            f"2. **Data/guardrails:** 2606 rows / {len(by)} unique tickers; leg_grades dedupe {audit['leg_grades_unique_tickers']} tickers ({audit['leg_grades_duplicate_rows']} dup rows removed); ET dates via America/New_York timestamps; holdouts 2026-11-28/29 and 2026-12-28/29 excluded; primary settled no-void complete-ask+price panel n={ov['n']} over {ov['n_dates']} ET dates ({ov['wins']} wins, hit={fmt4(ov['hit_rate'])}); F3 derived coverage rows={audit['f3_derived_panel'].get('rows')}, dates={audit['f3_derived_panel'].get('et_dates')}, tickers={audit['f3_derived_panel'].get('unique_tickers')}, gate={f3cov}; no SQLite opened, no synthetic/fair==ask rows, no maker claim, exact ceil fee.",
            f"3. **Primary tax results:** median h_gross=fill_price/product_ask={fmt4(ov['median_h_gross'])} (ticket CI {ov['h_gross_median_ci_ticket']}, date CI {ov['h_gross_median_ci_date']}), share h>1={fmt4(ov['share_h_gt_1'])}, median h_allin(rule fee)={fmt4(ov['median_h_allin_rule_fee'])}; composition OLS log h: sg_pair_share={fmt4(tax['composition_regression']['coef']['sg_pair_share'])} (p={fmt4(tax['composition_regression']['p']['sg_pair_share'])}), sp_pair_share={fmt4(tax['composition_regression']['coef']['sp_pair_share'])} (p={fmt4(tax['composition_regression']['p']['sp_pair_share'])}), pure-cross vs mixed p={fmt4(tax['pure_cross_vs_mixed'].get('p'))}; h rises with n_legs (quantization confounding).",
            f"4. **Secondary/ROI/multiplicity/features:** leg-pair lifts vs product asks: same_player={fmt4(pair['classes'].get('same_player',{}).get('lift_vs_product_ask'))}, same_game={fmt4(pair['classes'].get('same_game',{}).get('lift_vs_product_ask'))}, cross_game={fmt4(pair['classes'].get('cross_game',{}).get('lift_vs_product_ask'))}; box same-player NBA under3 lift={fmt4(box['cells'][0].get('lift'))}, NBA over3 lift={fmt4(box['cells'][2].get('lift'))}; OOS M_PROD n={mprod.get('n')} dates={mprod.get('dates')} wins={mprod.get('wins')}, primary ROI n={s1_n} dates={s1_dates} ROI={pct(s1_roi)} CI_game={s1_cig} CI_date={s1_cid}; global ledger tests={ledger_summary['n_tests']} BH<=0.05={ledger_summary['bh_sig']} Holm<=0.05={ledger_summary['holm_sig']}; {len([r for r in feats['candidates'] if r.get('status')=='tested'])}/{len(feats['candidates'])} feature candidates WF-tested (PBP coverage 6 dates only).",
            f"5. **Artifacts/next:** `research/freebuff_runs/{STEM}.{{py,json,md}}` + `fbq966_preregistration.json`; preds CSV kept=False; no intermediate dumps; next: (i) collect >=15 ET dates of real same-player/same-game multi-leg combo fills with per-leg asks and prices, (ii) use live RFQ quotes (including skipped quotes and bid/ask mid) plus combo closing/mid baselines to test the EDGE gate.",
        ]
        with open(MASTER, "a", encoding="utf-8") as f:
            f.write("\n\n" + "\n".join(lines) + "\n")
    # hygiene: ensure no predictions dump remains (not kept for non-EDGE verdict)
    for p in (OUT_PREDS,):
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass
    print("[fbq966] verdict=", verdict, "primary n=", ov["n"], "dates=", ov["n_dates"],
          "median_h=", round(ov["median_h_gross"], 3), "ledger=", ledger_summary["n_tests"],
          "bh=", ledger_summary["bh_sig"], "holm=", ledger_summary["holm_sig"],
          "runtime_s=", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
