#!/usr/bin/env python3
"""Runpod GPU Batch 11 (batch11_v1): Execution Timing, Adverse Selection & Execution-Price Study for Protected legs and parlays.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens production databases
or live models. Core 6 sports only (NCAAB shadow-only). All dates < 2026-12-27 (asserted).

Stage 1  Outcomes by pregame lead time, in-game vs pregame entry, and pregame Kalshi price movement
         (recorded pregame bid/ask snapshots, research/freebuff_runs/_fbq723_snap_stage export).
Stage 2  GPU models (XGBoost CUDA, CatBoost GPU, PyTorch) on strictly decision-time information:
         bust prediction and adverse pregame price movement prediction. Strict chronological walk-forward.
Stage 3  Predeclared execution strategies on legs: buy at original time, wait for later pregame snapshot,
         limit orders (fill only if a later recorded ask <= limit), buy NO on overpriced Protected legs.
         Real recorded bids/asks used where available; otherwise labelled hypothetical sensitivity.
Stage 4  Real Kalshi combos: actual price paid vs prod(leg asks) vs joint probabilities; shortening to 2-4 legs
         and splitting long parlays into smaller tickets (leg-product approximation, labelled).
Stage 5  >= 5M CUDA Monte Carlo trials on real tickets (bootstrap of realized ticket PnL), fees 0.07*P*(1-P).
"""
import argparse, hashlib, json, math, os, re, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()
VERSION = "batch11_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CUTOFF_UTC = pd.Timestamp("2026-12-27T08:00:00Z")
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
FEE_K = 0.07
FWD_START = pd.Timestamp("2026-12-18")
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0,
        "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}
LIMIT_OFFSETS = [0.01, 0.02, 0.03]   # predeclared
NO_PROT_MIN_ASK = 0.80              # predeclared: Protected legs priced >= 80c

def rss():
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"): return int(l.split()[1]) // 1024
    except Exception:
        return -1
    return -1

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {rss()}MB]", *a, flush=True)

def clip(p, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), lo, hi)

def logit(p):
    p = clip(p); return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))

def logloss(y, p):
    p = clip(p, 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def fee_of(P):
    P = np.asarray(P, float); return FEE_K * P * (1 - P)

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def _jd(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp,)): return str(o)
    if isinstance(o, float) and not np.isfinite(o): return None
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, set): return sorted(o)
    return str(o)

def jdump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)

def bh_qvalues(p):
    p = np.asarray(p, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    idx = np.where(ok)[0]; pp = p[idx]; m = len(pp)
    order = np.argsort(pp)
    ranked = pp[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.minimum(ranked, 1.0)
    q[idx] = out
    return q

def clustered_t(v, groups):
    v = np.asarray(v, float); groups = np.asarray(groups)
    ok = np.isfinite(v)
    v, groups = v[ok], groups[ok]
    n = len(v)
    if n < 3:
        return {"n": int(n), "clusters": 0, "mean": None, "t": None, "p_one": None}
    m = v.mean()
    s = pd.Series(v - m).groupby(pd.Series(groups).astype(str).values).sum().values
    G = len(s)
    if G < 2:
        return {"n": int(n), "clusters": int(G), "mean": round(float(m), 6), "t": None, "p_one": None}
    var = (s ** 2).sum() * (G / (G - 1.0)) / (n ** 2)
    se = math.sqrt(var) if var > 0 else float("nan")
    t = m / se if se and np.isfinite(se) and se > 0 else float("nan")
    from scipy.stats import t as tdist
    p_one = float(tdist.sf(t, G - 1)) if np.isfinite(t) else None
    return {"n": int(n), "clusters": int(G), "mean": round(float(m), 6),
            "se": round(float(se), 6) if np.isfinite(se) else None,
            "t": round(float(t), 3) if np.isfinite(t) else None, "p_one": p_one}

def min_cluster_t(v, g1, g2):
    a = clustered_t(v, g1); b = clustered_t(v, g2)
    ta, tb = a["t"], b["t"]
    if ta is None and tb is None: return None, None
    if ta is None: return tb, b["p_one"]
    if tb is None: return ta, a["p_one"]
    return (ta, a["p_one"]) if ta <= tb else (tb, b["p_one"])

def sanitize(cols):
    return [re.sub(r"[\[\]<>]", "_", str(c)) for c in cols]

def walk_forward_blocks(dates, n_blocks, min_train_frac=0.35):
    ud = np.array(sorted(pd.unique(dates)))
    start = max(1, int(len(ud) * min_train_frac))
    rest = ud[start:]
    blocks = np.array_split(rest, n_blocks) if len(rest) else []
    return [(pd.Timestamp(b[0]), pd.Timestamp(b[-1])) for b in blocks if len(b)]

AUDIT = {}

def _audit(name, df, datecol, before):
    d = pd.to_datetime(df[datecol], errors="coerce")
    AUDIT[name] = {"rows_before_filter": int(before), "rows_after_filter": int(len(df)),
                   "min_date": str(d.min().date()) if len(df) and pd.notna(d.min()) else None,
                   "max_date": str(d.max().date()) if len(df) and pd.notna(d.max()) else None}
    if len(df):
        assert d.notna().all(), f"{name}: unparsed dates"
        assert (d < CUTOFF).all(), f"{name}: holdout violation"

MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")

def parse_ticker(mt):
    parts = str(mt).split("-")
    if len(parts) < 2:
        return pd.NaT, None
    m = EV_RE.match(parts[1])
    if not m:
        return pd.NaT, parts[1]
    yy, mon, dd, hhmm, teams = m.groups()
    try:
        d = pd.Timestamp(2000 + int(yy), MONTHS[mon], int(dd))
    except Exception:
        d = pd.NaT
    return d, parts[1]

def base_ticker(mt):
    """Protected series -> underlying base series ticker (price-path proxy, labelled)."""
    p = str(mt).split("-")
    p[0] = p[0].replace("PROT", "")
    return "-".join(p)
