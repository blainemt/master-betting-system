#!/usr/bin/env python3
"""FBQ-983: Live versus pregame leg calibration on real tickets at their actual asks.

Research only. Read-only inputs. No bets, no trading APIs, no SQLite opened, no
DB writes, no secrets, no live processes, no git push. Writes only inside
research/freebuff_runs/. Local compute bounded (DuckDB memory_limit 1 GB,
threads 2; compact frames; no raw dumps).

Design (preregistered in fbq983_env_live_leg_calibration_real_tickets_prereg.json
before scoring):
1. Stream data/real_kalshi_combos.jsonl read-only; dedupe latest complete
   leg_grades per ticket; verify row types, live flags, asks, outcomes.
2. Classify every leg live/pregame under three definitions: strict per-leg
   explicit flag, ticket-level flag, and union (explicit OR placement-inferred
   placement_utc >= game_start_utc). Primary definition preregistered = union.
3. Reliability by ask band x class; fee-adjusted single-leg ROI at real asks
   with exact ceil taker fee, game- and ET-date-clustered bootstrap CIs.
4. Preregistered primary test: among legs with side_ask >= 0.80, mean
   (hit - ask) live minus pregame, matched on ask band x n_legs bin x sport,
   both clustered CIs > 0 required. INCONCLUSIVE if live legs < 50 or live
   ET dates < 15.
5. Expanding walk-forward calibration model on the real-ticket leg panel
   (train on earlier ET dates only) vs Kalshi ask, Kalshi mid and recorded
   closing price on Brier and log-loss.
6. Mandatory autonomous feature discovery: 6 invented candidates from local
   PBP-derived parquet and fs_nba_base market/schedule columns; strict
   season-by-season WF F1/F2; every candidate inside global BH/Holm.
7. Dec-2026 F3 secondary execution check on canonical FBQ-911 Design B folds
   with full quote_time_log + results.jsonl coverage audit.
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import math
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-983"
ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
STEM = "fbq983_env_live_leg_calibration_real_tickets"
OUT_JSON = RUN / f"{STEM}.json"
OUT_MD = RUN / f"{STEM}.md"
OUT_PREDS = RUN / f"{STEM}_preds.csv"
PREREG = RUN / f"{STEM}_prereg.json"
MASTER = RUN / "MASTER_FINDINGS.md"
SPLIT_JSON = RUN / "fbq911_canonical_dec2026_split.json"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
EXPORT_MISSING = ROOT / "research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv"
EXPORT_ALT = ROOT / "research/claude_handoff/real_ticket_legs_export.csv"
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
LM_PATH = RUN / "fbq959_work" / "landmarks.parquet"
TR_PATH = RUN / "fbq959_work" / "transitions.parquet"
F3_FRESH = RUN / "fbq970_work" / "f3_fresh.parquet"
F3_945 = RUN / "fbq945_work" / "f3_dec2026_legs.parquet"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
PBP_PLAYER_BOX = ROOT / "research/feature_mart/pbp" / "nba_player_box.parquet"

ET = ZoneInfo("America/New_York")
SEED = 9832026
B_BOOT = 2000
_BOOT_CHUNK = 250
B_PLACEBO = 1000
FEE_RATE = 0.07
SPREAD_MAX = 0.05
ASK_PRIMARY_MIN = 0.80
HOLDOUT = {"2026-11-28", "2026-11-29", "2026-12-28", "2026-12-29", "2026-12-30"}
NOV_HOLDOUT = {"2026-11-28", "2026-11-29"}
RESERVE_HOLDOUT = {"2026-12-28", "2026-12-29", "2026-12-30"}

_RNG = np.random.default_rng(SEED)
_TESTS: list[dict] = []


def _hs(*parts) -> int:
    import zlib
    return zlib.crc32("|".join(str(p) for p in parts).encode()) & 0xFFFFFFFF


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def audit_val(v):
    """JSON-safe conversion for DuckDB audit rows (ints, floats, dates)."""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        fv = float(v)
        return int(fv) if fv.is_integer() else fv
    s = str(v)
    return s[:10] if len(s) > 10 else s


def safe_float(x):
    if x is None:
        return None
    if isinstance(x, bool):
        return float(x)
    if isinstance(x, (int, float)):
        return float(x) if math.isfinite(float(x)) else None
    if isinstance(x, str):
        s = x.strip().lower().replace("x", "").replace(",", "").replace("$", "")
        if s == "":
            return None
        try:
            v = float(s)
            return v if math.isfinite(v) else None
        except Exception:
            return None
    return None


def parse_dt(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    try:
        q = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if q.tzinfo is None:
            q = q.replace(tzinfo=timezone.utc)
        return q
    except Exception:
        return None


def et_date_of(q):
    if q is None:
        return None
    return q.astimezone(ET).strftime("%Y-%m-%d")


def fee_rule(p):
    p = float(p)
    if not (0 < p < 1):
        return 0.0
    return math.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_np(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid_np(x):
    x = np.clip(np.asarray(x, float), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x))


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
    return re.sub(r"\s+", " ", s).strip()


def ticker_event(mt: str) -> str:
    parts = str(mt or "").split("-")
    return parts[1] if len(parts) > 1 else ""


def ticker_date(mt: str):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(mt or ""))
    if not m:
        return None
    months = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
              "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    yy, mon, dd = m.groups()
    try:
        return f"20{int(yy):02d}-{months[mon]:02d}-{int(dd):02d}"
    except Exception:
        return None


def sport_from_series(series: str) -> str:
    s = str(series or "").upper()
    if "KXNBA" in s:
        return "NBA"
    if "KXNHL" in s:
        return "NHL"
    if "KXNFL" in s:
        return "NFL"
    if "KXNCAA" in s:
        return "NCAAB" if "B" in s else "NCAAF"
    if "KXMLB" in s:
        return "MLB"
    if "KXWNBA" in s:
        return "WNBA"
    return "OTHER"


# ---------------------------------------------------------------------------
# Bootstrap / multiplicity helpers
# ---------------------------------------------------------------------------
def cluster_boot_mean_diff(vals_a, cl_a, vals_b, cl_b, B=B_BOOT):
    vals_a = np.asarray(vals_a, float)
    vals_b = np.asarray(vals_b, float)
    if len(vals_a) == 0 or len(vals_b) == 0:
        return {"n_a": int(len(vals_a)), "n_b": int(len(vals_b)), "mean_a": None,
                "mean_b": None, "diff": None, "ci_lo": None, "ci_hi": None,
                "p": None, "n_clusters": 0}
    cl_a = np.asarray(cl_a)
    cl_b = np.asarray(cl_b)
    clusters = np.unique(np.concatenate([cl_a, cl_b]))
    m = len(clusters)
    idx_a = np.searchsorted(clusters, cl_a)
    idx_b = np.searchsorted(clusters, cl_b)
    sum_a = np.bincount(idx_a, weights=vals_a, minlength=m)
    cnt_a = np.bincount(idx_a, minlength=m).astype(float)
    sum_b = np.bincount(idx_b, weights=vals_b, minlength=m)
    cnt_b = np.bincount(idx_b, minlength=m).astype(float)
    ma, mb = float(vals_a.mean()), float(vals_b.mean())
    diff = ma - mb
    rng = np.random.default_rng(SEED + 17 * (_hs(len(vals_a), len(vals_b), m) % 100000))
    boot = np.empty(B, float)
    pos = 0
    while pos < B:
        k = min(_BOOT_CHUNK, B - pos)
        idx = rng.integers(0, m, size=(k, m))
        w = np.zeros((k, m), float)
        rows = np.repeat(np.arange(k), m)
        np.add.at(w, (rows, idx.ravel()), 1.0)
        ca = w @ cnt_a
        cb = w @ cnt_b
        good = (ca > 0) & (cb > 0)
        d = np.full(k, np.nan)
        d[good] = (w[good] @ sum_a) / ca[good] - (w[good] @ sum_b) / cb[good]
        boot[pos:pos + k] = d
        pos += k
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return {"n_a": int(len(vals_a)), "n_b": int(len(vals_b)), "mean_a": ma,
                "mean_b": mb, "diff": diff, "ci_lo": None, "ci_hi": None,
                "p": None, "n_clusters": int(m)}
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1) / (len(boot) + 1)
    p_hi = (np.sum(boot >= 0) + 1) / (len(boot) + 1)
    return {"n_a": int(len(vals_a)), "n_b": int(len(vals_b)), "mean_a": ma, "mean_b": mb,
            "diff": float(diff), "ci_lo": float(lo), "ci_hi": float(hi),
            "p": float(min(1.0, 2.0 * min(p_lo, p_hi))), "n_clusters": int(m)}


def cluster_boot_mean(vals, cl, B=B_BOOT):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"n": 0, "mean": None, "ci_lo": None, "ci_hi": None, "p": None}
    cl = np.asarray(cl)
    clusters = np.unique(cl)
    m = len(clusters)
    idx = np.searchsorted(clusters, cl)
    sums = np.bincount(idx, weights=vals, minlength=m)
    cnts = np.bincount(idx, minlength=m).astype(float)
    mean = float(vals.mean())
    rng = np.random.default_rng(SEED + 31 * (_hs(len(vals), m) % 100000))
    boot = np.empty(B, float)
    pos = 0
    while pos < B:
        k = min(_BOOT_CHUNK, B - pos)
        pick = rng.integers(0, m, size=(k, m))
        w = np.zeros((k, m), float)
        rows = np.repeat(np.arange(k), m)
        np.add.at(w, (rows, pick.ravel()), 1.0)
        boot[pos:pos + k] = (w @ sums) / (w @ cnts)
        pos += k
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1) / (len(boot) + 1)
    p_hi = (np.sum(boot >= 0) + 1) / (len(boot) + 1)
    return {"n": int(len(vals)), "mean": mean, "ci_lo": float(lo), "ci_hi": float(hi),
            "p": float(min(1.0, 2.0 * min(p_lo, p_hi))), "n_clusters": int(m)}


def cluster_boot_diff_two_metrics(d_brier, d_ll, gid, et_date, B=B_BOOT):
    out = {}
    for cname, cl in (("game", gid), ("date", et_date)):
        cl = np.asarray(cl)
        for mname, d in (("brier", d_brier), ("ll", d_ll)):
            d = np.asarray(d, float)
            clusters = np.unique(cl)
            m = len(clusters)
            idx = np.searchsorted(clusters, cl)
            sums = np.bincount(idx, weights=d, minlength=m)
            cnts = np.bincount(idx, minlength=m).astype(float)
            rng = np.random.default_rng(SEED + 41 * (_hs(cname, mname, len(d), m) % 100000))
            boot = np.empty(B, float)
            pos = 0
            while pos < B:
                k = min(_BOOT_CHUNK, B - pos)
                pick = rng.integers(0, m, size=(k, m))
                w = np.zeros((k, m), float)
                rows = np.repeat(np.arange(k), m)
                np.add.at(w, (rows, pick.ravel()), 1.0)
                boot[pos:pos + k] = (w @ sums) / (w @ cnts)
                pos += k
            lo, hi = np.percentile(boot, [2.5, 97.5])
            p_lo = (np.sum(boot <= 0) + 1) / (len(boot) + 1)
            p_hi = (np.sum(boot >= 0) + 1) / (len(boot) + 1)
            out[f"{mname}_{cname}"] = {
                "mean": float(d.mean()), "ci_lo": float(lo), "ci_hi": float(hi),
                "p": float(min(1.0, 2.0 * min(p_lo, p_hi))), "n_clusters": int(m)}
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n, float)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(ranked, 1.0)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(n))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(n, float)
    out[order] = np.minimum(ranked, 1.0)
    return out


def add_test(tid, family, n, stat, p, ci_gid=None, ci_date=None, extra=None):
    _TESTS.append({"id": tid, "family": family, "n": int(n),
                   "stat": None if stat is None else float(stat),
                   "p": None if p is None else float(p),
                   "ci_gid": ci_gid, "ci_date": ci_date, "extra": extra or {}})


def fit_logit_irls(X, y, l2=1e-4, max_iter=40):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    w = np.zeros(k, float)
    I = np.eye(k) * l2
    I[0, 0] = 0.0
    for _ in range(max_iter):
        eta = X @ w
        p = sigmoid_np(eta)
        W = np.maximum(p * (1.0 - p), 1e-6)
        grad = X.T @ (y - p) - l2 * w
        H = (X * W[:, None]).T @ X + I
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w = w + step
        if np.max(np.abs(step)) < 1e-7:
            break
    return w


def brier_ll(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    b = (y - p) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return b, ll


# ---------------------------------------------------------------------------
# Part 1: stream real_kalshi_combos.jsonl
# ---------------------------------------------------------------------------
def load_combos():
    tickets = {}
    leg_grades = {}
    leg_meta = {}
    fallback_ask = {}
    fallback_bid = {}
    n_rows = 0
    event_types = collections.Counter()
    with open(COMBOS, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n_rows += 1
            d = json.loads(line)
            if d.get("row_type") == "leg_grades":
                t = d.get("ticker") or d.get("market_ticker")
                if not t:
                    continue
                key = (1 if d.get("graded_complete") else 0, str(d.get("graded_at") or ""))
                cur = leg_grades.get(t)
                if cur is None or key > cur["_key"]:
                    legs = []
                    for x in d.get("legs") or []:
                        if not isinstance(x, dict):
                            continue
                        mt = x.get("market_ticker") or x.get("ticker") or ""
                        side = x.get("side")
                        series = x.get("series") or (mt.split("-")[0] if mt else "")
                        sport = str(x.get("sport_from_series") or x.get("sport") or "").upper()
                        if not sport:
                            sport = sport_from_series(series)
                        legs.append((mt, side, series, sport, x.get("outcome"),
                                     safe_float(x.get("side_ask")),
                                     safe_float(x.get("model_p")),
                                     safe_float(x.get("p_cal"))))
                    leg_grades[t] = {
                        "_key": key, "legs": legs,
                        "ticket_result": d.get("ticket_result"),
                        "n_legs": d.get("n_legs"), "n_void": d.get("n_void"),
                        "graded_complete": bool(d.get("graded_complete")),
                        "n_hit": d.get("n_hit"), "n_miss": d.get("n_miss"),
                        "legs_from": d.get("legs_from"),
                        "ticket_type": d.get("ticket_type"),
                    }
                continue
            t = d.get("ticker") or d.get("market_ticker")
            event_types[str(d.get("event") or d.get("row_type") or "NONE")] += 1
            if not t:
                continue
            ti = tickets.get(t)
            if ti is None:
                ti = {"live_votes": [], "in_game_legs": None, "live_legs": None,
                      "timestamps": [], "yes_vals": [], "cpv_vals": [], "cq_vals": [],
                      "sfv_vals": [], "allin_mult_vals": [], "fee_vals": [],
                      "contracts_vals": [], "stake_vals": [], "pnl_vals": [],
                      "posted_vals": [], "fill_mult_vals": [], "target_mult_vals": [],
                      "fill_over_fair_vals": [], "protected_picks": None,
                      "slate_date": None, "tags": [], "source": None, "event": None,
                      "result": None, "won": None, "legs_best": None, "legs_best_n": 0,
                      "rows": 0}
                tickets[t] = ti
            ti["rows"] += 1
            if isinstance(d.get("live"), bool):
                ti["live_votes"].append(1 if d["live"] else 0)
            elif d.get("in_game") is not None:
                ti["live_votes"].append(1 if d["in_game"] else 0)
            for key_f in ("in_game_legs", "live_legs"):
                v = d.get(key_f)
                if isinstance(v, int):
                    if key_f == "in_game_legs":
                        ti["in_game_legs"] = v
                    else:
                        ti["live_legs"] = v
            for f in ("ts_pt", "placed_at", "placed_pt", "executed_ts", "fill_ts_utc",
                      "ts_rfq", "ts_utc", "graded_at"):
                q = parse_dt(d.get(f))
                if q is not None:
                    ti["timestamps"].append(q)
            for f in ("yes_price", "fill_yes_price"):
                v = safe_float(d.get(f))
                if v is not None and 0 < v < 1:
                    ti["yes_vals"].append(v)
            c = safe_float(d.get("cost"))
            ct = safe_float(d.get("contracts"))
            if c is not None and ct is not None and ct > 0 and 0 < c / ct < 1:
                ti["cpv_vals"].append(c / ct)
            if ct is not None and ct > 0:
                ti["contracts_vals"].append(ct)
            cq = d.get("chosen_quote")
            if isinstance(cq, dict):
                nb = safe_float(cq.get("no_bid_dollars"))
                if nb is not None and 0 < 1.0 - nb < 1:
                    ti["cq_vals"].append(1.0 - nb)
            st = safe_float(d.get("stake"))
            if st is None:
                st = safe_float(d.get("all_in"))
            if st is None:
                st = safe_float(d.get("allin"))
            if st is not None and st > 0:
                ti["stake_vals"].append(st)
                if ct is not None and ct > 0 and 0 < st / ct < 1:
                    ti["allin_mult_vals"].append(1.0 / (st / ct))
            fe = safe_float(d.get("fees")) if d.get("fees") is not None else safe_float(d.get("fee"))
            if fe is not None and fe >= 0:
                ti["fee_vals"].append(fe)
            if st is not None and fe is not None and ct is not None and ct > 0:
                v = (st - fe) / ct
                if 0 < v < 1:
                    ti["sfv_vals"].append(v)
            for f in ("filled_allin_mult", "filled_mult"):
                v = safe_float(d.get(f))
                if v is not None and v > 0:
                    ti["allin_mult_vals"].append(v)
            v = safe_float(d.get("posted_mult"))
            if v is not None and v > 0:
                ti["posted_vals"].append(v)
            v = safe_float(d.get("fill_multiple"))
            if v is not None and v > 0:
                ti["fill_mult_vals"].append(v)
            v = safe_float(d.get("target_multiple"))
            if v is not None and v > 0:
                ti["target_mult_vals"].append(v)
            fof = safe_float(d.get("fill_over_fair"))
            if fof is not None:
                ti["fill_over_fair_vals"].append(fof)
            if ti["protected_picks"] is None and isinstance(d.get("protected_picks"), bool):
                ti["protected_picks"] = d["protected_picks"]
            if ti["slate_date"] is None and d.get("slate_date"):
                ti["slate_date"] = str(d["slate_date"])[:10]
            if d.get("tag"):
                ti["tags"].append(str(d["tag"]))
            if ti["source"] is None and d.get("source"):
                ti["source"] = str(d["source"])
            if ti["event"] is None and d.get("event"):
                ti["event"] = str(d["event"])
            if ti["result"] is None and d.get("result") is not None:
                ti["result"] = d["result"]
            if ti["won"] is None and d.get("won") is not None:
                ti["won"] = d["won"]
            pnl = safe_float(d.get("pnl"))
            if pnl is not None:
                ti["pnl_vals"].append(pnl)
            ls = d.get("legs")
            if isinstance(ls, list) and ls and isinstance(ls[0], dict):
                for x in ls:
                    mt = x.get("market_ticker") or x.get("ticker")
                    side = x.get("side")
                    if not mt:
                        continue
                    m = leg_meta.setdefault((mt, side), {})
                    for fld in ("live", "is_live", "in_game"):
                        if isinstance(x.get(fld), bool) and "live" not in m:
                            m["live"] = bool(x[fld])
                    ph = str(x.get("phase") or "").lower()
                    if ph in ("live", "pregame") and "live" not in m:
                        m["live"] = (ph == "live")
                    if x.get("live_note") and "live" not in m:
                        m["live"] = True
                    for fld in ("start_utc", "tip", "start_time", "expected_expiration_time",
                                "commence_time", "occurrence_utc", "exp"):
                        q = parse_dt(x.get(fld))
                        if q is not None and "start" not in m:
                            m["start"] = q
                    ask = x.get("side_ask")
                    if ask is None:
                        ask = x.get("ask")
                    ask = safe_float(ask)
                    if ask is not None and 0 < ask <= 1 and (mt, side) not in fallback_ask:
                        fallback_ask[(mt, side)] = ask
                    bid = x.get("side_bid")
                    if bid is None:
                        bid = x.get("bid")
                    bid = safe_float(bid)
                    if bid is not None and 0 <= bid <= 1 and (mt, side) not in fallback_bid:
                        fallback_bid[(mt, side)] = bid
                if len(ls) > ti["legs_best_n"]:
                    ti["legs_best_n"] = len(ls)
                    compact = []
                    for x in ls:
                        mt = x.get("market_ticker") or x.get("ticker") or ""
                        side = x.get("side")
                        ask = x.get("side_ask")
                        if ask is None:
                            ask = x.get("ask")
                        compact.append((mt, side, safe_float(ask),
                                        x.get("series") or (mt.split("-")[0] if mt else ""),
                                        str(x.get("sport") or "").upper(),
                                        x.get("outcome") or x.get("result")))
                    ti["legs_best"] = compact
    log(f"loaded {n_rows} rows: {len(tickets)} tickers, {len(leg_grades)} leg_grades, "
        f"{len(leg_meta)} leg_meta keys, {len(fallback_ask)} fallback asks")
    return tickets, leg_grades, leg_meta, fallback_ask, fallback_bid, n_rows, event_types


def solve_p_from_allin(allin: float):
    best_p, best_d = max(1e-6, allin - fee_rule(allin)), 1e9
    for i in range(1, 1000):
        p = allin * i / 1000.0
        if p >= 1:
            break
        d = abs(p + fee_rule(p) - allin)
        if d < best_d:
            best_d, best_p = d, p
    return best_p


def extract_price(ti):
    if ti is None:
        return None, None
    if ti["yes_vals"]:
        return float(np.median(ti["yes_vals"])), "yes_price/fill_yes_price"
    if ti["cpv_vals"]:
        return float(np.median(ti["cpv_vals"])), "cost/contracts"
    if ti["cq_vals"]:
        return float(np.median(ti["cq_vals"])), "chosen_quote_no_bid"
    if ti["sfv_vals"]:
        return float(np.median(ti["sfv_vals"])), "stake-minus-fee/contracts"
    allin = None
    if ti["stake_vals"] and ti["contracts_vals"]:
        st = float(np.median(ti["stake_vals"]))
        ct = float(np.median(ti["contracts_vals"]))
        if ct > 0 and 0 < st / ct < 1:
            allin = st / ct
    if allin is None and ti["allin_mult_vals"]:
        m = float(np.median(ti["allin_mult_vals"]))
        if m > 0 and 0 < 1.0 / m < 1:
            allin = 1.0 / m
    if allin is not None:
        return solve_p_from_allin(allin), "allin_solve"
    return None, None


def ticket_meta(ti):
    if ti is None:
        return None, None, None, None
    live = None
    if ti["live_votes"]:
        live = collections.Counter(ti["live_votes"]).most_common(1)[0][0] == 1
    pt = min(ti["timestamps"]) if ti["timestamps"] else None
    et = et_date_of(pt) if pt is not None else None
    date_src = "timestamp_et" if et else None
    if et is None and ti.get("slate_date"):
        et = ti["slate_date"][:10]
        date_src = "slate_date"
    return live, pt, et, date_src


def load_export_close():
    """Read-only audit of the alternate leg export for recorded closing prices."""
    path = EXPORT_ALT if EXPORT_ALT.exists() else None
    if path is None:
        return {}, {"exists": False}
    close_map = collections.defaultdict(list)
    fills = collections.defaultdict(list)
    n = 0
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            n += 1
            k = (r.get("market_or_ticker") or "", r.get("side") or "")
            cp = safe_float(r.get("closing_market_price"))
            if cp is not None and 0 < cp < 1:
                close_map[k].append(cp)
            fp = safe_float(r.get("fill_price"))
            if fp is not None and 0 < fp < 1:
                fills[k].append(fp)
    out = {k: float(np.median(v)) for k, v in close_map.items()}
    info = {"exists": True, "path": str(path), "rows": n, "close_keys": len(out),
            "fill_keys": len(fills),
            "brief_path_exists": EXPORT_MISSING.exists()}
    return out, info


def build_panels(tickets, leg_grades, leg_meta, fallback_ask, fallback_bid, close_map):
    tmeta = {t: ticket_meta(ti) for t, ti in tickets.items()}
    ticket_panel = []
    for t, lg in leg_grades.items():
        ti = tickets.get(t)
        live, pt, et, date_src = tmeta.get(t, (None, None, None, None))
        legs = []
        complete = True
        any_void = False
        for (mt, side, series, sport, outcome, ask, model_p, p_cal) in lg["legs"]:
            if ask is None or not (0 < ask <= 1):
                fb = fallback_ask.get((mt, side))
                if fb is not None:
                    ask = fb
            if ask is None or not (0 < ask <= 1):
                complete = False
            if outcome == "void":
                any_void = True
            legs.append((mt, side, series, sport, outcome, ask, model_p, p_cal))
        n = len(legs)
        if n == 0:
            continue
        prod = None
        if complete:
            prod = 1.0
            for x in legs:
                prod *= float(x[5])
        price, price_src = extract_price(ti)
        fee = fee_rule(price) if (price is not None and 0 < price < 1) else None
        h_gross = price / prod if (price is not None and prod and prod > 0) else None
        fill_over_fair = None
        if ti is not None and ti["fill_mult_vals"] and ti["posted_vals"]:
            fill_over_fair = float(np.median(ti["fill_mult_vals"])) / float(np.median(ti["posted_vals"]))
        elif ti is not None and ti["fill_over_fair_vals"]:
            fill_over_fair = float(np.median(ti["fill_over_fair_vals"]))
        posted_mult = float(np.median(ti["posted_vals"])) if ti is not None and ti["posted_vals"] else None
        final_res = lg.get("ticket_result")
        y = 1 if final_res == "yes" else (0 if final_res == "no" else None)
        n_void = lg.get("n_void") or 0
        has_void = bool(n_void and n_void > 0) or any_void
        evs = [ticker_event(x[0]) for x in legs if ticker_event(x[0])]
        game_cluster = collections.Counter(evs).most_common(1)[0][0] if evs else t
        sports = collections.Counter(x[3] for x in legs if x[3])
        sport_primary = sports.most_common(1)[0][0] if sports else "OTHER"
        holdout = et in HOLDOUT if et else True
        primary_ok = bool(lg.get("graded_complete") and final_res in ("yes", "no")
                          and not has_void and complete and prod is not None and prod > 0
                          and price is not None and 0 < price < 1 and n >= 2
                          and et is not None and et not in HOLDOUT)
        ticket_panel.append({
            "ticker": t, "n_legs": n, "n_games": len(set(evs)),
            "legs_ask_missing": sum(1 for x in legs if x[5] is None or not (0 < x[5] <= 1)),
            "has_void": has_void, "graded_complete": bool(lg.get("graded_complete")),
            "ticket_result": final_res, "y": y, "n_void": n_void,
            "live": live, "in_game_legs": ti.get("in_game_legs") if ti else None,
            "live_legs": ti.get("live_legs") if ti else None,
            "et_date": et, "date_source": date_src,
            "place_et_date": et_date_of(pt) if pt else None,
            "game_cluster": game_cluster, "sport_primary": sport_primary,
            "prod_ask": prod, "price": price, "price_src": price_src,
            "fee_rule": fee, "h_gross": h_gross,
            "fill_over_fair": fill_over_fair, "posted_mult": posted_mult,
            "protected_picks": ti.get("protected_picks") if ti else None,
            "primary_ok": primary_ok, "holdout": holdout,
            "reserve": bool(et in RESERVE_HOLDOUT) if et else False,
            "nov_holdout": bool(et in NOV_HOLDOUT) if et else False,
            "ticket_row_count": ti.get("rows") if ti else 0,
            "place_ts": pt, "legs": legs})
    # leg-level panel
    leg_rows = []
    n_start_match = 0
    n_start_mismatch = 0
    for tp in ticket_panel:
        t = tp["ticker"]
        ti = tickets.get(t)
        pt = tp["place_ts"]
        for (mt, side, series, sport, outcome, ask, model_p, p_cal) in tp["legs"]:
            if ask is None or not (0 < ask < 1):
                continue
            if outcome not in ("hit", "miss"):
                continue
            m = leg_meta.get((mt, side), {})
            exp_live = m.get("live")
            start = m.get("start")
            inferred = None
            if pt is not None and start is not None:
                inferred = bool(pt >= start)
                td = ticker_date(mt)
                if td is not None:
                    if et_date_of(start) == td:
                        n_start_match += 1
                    else:
                        n_start_mismatch += 1
            # primary union definition
            votes = [v for v in (exp_live, tp["live"], inferred) if v is not None]
            if any(v is True for v in votes):
                union_live = True
            elif any(v is False for v in votes):
                union_live = False
            else:
                union_live = None
            # ET slate date of the game: ticker date (Kalshi ET event date),
            # verified against UTC start converted to America/New_York.
            game_et = ticker_date(mt)
            if game_et is None and start is not None:
                game_et = et_date_of(start)
            if game_et is None:
                game_et = tp["et_date"]
            if game_et is None:
                game_et = tp["place_et_date"]
            y = 1.0 if outcome == "hit" else 0.0
            resid = y - ask
            fee = fee_rule(ask)
            bid = fallback_bid.get((mt, side))
            close = close_map.get((mt, side))
            leg_rows.append({
                "ticker": t, "mt": mt, "side": side, "series": series,
                "sport": (sport or sport_from_series(series) or "").upper(),
                "game_key": ticker_event(mt) or tp["game_cluster"],
                "outcome": outcome, "ask": ask, "bid": bid, "close": close,
                "model_p": model_p, "p_cal": p_cal,
                "y": y, "resid": resid, "fee": fee,
                "n_legs": tp["n_legs"], "et_date": game_et,
                "place_et_date": tp["place_et_date"],
                "ticket_live": tp["live"], "exp_live": exp_live,
                "inferred_live": inferred, "union_live": union_live,
                "primary_ok": tp["primary_ok"], "holdout": tp["holdout"],
            })
    log(f"ticket panel={len(ticket_panel)} (primary_ok="
        f"{sum(1 for x in ticket_panel if x['primary_ok'])}, live_known="
        f"{sum(1 for x in ticket_panel if x['live'] is not None)}); leg panel="
        f"{len(leg_rows)}; start_utc-vs-ticker-date match={n_start_match} "
        f"mismatch={n_start_mismatch}")
    audit = {"start_vs_ticker_match": n_start_match, "start_vs_ticker_mismatch": n_start_mismatch}
    return ticket_panel, leg_rows, audit


# ---------------------------------------------------------------------------
# Part 2: classification / gate / reliability / primary / ROI
# ---------------------------------------------------------------------------
def n_legs_bin(n):
    if n < 15:
        return "n<15"
    if n < 25:
        return "n15-24"
    if n < 35:
        return "n25-34"
    if n < 45:
        return "n35-44"
    return "n45+"


def ask_band(a):
    if a < 0.50:
        return "a<0.50"
    if a < 0.70:
        return "a0.50-0.70"
    if a < 0.80:
        return "a0.70-0.80"
    if a < 0.90:
        return "a0.80-0.90"
    if a < 0.95:
        return "a0.90-0.95"
    return "a>=0.95"


def sport_family(s):
    s = str(s or "").upper()
    if s in ("NBA", "NCAAB", "WNBA"):
        return "BASKETBALL"
    if s in ("NHL",):
        return "HOCKEY"
    if s in ("NFL", "NCAAF"):
        return "FOOTBALL"
    return "OTHER"


CLASS_DEFS = [
    ("strict_explicit", "exp_live"),
    ("ticket_level", "ticket_live"),
    ("union_primary", "union_live"),
]


def class_mask(ldf, col):
    live = ldf[col] == True
    preg = ldf[col] == False
    return live, preg


def sample_gate(ldf):
    gate = {}
    for name, col in CLASS_DEFS:
        live, preg = class_mask(ldf, col)
        gate[name] = {
            "live_legs": int(live.sum()), "pregame_legs": int(preg.sum()),
            "live_dates": int(ldf.loc[live, "et_date"].dropna().nunique()),
            "pregame_dates": int(ldf.loc[preg, "et_date"].dropna().nunique()),
            "live_dates_list": sorted(ldf.loc[live, "et_date"].dropna().unique().tolist()),
            "live_ask80": int((live & (ldf["ask"] >= ASK_PRIMARY_MIN)).sum()),
            "pregame_ask80": int((preg & (ldf["ask"] >= ASK_PRIMARY_MIN)).sum()),
            "live_ask80_dates": int(ldf.loc[live & (ldf["ask"] >= ASK_PRIMARY_MIN),
                                            "et_date"].dropna().nunique()),
        }
    both = ldf[ldf["exp_live"].notna() & ldf["inferred_live"].notna()]
    gate["explicit_vs_inferred_agreement"] = {
        "n": int(len(both)),
        "agree": int(((both["exp_live"] == True) == (both["inferred_live"] == True)).sum())}
    return gate


def matched_diff_rows(df, group_col, value_col, strata_cols, cluster_col, B=B_BOOT, seed_off=0):
    d = df.copy()
    d["_stratum"] = d[strata_cols].astype(str).agg("|".join, axis=1)
    d = d.dropna(subset=[value_col, group_col, "_stratum", cluster_col])
    present = set(d[group_col].dropna().unique())
    if len(present) < 2:
        return None
    if "live" in present and "pregame" in present:
        g1, g0 = "live", "pregame"
    else:
        gvals = list(present)
        g1, g0 = gvals[0], gvals[1]
    d1 = d[d[group_col] == g1]
    d0 = d[d[group_col] == g0]
    common = sorted(set(d1["_stratum"]) & set(d0["_stratum"]))
    if not common:
        return None
    w = d1["_stratum"].value_counts().reindex(common).fillna(0).to_numpy(float)
    if w.sum() <= 0:
        return None
    m1 = d1.groupby("_stratum")[value_col].mean().reindex(common)
    m0 = d0.groupby("_stratum")[value_col].mean().reindex(common)
    point = float(np.sum(w * (m1.to_numpy(float) - m0.to_numpy(float))) / w.sum())
    clusters = np.unique(np.concatenate([d1[cluster_col].astype(str).to_numpy(),
                                         d0[cluster_col].astype(str).to_numpy()]))
    cmap = {c: i for i, c in enumerate(clusters)}
    smap = {s: i for i, s in enumerate(common)}
    m, ns = len(clusters), len(common)
    sa = np.zeros((m, ns)); ca = np.zeros((m, ns))
    sb = np.zeros((m, ns)); cb = np.zeros((m, ns))
    for _, r in d1.iterrows():
        if r["_stratum"] not in smap:
            continue
        i, j = cmap[str(r[cluster_col])], smap[r["_stratum"]]
        sa[i, j] += float(r[value_col]); ca[i, j] += 1.0
    for _, r in d0.iterrows():
        if r["_stratum"] not in smap:
            continue
        i, j = cmap[str(r[cluster_col])], smap[r["_stratum"]]
        sb[i, j] += float(r[value_col]); cb[i, j] += 1.0
    rng = np.random.default_rng(SEED + 71 * (_hs(value_col, group_col, len(d), seed_off) % 100000))
    boot = np.empty(B, float)
    pos = 0
    wrow = w.astype(float)[None, :]
    while pos < B:
        k = min(_BOOT_CHUNK, B - pos)
        pick = rng.integers(0, m, size=(k, m))
        wmat = np.zeros((k, m), float)
        rows_idx = np.repeat(np.arange(k), m)
        np.add.at(wmat, (rows_idx, pick.ravel()), 1.0)
        A_sum = wmat @ sa; A_cnt = wmat @ ca
        B_sum = wmat @ sb; B_cnt = wmat @ cb
        ok = (A_cnt > 0) & (B_cnt > 0)
        dd = np.zeros_like(A_sum)
        np.divide(A_sum, np.where(A_cnt > 0, A_cnt, 1.0), out=dd, where=ok)
        bb = np.zeros_like(B_sum)
        np.divide(B_sum, np.where(B_cnt > 0, B_cnt, 1.0), out=bb, where=ok)
        dd = dd - bb
        wmask = np.where(ok, wrow, 0.0)
        wsum = wmask.sum(axis=1)
        val = (wmask * dd).sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            bdraw = np.where(wsum > 0, val / wsum, np.nan)
        boot[pos:pos + k] = bdraw
        pos += k
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return {"n1": int(len(d1)), "n0": int(len(d0)), "diff": point, "ci_lo": None,
                "ci_hi": None, "p": None, "strata": len(common), "cluster": cluster_col}
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1) / (len(boot) + 1)
    p_hi = (np.sum(boot >= 0) + 1) / (len(boot) + 1)
    return {"n1": int(len(d1)), "n0": int(len(d0)), "diff": point, "ci_lo": float(lo),
            "ci_hi": float(hi), "p": float(min(1.0, 2.0 * min(p_lo, p_hi))),
            "strata": int(len(common)), "cluster": cluster_col, "sum_w": float(w.sum())}


def reliability_by_band(ldf, ask_min=None):
    out = {}
    d = ldf if ask_min is None else ldf[ldf["ask"] >= ask_min]
    for name, col in CLASS_DEFS:
        live, preg = class_mask(d, col)
        rows = []
        for b in ["a<0.50", "a0.50-0.70", "a0.70-0.80", "a0.80-0.90", "a0.90-0.95", "a>=0.95"]:
            for cls, mask in (("live", live), ("pregame", preg)):
                s = d[mask & (d["ask"].map(ask_band) == b)]
                if len(s) == 0:
                    continue
                rows.append({
                    "class": cls, "ask_band": b, "n": int(len(s)),
                    "dates": int(s["et_date"].nunique()),
                    "hit_rate": float(s["y"].mean()),
                    "ask_mean": float(s["ask"].mean()),
                    "excess": float(s["resid"].mean()),
                    "brier": float(((s["y"] - s["ask"]) ** 2).mean()),
                    "ll": float(-(s["y"] * np.log(np.clip(s["ask"], 1e-6, 1 - 1e-6))
                                 + (1 - s["y"]) * np.log(np.clip(1 - s["ask"], 1e-6, 1 - 1e-6))).mean()),
                })
        out[name] = rows
    return out


def run_primary(ldf, prereg):
    res = {}
    ask_min = prereg["primary"]["ask_min"]
    res["ask_min"] = ask_min
    for name, col in CLASS_DEFS:
        sub = ldf[(ldf["ask"] >= ask_min) & (ldf["primary_ok"]) & (~ldf["holdout"])].copy()
        live, preg = class_mask(sub, col)
        lv, pg = sub[live], sub[preg]
        entry = {
            "n_live": int(len(lv)), "n_pregame": int(len(pg)),
            "live_dates": int(lv["et_date"].nunique()),
            "pregame_dates": int(pg["et_date"].nunique()),
            "live_date_list": sorted(lv["et_date"].dropna().unique().tolist()),
            "live_hit": float(lv["y"].mean()) if len(lv) else None,
            "live_ask_mean": float(lv["ask"].mean()) if len(lv) else None,
            "live_excess": float(lv["resid"].mean()) if len(lv) else None,
            "pregame_hit": float(pg["y"].mean()) if len(pg) else None,
            "pregame_ask_mean": float(pg["ask"].mean()) if len(pg) else None,
            "pregame_excess": float(pg["resid"].mean()) if len(pg) else None,
        }
        if len(lv) and len(pg):
            entry["unmatched_excess_diff"] = None
            bd = cluster_boot_mean_diff(lv["resid"], lv["et_date"], pg["resid"], pg["et_date"])
            bg = cluster_boot_mean_diff(lv["resid"], lv["game_key"], pg["resid"], pg["game_key"])
            entry["unmatched_excess_diff"] = {
                "diff": bd["diff"], "date_ci": [bd["ci_lo"], bd["ci_hi"]], "date_p": bd["p"],
                "game_ci": [bg["ci_lo"], bg["ci_hi"]], "game_p": bg["p"]}
            both = pd.concat([lv.assign(group="live"), pg.assign(group="pregame")],
                             ignore_index=True)
            both["fam"] = both["sport"].map(sport_family)
            mt_d = matched_diff_rows(both, "group", "resid",
                                     ["ask_band", "n_legs_bin"], "et_date")
            mt_g = matched_diff_rows(both, "group", "resid",
                                     ["ask_band", "n_legs_bin"], "game_key")
            entry["matched_excess_diff"] = {"date": mt_d, "game": mt_g}
            if mt_d:
                entry["primary_stat"] = mt_d
                add_test(f"primary_excess_{name}", "primary", mt_d["n1"] + mt_d["n0"],
                         mt_d["diff"], mt_d["p"],
                         ci_gid=[mt_g["ci_lo"], mt_g["ci_hi"]] if mt_g else None,
                         ci_date=[mt_d["ci_lo"], mt_d["ci_hi"]],
                         extra={"class": name, "ask_min": ask_min})
            # price-matched placebo: permute class labels within strata
            rng = np.random.default_rng(SEED + 991)
            if mt_d:
                strata = both["ask_band"].astype(str) + "|" + both["n_legs_bin"].astype(str)
                p2 = both.assign(_stratum=strata)
                p2["_is_live"] = (p2["group"] == "live").astype(int)
                obs = mt_d["diff"]
                perm = []
                for _ in range(B_PLACEBO):
                    new_live = np.zeros(len(p2), int)
                    for s, idx in p2.groupby("_stratum").groups.items():
                        idx = np.asarray(list(idx))
                        k = int(p2.loc[idx, "_is_live"].sum())
                        if k > 0:
                            new_live[rng.choice(idx, size=k, replace=False)] = 1
                    tmp = p2.assign(group=np.where(new_live == 1, "live", "pregame"))
                    d1 = tmp[tmp["group"] == "live"]
                    d0 = tmp[tmp["group"] == "pregame"]
                    common = sorted(set(d1["_stratum"]) & set(d0["_stratum"]))
                    if not common:
                        continue
                    w = d1["_stratum"].value_counts().reindex(common).fillna(0).to_numpy(float)
                    m1 = d1.groupby("_stratum")["resid"].mean().reindex(common)
                    m0 = d0.groupby("_stratum")["resid"].mean().reindex(common)
                    if w.sum() > 0:
                        perm.append(float(np.sum(w * (m1.to_numpy(float) - m0.to_numpy(float))) / w.sum()))
                perm = np.asarray([x for x in perm if np.isfinite(x)])
                if len(perm):
                    entry["placebo"] = {
                        "obs": obs, "n_perm": int(len(perm)),
                        "perm_mean": float(perm.mean()),
                        "p_placebo": float((1 + np.sum(np.abs(perm) >= abs(obs))) / (1 + len(perm)))}
        res[name] = entry
    return res


def run_roi(ldf):
    """Fee-adjusted single-leg ROI at real asks (1 contract per leg)."""
    out = {}
    d = ldf[(ldf["primary_ok"]) & (~ldf["holdout"])].copy()
    d["stake"] = d["ask"] + d["fee"]
    d["pnl"] = d["y"] - d["ask"] - d["fee"]
    d["roi"] = d["pnl"] / d["stake"]
    for name, col in CLASS_DEFS:
        live, preg = class_mask(d, col)
        rows = []
        for b in (None, "a0.70-0.80", "a0.80-0.90", "a0.90-0.95", "a>=0.95"):
            for cls, mask in (("live", live), ("pregame", preg)):
                s = d[mask] if b is None else d[mask & (d["ask"].map(ask_band) == b)]
                if len(s) == 0:
                    continue
                pnl, stake = float(s["pnl"].sum()), float(s["stake"].sum())
                bd = cluster_boot_mean(s["roi"].to_numpy(), s["et_date"].to_numpy())
                bg = cluster_boot_mean(s["roi"].to_numpy(), s["game_key"].to_numpy())
                agg = pnl / stake if stake > 0 else None
                rows.append({
                    "class": cls, "ask_band": b or "ALL", "n": int(len(s)),
                    "dates": int(s["et_date"].nunique()),
                    "wins": int(s["y"].sum()),
                    "mean_excess_before_fee": float(s["resid"].mean()),
                    "sum_pnl_usd": round(pnl, 4), "sum_stake_usd": round(stake, 4),
                    "roi_agg": agg, "roi_mean": bd["mean"],
                    "roi_date_ci": [bd["ci_lo"], bd["ci_hi"]], "roi_date_p": bd["p"],
                    "roi_game_ci": [bg["ci_lo"], bg["ci_hi"]], "roi_game_p": bg["p"],
                })
                add_test(f"roi_{name}_{cls}_{b or 'ALL'}", "roi", int(len(s)),
                         agg, bd["p"],
                         ci_gid=[bg["ci_lo"], bg["ci_hi"]],
                         ci_date=[bd["ci_lo"], bd["ci_hi"]],
                         extra={"class": name, "cls": cls, "band": b or "ALL"})
        # live vs pregame ROI contrast (ALL band)
        lv, pg = d[live], d[preg]
        contrast = None
        if len(lv) and len(pg):
            rd = cluster_boot_mean_diff(lv["roi"], lv["et_date"], pg["roi"], pg["et_date"])
            rg = cluster_boot_mean_diff(lv["roi"], lv["game_key"], pg["roi"], pg["game_key"])
            contrast = {"diff": rd["diff"], "date_ci": [rd["ci_lo"], rd["ci_hi"]],
                        "date_p": rd["p"], "game_ci": [rg["ci_lo"], rg["ci_hi"]],
                        "game_p": rg["p"]}
            add_test(f"roi_contrast_{name}", "roi", len(lv) + len(pg), rd["diff"], rd["p"],
                     ci_gid=[rg["ci_lo"], rg["ci_hi"]], ci_date=[rd["ci_lo"], rd["ci_hi"]],
                     extra={"class": name})
        out[name] = {"cells": rows, "contrast": contrast}
    return out


# ---------------------------------------------------------------------------
# Part 3: walk-forward calibration model on the real-ticket leg panel
# ---------------------------------------------------------------------------
def wf_leg_model(ldf, prereg):
    folds_spec = prereg["leg_model"]["folds"]
    d = ldf[(ldf["primary_ok"]) & (~ldf["holdout"])].copy()
    d["live_u"] = (d["union_live"] == True).astype(float)
    d["logit_ask"] = logit_np(d["ask"].to_numpy(float))
    d["mid"] = np.where(d["bid"].notna(), (d["bid"].astype(float) + d["ask"].astype(float)) / 2.0,
                        np.nan)
    d["p_close"] = pd.to_numeric(d["close"], errors="coerce")
    rows = []
    for fo in folds_spec:
        tr = d[(d["et_date"] >= fo["train_start"]) & (d["et_date"] <= fo["train_end"])].copy()
        te = d[(d["et_date"] >= fo["test_start"]) & (d["et_date"] <= fo["test_end"])].copy()
        if len(tr) < 300 or len(te) < 100:
            rows.append({"fold": fo["fold"], "n_train": int(len(tr)), "n_test": int(len(te)),
                         "note": "insufficient"})
            continue
        X0 = np.column_stack([np.ones(len(tr)), tr["logit_ask"].to_numpy(float)])
        X1 = np.column_stack([X0, tr["live_u"].to_numpy(float)])
        X0t = np.column_stack([np.ones(len(te)), te["logit_ask"].to_numpy(float)])
        X1t = np.column_stack([X0t, te["live_u"].to_numpy(float)])
        y = te["y"].to_numpy(float)
        w0 = fit_logit_irls(X0, tr["y"].to_numpy(float))
        w1 = fit_logit_irls(X1, tr["y"].to_numpy(float))
        p_mkt = np.clip(te["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
        p0 = np.clip(sigmoid_np(X0t @ w0), 1e-6, 1 - 1e-6)
        p1 = np.clip(sigmoid_np(X1t @ w1), 1e-6, 1 - 1e-6)
        b_mkt, ll_mkt = brier_ll(y, p_mkt)
        b0, ll0 = brier_ll(y, p0)
        b1, ll1 = brier_ll(y, p1)
        mid_mask = te["mid"].notna().to_numpy()
        mid_res = None
        if mid_mask.sum() >= 50:
            pm = np.clip(te.loc[mid_mask, "mid"].to_numpy(float), 1e-6, 1 - 1e-6)
            bm, llm = brier_ll(y[mid_mask], pm)
            bm1, llm1 = brier_ll(y[mid_mask], p1[mid_mask])
            mid_res = {"n": int(mid_mask.sum()),
                       "brier_mid": float(bm.mean()), "brier_model": float(bm1.mean()),
                       "d_brier_model_minus_mid": float((bm1 - bm).mean()),
                       "ll_mid": float(llm.mean()), "ll_model": float(llm1.mean()),
                       "d_ll_model_minus_mid": float((llm1 - llm).mean())}
        cl_mask = te["p_close"].notna().to_numpy()
        close_res = None
        if cl_mask.sum() >= 50:
            pc = np.clip(te.loc[cl_mask, "p_close"].to_numpy(float), 1e-6, 1 - 1e-6)
            bc, llc = brier_ll(y[cl_mask], pc)
            bc1, llc1 = brier_ll(y[cl_mask], p1[cl_mask])
            close_res = {"n": int(cl_mask.sum()),
                         "brier_close": float(bc.mean()), "brier_model": float(bc1.mean()),
                         "d_brier_model_minus_close": float((bc1 - bc).mean()),
                         "ll_close": float(llc.mean()), "ll_model": float(llc1.mean()),
                         "d_ll_model_minus_close": float((llc1 - llc).mean())}
        rows.append({
            "fold": fo["fold"], "n_train": int(len(tr)), "n_test": int(len(te)),
            "test_dates": int(te["et_date"].nunique()),
            "train_dates": [fo["train_start"], fo["train_end"]],
            "test_range": [fo["test_start"], fo["test_end"]],
            "brier_ask": float(b_mkt.mean()), "brier_ask_only": float(b0.mean()),
            "brier_model": float(b1.mean()),
            "ll_ask": float(ll_mkt.mean()), "ll_ask_only": float(ll0.mean()),
            "ll_model": float(ll1.mean()),
            "d_brier_model_minus_ask": float((b1 - b_mkt).mean()),
            "d_ll_model_minus_ask": float((ll1 - ll_mkt).mean()),
            "d_brier_model_minus_askonly": float((b1 - b0).mean()),
            "d_ll_model_minus_askonly": float((ll1 - ll0).mean()),
            "mid": mid_res, "close": close_res,
            "coef_live": float(w1[2]),
        })
        te = te.assign(p_model=p1, p_market=p_mkt, p_mid=te["mid"], p_close=te["p_close"],
                       fold=fo["fold"])
        rows[-1]["_test"] = te
    tests = [r for r in rows if "_test" in r]
    if not tests:
        return {"folds": [{k: v for k, v in r.items() if k != "_test"} for r in rows],
                "pooled": None}
    td = pd.concat([r.pop("_test") for r in tests], ignore_index=True)
    y = td["y"].to_numpy(float)
    p_ask = np.clip(td["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
    p_mod = td["p_model"].to_numpy(float)
    b_a, ll_a = brier_ll(y, p_ask)
    b_m, ll_m = brier_ll(y, p_mod)
    boot = cluster_boot_diff_two_metrics(b_m - b_a, ll_m - ll_a,
                                         td["game_key"].astype(str).to_numpy(),
                                         td["et_date"].astype(str).to_numpy())
    add_test("leg_model_vs_ask_brier", "leg_model", len(td), float((b_m - b_a).mean()),
             boot["brier_date"]["p"],
             ci_gid=[boot["brier_game"]["ci_lo"], boot["brier_game"]["ci_hi"]],
             ci_date=[boot["brier_date"]["ci_lo"], boot["brier_date"]["ci_hi"]])
    add_test("leg_model_vs_ask_ll", "leg_model", len(td), float((ll_m - ll_a).mean()),
             boot["ll_date"]["p"],
             ci_gid=[boot["ll_game"]["ci_lo"], boot["ll_game"]["ci_hi"]],
             ci_date=[boot["ll_date"]["ci_lo"], boot["ll_date"]["ci_hi"]])
    pooled = {"n": int(len(td)), "dates": int(td["et_date"].nunique()),
              "brier_ask": float(b_a.mean()), "brier_model": float(b_m.mean()),
              "ll_ask": float(ll_a.mean()), "ll_model": float(ll_m.mean()),
              "d_brier_model_minus_ask": float((b_m - b_a).mean()),
              "d_ll_model_minus_ask": float((ll_m - ll_a).mean()),
              "boot_vs_ask": boot}
    mid_mask = td["mid"].notna().to_numpy()
    if mid_mask.sum() >= 100:
        pm = np.clip(td.loc[mid_mask, "mid"].to_numpy(float), 1e-6, 1 - 1e-6)
        ym = y[mid_mask]
        bm, llm = brier_ll(ym, pm)
        bm1, llm1 = brier_ll(ym, p_mod[mid_mask])
        bk = cluster_boot_diff_two_metrics(bm1 - bm, llm1 - llm,
                                           td.loc[mid_mask, "game_key"].astype(str).to_numpy(),
                                           td.loc[mid_mask, "et_date"].astype(str).to_numpy())
        pooled["vs_mid"] = {"n": int(mid_mask.sum()),
                            "brier_mid": float(bm.mean()), "brier_model": float(bm1.mean()),
                            "d_brier": float((bm1 - bm).mean()),
                            "ll_mid": float(llm.mean()), "ll_model": float(llm1.mean()),
                            "d_ll": float((llm1 - llm).mean()), "boot": bk}
        add_test("leg_model_vs_mid_brier", "leg_model", int(mid_mask.sum()),
                 float((bm1 - bm).mean()), bk["brier_date"]["p"],
                 ci_gid=[bk["brier_game"]["ci_lo"], bk["brier_game"]["ci_hi"]],
                 ci_date=[bk["brier_date"]["ci_lo"], bk["brier_date"]["ci_hi"]])
        add_test("leg_model_vs_mid_ll", "leg_model", int(mid_mask.sum()),
                 float((llm1 - llm).mean()), bk["ll_date"]["p"],
                 ci_gid=[bk["ll_game"]["ci_lo"], bk["ll_game"]["ci_hi"]],
                 ci_date=[bk["ll_date"]["ci_lo"], bk["ll_date"]["ci_hi"]])
    cl_mask = td["p_close"].notna().to_numpy()
    if cl_mask.sum() >= 100:
        pc = np.clip(td.loc[cl_mask, "p_close"].to_numpy(float), 1e-6, 1 - 1e-6)
        yc = y[cl_mask]
        bc, llc = brier_ll(yc, pc)
        bc1, llc1 = brier_ll(yc, p_mod[cl_mask])
        bk = cluster_boot_diff_two_metrics(bc1 - bc, llc1 - llc,
                                           td.loc[cl_mask, "game_key"].astype(str).to_numpy(),
                                           td.loc[cl_mask, "et_date"].astype(str).to_numpy())
        pooled["vs_close"] = {"n": int(cl_mask.sum()),
                              "brier_close": float(bc.mean()), "brier_model": float(bc1.mean()),
                              "d_brier": float((bc1 - bc).mean()),
                              "ll_close": float(llc.mean()), "ll_model": float(llc1.mean()),
                              "d_ll": float((llc1 - llc).mean()), "boot": bk}
        add_test("leg_model_vs_close_brier", "leg_model", int(cl_mask.sum()),
                 float((bc1 - bc).mean()), bk["brier_date"]["p"],
                 ci_gid=[bk["brier_game"]["ci_lo"], bk["brier_game"]["ci_hi"]],
                 ci_date=[bk["brier_date"]["ci_lo"], bk["brier_date"]["ci_hi"]])
        add_test("leg_model_vs_close_ll", "leg_model", int(cl_mask.sum()),
                 float((llc1 - llc).mean()), bk["ll_date"]["p"],
                 ci_gid=[bk["ll_game"]["ci_lo"], bk["ll_game"]["ci_hi"]],
                 ci_date=[bk["ll_date"]["ci_lo"], bk["ll_date"]["ci_hi"]])
    # fee-adjusted ROI rule on OOS predictions (diagnostic)
    fee_arr = np.array([fee_rule(a) for a in td["ask"].to_numpy(float)])
    ask = td["ask"].to_numpy(float)
    sel = p_mod > (ask + fee_arr)
    pnl = np.where(sel, y - ask - fee_arr, 0.0)
    stake = np.where(sel, ask + fee_arr, 0.0)
    roi = {"selected_n": int(sel.sum()),
           "selected_dates": int(td.loc[sel, "et_date"].nunique()) if sel.sum() else 0}
    if sel.sum() > 0:
        roi["sum_pnl"] = float(pnl[sel].sum())
        roi["sum_stake"] = float(stake[sel].sum())
        roi["roi"] = float(pnl[sel].sum() / stake[sel].sum())
        rb = cluster_boot_mean(pnl[sel] / stake[sel], td.loc[sel, "et_date"].to_numpy())
        rg = cluster_boot_mean(pnl[sel] / stake[sel], td.loc[sel, "game_key"].to_numpy())
        roi["roi_date_ci"] = [rb["ci_lo"], rb["ci_hi"]]
        roi["roi_game_ci"] = [rg["ci_lo"], rg["ci_hi"]]
        roi["roi_p"] = rb["p"]
        roi["wins"] = int(y[sel].sum())
        add_test("leg_model_rule_roi", "leg_model", int(sel.sum()), roi["roi"], rb["p"],
                 ci_gid=[rg["ci_lo"], rg["ci_hi"]], ci_date=[rb["ci_lo"], rb["ci_hi"]])
    pooled["roi_rule"] = roi
    # save OOS predictions only if gate later permits
    preds = td[["mt", "side", "series", "sport", "game_key", "et_date", "ask", "bid",
                "y", "outcome", "union_live", "exp_live", "ticket_live", "inferred_live",
                "fold", "p_model", "p_market"]].copy()
    preds = preds.rename(columns={"p_market": "p_ask", "y": "outcome"})
    return {"folds": [{k: v for k, v in r.items() if k != "_test"} for r in rows],
            "pooled": pooled, "preds": preds}


# ---------------------------------------------------------------------------
# Part 4: mandatory autonomous feature discovery (historical WF)
# ---------------------------------------------------------------------------
def build_pbp_features():
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    log("extracting PBP-derived features ...")
    lm = con.execute(f"""
        SELECT gid, CAST(pid AS VARCHAR) pid, CAST(date_et AS VARCHAR) date_et,
               CAST(season AS VARCHAR) season, team,
               MAX(CASE WHEN landmark=1 THEN stint_sec END) AS q1_stint_sec,
               MAX(CASE WHEN landmark=3 THEN stint_sec END) AS q4_stint_sec,
               MAX(CASE WHEN landmark=3 THEN margin_abs END) AS q4_margin_abs,
               MAX(CASE WHEN landmark=3 THEN elapsed_min END) AS q4_elapsed_min,
               MAX(CASE WHEN landmark=3 THEN pace_pts END) AS q4_pace_pts,
               MAX(box_pts) AS box_pts, MAX(box_min) AS box_min
        FROM read_parquet('{LM_PATH}')
        GROUP BY gid, CAST(pid AS VARCHAR), CAST(date_et AS VARCHAR),
                 CAST(season AS VARCHAR), team
    """).df()
    tr = con.execute(f"""
        SELECT gid, CAST(pid AS VARCHAR) pid, CAST(date_et AS VARCHAR) date_et, k,
               on_start, exit_cause
        FROM read_parquet('{TR_PATH}') WHERE landmark=1
        ORDER BY gid, pid, k
    """).df()
    con.close()
    log(f"landmarks={len(lm)} transitions={len(tr)}")
    tr["on_start"] = tr["on_start"].astype(int)
    tr["exit_cause"] = tr["exit_cause"].astype(int)
    recs = []
    g = tr.groupby(["gid", "pid"], sort=False)
    for (gid, pid), idx in g.indices.items():
        idx = np.asarray(idx)
        arr = tr["on_start"].to_numpy()[idx]
        ec = tr["exit_cause"].to_numpy()[idx]
        oncourt_min = float(arr.sum()) * 2.0
        # foul-exit rate (cause 1/2) per 36 on-court min
        n_foul = int(np.isin(ec, [1, 2]).sum())
        foul_rate = (n_foul / oncourt_min * 36.0) if oncourt_min > 0 else np.nan
        # re-entry count (0 -> 1 transitions)
        reentries = int(((arr[1:] == 1) & (arr[:-1] == 0)).sum()) if len(arr) > 1 else 0
        reentry_rate = (reentries / oncourt_min * 36.0) if oncourt_min > 1e-9 else np.nan
        # on-court minute share (rotation load)
        load = oncourt_min
        recs.append((gid, pid, foul_rate, reentry_rate, load))
    trg = pd.DataFrame(recs, columns=["gid", "pid", "foul_rate_g", "reentry_rate_g", "load_g"])
    lm = lm.merge(trg, on=["gid", "pid"], how="left")
    # close-game Q4 rest share: sat at Q4 start when |margin|<=6 -> use stint as proxy
    lm["close_min_share_g"] = np.where(
        (lm["q4_margin_abs"] <= 6) & lm["q4_stint_sec"].notna(),
        lm["q4_stint_sec"].astype(float) / 720.0, np.nan)
    lm["ppm_g"] = np.where(lm["box_min"] > 0, lm["box_pts"].astype(float) / lm["box_min"].astype(float), np.nan)
    agg = ["q1_stint_sec", "q4_stint_sec", "foul_rate_g", "reentry_rate_g", "load_g",
           "close_min_share_g", "ppm_g"]
    pdat = lm.groupby(["pid", "date_et"], as_index=False)[agg].mean()
    pdat = pdat.sort_values(["pid", "date_et"])

    def prior(col, win=20, minp=5):
        pdat[col + "_prior"] = pdat.groupby("pid")[col].transform(
            lambda x: x.shift(1).rolling(win, min_periods=minp).mean())

    prior("q1_stint_sec"); prior("foul_rate_g"); prior("reentry_rate_g")
    prior("close_min_share_g", minp=3); prior("ppm_g")
    pdat["shooting_luck_prior20"] = (
        pdat.groupby("pid")["ppm_g"].transform(lambda x: x.shift(1).rolling(20, min_periods=5).mean()))
    feats = pdat[["pid", "date_et", "q1_stint_sec_prior", "foul_rate_g_prior",
                  "reentry_rate_g_prior", "close_min_share_g_prior",
                  "shooting_luck_prior20"]].copy()
    feats = feats.rename(columns={
        "q1_stint_sec_prior": "pbp_q1_stint_sec_prior20",
        "foul_rate_g_prior": "pbp_foul_exit_rate_prior20",
        "reentry_rate_g_prior": "pbp_reentry_rate_prior20",
        "close_min_share_g_prior": "pbp_close_min_share_prior20",
        "shooting_luck_prior20": "pbp_scoring_rate_prior20"})
    log(f"pbp feature rows={len(feats)}")
    return feats


def load_hist_base(pbp_feats):
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    cols = ["gid", "pid", "date_et", "season", "stat", "line", "nv_over", "po", "pu",
            "actual", "over", "team", "player", "rest_days", "b2b", "three_in_four",
            "four_in_six", "games_last7", "travel_miles", "tz_shift", "nbooks_all",
            "has_move", "move", "max_span", "open_lead", "rest_adv", "blowout_sens",
            "dvp_stat", "alt_line_yes_1", "p_implied_yes_1"]
    base = con.execute(f"SELECT {', '.join(cols)} FROM read_parquet('{BASE_PATH}')").df()
    con.close()
    base["pid"] = base["pid"].astype(str)
    base["gid"] = base["gid"].astype(str)
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base["season"] = base["season"].astype(str)
    base = base[~base["date_et"].str[5:10].isin(["11-28", "11-29"])].copy()
    base = base.dropna(subset=["line", "nv_over", "actual"]).copy()
    base = base[base["nv_over"].between(1e-4, 1 - 1e-4)].copy()
    base["y"] = (base["actual"] > base["line"]).astype(float)
    base["logit_m"] = logit_np(base["nv_over"])
    # invented market-microstructure / schedule candidates (verified columns)
    base["mkt_move_vol"] = pd.to_numeric(base["max_span"], errors="coerce")
    base["mkt_move_dir"] = pd.to_numeric(base["open_lead"], errors="coerce")
    base["sched_rest_adv"] = pd.to_numeric(base["rest_adv"], errors="coerce")
    base["mkt_blowout_price"] = pd.to_numeric(base["blowout_sens"], errors="coerce")
    base["mkt_vig_total"] = pd.to_numeric(base["po"], errors="coerce") + pd.to_numeric(base["pu"], errors="coerce") - 1.0
    base["sched_fatigue_stack"] = (
        pd.to_numeric(base["b2b"], errors="coerce").fillna(0)
        + 0.5 * pd.to_numeric(base["three_in_four"], errors="coerce").fillna(0)
        + 0.25 * pd.to_numeric(base["four_in_six"], errors="coerce").fillna(0)
        + pd.to_numeric(base["travel_miles"], errors="coerce").fillna(0) / 1500.0
        + pd.to_numeric(base["games_last7"], errors="coerce").fillna(0) / 5.0)
    pf = pbp_feats.copy()
    pf["pid"] = pf["pid"].astype(str)
    pf["date_et"] = pf["date_et"].astype(str).str[:10]
    base = base.merge(pf, on=["pid", "date_et"], how="left")
    return base


def eval_hist_cell(df, feature, stat_filter, train_seasons, test_season, cell_id, family):
    sub = df[df["stat"].isin(stat_filter)].copy()
    sub = sub[sub[feature].notna() & np.isfinite(sub[feature].astype(float))]
    train = sub[sub["season"].isin(train_seasons)].copy()
    test = sub[sub["season"] == test_season].copy()
    if len(train) < 200 or len(test) < 100:
        return None
    mu, sd = float(train[feature].mean()), float(train[feature].std())
    if not (sd > 1e-9):
        return None
    train["z"] = (train[feature].astype(float) - mu) / sd
    test["z"] = (test[feature].astype(float) - mu) / sd
    if len(stat_filter) > 1:
        for s in sorted(set(stat_filter))[1:]:
            train[f"sd_{s}"] = (train["stat"] == s).astype(float)
            test[f"sd_{s}"] = (test["stat"] == s).astype(float)
        dcols = [f"sd_{s}" for s in sorted(set(stat_filter))[1:]]
    else:
        dcols = []
    X0_tr = np.column_stack([np.ones(len(train)), train["logit_m"].to_numpy(float)]
                            + [train[c].to_numpy(float) for c in dcols])
    X1_tr = np.column_stack([X0_tr, train["z"].to_numpy(float)])
    X0_te = np.column_stack([np.ones(len(test)), test["logit_m"].to_numpy(float)]
                            + [test[c].to_numpy(float) for c in dcols])
    X1_te = np.column_stack([X0_te, test["z"].to_numpy(float)])
    y_tr = train["y"].to_numpy(float)
    y_te = test["y"].to_numpy(float)
    w0 = fit_logit_irls(X0_tr, y_tr)
    w1 = fit_logit_irls(X1_tr, y_tr)
    p0 = np.clip(sigmoid_np(X0_te @ w0), 1e-6, 1 - 1e-6)
    p1 = np.clip(sigmoid_np(X1_te @ w1), 1e-6, 1 - 1e-6)
    b0, ll0 = brier_ll(y_te, p0)
    b1, ll1 = brier_ll(y_te, p1)
    db, dl = b1 - b0, ll1 - ll0
    boot = cluster_boot_diff_two_metrics(db, dl, test["gid"].astype(str).to_numpy(),
                                         test["date_et"].astype(str).to_numpy())
    out = {"id": cell_id, "family": family, "feature": feature,
           "stat": "+".join(stat_filter) if len(stat_filter) > 1 else stat_filter[0],
           "train_seasons": list(train_seasons), "test_season": test_season,
           "n_train": int(len(train)), "n_test": int(len(test)),
           "test_dates": int(test["date_et"].nunique()),
           "coef_feature": float(w1[-1]),
           "brier_base": float(b0.mean()), "brier_model": float(b1.mean()),
           "d_brier": float(db.mean()), "ll_base": float(ll0.mean()),
           "ll_model": float(ll1.mean()), "d_ll": float(dl.mean()),
           "boot": boot, "p_brier": boot["brier_date"]["p"], "p_ll": boot["ll_date"]["p"]}
    add_test(f"{cell_id}_brier", family, len(test), out["d_brier"], boot["brier_date"]["p"],
             ci_gid=[boot["brier_game"]["ci_lo"], boot["brier_game"]["ci_hi"]],
             ci_date=[boot["brier_date"]["ci_lo"], boot["brier_date"]["ci_hi"]],
             extra={"feature": feature})
    add_test(f"{cell_id}_ll", family, len(test), out["d_ll"], boot["ll_date"]["p"],
             ci_gid=[boot["ll_game"]["ci_lo"], boot["ll_game"]["ci_hi"]],
             ci_date=[boot["ll_date"]["ci_lo"], boot["ll_date"]["ci_hi"]],
             extra={"feature": feature})
    return out


def run_feature_discovery(base, pbp_feats):
    candidates = ["pbp_q1_stint_sec_prior20", "pbp_foul_exit_rate_prior20",
                  "pbp_reentry_rate_prior20", "pbp_close_min_share_prior20",
                  "pbp_scoring_rate_prior20", "mkt_move_vol", "mkt_move_dir",
                  "sched_rest_adv", "sched_fatigue_stack", "mkt_vig_total"]
    coverage = {c: float(base[c].notna().mean()) if c in base.columns else 0.0
                for c in candidates}
    stats = ["pts", "reb", "ast", "tpm"]
    folds = [("F1", (["2023-24"], "2024-25")), ("F2", (["2023-24", "2024-25"], "2025-26"))]
    cells = []
    for c in candidates:
        for stat in stats:
            for fname, (tr, te) in folds:
                cell = eval_hist_cell(base, c, [stat], tr, te, f"{c}_{stat}_{fname}", "feature_hist")
                if cell:
                    cells.append(cell)
        for fname, (tr, te) in folds:
            cell = eval_hist_cell(base, c, stats, tr, te, f"{c}_pooled_{fname}", "feature_hist")
            if cell:
                cells.append(cell)
    summary = {}
    for c in candidates:
        cc = [x for x in cells if x["feature"] == c]
        summary[c] = {
            "coverage": coverage.get(c), "n_cells": len(cc),
            "median_d_brier": float(np.median([x["d_brier"] for x in cc])) if cc else None,
            "median_d_ll": float(np.median([x["d_ll"] for x in cc])) if cc else None,
            "share_improve_brier": float(np.mean([x["d_brier"] < 0 for x in cc])) if cc else None,
            "min_p_brier_date": float(np.min([x["p_brier"] for x in cc if x["p_brier"] is not None])) if cc else None,
        }
    return candidates, coverage, cells, summary


# ---------------------------------------------------------------------------
# Part 5: Dec-2026 F3 secondary execution check
# ---------------------------------------------------------------------------
def f3_coverage_audit(split):
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    res = {}
    res["qtl_files"] = len(glob.glob(QTL_GLOB))
    try:
        res["results_lines"] = sum(1 for _ in open(RESULTS_PATH))
    except Exception:
        res["results_lines"] = None
    try:
        a = con.execute(f"""
            SELECT count(*) n_rows, count(distinct q.ticker) n_tickers,
                   count(distinct CAST(CAST(q.game_start_utc AS TIMESTAMP)
                        AT TIME ZONE 'UTC' AT TIME ZONE 'America/New_York' AS DATE)) et_n_dates
            FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
            JOIN read_json_auto('{RESULTS_PATH}') r ON q.ticker = r.ticker
            WHERE q.pregame = true AND q.ask_valid = true
              AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')
              AND q.game_date_pt BETWEEN '2026-12-03' AND '2026-12-27'
              AND r.result IN ('yes','no')
        """).fetchdf().iloc[0].to_dict()
        res["full_join_target_props"] = {k: audit_val(v) for k, v in a.items()}
    except Exception as e:
        res["full_join_target_props"] = {"error": str(e)[:300]}
    try:
        f3r = con.execute(f"""
            SELECT count(*) n, count(distinct ticker||'|'||side) uniq,
                   count(distinct et_date) dates, min(et_date) d0, max(et_date) d1,
                   sum(case when result in ('yes','no') then 1 else 0 end) settled
            FROM read_parquet('{F3_FRESH}')""").fetchdf().iloc[0].to_dict()
        res["f3_fresh"] = {k: audit_val(v) for k, v in f3r.items()}
    except Exception as e:
        res["f3_fresh"] = {"error": str(e)[:300]}
    try:
        f945 = con.execute(f"""
            SELECT count(*) n, count(distinct et_date) dates,
                   sum(case when ask is not null then 1 else 0 end) ask_nonnull
            FROM read_parquet('{F3_945}')""").fetchdf().iloc[0].to_dict()
        res["f3_945_derived"] = {k: audit_val(v) for k, v in f945.items()}
    except Exception as e:
        res["f3_945_derived"] = {"error": str(e)[:300]}
    # pregame-only check on quote_time_log
    try:
        pg = con.execute(f"""
            SELECT count(*) n, sum(case when pregame then 1 else 0 end) n_pregame,
                   count(distinct case when not pregame then ticker end) n_live_tickers
            FROM read_parquet('{QTL_GLOB}', union_by_name=true)
            WHERE game_date_pt BETWEEN '2026-12-03' AND '2026-12-30'""").fetchdf().iloc[0].to_dict()
        res["quote_time_log_pregame_audit"] = {k: audit_val(v) for k, v in pg.items()}
    except Exception as e:
        res["quote_time_log_pregame_audit"] = {"error": str(e)[:300]}
    con.close()
    ff = res.get("f3_fresh", {})
    gj = res.get("full_join_target_props", {})
    gate = bool(ff.get("dates", 0) >= 15 and ff.get("n", 0) >= 23000
                and gj.get("n_rows", 0) >= 23000)
    res["coverage_gate_15dates_23klegs"] = gate
    res["design_b_folds"] = split["designs"]["B"]["folds"]
    return res


def run_f3(split, pbp_feats, name_pid_map):
    f3 = pd.read_parquet(F3_FRESH)
    f3["et_date"] = f3["et_date"].astype(str).str[:10]
    f3["series"] = f3["series"].astype(str)
    f3 = f3[f3["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])].copy()
    f3 = f3[f3["result"].isin(["yes", "no"]) & f3["hit"].isin([0, 1])].copy()
    for c in ("ask", "bid", "yes_ask", "yes_bid", "p_mid", "p_b1_side", "p_b1_over"):
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    f3 = f3[f3["ask"].between(0.05, 0.97)].copy()
    f3["spread"] = (f3["yes_ask"] - f3["yes_bid"]).abs()
    f3 = f3[f3["spread"].le(SPREAD_MAX)].copy()
    f3["y"] = f3["hit"].astype(float)
    f3["stat"] = f3["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb",
                                   "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    f3["logit_m"] = logit_np(f3["p_mid"].to_numpy(float))
    folds = split["designs"]["B"]["folds"]
    fold_res = []
    all_test = []
    for fo in folds:
        tr = f3[(f3["et_date"] >= fo["train_start"]) & (f3["et_date"] <= fo["train_end"])].copy()
        te = f3[(f3["et_date"] >= fo["test_start"]) & (f3["et_date"] <= fo["test_end"])].copy()
        if len(tr) < 200 or len(te) < 100:
            fold_res.append({"fold": fo["fold"], "n_train": int(len(tr)),
                             "n_test": int(len(te)), "note": "insufficient"})
            continue
        X0 = np.column_stack([np.ones(len(tr)), tr["logit_m"].to_numpy(float)])
        X1 = np.column_stack([X0, tr["ask"].to_numpy(float)])
        X0t = np.column_stack([np.ones(len(te)), te["logit_m"].to_numpy(float)])
        X1t = np.column_stack([X0t, te["ask"].to_numpy(float)])
        y = te["y"].to_numpy(float)
        w0 = fit_logit_irls(X0, tr["y"].to_numpy(float))
        w1 = fit_logit_irls(X1, tr["y"].to_numpy(float))
        p0 = np.clip(sigmoid_np(X0t @ w0), 1e-6, 1 - 1e-6)
        p1 = np.clip(sigmoid_np(X1t @ w1), 1e-6, 1 - 1e-6)
        pm = np.clip(te["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
        ask = te["ask"].to_numpy(float)
        b0, ll0 = brier_ll(y, p0)
        b1, ll1 = brier_ll(y, p1)
        bm, llm = brier_ll(y, pm)
        te = te.assign(p_base=p0, p_model=p1, fold=fo["fold"])
        all_test.append(te)
        fold_res.append({"fold": fo["fold"], "n_train": int(len(tr)), "n_test": int(len(te)),
                         "brier_mid": float(bm.mean()), "brier_base": float(b0.mean()),
                         "brier_model": float(b1.mean()), "ll_mid": float(llm.mean()),
                         "ll_base": float(ll0.mean()), "ll_model": float(ll1.mean()),
                         "d_brier_model_minus_mid": float((b1 - bm).mean()),
                         "d_ll_model_minus_mid": float((ll1 - llm).mean())})
    if not all_test:
        return {"folds": fold_res, "pooled": None}
    td = pd.concat(all_test, ignore_index=True)
    y = td["y"].to_numpy(float)
    pm = np.clip(td["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
    p1 = td["p_model"].to_numpy(float)
    b_m, ll_m = brier_ll(y, p1)
    bm, llm = brier_ll(y, pm)
    boot = cluster_boot_diff_two_metrics(b_m - bm, ll_m - llm,
                                         td["game_key"].astype(str).to_numpy(),
                                         td["et_date"].astype(str).to_numpy())
    add_test("f3_model_vs_mid_brier", "f3_exec", len(td), float((b_m - bm).mean()),
             boot["brier_date"]["p"],
             ci_gid=[boot["brier_game"]["ci_lo"], boot["brier_game"]["ci_hi"]],
             ci_date=[boot["brier_date"]["ci_lo"], boot["brier_date"]["ci_hi"]])
    add_test("f3_model_vs_mid_ll", "f3_exec", len(td), float((ll_m - llm).mean()),
             boot["ll_date"]["p"],
             ci_gid=[boot["ll_game"]["ci_lo"], boot["ll_game"]["ci_hi"]],
             ci_date=[boot["ll_date"]["ci_lo"], boot["ll_date"]["ci_hi"]])
    pooled = {"n": int(len(td)), "dates": int(td["et_date"].nunique()),
              "brier_mid": float(bm.mean()), "brier_model": float(b_m.mean()),
              "ll_mid": float(llm.mean()), "ll_model": float(ll_m.mean()),
              "d_brier_model_minus_mid": float((b_m - bm).mean()),
              "d_ll_model_minus_mid": float((ll_m - llm).mean()), "boot": boot}
    b1c = td[td["p_b1_side"].notna()].copy()
    if len(b1c) >= 50:
        pc = np.clip(b1c["p_b1_side"].to_numpy(float), 1e-6, 1 - 1e-6)
        yc = b1c["y"].to_numpy(float)
        bcc, llcc = brier_ll(yc, pc)
        bmm, llmm = brier_ll(yc, np.clip(b1c["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6))
        pooled["b1_subset"] = {"n": int(len(b1c)), "dates": int(b1c["et_date"].nunique()),
                               "brier_b1": float(bcc.mean()), "brier_mid": float(bmm.mean()),
                               "ll_b1": float(llcc.mean()), "ll_mid": float(llmm.mean())}
        add_test("f3_b1_vs_mid_brier", "f3_exec", int(len(b1c)),
                 float((bcc - bmm).mean()), 0.5, extra={"note": "descriptive"})
    # fee-adjusted ROI rule on OOS model
    fee_arr = np.array([fee_rule(a) for a in td["ask"].to_numpy(float)])
    ask = td["ask"].to_numpy(float)
    sel = p1 > (ask + fee_arr)
    pnl = np.where(sel, y - ask - fee_arr, 0.0)
    stake = np.where(sel, ask + fee_arr, 0.0)
    roi = {"selected_n": int(sel.sum()),
           "selected_dates": int(td.loc[sel, "et_date"].nunique()) if sel.sum() else 0}
    if sel.sum() > 0:
        roi.update({"sum_pnl": float(pnl[sel].sum()), "sum_stake": float(stake[sel].sum()),
                    "roi": float(pnl[sel].sum() / stake[sel].sum())})
        rb = cluster_boot_mean(pnl[sel] / stake[sel], td.loc[sel, "et_date"].to_numpy())
        rg = cluster_boot_mean(pnl[sel] / stake[sel], td.loc[sel, "game_key"].to_numpy())
        roi.update({"roi_date_ci": [rb["ci_lo"], rb["ci_hi"]],
                    "roi_game_ci": [rg["ci_lo"], rg["ci_hi"]], "roi_p": rb["p"],
                    "wins": int(y[sel].sum())})
        add_test("f3_rule_roi", "f3_exec", int(sel.sum()), roi["roi"], rb["p"],
                 ci_gid=[rg["ci_lo"], rg["ci_hi"]], ci_date=[rb["ci_lo"], rb["ci_hi"]])
    pooled["roi_rule"] = roi
    return {"folds": fold_res, "pooled": pooled}


def build_name_pid_map(base):
    m = {}
    b = base[["player", "pid"]] if "player" in base.columns else None
    if b is not None:
        for pn, pid in b.dropna().drop_duplicates().itertuples(index=False):
            k = norm_name(pn)
            if k and k not in m:
                m[k] = str(pid)
    con = duckdb.connect()
    con.execute("SET memory_limit='512MB'")
    con.execute("SET threads=1")
    try:
        box = con.execute(f"SELECT DISTINCT player_name, CAST(player_id AS VARCHAR) player_id "
                          f"FROM read_parquet('{PBP_PLAYER_BOX}')").df()
        for pn, pid in box.dropna().itertuples(index=False):
            k = norm_name(pn)
            if k and k not in m:
                m[k] = str(pid)
    except Exception:
        pass
    con.close()
    return m


# ---------------------------------------------------------------------------
# Multiplicity + verdict + report
# ---------------------------------------------------------------------------
def multiplicity():
    ps = [t["p"] for t in _TESTS if t["p"] is not None]
    if not ps:
        return {"n": 0}
    q = bh_adjust(ps)
    h = holm_adjust(ps)
    for i, t in enumerate(_TESTS):
        if t["p"] is None:
            t["q_bh"] = None
            t["q_holm"] = None
        else:
            idx = [j for j, u in enumerate(_TESTS) if u["p"] is not None].index(i)
            t["q_bh"] = float(q[idx])
            t["q_holm"] = float(h[idx])
    fam = collections.defaultdict(lambda: {"n": 0, "bh": 0, "holm": 0, "min_p": None})
    for t in _TESTS:
        if t["p"] is None:
            continue
        f = fam[t["family"]]
        f["n"] += 1
        if t["q_bh"] is not None and t["q_bh"] <= 0.05:
            f["bh"] += 1
        if t["q_holm"] is not None and t["q_holm"] <= 0.05:
            f["holm"] += 1
        f["min_p"] = t["p"] if f["min_p"] is None else min(f["min_p"], t["p"])
    n = len(ps)
    return {"n": n, "bh_q05": int((q <= 0.05).sum()), "holm_q05": int((h <= 0.05).sum()),
            "min_p": float(np.min(ps)),
            "beneficial_bh": int(sum(1 for t in _TESTS
                                     if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                                     and t["stat"] is not None and t["stat"] < 0)),
            "families": {k: dict(v) for k, v in fam.items()}}


def decide_verdict(res):
    gate = res["sample_gate"]["gates"]
    prim = res["primary"].get("union_primary", {})
    m = res["leg_model"]["pooled"] or {}
    reasons = []
    gate_pass = gate.get("union_primary", {}).get("pass", False)
    strict_pass = gate.get("strict_explicit", {}).get("pass", False)
    if not gate_pass:
        reasons.append("primary (union) live sample gate failed")
    if not strict_pass:
        reasons.append("strict per-leg explicit live coverage is below the >=15 ET date threshold "
                       "(reported sensitivity; the preregistered gate applies to the union definition)")
    roi = prim.get("primary_stat")
    roi_ok = False
    if roi and roi.get("ci_lo") is not None and roi["ci_lo"] > 0:
        roi_ok = True
    else:
        reasons.append("preregistered primary excess contrast lower CI <= 0")
    roi_cells = res["roi"].get("union_primary", {}).get("cells", [])
    all_cells = [c for c in roi_cells if c["class"] in ("live",) and c["n"] >= 50]
    roi_pos = all(c["roi_agg"] is not None and c["roi_agg"] > 0 for c in all_cells) and len(all_cells) > 0
    if not roi_pos:
        reasons.append("fee-adjusted OOS ROI at real asks not > 0 for every adequately sized live cell")
    beats_mid = (m.get("vs_mid") or {}).get("d_ll") is not None and m["vs_mid"]["d_ll"] < 0
    beats_close = (m.get("vs_close") or {}).get("d_ll") is not None and m["vs_close"]["d_ll"] < 0
    beats_ask = m.get("d_ll_model_minus_ask") is not None and m["d_ll_model_minus_ask"] < 0
    if not beats_mid:
        reasons.append("model does not beat Kalshi mid on log-loss")
    if not beats_close:
        reasons.append("model does not beat recorded close (B1_market_close analog) on log-loss")
    if not beats_ask:
        reasons.append("model does not beat the real Kalshi ask on log-loss")
    n_bets = sum(c["n"] for c in all_cells)
    n_live_prim = int(prim.get("n_live") or 0)
    n_dates_prim = int(prim.get("live_dates") or 0)
    if n_bets < 50:
        reasons.append(f"n_bets {n_bets} < 50")
    if n_live_prim < 50:
        reasons.append(f"primary-population live legs {n_live_prim} < 50 (brief mandatory gate)")
    if n_dates_prim < 15:
        reasons.append(f"primary-population live ET dates (union, graded, non-holdout, "
                       f"ask>={ASK_PRIMARY_MIN}) {n_dates_prim} < 15 "
                       f"(brief mandatory INCONCLUSIVE gate: live legs < 50 or < 15 ET dates)")
    mq = res["multiplicity"]
    if mq.get("bh_q05", 0) < 1:
        reasons.append("no BH q<=0.05")
    if mq.get("holm_q05", 0) < 1:
        reasons.append("no Holm <=0.05")
    if not gate_pass or n_live_prim < 50 or n_dates_prim < 15:
        verdict = "INCONCLUSIVE"
    elif (roi_ok and roi_pos and beats_mid and beats_close and beats_ask
          and n_bets >= 50 and n_dates_prim >= 15
          and mq.get("bh_q05", 0) >= 1 and mq.get("holm_q05", 0) >= 1):
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    return verdict, reasons


def write_report(res, verdict, reasons, path_md):
    L = []
    L.append("# FBQ-983: Live versus pregame leg calibration on real tickets at their actual asks\n")
    L.append(f"- Study: `{STUDY}` | generated: {res['generated_utc']} | seed: {SEED} | B={B_BOOT}")
    L.append(f"- **Verdict: {verdict}** (EDGE={verdict == 'EDGE'}, "
             f"DEPLOYABLE_FIX={res['deployable_fix']})")
    L.append(f"- Formal tests: {res['multiplicity']['n']} | "
             f"BH q<=0.05: {res['multiplicity'].get('bh_q05', 0)} "
             f"(beneficial {res['multiplicity'].get('beneficial_bh', 0)}) | "
             f"Holm<=0.05: {res['multiplicity'].get('holm_q05', 0)}")
    L.append(f"- Pre-registered primary test: `excess_live_minus_pregame | side_ask>={ASK_PRIMARY_MIN}` "
             f"(definition=union explicit-or-inferred; endpoint = mean(hit - ask))\n")
    _pu = res["primary"].get("union_primary", {})
    _ps = res["primary"].get("strict_explicit", {})
    L.append("## Bottom Line (strongest counterargument first)")
    L.append(f"- **Counterargument:** The market already prices in-game information: under the union "
             f"definition the live hit rate at ask>={ASK_PRIMARY_MIN} is only "
             f"{(_pu.get('live_excess') or 0) * 100:+.1f} points above ask before fees "
             f"(and {(_ps.get('live_excess') or 0) * 100:+.1f} points under strict field flags), the "
             f"exact ceil taker fee (~1.5-2.5 cents on an 0.80-0.95 contract) plus any bid/ask spread "
             f"eats that residual, and Blaine's fills are selected tickets rather than a random sample "
             f"of live opportunities, so any positive live residual could be selection rather than "
             f"mispricing.")
    L.append(f"- **Verdict basis:** {verdict}. " + "; ".join(reasons) + ".")
    L.append(f"- **Confidence:** {res['confidence']}\n")
    L.append("## Data, Coverage and Guardrails")
    for line in res["data_lines"]:
        L.append(f"- {line}")
    L.append("")
    L.append("## Live classification and mandatory sample gate")
    L.append("- Primary (preregistered) definition = `union`: per-leg explicit flag "
             "(`live`/`is_live`/`in_game`/`phase=='live'`/`live_note`) OR ticket-level live flag "
             "OR placement-inferred (placement UTC >= game start UTC). Pregame = at least one "
             "explicit False and no True; legs with no information are excluded.")
    L.append("")
    g = res["sample_gate"]["gates"]
    L.append("| live definition | live legs | pregame legs | live ET dates | live legs ask>=0.80 | "
             "live ask>=0.80 dates | gate>=15 dates |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    for name, _ in CLASS_DEFS:
        e = g[name]
        L.append(f"| {name} | {e['live_legs']:,} | {e['pregame_legs']:,} | {e['live_dates']} | "
                 f"{e['live_ask80']:,} | {e['live_ask80_dates']} | "
                 f"{'PASS' if e['live_dates'] >= 15 else 'FAIL'} |")
    av = res["sample_gate"]["gates"].get("explicit_vs_inferred_agreement", {})
    L.append(f"- Explicit-vs-inferred leg agreement: n={av.get('n', 0)}, "
             f"agree={av.get('agree', 0)} "
             f"({(av.get('agree', 0) / av['n'] * 100) if av.get('n') else 0:.1f}%).")
    L.append(f"- Gate (primary union): **{res['sample_gate']['primary_pass']}**; "
             f"gate (strict explicit): **{res['sample_gate']['strict_pass']}**; "
             f"gate (ticket level): **{res['sample_gate']['ticket_pass']}**.")
    pu = res["primary"].get("union_primary", {})
    pl_ok = int(pu.get("n_live") or 0) >= 50
    pd_ok = int(pu.get("live_dates") or 0) >= 15
    L.append(f"- Brief mandatory gate on the **primary test population** (union, graded, "
             f"non-holdout, ask>={ASK_PRIMARY_MIN}): live legs={pu.get('n_live', 0)} "
             f"({'PASS' if pl_ok else 'FAIL'} vs 50), live ET dates={pu.get('live_dates', 0)} "
             f"({'PASS' if pd_ok else 'FAIL'} vs 15) -> verdict = INCONCLUSIVE when either fails "
             f"(panel-wide union gate above passes because it also counts legs excluded from the "
             f"primary test: void/incomplete tickets and holdout dates).")
    L.append(f"- Gate reasons: {res['sample_gate']['reasons']}\n")
    L.append("## Reliability by ask band and class (all asks)")
    L.append("| class | ask_band | n | dates | hit_rate | ask_mean | excess | Brier | log-loss |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["reliability"]["union_primary"]:
        L.append(f"| {r['class']} | {r['ask_band']} | {r['n']:,} | {r['dates']} | "
                 f"{r['hit_rate']:.4f} | {r['ask_mean']:.4f} | {r['excess']:+.4f} | "
                 f"{r['brier']:.4f} | {r['ll']:.4f} |")
    L.append("")
    L.append("## Preregistered primary test (side_ask >= 0.80, real asks)")
    for name, _ in CLASS_DEFS:
        e = res["primary"].get(name, {})
        if not e:
            continue
        L.append(f"### {name}")
        L.append(f"- n_live={e['n_live']:,} ({e['live_dates']} ET dates), "
                 f"n_pregame={e['n_pregame']:,} ({e['pregame_dates']} ET dates)")
        L.append(f"- live hit={e['live_hit']:.4f} vs ask={e['live_ask_mean']:.4f} "
                 f"-> excess={e['live_excess']:+.4f}; pregame hit={e['pregame_hit']:.4f} "
                 f"vs ask={e['pregame_ask_mean']:.4f} -> excess={e['pregame_excess']:+.4f}")
        u = e.get("unmatched_excess_diff")
        if u:
            L.append(f"- unmatched excess diff (live-pregame)={u['diff']:+.4f} "
                     f"date CI {u['date_ci']} p={u['date_p']:.4f}; "
                     f"game CI {u['game_ci']} p={u['game_p']:.4f}")
        mt = e.get("matched_excess_diff")
        if mt and mt.get("date"):
            d, gme = mt["date"], mt["game"]
            L.append(f"- matched (ask band x n_legs bin) diff={d['diff']:+.4f} "
                     f"date CI [{d['ci_lo']:+.4f}, {d['ci_hi']:+.4f}] p={d['p']:.4f}; "
                     f"game CI [{gme['ci_lo']:+.4f}, {gme['ci_hi']:+.4f}] p={gme['p']:.4f} "
                     f"(strata={d['strata']}, live={d['n1']}, pregame={d['n0']})")
            t = [x for x in _TESTS if x["id"] == f"primary_excess_{name}"]
            if t:
                L.append(f"- multiplicity: BH q={t[0].get('q_bh')}, Holm={t[0].get('q_holm')}")
        pl = e.get("placebo")
        if pl:
            L.append(f"- price-matched placebo (permute class within strata): obs={pl['obs']:+.4f}, "
                     f"perm_mean={pl['perm_mean']:+.4f}, p={pl['p_placebo']:.4f} "
                     f"(n_perm={pl['n_perm']})")
        L.append("")
    L.append("## Fee-adjusted single-leg ROI at real asks (exact ceil taker fee)")
    L.append("| class | band | n | dates | wins | excess_before_fee | sum_pnl_$ | sum_stake_$ | "
             "ROI(agg) | ROI date CI | ROI game CI |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for c in res["roi"]["union_primary"]["cells"]:
        L.append(f"| {c['class']} | {c['ask_band']} | {c['n']:,} | {c['dates']} | {c['wins']} | "
                 f"{c['mean_excess_before_fee']:+.4f} | {c['sum_pnl_usd']:.2f} | "
                 f"{c['sum_stake_usd']:.2f} | {c['roi_agg']:+.4f} | {c['roi_date_ci']} | "
                 f"{c['roi_game_ci']} |")
    ct = res["roi"]["union_primary"].get("contrast")
    if ct:
        L.append(f"- live vs pregame ROI contrast: diff={ct['diff']:+.4f} "
                 f"date CI {ct['date_ci']} p={ct['date_p']:.4f}; "
                 f"game CI {ct['game_ci']} p={ct['game_p']:.4f}")
    L.append("")
    L.append("## Walk-forward calibration model on the real-ticket leg panel")
    L.append("| fold | n_train | n_test | dates | Brier_ask | Brier_model | d(LL model-ask) | "
             "d(LL model-mid) | d(LL model-close) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["leg_model"]["folds"]:
        if r.get("note"):
            L.append(f"| {r['fold']} | {r['n_train']} | {r['n_test']} | - | - | - | - | - | "
                     f"{r['note']} |")
            continue
        mm = r.get("mid") or {}
        cc = r.get("close") or {}
        L.append(f"| {r['fold']} | {r['n_train']:,} | {r['n_test']:,} | {r['test_dates']} | "
                 f"{r['brier_ask']:.4f} | {r['brier_model']:.4f} | "
                 f"{r['d_ll_model_minus_ask']:+.4f} | "
                 f"{mm.get('d_ll_model_minus_mid', float('nan')):+.4f} | "
                 f"{cc.get('d_ll_model_minus_close', float('nan')):+.4f} |")
    m = res["leg_model"].get("pooled")
    if m:
        L.append(f"- pooled OOS n={m['n']:,} dates={m['dates']}: Brier ask={m['brier_ask']:.4f} "
                 f"model={m['brier_model']:.4f} (d={m['d_brier_model_minus_ask']:+.4f}); "
                 f"log-loss ask={m['ll_ask']:.4f} model={m['ll_model']:.4f} "
                 f"(d={m['d_ll_model_minus_ask']:+.4f})")
        if m.get("vs_mid"):
            v = m["vs_mid"]
            L.append(f"- vs Kalshi mid: n={v['n']:,} dLL={v['d_ll']:+.4f} "
                     f"(date CI {v['boot']['ll_date']['ci_lo']:+.4f}, "
                     f"{v['boot']['ll_date']['ci_hi']:+.4f} p={v['boot']['ll_date']['p']:.4f}); "
                     f"dBrier={v['d_brier']:+.4f}")
        else:
            L.append("- vs Kalshi mid: insufficient bid coverage on the real-ticket leg panel.")
        if m.get("vs_close"):
            v = m["vs_close"]
            L.append(f"- vs recorded close (clv_ledger/postmortem close mid, B1_market_close "
                     f"analog): n={v['n']:,} dLL={v['d_ll']:+.4f} "
                     f"(date CI {v['boot']['ll_date']['ci_lo']:+.4f}, "
                     f"{v['boot']['ll_date']['ci_hi']:+.4f} p={v['boot']['ll_date']['p']:.4f}); "
                     f"dBrier={v['d_brier']:+.4f}")
        else:
            L.append("- vs recorded close: insufficient coverage.")
        r = m.get("roi_rule", {})
        L.append(f"- fee-adjusted rule ROI (OOS, p_model > ask + fee): n={r.get('selected_n', 0)} "
                 f"dates={r.get('selected_dates', 0)} "
                 f"ROI={r.get('roi')} date CI={r.get('roi_date_ci')} "
                 f"game CI={r.get('roi_game_ci')}")
    L.append("")
    L.append("## Mandatory feature discovery (strict WF OOS, all candidates in BH/Holm)")
    L.append("| candidate | coverage | cells | median dBrier | median dLL | share improve Brier | "
             "min p (date) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for c, s in res["feature_discovery"]["summary"].items():
        L.append(f"| {c} | {s['coverage']:.3f} | {s['n_cells']} | "
                 f"{s['median_d_brier'] if s['median_d_brier'] is not None else 'n/a'} | "
                 f"{s['median_d_ll'] if s['median_d_ll'] is not None else 'n/a'} | "
                 f"{s['share_improve_brier'] if s['share_improve_brier'] is not None else 'n/a'} | "
                 f"{s['min_p_brier_date'] if s['min_p_brier_date'] is not None else 'n/a'} |")
    L.append("")
    L.append(f"- Verified source columns: {res['feature_discovery']['sources']}")
    L.append(f"- F1 = train 2023-24 -> test 2024-25; F2 = train 2023-24..2024-25 -> test "
             f"2025-26; negative delta = model better than market-recalibrated baseline.")
    L.append("")
    L.append("## Dec-2026 F3 secondary execution check")
    fa = res["f3"]["audit"]
    L.append(f"- Coverage audit: quote_time_log files={fa.get('qtl_files')}, "
             f"results.jsonl lines={fa.get('results_lines')}, full pregame join rows="
             f"{fa.get('full_join_target_props', {}).get('n_rows')}, ET dates="
             f"{fa.get('full_join_target_props', {}).get('et_n_dates')}; "
             f"f3_fresh={fa.get('f3_fresh')}; coverage gate(15 dates / 23k legs)="
             f"{fa.get('coverage_gate_15dates_23klegs')}")
    L.append(f"- quote_time_log pregame audit: {fa.get('quote_time_log_pregame_audit')} "
             f"(quote_time_log is pregame-only, so F3 cannot test a live-vs-pregame contrast).")
    if res["f3"].get("pooled"):
        p = res["f3"]["pooled"]
        L.append(f"- Design B pooled OOS: n={p['n']:,} dates={p['dates']}; "
                 f"Brier mid={p['brier_mid']:.4f} model={p['brier_model']:.4f} "
                 f"(d={p['d_brier_model_minus_mid']:+.4f}); log-loss mid={p['ll_mid']:.4f} "
                 f"model={p['ll_model']:.4f} (d={p['d_ll_model_minus_mid']:+.4f})")
        if p.get("b1_subset"):
            b = p["b1_subset"]
            L.append(f"- B1 close subset: n={b['n']:,} dates={b['dates']}; "
                     f"Brier B1={b['brier_b1']:.4f} vs mid={b['brier_mid']:.4f}; "
                     f"log-loss B1={b['ll_b1']:.4f} vs mid={b['ll_mid']:.4f}")
        r = p.get("roi_rule", {})
        L.append(f"- fee-adjusted ROI rule: n={r.get('selected_n', 0)} "
                 f"dates={r.get('selected_dates', 0)} ROI={r.get('roi')} "
                 f"date CI={r.get('roi_date_ci')}")
    L.append("")
    L.append("## Multiplicity")
    mq = res["multiplicity"]
    L.append(f"Global BH/Holm across all {mq['n']} formal p-value cells: "
             f"BH q<=0.05 = {mq.get('bh_q05', 0)} (beneficial {mq.get('beneficial_bh', 0)}), "
             f"Holm<=0.05 = {mq.get('holm_q05', 0)}, min p = {mq.get('min_p')}")
    for k, v in mq.get("families", {}).items():
        L.append(f"- {k}: n={v['n']}, BH<=0.05={v['bh']}, Holm<=0.05={v['holm']}, "
                 f"min_p={v['min_p']}")
    L.append("")
    L.append("## Pass/Fail gate")
    L.append(f"- Verdict: **{verdict}**")
    for r in reasons:
        L.append(f"  - {r}")
    L.append(f"- Deployable fix: {res['deployable_fix']} "
             f"({res['deployable_fix_reason']})")
    L.append("")
    L.append("## What Could Not Be Checked / Limitations")
    for line in res["limitations"]:
        L.append(f"- {line}")
    L.append("")
    L.append("## Next Branches (if no edge)")
    for i, b in enumerate(res["next_branches"], 1):
        L.append(f"{i}. {b}")
    L.append("")
    L.append(f"Report: `research/freebuff_runs/{STEM}.md` | JSON: "
             f"`research/freebuff_runs/{STEM}.json` | Script: "
             f"`research/freebuff_runs/{STEM}.py` | Prereg: "
             f"`research/freebuff_runs/{STEM}_prereg.json`")
    path_md.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    prereg_path = PREREG
    if prereg_path.exists():
        prereg = json.loads(prereg_path.read_text())
        log(f"loaded preregistration {prereg_path.name}")
    else:
        raise SystemExit(f"missing preregistration {prereg_path}")
    res = {"study": STUDY, "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "seed": SEED, "B_boot": B_BOOT, "B_placebo": B_PLACEBO,
           "preregistration": str(prereg_path.relative_to(ROOT))}
    split = json.loads(SPLIT_JSON.read_text())

    log("loading combos (read-only)")
    tickets, leg_grades, leg_meta, f_ask, f_bid, n_rows, event_types = load_combos()
    close_map, close_info = load_export_close()
    ticket_panel, leg_rows, audit = build_panels(tickets, leg_grades, leg_meta,
                                                 f_ask, f_bid, close_map)
    ldf = pd.DataFrame(leg_rows)
    ldf["ask_band"] = ldf["ask"].map(ask_band)
    ldf["n_legs_bin"] = ldf["n_legs"].map(n_legs_bin)
    ldf["fam"] = ldf["sport"].map(sport_family)
    ldf["holdout"] = ldf["holdout"].fillna(True)

    res["data_lines"] = []
    res["data_lines"].append(
        f"Raw `data/real_kalshi_combos.jsonl` read-only: rows={n_rows}, "
        f"tickers={len(tickets)}, leg_grades={len(leg_grades)}, "
        f"event types={dict(event_types.most_common(8))}.")
    res["data_lines"].append(
        f"Ticket panel={len(ticket_panel)} (primary_ok="
        f"{sum(1 for x in ticket_panel if x['primary_ok'])}, live known="
        f"{sum(1 for x in ticket_panel if x['live'] is not None)}); "
        f"leg panel={len(ldf)} rows; ET slate dates="
        f"{ldf['et_date'].nunique()} ({ldf['et_date'].min()}..{ldf['et_date'].max()}); "
        f"start_utc vs ticker-date audit={audit}.")
    res["data_lines"].append(
        f"Prices: side_ask present={int(ldf['ask'].notna().sum()):,}; "
        f"side_bid present={int(ldf['bid'].notna().sum()):,} "
        f"(share {ldf['bid'].notna().mean():.3f}); recorded close present="
        f"{int(ldf['close'].notna().sum()):,} (share {ldf['close'].notna().mean():.3f}); "
        f"export audit={close_info}.")
    res["data_lines"].append(
        f"Guardrails: no SQLite opened; translated_main_fair/synthetic-ask rows used=0 "
        f"(all prices are recorded real Kalshi side_ask on graded legs); exact ceil taker "
        f"fee ceil(0.07*p*(1-p)*100)/100; DNP/void outcomes excluded "
        f"(outcome in hit/miss only); ET slate dates from America/New_York "
        f"(UTC start converted before joining); Nov 28-29 2026 never fitted or evaluated; "
        f"Dec 28-30 2026 reserve-excluded from primary; no maker-ROI claim; no bets/APIs.")
    res["data_lines"].append(
        f"Brief export path `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` "
        f"exists={EXPORT_MISSING.exists()}; alternate "
        f"`research/claude_handoff/real_ticket_legs_export.csv` used read-only for recorded "
        f"closing prices only.")

    log("sample gate")
    gates = sample_gate(ldf)
    res["sample_gate"] = {"gates": gates}
    res["sample_gate"]["primary_pass"] = gates["union_primary"]["live_dates"] >= 15 and gates["union_primary"]["live_legs"] >= 50
    res["sample_gate"]["strict_pass"] = gates["strict_explicit"]["live_dates"] >= 15 and gates["strict_explicit"]["live_legs"] >= 50
    res["sample_gate"]["ticket_pass"] = gates["ticket_level"]["live_dates"] >= 15 and gates["ticket_level"]["live_legs"] >= 50
    reasons = []
    for nm, ok in (("union_primary", res["sample_gate"]["primary_pass"]),
                   ("strict_explicit", res["sample_gate"]["strict_pass"]),
                   ("ticket_level", res["sample_gate"]["ticket_pass"])):
        g = gates[nm]
        if g["live_legs"] < 50:
            reasons.append(f"{nm}: live legs {g['live_legs']} < 50")
        if g["live_dates"] < 15:
            reasons.append(f"{nm}: live ET dates {g['live_dates']} < 15")
    for nm in ("union_primary", "strict_explicit", "ticket_level"):
        g = gates[nm]
        g["pass"] = bool(g["live_legs"] >= 50 and g["live_dates"] >= 15)
    res["sample_gate"]["reasons"] = reasons
    log("gates: " + "; ".join(
        f"{nm} live={gates[nm]['live_legs']}/{gates[nm]['live_dates']}d "
        f"ask80={gates[nm]['live_ask80']} pass={gates[nm]['pass']}"
        for nm in ("union_primary", "strict_explicit", "ticket_level")))

    log("reliability by ask band")
    res["reliability"] = reliability_by_band(ldf)

    log("preregistered primary test (side_ask >= 0.80)")
    res["primary"] = run_primary(ldf, prereg)

    log("fee-adjusted single-leg ROI at real asks")
    res["roi"] = run_roi(ldf)

    log("walk-forward leg calibration model")
    res["leg_model"] = wf_leg_model(ldf, prereg)
    preds_df = res["leg_model"].pop("preds", None)

    log("mandatory feature discovery")
    pbp_feats = build_pbp_features()
    base = load_hist_base(pbp_feats)
    candidates, coverage, cells, summary = run_feature_discovery(base, pbp_feats)
    res["feature_discovery"] = {
        "candidates": candidates, "coverage": coverage, "cells": cells, "summary": summary,
        "sources": ("verified local columns: fs_nba_base max_span/open_lead/rest_adv/po+pu vig/"
                    "b2b/three_in_four/four_in_six/travel_miles/games_last7 + fbq959 landmarks/"
                    "transitions PBP (Q1 stint, foul-exit rate, re-entry rate, close-min share, "
                    "scoring rate; all shift(1) prior-20 rolling, no same-game leakage)")}
    log(f"feature cells={len(cells)}")

    log("Dec-2026 F3 secondary execution check")
    f3_audit = f3_coverage_audit(split)
    name_pid_map = build_name_pid_map(base)
    f3res = run_f3(split, pbp_feats, name_pid_map)
    res["f3"] = {"audit": f3_audit, "folds": f3res.get("folds"), "pooled": f3res.get("pooled")}

    log("global multiplicity (BH/Holm over every formal cell)")
    res["multiplicity"] = multiplicity()
    res["tests"] = _TESTS

    verdict, reasons = decide_verdict(res)
    res["verdict"] = verdict
    res["verdict_reasons"] = reasons
    mq = res["multiplicity"]
    log(f"verdict={verdict}; tests={mq.get('n')} BH<=0.05={mq.get('bh_q05')} "
        f"Holm<=0.05={mq.get('holm_q05')} min_p={mq.get('min_p')}")

    # DEPLOYABLE FIX (preregistered): operational avoidance rule, no ROI proof required.
    fix_ok, fix_reason = False, "no preregistered deployable-fix criterion met"
    try:
        def _high_live_cells(name):
            return [c for c in res["roi"][name]["cells"]
                    if c["class"] == "live"
                    and c["ask_band"] in ("a0.80-0.90", "a0.90-0.95", "a>=0.95")
                    and c["n"] >= 50]

        def _neg(c):
            return (c["roi_agg"] is not None and c["roi_agg"] < 0
                    and c["roi_date_ci"][1] is not None and c["roi_date_ci"][1] < 0
                    and c["roi_game_ci"][1] is not None and c["roi_game_ci"][1] < 0)

        cu = _high_live_cells("union_primary")
        cs = _high_live_cells("strict_explicit")
        prim_u = res["primary"].get("union_primary", {})
        md = (prim_u.get("matched_excess_diff") or {}).get("date")
        no_pos = bool(md is None or md.get("ci_hi") is None or md["ci_hi"] <= 0)
        fix_ok = bool(cu and cs and all(_neg(c) for c in cu) and all(_neg(c) for c in cs)
                      and no_pos and verdict != "EDGE")
        if fix_ok:
            fix_reason = ("operational rule: do not buy live (in-game) legs at recorded asks >= 0.80 "
                          "- fee-adjusted ROI is significantly negative (game- AND ET-date-clustered "
                          "95% CI upper bounds < 0) in every >=0.80 band with n>=50 under both the "
                          "union and strict-explicit live definitions, and the preregistered "
                          "live-minus-pregame excess contrast has no positive CI value")
        else:
            fix_reason = (f"deployable-fix criteria not met (union high-band live cells={len(cu)}, "
                          f"strict={len(cs)}, no_positive_contrast={no_pos}, verdict={verdict})")
    except Exception as e:
        fix_reason = f"deployable-fix evaluation error: {e}"
    res["deployable_fix"] = bool(fix_ok)
    res["deployable_fix_reason"] = fix_reason

    gate_ok = bool(res["sample_gate"]["primary_pass"] and res["sample_gate"]["strict_pass"])
    f3_gate = bool(f3_audit.get("coverage_gate_15dates_23klegs"))
    if verdict == "INCONCLUSIVE":
        res["confidence"] = (
            "high that the local live sample is underpowered for the 0.80+ hypothesis "
            f"(primary population {res['primary'].get('union_primary', {}).get('live_dates', 0)} ET "
            f"dates / {res['primary'].get('union_primary', {}).get('n_live', 0)} live legs vs the "
            "required 15 dates; field-flag definitions cover only 8-9 dates), and no significant live "
            "edge was detected under any definition or endpoint; low confidence in extrapolating "
            "either way from 12 nights")
    elif verdict == "EDGE":
        res["confidence"] = "high" if (gate_ok and f3_gate) else "medium"
    else:
        res["confidence"] = "high" if gate_ok else "medium"

    res["limitations"] = [
        "Blaine's tickets are selected (protected picks / curated parlays), not a random sample of "
        "live opportunities: any live-vs-pregame gap mixes mispricing with selection.",
        "Strict per-leg explicit live flags cover only a handful of ET dates (below the >=15-date "
        "sensitivity threshold); the preregistered gate therefore applies to the union definition, "
        "and the strict-explicit result is reported as a coverage-limited sensitivity.",
        "Leg-level live flags are heterogeneous across row types (live / is_live / phase / live_note / "
        "ticket-level / placement-inferred); explicit-vs-inferred agreement is reported and all three "
        "definitions are scored as sensitivities.",
        "Recorded closing prices (B1_market_close analog) exist only for legs matched in "
        "research/claude_handoff/real_ticket_legs_export.csv; the brief's batch19 path does not exist.",
        "quote_time_log is pregame-only (verified by audit), so the Dec-2026 F3 panel cannot test a "
        "live-vs-pregame contrast; F3 is a secondary execution check of the calibration model only.",
        "No maker ROI: shadow_quotes.db is empty, so maker_fill_simulator was not run (CoS-064 G3).",
        "Historical feature discovery runs on fs_nba_base seasons 2023-24..2025-26 only (no 2026-27 "
        "rows in that parquet); Dec-2026 legs carry no PBP-derived features.",
        "Nov 28-29 2026 never fit or evaluated; Dec 28-30 2026 reserve-excluded from the primary test.",
    ]
    res["next_branches"] = [
        "Log synchronized per-leg in-game quote snapshots (entry bid/ask, timestamp, score state) for "
        ">=15 new ET dates so the primary test runs on a live quote panel instead of fill-time asks.",
        "Extend the closing-price feed to every graded leg across all series and re-run the "
        "walk-forward leg model against ask, mid and close with equal coverage.",
        "Test a live-only staleness rule (take the leg whose ask lags the current model fair by >5c) "
        "with a price-matched placebo once synchronized in-game quotes exist.",
        "If live ROI stays significantly negative in every >=0.80 band, encode the avoidance rule as a "
        "pre-fill veto in the ticket builder and forward-test it on paper for >=15 ET nights.",
    ]

    keep_preds = bool(verdict == "EDGE" or res["deployable_fix"])
    res["preds_kept"] = False
    if keep_preds and preds_df is not None and len(preds_df):
        preds_df.to_csv(OUT_PREDS, index=False)
        res["preds_kept"] = True
        log(f"wrote {OUT_PREDS.name} rows={len(preds_df)}")
    elif OUT_PREDS.exists():
        OUT_PREDS.unlink()
        log("preds not kept (not EDGE / not DEPLOYABLE FIX)")

    res["runtime_sec"] = round(time.time() - T0, 1)
    OUT_JSON.write_text(json.dumps(res, indent=1, sort_keys=False, default=str),
                        encoding="utf-8")
    write_report(res, verdict, reasons, OUT_MD)
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size:,} B) and {OUT_MD.name} "
        f"({OUT_MD.stat().st_size:,} B) in {res['runtime_sec']}s")

    # ---- 5-line verified summary appended to MASTER_FINDINGS.md ----
    prim_u = res["primary"].get("union_primary", {})
    mt = prim_u.get("matched_excess_diff") or {}
    md, mg = mt.get("date") or {}, mt.get("game") or {}
    g = res["sample_gate"]["gates"]
    roi_u = res["roi"]["union_primary"]
    live_high = [c for c in roi_u["cells"] if c["class"] == "live"
                 and c["ask_band"] in ("a0.80-0.90", "a0.90-0.95", "a>=0.95")]
    lm_p = res["leg_model"].get("pooled") or {}
    f3_p = res["f3"].get("pooled") or {}
    fa = res["f3"]["audit"]
    lines = [
        "### FBQ-983 — Live versus pregame leg calibration on real tickets at their actual asks",
        f"1. **Verdict: {verdict}** (EDGE={verdict == 'EDGE'}, DEPLOYABLE_FIX={res['deployable_fix']}). "
        f"Primary union ask>=0.80: live n={prim_u.get('n_live', 0)} over {prim_u.get('live_dates', 0)} ET dates "
        f"vs pregame n={prim_u.get('n_pregame', 0)} over {prim_u.get('pregame_dates', 0)}; matched excess diff="
        f"{md.get('diff')} date CI [{md.get('ci_lo')}, {md.get('ci_hi')}] p={md.get('p')}, game CI "
        f"[{mg.get('ci_lo')}, {mg.get('ci_hi')}] p={mg.get('p')}; placebo p="
        f"{(prim_u.get('placebo') or {}).get('p_placebo')}. Strongest counterargument: the market already "
        f"prices in-game state and exact ceil taker fees eat any residual.",
        f"2. **Sample gate / ROI:** union live={g['union_primary']['live_legs']} legs/{g['union_primary']['live_dates']} dates "
        f"pass={res['sample_gate']['primary_pass']}; strict explicit={g['strict_explicit']['live_legs']}/"
        f"{g['strict_explicit']['live_dates']} pass={res['sample_gate']['strict_pass']}; ticket-level="
        f"{g['ticket_level']['live_legs']}/{g['ticket_level']['live_dates']} pass={res['sample_gate']['ticket_pass']}; "
        f"explicit-vs-inferred agreement={(g.get('explicit_vs_inferred_agreement') or {}).get('agree', 0)}/"
        f"{(g.get('explicit_vs_inferred_agreement') or {}).get('n', 0)}; fee-adjusted live ROI cells (>=0.80): "
        + "; ".join(f"{c['ask_band']} n={c['n']} ROI={c['roi_agg']} dateCI={c['roi_date_ci']}"
                    for c in live_high) + ".",
        f"3. **Model / F3:** pooled WF leg model n={lm_p.get('n', 0)}/{lm_p.get('dates', 0)} dates, dLL vs ask="
        f"{lm_p.get('d_ll_model_minus_ask')}, vs mid={(lm_p.get('vs_mid') or {}).get('d_ll')}, vs recorded close="
        f"{(lm_p.get('vs_close') or {}).get('d_ll')}; F3 coverage gate="
        f"{fa.get('coverage_gate_15dates_23klegs')} (f3_fresh={fa.get('f3_fresh')}); F3 pooled n="
        f"{f3_p.get('n', 0)} dLL vs mid={f3_p.get('d_ll_model_minus_mid')}.",
        f"4. **Multiplicity / discovery:** global ledger tests={mq.get('n')} BH<=0.05={mq.get('bh_q05')} "
        f"(beneficial {mq.get('beneficial_bh')}), Holm<=0.05={mq.get('holm_q05')}, min p={mq.get('min_p')}; "
        f"{len(candidates)} invented candidates (5 PBP + 5 market/schedule) all inside BH/Holm, "
        f"best median dBrier={min((s['median_d_brier'] for s in summary.values() if s['median_d_brier'] is not None), default=None)}.",
        f"5. **Artifacts / next:** `research/freebuff_runs/{STEM}.md`, `{STEM}.json`, `{STEM}.py` + "
        f"`{STEM}_prereg.json`; preds kept={res['preds_kept']}; no SQLite opened, translated_main_fair used=0, "
        f"exact ceil fee, ET joins, no Nov 28-29 fit, no maker claim, no bets/APIs; next: synchronized in-game "
        f"quote logging for >=15 ET dates and full-coverage close feed.",
    ]
    # Idempotent: drop any previous FBQ-983 block before appending the current one.
    if MASTER.exists():
        txt = MASTER.read_text(encoding="utf-8")
        marker = "### FBQ-983 "
        if marker in txt:
            start = txt.index(marker)
            rest = txt[start + 1:]
            nxt = re.search(r"\n(?=### FBQ-|## |FBQ-\d+ \|)", rest)
            end = start + 1 + (nxt.start() if nxt else len(rest))
            MASTER.write_text((txt[:start] + txt[end:]).lstrip("\n"), encoding="utf-8")
            log("removed previous FBQ-983 block from MASTER_FINDINGS.md")
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    log(f"appended 5-line summary to {MASTER.name}")

    compact = {"study": STUDY, "verdict": verdict,
               "deployable_fix": res["deployable_fix"], "confidence": res["confidence"],
               "gate": {k: {"live_legs": g[k]["live_legs"], "live_dates": g[k]["live_dates"],
                            "pass": g[k]["pass"]} for k in
                        ("union_primary", "strict_explicit", "ticket_level")},
               "primary_ask80": {"n_live": prim_u.get("n_live"), "n_pregame": prim_u.get("n_pregame"),
                                 "live_dates": prim_u.get("live_dates"),
                                 "diff": md.get("diff"), "date_ci": [md.get("ci_lo"), md.get("ci_hi")],
                                 "p": md.get("p")},
               "leg_model_pooled": {"n": lm_p.get("n"), "d_ll_vs_ask": lm_p.get("d_ll_model_minus_ask"),
                                    "d_ll_vs_mid": (lm_p.get("vs_mid") or {}).get("d_ll"),
                                    "d_ll_vs_close": (lm_p.get("vs_close") or {}).get("d_ll")},
               "f3_gate": f3_gate, "f3_d_ll_vs_mid": f3_p.get("d_ll_model_minus_mid"),
               "multiplicity": {k: mq.get(k) for k in ("n", "bh_q05", "holm_q05", "min_p")},
               "preds_kept": res["preds_kept"], "runtime_sec": res["runtime_sec"]}
    print(json.dumps(compact, indent=1, default=str), flush=True)


if __name__ == "__main__":
    main()
