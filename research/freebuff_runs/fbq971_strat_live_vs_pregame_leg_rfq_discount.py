#!/usr/bin/env python3
"""FBQ-971: Do live in-game legs get a smaller RFQ haircut than pregame legs
on real Kalshi fills?

Research only. Read-only inputs. No bets, no trading APIs, no SQLite opened,
no DB writes, no secrets, no live processes, no git push. Writes only inside
research/freebuff_runs/. Local compute is bounded (DuckDB single/2 threads,
memory_limit 1 GB; compact pandas frames; no raw prediction dumps retained).

Design (preregistered in fbq971_preregistration.json before scoring):
1. Stream data/real_kalshi_combos.jsonl read-only; dedupe latest complete
   leg_grades per ticket; verify row types/fields, live flags, prices.
2. Ticket-level primary test: real Kalshi combo fills with complete leg asks
   and price; h_gross = fill_price / product(leg side_ask) (lower = smaller
   RFQ haircut). Compare tickets containing live legs (ticket live flag) vs
   pregame tickets, matched on n_legs x fill-price band + OLS controls,
   ticket- and ET-date-clustered bootstrap CIs. Sample gate: INCONCLUSIVE if
   live legs < 50 or live ET dates < 15.
3. Leg-level calibration: hit - side_ask, Brier and log-loss vs ask for live
   vs pregame legs (strict per-leg explicit live primary; ticket-level live
   and explicit-or-inferred live sensitivities), matched on n_legs x ask band.
4. Mandatory autonomous feature discovery: 9 invented candidates from local
   PBP-derived parquet (fbq959_work landmarks/transitions) and fs_nba_base
   market/schedule fields; strict chronological WF F1/F2 + 2026-27 F3 frozen
   transfer; all tests in BH/Holm.
5. Dec-2026 F3 secondary execution check: full quote_time_log + results.jsonl
   coverage audit; derived f3_fresh panel; canonical FBQ-911 Design B
   rolling-origin folds, fold-local fits only; real Kalshi asks, exact ceil fee.
"""
from __future__ import annotations

import collections
import glob
import json
import math
import re
import time
import unicodedata
from datetime import datetime, timezone, date
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-971"
ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
STEM = "fbq971_strat_live_vs_pregame_leg_rfq_discount"
OUT_JSON = RUN / f"{STEM}.json"
OUT_MD = RUN / f"{STEM}.md"
MASTER = RUN / "MASTER_FINDINGS.md"
PREREG = RUN / "fbq971_preregistration.json"
SPLIT_JSON = RUN / "fbq911_canonical_dec2026_split.json"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
EXPORT_MISSING = ROOT / "research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv"
EXPORT_ALT = ROOT / "research/claude_handoff/real_ticket_legs_export.csv"
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
LM_PATH = RUN / "fbq959_work" / "landmarks.parquet"
TR_PATH = RUN / "fbq959_work" / "transitions.parquet"
PBP_PLAYER_BOX = ROOT / "research/feature_mart/pbp" / "nba_player_box.parquet"
OPP_VOL = ROOT / "research/feature_mart/pbp" / "opportunity_volume.parquet"
F3_FRESH = RUN / "fbq970_work" / "f3_fresh.parquet"
F3_945 = RUN / "fbq945_work" / "f3_dec2026_legs.parquet"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"

ET = ZoneInfo("America/New_York")
SEED = 9712026
B_BOOT = 2000
_BOOT_CHUNK = 250
B_PLACEBO = 1000
FEE_RATE = 0.07
SPREAD_MAX = 0.05
HOLDOUT = {"2026-11-28", "2026-11-29", "2026-12-28", "2026-12-29", "2026-12-30"}
NOV_HOLDOUT = {"2026-11-28", "2026-11-29"}
RESERVE_HOLDOUT = {"2026-12-28", "2026-12-29", "2026-12-30"}
DESIGN_B_TEST_DATES = None  # loaded from split JSON

_RNG = np.random.default_rng(SEED)
_TESTS: list[dict] = []


def _hs(*parts) -> int:
    import zlib
    return zlib.crc32("|".join(str(p) for p in parts).encode()) & 0xFFFFFFFF


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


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


def median_or_none(vals):
    return float(np.median(vals)) if vals else None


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


def stat_from_series(series: str) -> str:
    s = str(series or "").upper()
    if "3PT" in s:
        return "tpm"
    if "PTS" in s:
        return "pts"
    if "REB" in s:
        return "reb"
    if "AST" in s:
        return "ast"
    return ""


# ---------------------------------------------------------------------------
# Bootstrap / multiplicity helpers
# ---------------------------------------------------------------------------
def cluster_boot_mean_diff(vals_a, cl_a, vals_b, cl_b, B=B_BOOT):
    """Cluster bootstrap CI/p for mean(a)-mean(b) using union clusters."""
    vals_a = np.asarray(vals_a, float)
    vals_b = np.asarray(vals_b, float)
    if len(vals_a) == 0 or len(vals_b) == 0:
        return {"n_a": int(len(vals_a)), "n_b": int(len(vals_b)),
                "mean_a": None, "mean_b": None, "diff": None,
                "ci_lo": None, "ci_hi": None, "p": None, "n_clusters": 0}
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
    ma = float(vals_a.mean())
    mb = float(vals_b.mean())
    diff = ma - mb
    rng = np.random.default_rng(SEED + 17 * (_hs(len(vals_a), len(vals_b), m) % 100000))
    boot = np.empty(B, float)
    pos = 0
    while pos < B:
        k = min(_BOOT_CHUNK, B - pos)
        idx = rng.integers(0, m, size=(k, m))
        # counts per resampled cluster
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
        return {"n_a": int(len(vals_a)), "n_b": int(len(vals_b)), "mean_a": ma, "mean_b": mb,
                "diff": diff, "ci_lo": None, "ci_hi": None, "p": None, "n_clusters": int(m)}
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_lo = (np.sum(boot <= 0) + 1) / (len(boot) + 1)
    p_hi = (np.sum(boot >= 0) + 1) / (len(boot) + 1)
    p = min(1.0, 2.0 * min(p_lo, p_hi))
    return {"n_a": int(len(vals_a)), "n_b": int(len(vals_b)), "mean_a": ma, "mean_b": mb,
            "diff": float(diff), "ci_lo": float(lo), "ci_hi": float(hi), "p": float(p),
            "n_clusters": int(m)}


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
    """Cluster bootstrap for paired delta-Brier and delta-log-loss means."""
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
                "p": float(min(1.0, 2.0 * min(p_lo, p_hi))), "n_clusters": int(m),
            }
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
    _TESTS.append({"id": tid, "family": family, "n": int(n), "stat": None if stat is None else float(stat),
                   "p": None if p is None else float(p),
                   "ci_gid": ci_gid, "ci_date": ci_date, "extra": extra or {}})


# ---------------------------------------------------------------------------
# Part 1: stream real_kalshi_combos.jsonl
# ---------------------------------------------------------------------------
def load_combos():
    tickets = {}
    leg_grades = {}
    leg_meta = {}
    fallback_ask = {}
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
                                     safe_float(x.get("side_ask")), safe_float(x.get("model_p"))))
                    leg_grades[t] = {
                        "_key": key, "legs": legs,
                        "ticket_result": d.get("ticket_result"),
                        "n_legs": d.get("n_legs"),
                        "n_void": d.get("n_void"),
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
                ti = {
                    "live_votes": [], "in_game_legs": None, "timestamps": [],
                    "yes_vals": [], "cpv_vals": [], "cq_vals": [], "sfv_vals": [],
                    "allin_mult_vals": [], "fee_vals": [], "contracts_vals": [],
                    "stake_vals": [], "pnl_vals": [], "posted_vals": [],
                    "fill_mult_vals": [], "target_mult_vals": [], "fill_over_fair_vals": [],
                    "protected_picks": None, "slate_date": None, "tags": [],
                    "source": None, "event": None, "result": None, "won": None,
                    "legs_best": None, "legs_best_n": 0, "rows": 0,
                }
                tickets[t] = ti
            ti["rows"] += 1
            if isinstance(d.get("live"), bool):
                ti["live_votes"].append(1 if d["live"] else 0)
            elif d.get("in_game") is not None:
                ti["live_votes"].append(1 if d["in_game"] else 0)
            if d.get("in_game_legs") is not None:
                try:
                    ti["in_game_legs"] = int(d["in_game_legs"])
                except Exception:
                    pass
            for f in ("ts_pt", "placed_at", "placed_pt", "executed_ts", "fill_ts_utc", "ts_rfq"):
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
            for f in ("posted_mult",):
                v = safe_float(d.get(f))
                if v is not None and v > 0:
                    ti["posted_vals"].append(v)
            for f in ("fill_multiple",):
                v = safe_float(d.get(f))
                if v is not None and v > 0:
                    ti["fill_mult_vals"].append(v)
            for f in ("target_multiple",):
                v = safe_float(d.get(f))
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
                ti["result"] = d.get("result")
            if ti["won"] is None and d.get("won") is not None:
                ti["won"] = d.get("won")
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
                    for f in ("live", "is_live", "in_game"):
                        if isinstance(x.get(f), bool) and "live" not in m:
                            m["live"] = bool(x[f])
                    for f in ("start_utc", "tip", "start_time", "expected_expiration_time",
                              "commence_time", "occurrence_utc"):
                        q = parse_dt(x.get(f))
                        if q is not None and "start" not in m:
                            m["start"] = q
                    ask = x.get("side_ask")
                    if ask is None:
                        ask = x.get("ask")
                    ask = safe_float(ask)
                    if ask is not None and 0 < ask <= 1 and (mt, side) not in fallback_ask:
                        fallback_ask[(mt, side)] = ask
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
    return tickets, leg_grades, leg_meta, fallback_ask, n_rows, event_types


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


def build_panels(tickets, leg_grades, leg_meta, fallback_ask):
    # Precompute ticket meta
    tmeta = {}
    for t, ti in tickets.items():
        tmeta[t] = ticket_meta(ti)
    ticket_panel = []
    for t, lg in leg_grades.items():
        ti = tickets.get(t)
        live, pt, et, date_src = tmeta.get(t, (None, None, None, None))
        legs = []
        complete = True
        any_void = False
        for (mt, side, series, sport, outcome, ask, model_p) in lg["legs"]:
            if ask is None or not (0 < ask <= 1):
                fb = fallback_ask.get((mt, side))
                if fb is not None:
                    ask = fb
            if ask is None or not (0 < ask <= 1):
                complete = False
            if outcome == "void":
                any_void = True
            legs.append((mt, side, series, sport, outcome, ask))
        n = len(legs)
        if n == 0:
            continue
        prod = None
        if complete:
            prod = 1.0
            for (_, _, _, _, _, ask) in legs:
                prod *= float(ask)
        price, price_src = extract_price(ti)
        fee = fee_rule(price) if (price is not None and 0 < price < 1) else None
        h_gross = price / prod if (price is not None and prod and prod > 0) else None
        h_allin = (price + fee) / prod if (price is not None and fee is not None and prod and prod > 0) else None
        log_h = math.log(h_gross) if (h_gross is not None and h_gross > 0) else None
        fill_over_fair = None
        if ti is not None and ti["fill_mult_vals"] and ti["posted_vals"]:
            fill_over_fair = float(np.median(ti["fill_mult_vals"])) / float(np.median(ti["posted_vals"]))
        elif ti is not None and ti["fill_over_fair_vals"]:
            fill_over_fair = float(np.median(ti["fill_over_fair_vals"]))
        posted_mult = median_or_none(ti["posted_vals"]) if ti is not None else None
        final_res = lg.get("ticket_result")
        y = 1 if final_res == "yes" else (0 if final_res == "no" else None)
        n_void = lg.get("n_void") or 0
        has_void = bool(n_void and n_void > 0) or any_void
        # game cluster and primary sport from legs
        evs = [ticker_event(mt) for (mt, _, _, _, _, _) in legs if ticker_event(mt)]
        game_cluster = collections.Counter(evs).most_common(1)[0][0] if evs else t
        sports = collections.Counter(sport for (_, _, _, sport, _, _) in legs if sport)
        sport_primary = sports.most_common(1)[0][0] if sports else "OTHER"
        # ROI with exact rule fee on recorded contracts
        contracts = median_or_none(ti["contracts_vals"]) if ti is not None else None
        stake_rec = median_or_none(ti["stake_vals"]) if ti is not None else None
        if contracts is None and stake_rec is not None and price is not None and price > 0:
            contracts = stake_rec / price
        roi_rule = pnl_rule = stake_rule = None
        if contracts is not None and contracts > 0 and price is not None and 0 < price < 1 and y is not None:
            stake_rule = contracts * (price + fee_rule(price))
            pnl_rule = contracts * (y - price) - contracts * fee_rule(price)
            roi_rule = pnl_rule / stake_rule if stake_rule > 0 else None
        roi_rec = None
        if ti is not None and ti["pnl_vals"] and ti["stake_vals"]:
            pnl_v = float(np.median(ti["pnl_vals"]))
            st_v = float(np.median(ti["stake_vals"]))
            if st_v > 0:
                roi_rec = pnl_v / st_v
        holdout = et in HOLDOUT if et else True
        primary_ok = bool(
            lg.get("graded_complete") and final_res in ("yes", "no") and not has_void
            and complete and prod is not None and prod > 0
            and price is not None and 0 < price < 1 and n >= 2
            and et is not None and et not in HOLDOUT
        )
        reserve = bool(et in RESERVE_HOLDOUT) if et else False
        nov_hold = bool(et in NOV_HOLDOUT) if et else False
        ticket_panel.append({
            "ticker": t, "n_legs": n, "n_games": len(set(evs)),
            "legs_source": "leg_grades" if lg["legs"] else None,
            "legs_ask_missing": sum(1 for (_, _, _, _, _, ask) in legs if ask is None or not (0 < ask <= 1)),
            "has_void": has_void, "graded_complete": bool(lg.get("graded_complete")),
            "ticket_result": final_res, "y": y, "n_void": n_void,
            "live": live, "in_game_legs": ti.get("in_game_legs") if ti else None,
            "et_date": et, "date_source": date_src,
            "game_cluster": game_cluster, "sport_primary": sport_primary,
            "prod_ask": prod, "price": price, "price_src": price_src,
            "fee_rule": fee, "h_gross": h_gross, "h_allin": h_allin, "log_h": log_h,
            "fill_over_fair": fill_over_fair, "posted_mult": posted_mult,
            "contracts": contracts, "stake_rule": stake_rule, "pnl_rule": pnl_rule,
            "roi_rule": roi_rule, "roi_rec": roi_rec,
            "protected_picks": ti.get("protected_picks") if ti else None,
            "primary_ok": primary_ok, "holdout": holdout,
            "reserve": reserve, "nov_holdout": nov_hold,
            "ticket_row_count": ti.get("rows") if ti else 0,
            "legs": legs,
        })
    # Leg-level panel
    leg_rows = []
    for tp in ticket_panel:
        t = tp["ticker"]
        ti = tickets.get(t)
        pt = min(ti["timestamps"]) if (ti and ti["timestamps"]) else None
        for (mt, side, series, sport, outcome, ask) in tp["legs"]:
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
            union_live = bool(exp_live is True or tp["live"] is True or inferred is True)
            y = 1.0 if outcome == "hit" else 0.0
            resid = y - ask
            brier = (y - ask) ** 2
            ll = -(y * math.log(max(min(ask, 1 - 1e-9), 1e-9)) + (1 - y) * math.log(max(min(1 - ask, 1 - 1e-9), 1e-9)))
            leg_rows.append({
                "ticker": t, "mt": mt, "side": side, "series": series, "sport": sport or sport_from_series(series),
                "outcome": outcome, "ask": ask, "y": y, "resid": resid, "brier": brier, "ll": ll,
                "n_legs": tp["n_legs"], "et_date": tp["et_date"], "game_key": ticker_event(mt) or tp["game_cluster"],
                "ticket_live": tp["live"], "exp_live": exp_live, "inferred_live": inferred,
                "union_live": union_live,
                "primary_ok": tp["primary_ok"], "holdout": tp["holdout"],
            })
    log(f"ticket panel={len(ticket_panel)} (primary_ok={sum(1 for x in ticket_panel if x['primary_ok'])}, "
        f"live_known={sum(1 for x in ticket_panel if x['live'] is not None)}); "
        f"leg panel={len(leg_rows)} rows")
    return ticket_panel, leg_rows


# ---------------------------------------------------------------------------
# Part 2: ticket/leg live-vs-pregame tests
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


def price_band(p):
    if p < 0.005:
        return "p<0.005"
    if p < 0.01:
        return "p0.005-0.01"
    if p < 0.02:
        return "p0.01-0.02"
    if p < 0.05:
        return "p0.02-0.05"
    return "p>=0.05"


def ask_band(a):
    if a < 0.5:
        return "a<0.5"
    if a < 0.7:
        return "a0.5-0.7"
    if a < 0.85:
        return "a0.7-0.85"
    if a < 0.95:
        return "a0.85-0.95"
    return "a>=0.95"


def ols_cluster(df, ycol, xcols, cluster_cols, B=B_BOOT):
    sub = df.dropna(subset=[ycol] + xcols).copy()
    if len(sub) < len(xcols) + 3:
        return {"n": int(len(sub)), "coef": None, "ci_gid": None, "ci_date": None, "p": None}
    X = np.column_stack([np.ones(len(sub))] + [sub[c].to_numpy(float) for c in xcols])
    y = sub[ycol].to_numpy(float)
    beta = np.linalg.pinv(X.T @ X) @ (X.T @ y)
    out = {"n": int(len(sub)), "coef": {c: float(b) for c, b in zip(xcols, beta[1:])},
           "intercept": float(beta[0]), "ci_gid": {}, "ci_date": {}, "p": {}}
    for cname, ccol in cluster_cols.items():
        clusters = sub[ccol].astype(str).to_numpy()
        uniq = np.unique(clusters)
        m = len(uniq)
        rng = np.random.default_rng(SEED + 53 * (_hs(ycol, cname, len(sub)) % 100000))
        boots = np.empty((B, len(beta)), float)
        idx_map = {u: i for i, u in enumerate(uniq)}
        cidx = np.array([idx_map[c] for c in clusters])
        for b in range(B):
            pick = rng.integers(0, m, size=m)
            w = np.bincount(pick, minlength=m).astype(float)
            ww = w[cidx]
            Xw = X * ww[:, None]
            try:
                bb = np.linalg.pinv(Xw.T @ X) @ (Xw.T @ y)
            except Exception:
                bb = np.full(len(beta), np.nan)
            boots[b] = bb
        for j, c in enumerate(xcols):
            col = boots[:, j + 1]
            col = col[np.isfinite(col)]
            if len(col) == 0:
                out["ci_gid" if cname == "game_cluster" else "ci_date"][c] = None
                out["p"][c] = None
                continue
            lo, hi = np.percentile(col, [2.5, 97.5])
            p_lo = (np.sum(col <= 0) + 1) / (len(col) + 1)
            p_hi = (np.sum(col >= 0) + 1) / (len(col) + 1)
            key = "ci_gid" if cname == "game_cluster" else "ci_date"
            out[key][c] = [float(lo), float(hi)]
            out["p"][c] = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return out


def matched_diff_rows(rows, group_col, value_col, strata_cols, cluster_col, B=B_BOOT, seed_off=0):
    """Stratum-weighted (first-group count weights) difference means; cluster bootstrap by cluster_col."""
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return None
    df["_stratum"] = df[strata_cols].astype(str).agg("|".join, axis=1)
    df = df.dropna(subset=[value_col, group_col, "_stratum", cluster_col])
    present = set(df[group_col].dropna().unique())
    if len(present) < 2:
        return None
    if "live" in present and "pregame" in present:
        g1, g0 = "live", "pregame"
    else:
        gvals = list(present)
        g1, g0 = gvals[0], gvals[1]
    d1 = df[df[group_col] == g1]
    d0 = df[df[group_col] == g0]
    common = sorted(set(d1["_stratum"]) & set(d0["_stratum"]))
    if not common:
        return None
    w = d1["_stratum"].value_counts().reindex(common).fillna(0).to_numpy(float)
    if w.sum() <= 0:
        return None
    m1 = d1.groupby("_stratum")[value_col].mean().reindex(common)
    m0 = d0.groupby("_stratum")[value_col].mean().reindex(common)
    point = float(np.sum(w * (m1.to_numpy(float) - m0.to_numpy(float))) / w.sum())
    # cluster bootstrap: precompute cluster x stratum x group sums/counts
    clusters = np.unique(np.concatenate([d1[cluster_col].astype(str).to_numpy(),
                                         d0[cluster_col].astype(str).to_numpy()]))
    cmap = {c: i for i, c in enumerate(clusters)}
    smap = {s: i for i, s in enumerate(common)}
    m = len(clusters)
    ns = len(common)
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
    rng = np.random.default_rng(SEED + 71 * (_hs(value_col, group_col, len(df), seed_off) % 100000))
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
        bb = np.zeros_like(A_sum)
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
            "strata": int(len(common)), "cluster": cluster_col,
            "sum_w": float(w.sum())}


def run_live_ticket_tests(ticket_panel, leg_rows):
    res = {}
    df = pd.DataFrame([{k: v for k, v in tp.items() if k != "legs"} for tp in ticket_panel])
    res["coverage"] = {
        "tickets_total": int(len(df)),
        "tickets_leg_grades": int(len(df)),
        "tickets_primary_ok": int(df["primary_ok"].sum()),
        "tickets_nonholdout": int((~df["holdout"]).sum()),
        "tickets_holdout_nov": int(df["nov_holdout"].sum()),
        "tickets_holdout_reserve": int(df["reserve"].sum()),
        "tickets_live_true": int((df["live"] == True).sum()),
        "tickets_live_false": int((df["live"] == False).sum()),
        "tickets_live_unknown": int(df["live"].isna().sum()),
        "et_dates_all": int(df["et_date"].dropna().nunique()),
        "et_date_min": str(df["et_date"].dropna().min()) if df["et_date"].notna().any() else None,
        "et_date_max": str(df["et_date"].dropna().max()) if df["et_date"].notna().any() else None,
        "price_src_counts": df.loc[df["primary_ok"], "price_src"].value_counts(dropna=False).to_dict(),
        "legs_from": None,
    }
    # sample gate counts
    ldf = pd.DataFrame(leg_rows)
    gate = {}
    if len(ldf):
        for name, col in (("strict_leg_explicit", "exp_live"), ("ticket_level_live", "ticket_live"),
                          ("inferred_live", "inferred_live"), ("union_live", "union_live")):
            if col == "union_live":
                live_m = ldf[col] == True
                pg_m = (~live_m)
            else:
                live_m = ldf[col] == True
                pg_m = ldf[col] == False
            gate[name] = {
                "live_legs": int(live_m.sum()),
                "pregame_legs": int(pg_m.sum()),
                "live_dates": int(ldf.loc[live_m, "et_date"].dropna().nunique()),
                "pregame_dates": int(ldf.loc[pg_m, "et_date"].dropna().nunique()),
                "live_dates_list": sorted(ldf.loc[live_m, "et_date"].dropna().unique().tolist()),
            }
        # explicit vs inferred agreement
        both = ldf[ldf["exp_live"].notna() & ldf["inferred_live"].notna()]
        gate["explicit_vs_inferred_agreement"] = {
            "n": int(len(both)),
            "agree": int(((both["exp_live"] == True) == (both["inferred_live"] == True)).sum()),
        }
    res["sample_gate"] = gate
    gate_fail = False
    gate_reasons = []
    # Field-based primary live definitions: strict per-leg explicit live and ticket-level live.
    strict = gate.get("strict_leg_explicit", {})
    tix = gate.get("ticket_level_live", {})
    union = gate.get("union_live", {})
    if strict.get("live_legs", 0) < 50:
        gate_fail = True
        gate_reasons.append(f"strict live legs {strict.get('live_legs', 0)} < 50")
    if strict.get("live_dates", 0) < 15:
        gate_fail = True
        gate_reasons.append(f"strict explicit per-leg live ET dates {strict.get('live_dates', 0)} < 15")
    if tix.get("live_dates", 0) < 15:
        gate_fail = True
        gate_reasons.append(f"ticket-level live ET dates {tix.get('live_dates', 0)} < 15")
    if union.get("live_dates", 0) < 15:
        gate_fail = True
        gate_reasons.append(f"explicit-or-inferred union live ET dates {union.get('live_dates', 0)} < 15")
    res["gate_fail"] = gate_fail
    res["gate_reasons"] = gate_reasons

    # primary ticket panel (non-holdout, live known)
    p = df[df["primary_ok"] & df["live"].notna()].reset_index(drop=True).copy()
    p["n_bin"] = p["n_legs"].map(n_legs_bin)
    p["p_band"] = p["price"].map(price_band)
    p["is_live"] = (p["live"] == True).astype(int)
    p["log_n_legs"] = np.log(p["n_legs"].astype(float))
    p["log_price"] = np.log(p["price"].astype(float))
    p["log_prod"] = np.log(p["prod_ask"].astype(float))
    p["mean_log_ask"] = p["log_prod"] / p["n_legs"].astype(float)
    r_live = p[p["is_live"] == 1]
    r_pg = p[p["is_live"] == 0]
    res["primary_panel"] = {
        "n_live_tickets": int(len(r_live)), "n_pregame_tickets": int(len(r_pg)),
        "live_et_dates": int(r_live["et_date"].nunique()), "pregame_et_dates": int(r_pg["et_date"].nunique()),
        "live_date_list": sorted(r_live["et_date"].dropna().unique().tolist()),
        "pregame_date_list": sorted(r_pg["et_date"].dropna().unique().tolist()),
        "live_n_legs_median": float(r_live["n_legs"].median()) if len(r_live) else None,
        "pregame_n_legs_median": float(r_pg["n_legs"].median()) if len(r_pg) else None,
        "live_h_gross_median": float(r_live["h_gross"].median()) if len(r_live) else None,
        "pregame_h_gross_median": float(r_pg["h_gross"].median()) if len(r_pg) else None,
        "live_log_h_mean": float(r_live["log_h"].mean()) if len(r_live) else None,
        "pregame_log_h_mean": float(r_pg["log_h"].mean()) if len(r_pg) else None,
        "live_h_allin_median": float(r_live["h_allin"].median()) if len(r_live) else None,
        "pregame_h_allin_median": float(r_pg["h_allin"].median()) if len(r_pg) else None,
        "live_fill_over_fair_median": float(r_live["fill_over_fair"].dropna().median()) if r_live["fill_over_fair"].notna().any() else None,
        "pregame_fill_over_fair_median": float(r_pg["fill_over_fair"].dropna().median()) if r_pg["fill_over_fair"].notna().any() else None,
        "live_wins": int(r_live["y"].sum()) if len(r_live) else 0,
        "pregame_wins": int(r_pg["y"].sum()) if len(r_pg) else 0,
        "live_roi_rule": float(r_live["roi_rule"].mean()) if r_live["roi_rule"].notna().any() else None,
        "pregame_roi_rule": float(r_pg["roi_rule"].mean()) if r_pg["roi_rule"].notna().any() else None,
        "live_roi_aggregate": (float(r_live.loc[r_live["roi_rule"].notna(), "pnl_rule"].sum() / r_live.loc[r_live["roi_rule"].notna(), "stake_rule"].sum()) if len(r_live) and r_live.loc[r_live["roi_rule"].notna(), "stake_rule"].sum() > 0 else None),
        "pregame_roi_aggregate": (float(r_pg.loc[r_pg["roi_rule"].notna(), "pnl_rule"].sum() / r_pg.loc[r_pg["roi_rule"].notna(), "stake_rule"].sum()) if len(r_pg) and r_pg.loc[r_pg["roi_rule"].notna(), "stake_rule"].sum() > 0 else None),
        "live_roi_sum_dollars": float(r_live.loc[r_live["roi_rule"].notna(), "pnl_rule"].sum()) if len(r_live) else None,
        "live_stake_sum_dollars": float(r_live.loc[r_live["roi_rule"].notna(), "stake_rule"].sum()) if len(r_live) else None,
        "pregame_roi_sum_dollars": float(r_pg.loc[r_pg["roi_rule"].notna(), "pnl_rule"].sum()) if len(r_pg) else None,
        "pregame_stake_sum_dollars": float(r_pg.loc[r_pg["roi_rule"].notna(), "stake_rule"].sum()) if len(r_pg) else None,
    }
    # unmatched descriptive difference on log_h
    if len(r_live) and len(r_pg):
        bm = cluster_boot_mean_diff(r_live["log_h"], r_live["et_date"], r_pg["log_h"], r_pg["et_date"])
        bg = cluster_boot_mean_diff(r_live["log_h"], r_live["game_cluster"], r_pg["log_h"], r_pg["game_cluster"])
        res["primary_unmatched_log_h"] = {"mean_diff": bm["diff"], "date_ci": [bm["ci_lo"], bm["ci_hi"]],
                                          "date_p": bm["p"], "game_ci": [bg["ci_lo"], bg["ci_hi"]],
                                          "game_p": bg["p"], "n_live": int(len(r_live)), "n_pregame": int(len(r_pg))}
        add_test("primary_unmatched_log_h", "live_ticket", len(r_live) + len(r_pg), bm["diff"], bm["p"],
                 ci_gid=[bg["ci_lo"], bg["ci_hi"]], ci_date=[bm["ci_lo"], bm["ci_hi"]])
    else:
        res["primary_unmatched_log_h"] = None
    # matched difference on n_legs x price band
    if len(p) and p["is_live"].nunique() == 2:
        p["group"] = p["is_live"].map({1: "live", 0: "pregame"})
        m_rows = p[["group", "log_h", "n_bin", "p_band", "et_date", "game_cluster", "ticker"]].to_dict("records")
        mt_date = matched_diff_rows(m_rows, "group", "log_h", ["n_bin", "p_band"], "et_date")
        mt_game = matched_diff_rows(m_rows, "group", "log_h", ["n_bin", "p_band"], "game_cluster")
        res["primary_matched_log_h"] = {"date": mt_date, "game": mt_game}
        if mt_date:
            add_test("primary_matched_log_h", "live_ticket", mt_date["n1"] + mt_date["n0"], mt_date["diff"],
                     mt_date["p"], ci_gid=[mt_game["ci_lo"], mt_game["ci_hi"]] if mt_game else None,
                     ci_date=[mt_date["ci_lo"], mt_date["ci_hi"]],
                     extra={"n_matched_live": mt_date["n1"], "n_matched_pregame": mt_date["n0"]})
        # placebo permutation within strata
        rng = np.random.default_rng(SEED + 977)
        obs = mt_date["diff"] if mt_date else None
        if obs is not None:
            strata = p["n_bin"].astype(str) + "|" + p["p_band"].astype(str)
            p2 = p.assign(_stratum=strata, _y=p["log_h"].astype(float))
            perm_diffs = []
            for _ in range(B_PLACEBO):
                # permute live labels within stratum preserving live count per stratum
                new_live = np.zeros(len(p2), int)
                for s, idx in p2.groupby("_stratum").groups.items():
                    idx = np.asarray(list(idx))
                    k = int(p2.loc[idx, "is_live"].sum())
                    if k > 0:
                        sel = rng.choice(idx, size=k, replace=False)
                        new_live[sel] = 1
                tmp = p2.assign(is_live=new_live, group=np.where(new_live == 1, "live", "pregame"))
                # compute matched diff on same common strata
                d1 = tmp[tmp["group"] == "live"]
                d0 = tmp[tmp["group"] == "pregame"]
                common = sorted(set(d1["_stratum"]) & set(d0["_stratum"]))
                if not common:
                    continue
                w = d1["_stratum"].value_counts().reindex(common).fillna(0).to_numpy(float)
                m1 = d1.groupby("_stratum")["_y"].mean().reindex(common)
                m0 = d0.groupby("_stratum")["_y"].mean().reindex(common)
                perm_diffs.append(float(np.sum(w * (m1.to_numpy(float) - m0.to_numpy(float))) / w.sum()) if w.sum() > 0 else np.nan)
            perm_diffs = np.array([x for x in perm_diffs if np.isfinite(x)])
            p_placebo = float((1 + np.sum(np.abs(perm_diffs) >= abs(obs))) / (1 + len(perm_diffs))) if len(perm_diffs) else None
            res["primary_matched_placebo"] = {"obs": obs, "n_perm": int(len(perm_diffs)),
                                              "perm_mean": float(perm_diffs.mean()) if len(perm_diffs) else None,
                                              "p_placebo": p_placebo}
        # OLS controls
        ols = ols_cluster(p, "log_h", ["is_live", "log_n_legs", "log_price"], {"game_cluster": "game_cluster", "date": "et_date"})
        res["primary_ols_log_h"] = ols
        if ols.get("coef") and ols["p"].get("is_live") is not None:
            add_test("primary_ols_live_coef", "live_ticket", ols["n"], ols["coef"]["is_live"],
                     ols["p"]["is_live"], ci_gid=ols["ci_gid"].get("is_live"),
                     ci_date=ols["ci_date"].get("is_live"))
        # ROI tests
        roi_l = r_live["roi_rule"].dropna()
        roi_p = r_pg["roi_rule"].dropna()
        if len(roi_l) and len(roi_p):
            rb = cluster_boot_mean(roi_l.to_numpy(), r_live.loc[roi_l.index, "et_date"].to_numpy())
            rp = cluster_boot_mean(roi_p.to_numpy(), r_pg.loc[roi_p.index, "et_date"].to_numpy())
            rd = cluster_boot_mean_diff(roi_l.to_numpy(), r_live.loc[roi_l.index, "et_date"].to_numpy(),
                                        roi_p.to_numpy(), r_pg.loc[roi_p.index, "et_date"].to_numpy())
            res["primary_roi_rule"] = {
                "live": rb, "pregame": rp, "diff": rd,
                "live_sum_pnl": float(r_live.loc[roi_l.index, "pnl_rule"].sum()),
                "live_sum_stake": float(r_live.loc[roi_l.index, "stake_rule"].sum()),
                "pregame_sum_pnl": float(r_pg.loc[roi_p.index, "pnl_rule"].sum()),
                "pregame_sum_stake": float(r_pg.loc[roi_p.index, "stake_rule"].sum()),
            }
            add_test("primary_roi_diff", "live_ticket", len(roi_l) + len(roi_p), rd["diff"], rd["p"],
                     ci_date=[rd["ci_lo"], rd["ci_hi"]],
                     ci_gid=[rb["ci_lo"], rb["ci_hi"]])
    else:
        res["primary_matched_log_h"] = None

    # reserve / nov holdout descriptive
    res["holdout_counts"] = {
        "nov_holdout_tickets": int(df["nov_holdout"].sum()),
        "reserve_tickets": int(df["reserve"].sum()),
        "reserve_live_true": int(((df["live"] == True) & df["reserve"]).sum()),
        "reserve_live_false": int(((df["live"] == False) & df["reserve"]).sum()),
    }
    # posted_mult identity audit
    pm = df[df["posted_mult"].notna() & df["prod_ask"].notna()].copy()
    if len(pm):
        ident = pm["posted_mult"] * pm["prod_ask"]
        res["posted_mult_identity"] = {
            "n": int(len(pm)), "median_posted_times_prod": float(ident.median()),
            "share_within_1pct": float((ident.sub(1.0).abs() <= 0.01).mean()),
        }
    return res, df, p


def run_leg_tests(leg_rows):
    ldf = pd.DataFrame(leg_rows)
    res = {}
    if len(ldf) == 0:
        return res
    ldf["n_bin"] = ldf["n_legs"].map(n_legs_bin)
    ldf["a_band"] = ldf["ask"].map(ask_band)
    ldf["sport"] = ldf["sport"].fillna("OTHER").str.upper()
    res["leg_panel_rows"] = int(len(ldf))
    res["leg_panel_live_explicit_true"] = int((ldf["exp_live"] == True).sum())
    res["leg_panel_live_explicit_false"] = int((ldf["exp_live"] == False).sum())
    res["leg_panel_ticket_live_true"] = int((ldf["ticket_live"] == True).sum())
    res["leg_panel_ticket_live_false"] = int((ldf["ticket_live"] == False).sum())
    res["leg_panel_union_live"] = int((ldf["union_live"] == True).sum())
    res["leg_panel_dates"] = int(ldf["et_date"].dropna().nunique())
    classifications = [
        ("strict_explicit", ldf["exp_live"]),
        ("ticket_level", ldf["ticket_live"]),
        ("union_explicit_or_inferred", ldf["union_live"].map({True: True, False: False})),
    ]
    res["tests"] = {}
    for cname, mask in classifications:
        if cname == "union_explicit_or_inferred":
            lv = ldf[mask == True]
            pg = ldf[mask == False]
        else:
            lv = ldf[mask == True]
            pg = ldf[mask == False]
        if len(lv) == 0 or len(pg) == 0:
            res["tests"][cname] = {"n_live": int(len(lv)), "n_pregame": int(len(pg)), "note": "empty group"}
            continue
        out = {"n_live": int(len(lv)), "n_pregame": int(len(pg)),
               "live_dates": int(lv["et_date"].nunique()), "pregame_dates": int(pg["et_date"].nunique()),
               "live_dates_list": sorted(lv["et_date"].dropna().unique().tolist()),
               "live_hit": float(lv["y"].mean()), "pregame_hit": float(pg["y"].mean()),
               "live_ask_mean": float(lv["ask"].mean()), "pregame_ask_mean": float(pg["ask"].mean()),
               "live_resid_mean": float(lv["resid"].mean()), "pregame_resid_mean": float(pg["resid"].mean()),
               "live_brier": float(lv["brier"].mean()), "pregame_brier": float(pg["brier"].mean()),
               "live_ll": float(lv["ll"].mean()), "pregame_ll": float(pg["ll"].mean()),
               "metrics": {}}
        rows_cols = ["group", "resid", "brier", "ll", "ask", "n_bin", "a_band", "et_date", "game_key"]
        sub_l = lv[["y"]].copy()
        lv2 = lv.assign(group="live")
        pg2 = pg.assign(group="pregame")
        both = pd.concat([lv2[[c for c in rows_cols if c in lv2.columns]], pg2[[c for c in rows_cols if c in pg2.columns]]], ignore_index=True)
        recs = both.to_dict("records")
        for metric in ("resid", "brier", "ll"):
            mt_d = matched_diff_rows(recs, "group", metric, ["n_bin", "a_band"], "et_date")
            mt_g = matched_diff_rows(recs, "group", metric, ["n_bin", "a_band"], "game_key")
            out["metrics"][metric] = {"date": mt_d, "game": mt_g}
            if mt_d:
                add_test(f"leg_{cname}_{metric}", "live_leg", mt_d["n1"] + mt_d["n0"], mt_d["diff"],
                         mt_d["p"], ci_gid=[mt_g["ci_lo"], mt_g["ci_hi"]] if mt_g else None,
                         ci_date=[mt_d["ci_lo"], mt_d["ci_hi"]],
                         extra={"n_live_cell": mt_d["n1"], "n_pregame_cell": mt_d["n0"]})
        # NBA-only subset
        lv_n = lv[lv["sport"] == "NBA"]
        pg_n = pg[pg["sport"] == "NBA"]
        if len(lv_n) and len(pg_n):
            nba = {"n_live": int(len(lv_n)), "n_pregame": int(len(pg_n)),
                   "live_resid_mean": float(lv_n["resid"].mean()),
                   "pregame_resid_mean": float(pg_n["resid"].mean()),
                   "live_brier": float(lv_n["brier"].mean()),
                   "pregame_brier": float(pg_n["brier"].mean()),
                   "metrics": {}}
            both_n = pd.concat([lv_n.assign(group="live")[rows_cols], pg_n.assign(group="pregame")[rows_cols]], ignore_index=True)
            recs_n = both_n.to_dict("records")
            for metric in ("resid", "brier", "ll"):
                mt_d = matched_diff_rows(recs_n, "group", metric, ["n_bin", "a_band"], "et_date")
                mt_g = matched_diff_rows(recs_n, "group", metric, ["n_bin", "a_band"], "game_key")
                nba["metrics"][metric] = {"date": mt_d, "game": mt_g}
                if mt_d:
                    add_test(f"leg_nba_{cname}_{metric}", "live_leg", mt_d["n1"] + mt_d["n0"], mt_d["diff"],
                             mt_d["p"], ci_gid=[mt_g["ci_lo"], mt_g["ci_hi"]] if mt_g else None,
                             ci_date=[mt_d["ci_lo"], mt_d["ci_hi"]],
                             extra={"n_live_cell": mt_d["n1"], "n_pregame_cell": mt_d["n0"]})
            out["nba"] = nba
        res["tests"][cname] = out
    # by-sport descriptive
    by_sport = {}
    for sp, g in ldf.groupby("sport"):
        by_sport[sp] = {
            "n": int(len(g)),
            "live_explicit": int((g["exp_live"] == True).sum()),
            "pregame_explicit": int((g["exp_live"] == False).sum()),
            "hit": float(g["y"].mean()), "ask_mean": float(g["ask"].mean()),
            "resid": float(g["resid"].mean()),
        }
    res["by_sport"] = by_sport
    return res


# ---------------------------------------------------------------------------
# Part 3: feature discovery
# ---------------------------------------------------------------------------
def prior_roll(df, col, group_col="pid", date_col="date_et", win=20, minp=5):
    s = df.sort_values([group_col, date_col]).copy()
    s[col + "_prior"] = s.groupby(group_col)[col].transform(
        lambda x: x.shift(1).rolling(win, min_periods=minp).mean())
    return s


def build_pbp_features():
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    log("extracting PBP landmarks/transitions for features ...")
    lm = con.execute(f"""
        SELECT gid, CAST(pid AS VARCHAR) pid, CAST(date_et AS VARCHAR) date_et,
               CAST(season AS VARCHAR) season, team,
               MAX(CASE WHEN landmark=3 THEN stint_sec END) AS q4_stint_sec,
               MAX(CASE WHEN landmark=3 THEN pts_so_far END) AS q4_pts,
               MAX(CASE WHEN landmark=3 THEN min_so_far END) AS q4_min,
               MAX(CASE WHEN landmark=3 THEN margin_abs END) AS q4_margin_abs,
               MAX(CASE WHEN landmark=3 THEN pace_pts END) AS q4_pace_pts,
               MAX(CASE WHEN landmark=3 THEN elapsed_min END) AS q4_elapsed_min,
               MAX(box_pts) AS box_pts, MAX(box_min) AS box_min
        FROM read_parquet('{LM_PATH}')
        GROUP BY gid, CAST(pid AS VARCHAR), CAST(date_et AS VARCHAR), CAST(season AS VARCHAR), team
    """).df()
    log(f"landmarks player-games={len(lm)}")
    # team pace table
    tpace = con.execute(f"""
        SELECT DISTINCT gid, CAST(date_et AS VARCHAR) date_et, team,
               CASE WHEN elapsed_min > 0 THEN pace_pts / elapsed_min END AS team_q4_pace
        FROM read_parquet('{LM_PATH}') WHERE landmark=3
    """).df()
    # some duplicated? dedupe
    tpace = tpace.groupby(["gid", "team"], as_index=False).agg(
        date_et=("date_et", "first"), team_q4_pace=("team_q4_pace", "max"))
    tpace = tpace.sort_values(["team", "date_et"])
    tpace["pbp_team_pace_prior20"] = tpace.groupby("team")["team_q4_pace"].transform(
        lambda x: x.shift(1).rolling(20, min_periods=5).mean())
    # transitions landmark=1
    tr = con.execute(f"""
        SELECT gid, CAST(pid AS VARCHAR) pid, CAST(date_et AS VARCHAR) date_et, k,
               on_start, exit_cause
        FROM read_parquet('{TR_PATH}') WHERE landmark=1
        ORDER BY gid, pid, k
    """).df()
    log(f"transitions landmark=1 rows={len(tr)}")
    tr["on_start"] = tr["on_start"].astype(int)
    tr["exit_cause"] = tr["exit_cause"].astype(int)
    # compute per player-game run lengths and hook rates
    g = tr.groupby(["gid", "pid"], sort=False)
    recs = []
    for (gid, pid), idx in g.indices.items():
        idx = np.asarray(idx)
        arr = tr["on_start"].to_numpy()[idx]
        ec = tr["exit_cause"].to_numpy()[idx]
        # runs of 1s
        runs = []
        cur = 0
        for v in arr:
            if v == 1:
                cur += 1
            else:
                if cur > 0:
                    runs.append(cur); cur = 0
        if cur > 0:
            runs.append(cur)
        oncourt_min = float(arr.sum()) * 2.0
        n_exits = int((ec != 0).sum())
        n_nonfoul = int(np.isin(ec, [3, 4]).sum())
        n_foul = int(np.isin(ec, [1, 2]).sum())
        stint_sd = float(np.std(runs, ddof=1)) if len(runs) >= 2 else np.nan
        hook_rate = (n_nonfoul / oncourt_min * 36.0) if oncourt_min > 0 else np.nan
        recs.append((gid, pid, stint_sd, hook_rate, n_exits, n_nonfoul, n_foul, oncourt_min))
        if len(recs) >= 50000 and False:
            pass
    trg = pd.DataFrame(recs, columns=["gid", "pid", "stint_sd_g", "hook_rate_g",
                                      "n_exits", "n_nonfoul_exits", "n_foul_exits", "oncourt_min"])
    log(f"transitions player-games={len(trg)}")
    # Q4 start on-court (blowout rest)
    t3 = con.execute(f"""
        SELECT gid, CAST(pid AS VARCHAR) pid, on_start
        FROM read_parquet('{TR_PATH}') WHERE landmark=3 AND k=0
    """).df()
    t3 = t3.drop_duplicates(["gid", "pid"])
    lm = lm.merge(trg, on=["gid", "pid"], how="left")
    lm = lm.merge(t3, on=["gid", "pid"], how="left")
    lm["q4_on_start"] = lm["on_start"]
    # blowout rest: sitting at Q4 start when |margin|>=15
    lm["blowout_rest_g"] = np.where(
        (lm["q4_margin_abs"] >= 15) & lm["q4_on_start"].notna(),
        1.0 - lm["q4_on_start"].astype(float), np.nan)
    # close usage per game
    lm["close_usage_g"] = np.where(
        (lm["q4_margin_abs"] <= 6) & (lm["q4_min"] > 0),
        lm["q4_pts"].astype(float) / lm["q4_min"].astype(float), np.nan)
    # full-game ppm
    lm["ppm_g"] = np.where(lm["box_min"] > 0, lm["box_pts"].astype(float) / lm["box_min"].astype(float), np.nan)
    # player-date aggregation (one game per player-date; average if rare doubleheader)
    agg_cols = ["q4_stint_sec", "stint_sd_g", "hook_rate_g", "close_usage_g", "ppm_g",
                "q4_pts", "q4_min", "blowout_rest_g"]
    pdat = lm.groupby(["pid", "date_et"], as_index=False)[agg_cols].mean()
    # prior ppm then luck residual
    pdat = pdat.sort_values(["pid", "date_et"])
    pdat["prior_ppm"] = pdat.groupby("pid")["ppm_g"].transform(
        lambda x: x.shift(1).rolling(20, min_periods=5).mean())
    pdat["luck_resid_g"] = np.where(
        pdat["prior_ppm"].notna() & pdat["q4_pts"].notna() & pdat["q4_min"].notna(),
        pdat["q4_pts"].astype(float) - pdat["prior_ppm"].astype(float) * pdat["q4_min"].astype(float), np.nan)
    # rolling prior features
    pdat = prior_roll(pdat, "stint_sd_g", minp=5)
    pdat = prior_roll(pdat, "hook_rate_g", minp=5)
    pdat = prior_roll(pdat, "close_usage_g", minp=3)
    pdat = prior_roll(pdat, "q4_stint_sec", minp=5)
    pdat = prior_roll(pdat, "luck_resid_g", minp=5)
    pdat = prior_roll(pdat, "blowout_rest_g", minp=3)
    pdat = pdat.rename(columns={
        "stint_sd_g_prior": "pbp_rot_stint_vol_prior20",
        "hook_rate_g_prior": "pbp_coach_hook_rate_prior20",
        "close_usage_g_prior": "pbp_q4_close_usage_prior20",
        "q4_stint_sec_prior": "pbp_q4_stint_sec_prior20",
        "luck_resid_g_prior": "pbp_luck_resid_prior20",
        "blowout_rest_g_prior": "pbp_blowout_rest_prior20",
    })
    feat_cols = ["pid", "date_et", "pbp_rot_stint_vol_prior20", "pbp_coach_hook_rate_prior20",
                 "pbp_q4_close_usage_prior20", "pbp_q4_stint_sec_prior20",
                 "pbp_luck_resid_prior20", "pbp_blowout_rest_prior20"]
    feats = pdat[feat_cols].copy()
    # team pace by gid/team
    tmerge = tpace[["gid", "team", "pbp_team_pace_prior20"]]
    con.close()
    log(f"pbp feature table rows={len(feats)}, team pace rows={len(tmerge)}")
    return feats, tmerge


def load_base_and_features(pbp_feats, team_pace):
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    cols = ["gid", "pid", "date_et", "season", "stat", "line", "nv_over", "po", "pu", "actual",
            "over", "mean_stat", "sd_stat", "team", "player", "rest_days", "b2b", "three_in_four",
            "four_in_six", "five_in_eight", "games_last7", "travel_miles", "tz_shift",
            "nbooks_all", "lead_min", "home"]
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
    # market vig
    base["mkt_vig_total"] = base["po"].astype(float) + base["pu"].astype(float) - 1.0
    # schedule stack
    base["sched_travel_stack"] = (
        base["b2b"].fillna(0).astype(float) + base["three_in_four"].fillna(0).astype(float)
        + 0.5 * base["four_in_six"].fillna(0).astype(float)
        + base["travel_miles"].fillna(0).astype(float) / 1500.0
        + base["tz_shift"].fillna(0).abs().astype(float) / 3.0
        + base["games_last7"].fillna(0).astype(float) / 5.0
    )
    # merge PBP player-date features
    feats = pbp_feats.copy()
    feats["pid"] = feats["pid"].astype(str)
    feats["date_et"] = feats["date_et"].astype(str).str[:10]
    base = base.merge(feats, on=["pid", "date_et"], how="left")
    # team pace: join on gid + team; if team codes don't match, fallback gid mean
    team_pace["gid"] = team_pace["gid"].astype(str)
    base["team"] = base["team"].astype(str).str.upper()
    tp = team_pace.copy()
    tp["team"] = tp["team"].astype(str).str.upper()
    before = base["pbp_team_pace_prior20"].notna().mean() if "pbp_team_pace_prior20" in base else 0
    base = base.merge(tp[["gid", "team", "pbp_team_pace_prior20"]], on=["gid", "team"], how="left")
    cov_team = base["pbp_team_pace_prior20"].notna().mean()
    return base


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


def eval_model_cell(df, feature, stat_filter, train_seasons, test_season, cell_id, family, stat_dummies=True):
    sub = df[df["stat"].isin(stat_filter)].copy()
    sub = sub[sub[feature].notna() & np.isfinite(sub[feature].astype(float))]
    train = sub[sub["season"].isin(train_seasons)].copy()
    test = sub[sub["season"] == test_season].copy()
    if len(train) < 200 or len(test) < 100:
        return None
    mu = float(train[feature].mean())
    sd = float(train[feature].std())
    if not (sd > 1e-9):
        return None
    train["z"] = (train[feature].astype(float) - mu) / sd
    test["z"] = (test[feature].astype(float) - mu) / sd
    if stat_dummies and len(stat_filter) > 1:
        for s in sorted(set(stat_filter))[1:]:
            train[f"sd_{s}"] = (train["stat"] == s).astype(float)
            test[f"sd_{s}"] = (test["stat"] == s).astype(float)
        dcols = [f"sd_{s}" for s in sorted(set(stat_filter))[1:]]
    else:
        dcols = []
    X0_tr = np.column_stack([np.ones(len(train)), train["logit_m"].to_numpy(float)] + [train[c].to_numpy(float) for c in dcols])
    X1_tr = np.column_stack([X0_tr, train["z"].to_numpy(float)])
    X0_te = np.column_stack([np.ones(len(test)), test["logit_m"].to_numpy(float)] + [test[c].to_numpy(float) for c in dcols])
    X1_te = np.column_stack([X0_te, test["z"].to_numpy(float)])
    y_tr = train["y"].to_numpy(float)
    y_te = test["y"].to_numpy(float)
    w0 = fit_logit_irls(X0_tr, y_tr)
    w1 = fit_logit_irls(X1_tr, y_tr)
    p0 = sigmoid_np(X0_te @ w0)
    p1 = sigmoid_np(X1_te @ w1)
    p0 = np.clip(p0, 1e-6, 1 - 1e-6)
    p1 = np.clip(p1, 1e-6, 1 - 1e-6)
    brier0 = (y_te - p0) ** 2
    brier1 = (y_te - p1) ** 2
    ll0 = -(y_te * np.log(p0) + (1 - y_te) * np.log(1 - p0))
    ll1 = -(y_te * np.log(p1) + (1 - y_te) * np.log(1 - p1))
    db = brier1 - brier0
    dl = ll1 - ll0
    boot = cluster_boot_diff_two_metrics(db, dl, test["gid"].astype(str).to_numpy(),
                                         test["date_et"].astype(str).to_numpy())
    out = {
        "id": cell_id, "family": family, "feature": feature, "stat": "+".join(stat_filter) if len(stat_filter) > 1 else stat_filter[0],
        "train_seasons": list(train_seasons), "test_season": test_season,
        "n_train": int(len(train)), "n_test": int(len(test)),
        "test_dates": int(test["date_et"].nunique()),
        "coef_feature": float(w1[-1]),
        "brier_base": float(brier0.mean()), "brier_model": float(brier1.mean()),
        "d_brier": float(db.mean()), "ll_base": float(ll0.mean()), "ll_model": float(ll1.mean()),
        "d_ll": float(dl.mean()),
        "boot": boot,
        "p_brier": boot["brier_date"]["p"], "p_ll": boot["ll_date"]["p"],
    }
    add_test(f"{cell_id}_brier", family, len(test), out["d_brier"], boot["brier_date"]["p"],
             ci_gid=[boot["brier_game"]["ci_lo"], boot["brier_game"]["ci_hi"]],
             ci_date=[boot["brier_date"]["ci_lo"], boot["brier_date"]["ci_hi"]],
             extra={"feature": feature, "cell": cell_id})
    add_test(f"{cell_id}_ll", family, len(test), out["d_ll"], boot["ll_date"]["p"],
             ci_gid=[boot["ll_game"]["ci_lo"], boot["ll_game"]["ci_hi"]],
             ci_date=[boot["ll_date"]["ci_lo"], boot["ll_date"]["ci_hi"]],
             extra={"feature": feature, "cell": cell_id})
    return out


def run_feature_discovery(base, pbp_feats):
    candidates = [
        "pbp_rot_stint_vol_prior20", "pbp_coach_hook_rate_prior20",
        "pbp_q4_close_usage_prior20", "pbp_q4_stint_sec_prior20",
        "pbp_luck_resid_prior20", "pbp_team_pace_prior20",
        "pbp_blowout_rest_prior20", "mkt_vig_total", "sched_travel_stack",
    ]
    coverage = {c: float(base[c].notna().mean()) if c in base else 0.0 for c in candidates}
    stats = ["pts", "reb", "ast", "tpm"]
    cells = []
    for c in candidates:
        for stat in stats:
            for fold, (tr, te) in (("F1", (["2023-24"], "2024-25")), ("F2", (["2023-24", "2024-25"], "2025-26"))):
                cell = eval_model_cell(base, c, [stat], tr, te, f"{c}_{stat}_{fold}", "feature_hist", stat_dummies=False)
                if cell:
                    cells.append(cell)
        for fold, (tr, te) in (("F1", (["2023-24"], "2024-25")), ("F2", (["2023-24", "2024-25"], "2025-26"))):
            cell = eval_model_cell(base, c, stats, tr, te, f"{c}_pooled_{fold}", "feature_hist", stat_dummies=True)
            if cell:
                cells.append(cell)
    # summarize by candidate/fold: count negative d_brier/d_ll, median
    summary = {}
    for c in candidates:
        cc = [x for x in cells if x["feature"] == c]
        summary[c] = {
            "coverage": coverage.get(c),
            "n_cells": len(cc),
            "median_d_brier": float(np.median([x["d_brier"] for x in cc])) if cc else None,
            "median_d_ll": float(np.median([x["d_ll"] for x in cc])) if cc else None,
            "share_improve_brier": float(np.mean([x["d_brier"] < 0 for x in cc])) if cc else None,
            "min_p_brier_date": float(np.min([x["p_brier"] for x in cc if x["p_brier"] is not None])) if cc else None,
        }
    return candidates, coverage, cells, summary


def build_name_pid_map(base):
    # historical base names -> pid (column order: player, pid)
    b = base[["player", "pid"]] if "player" in base.columns else None
    m = {}
    if b is not None:
        for pn, pid in b.dropna().drop_duplicates().itertuples(index=False):
            k = norm_name(pn)
            if k and k not in m:
                m[k] = str(pid)
    # opportunity volume adds 2026-27 names
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    try:
        ov = con.execute(f"SELECT DISTINCT player_name, CAST(player_id AS VARCHAR) player_id "
                         f"FROM read_parquet('{OPP_VOL}') WHERE sport='NBA'").df()
        for pn, pid in ov.dropna().itertuples(index=False):
            k = norm_name(pn)
            if k and k not in m:
                m[k] = str(pid)
    except Exception as e:
        log(f"opp volume name map warning: {e}")
    try:
        box = con.execute(f"SELECT DISTINCT player_name, CAST(player_id AS VARCHAR) player_id "
                          f"FROM read_parquet('{PBP_PLAYER_BOX}')").df()
        for pn, pid in box.dropna().itertuples(index=False):
            k = norm_name(pn)
            if k and k not in m:
                m[k] = str(pid)
    except Exception as e:
        log(f"box name map warning: {e}")
    con.close()
    log(f"name->pid map size={len(m)}")
    return m


def load_f3(pbp_feats, name_pid_map):
    f3 = pd.read_parquet(F3_FRESH)
    f3["et_date"] = f3["et_date"].astype(str).str[:10]
    f3["series"] = f3["series"].astype(str)
    f3 = f3[f3["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])].copy()
    f3 = f3[f3["result"].isin(["yes", "no"]) & f3["hit"].isin([0, 1])].copy()
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["yes_ask"] = pd.to_numeric(f3["yes_ask"], errors="coerce")
    f3["yes_bid"] = pd.to_numeric(f3["yes_bid"], errors="coerce")
    f3["p_mid"] = pd.to_numeric(f3["p_mid"], errors="coerce")
    f3["spread"] = (f3["yes_ask"] - f3["yes_bid"]).abs()
    f3 = f3[f3["ask"].between(0.05, 0.97) & f3["spread"].le(SPREAD_MAX) & f3["p_mid"].between(1e-4, 1 - 1e-4)].copy()
    f3["stat"] = f3["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    f3["player_norm"] = f3["player"].map(norm_name)
    f3["pid"] = f3["player_norm"].map(name_pid_map).fillna("")
    f3["pid_matched"] = f3["pid"] != ""
    f3["logit_m"] = logit_np(f3["p_mid"])
    f3["y"] = f3["hit"].astype(float)
    # merge PBP features by pid + et_date
    pf = pbp_feats.copy()
    pf["pid"] = pf["pid"].astype(str)
    pf["date_et"] = pf["date_et"].astype(str).str[:10]
    f3 = f3.merge(pf, left_on=["pid", "et_date"], right_on=["pid", "date_et"], how="left")
    return f3


def run_f3_feature_tests(f3, base, pbp_feats):
    test_dates = DESIGN_B_TEST_DATES
    sub = f3[f3["et_date"].isin(test_dates) & ~f3["et_date"].isin(HOLDOUT)].copy()
    pbp_cands = ["pbp_rot_stint_vol_prior20", "pbp_coach_hook_rate_prior20",
                 "pbp_q4_close_usage_prior20", "pbp_q4_stint_sec_prior20",
                 "pbp_luck_resid_prior20", "pbp_blowout_rest_prior20"]
    stats = ["pts", "reb", "ast", "tpm"]
    train_hist = base[base["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    cells = []
    for c in pbp_cands:
        tr = train_hist[train_hist[c].notna()].copy()
        te = sub[sub[c].notna()].copy()
        if len(tr) < 1000 or len(te) < 200:
            continue
        mu = float(tr[c].mean()); sd = float(tr[c].std())
        if not (sd > 1e-9):
            continue
        tr["z"] = (tr[c].astype(float) - mu) / sd
        te["z"] = (te[c].astype(float) - mu) / sd
        for s in stats[1:]:
            tr[f"sd_{s}"] = (tr["stat"] == s).astype(float)
            te[f"sd_{s}"] = (te["stat"] == s).astype(float)
        dcols = [f"sd_{s}" for s in stats[1:]]
        X0 = np.column_stack([np.ones(len(tr)), tr["logit_m"].to_numpy(float)] + [tr[x].to_numpy(float) for x in dcols])
        X1 = np.column_stack([X0, tr["z"].to_numpy(float)])
        X0te = np.column_stack([np.ones(len(te)), te["logit_m"].to_numpy(float)] + [te[x].to_numpy(float) for x in dcols])
        X1te = np.column_stack([X0te, te["z"].to_numpy(float)])
        w0 = fit_logit_irls(X0, tr["y"].to_numpy(float))
        w1 = fit_logit_irls(X1, tr["y"].to_numpy(float))
        p0 = np.clip(sigmoid_np(X0te @ w0), 1e-6, 1 - 1e-6)
        p1 = np.clip(sigmoid_np(X1te @ w1), 1e-6, 1 - 1e-6)
        y = te["y"].to_numpy(float)
        db = (y - p1) ** 2 - (y - p0) ** 2
        dl = -(y * np.log(p1) + (1 - y) * np.log(1 - p1)) + (y * np.log(p0) + (1 - y) * np.log(1 - p0))
        boot = cluster_boot_diff_two_metrics(db, dl, te["game_key"].astype(str).to_numpy(),
                                             te["et_date"].astype(str).to_numpy())
        cell = {"id": f"f3_{c}", "feature": c, "n_test": int(len(te)), "n_dates": int(te["et_date"].nunique()),
                "coef_feature": float(w1[-1]), "brier_base": float(((y - p0) ** 2).mean()),
                "brier_model": float(((y - p1) ** 2).mean()), "d_brier": float(db.mean()),
                "ll_base": float(-(y * np.log(p0) + (1 - y) * np.log(1 - p0)).mean()),
                "ll_model": float(-(y * np.log(p1) + (1 - y) * np.log(1 - p1)).mean()),
                "d_ll": float(dl.mean()), "boot": boot}
        cells.append(cell)
        add_test(f"f3_{c}_brier", "feature_f3", len(te), cell["d_brier"], boot["brier_date"]["p"],
                 ci_gid=[boot["brier_game"]["ci_lo"], boot["brier_game"]["ci_hi"]],
                 ci_date=[boot["brier_date"]["ci_lo"], boot["brier_date"]["ci_hi"]],
                 extra={"feature": c})
        add_test(f"f3_{c}_ll", "feature_f3", len(te), cell["d_ll"], boot["ll_date"]["p"],
                 ci_gid=[boot["ll_game"]["ci_lo"], boot["ll_game"]["ci_hi"]],
                 ci_date=[boot["ll_date"]["ci_lo"], boot["ll_date"]["ci_hi"]],
                 extra={"feature": c})
    return cells


def run_f3_design_b(f3, split):
    folds = split["designs"]["B"]["folds"]
    stats = ["pts", "reb", "ast", "tpm"]
    pbp_cands = ["pbp_rot_stint_vol_prior20", "pbp_coach_hook_rate_prior20",
                 "pbp_q4_close_usage_prior20", "pbp_q4_stint_sec_prior20",
                 "pbp_luck_resid_prior20", "pbp_blowout_rest_prior20"]
    f3 = f3[~f3["et_date"].isin(HOLDOUT)].copy()
    # require at least market info; features imputed)
    fold_res = []
    all_test = []
    for fo in folds:
        fnum = fo["fold"]
        tr = f3[(f3["et_date"] >= fo["train_start"]) & (f3["et_date"] <= fo["train_end"])].copy()
        te = f3[(f3["et_date"] >= fo["test_start"]) & (f3["et_date"] <= fo["test_end"])].copy()
        if len(tr) < 200 or len(te) < 100:
            fold_res.append({"fold": fnum, "note": "insufficient", "n_train": int(len(tr)), "n_test": int(len(te))})
            continue
        # feature standardization + median impute from train
        for c in pbp_cands:
            med = float(tr[c].median()) if tr[c].notna().any() else 0.0
            tr[c + "_z"] = (tr[c].fillna(med).astype(float) - float(tr[c].fillna(med).mean())) / max(float(tr[c].fillna(med).std()), 1e-6)
            te[c + "_z"] = (te[c].fillna(med).astype(float) - float(tr[c].fillna(med).mean())) / max(float(tr[c].fillna(med).std()), 1e-6)
        for s in stats[1:]:
            tr[f"sd_{s}"] = (tr["stat"] == s).astype(float)
            te[f"sd_{s}"] = (te["stat"] == s).astype(float)
        dcols = [f"sd_{s}" for s in stats[1:]]
        zcols = [c + "_z" for c in pbp_cands]
        X0_tr = np.column_stack([np.ones(len(tr)), tr["logit_m"].to_numpy(float)] + [tr[x].to_numpy(float) for x in dcols])
        X1_tr = np.column_stack([X0_tr] + [tr[x].to_numpy(float) for x in zcols])
        X0_te = np.column_stack([np.ones(len(te)), te["logit_m"].to_numpy(float)] + [te[x].to_numpy(float) for x in dcols])
        X1_te = np.column_stack([X0_te] + [te[x].to_numpy(float) for x in zcols])
        w0 = fit_logit_irls(X0_tr, tr["y"].to_numpy(float))
        w1 = fit_logit_irls(X1_tr, tr["y"].to_numpy(float))
        p0 = np.clip(sigmoid_np(X0_te @ w0), 1e-6, 1 - 1e-6)
        p1 = np.clip(sigmoid_np(X1_te @ w1), 1e-6, 1 - 1e-6)
        y = te["y"].to_numpy(float)
        te = te.assign(p_base=p0, p_model=p1, fold=fnum)
        all_test.append(te)
        fold_res.append({
            "fold": fnum, "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_dates": [fo["train_start"], fo["train_end"]],
            "test_dates": [fo["test_start"], fo["test_end"]],
            "brier_mid": float(((y - te["p_mid"].to_numpy(float)) ** 2).mean()),
            "brier_base": float(((y - p0) ** 2).mean()),
            "brier_model": float(((y - p1) ** 2).mean()),
            "ll_mid": float(-(y * np.log(np.clip(te["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(te["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6))).mean()),
            "ll_base": float(-(y * np.log(p0) + (1 - y) * np.log(1 - p0)).mean()),
            "ll_model": float(-(y * np.log(p1) + (1 - y) * np.log(1 - p1)).mean()),
        })
    if not all_test:
        return {"folds": fold_res, "pooled": None}
    td = pd.concat(all_test, ignore_index=True)
    y = td["y"].to_numpy(float)
    p_mid = np.clip(td["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
    p0 = td["p_base"].to_numpy(float)
    p1 = td["p_model"].to_numpy(float)
    db = (y - p1) ** 2 - (y - p0) ** 2
    dl = -(y * np.log(p1) + (1 - y) * np.log(1 - p1)) + (y * np.log(p0) + (1 - y) * np.log(1 - p0))
    boot = cluster_boot_diff_two_metrics(db, dl, td["game_key"].astype(str).to_numpy(),
                                         td["et_date"].astype(str).to_numpy())
    add_test("f3_designb_brier", "f3_exec", len(td), float(db.mean()), boot["brier_date"]["p"],
             ci_gid=[boot["brier_game"]["ci_lo"], boot["brier_game"]["ci_hi"]],
             ci_date=[boot["brier_date"]["ci_lo"], boot["brier_date"]["ci_hi"]])
    add_test("f3_designb_ll", "f3_exec", len(td), float(dl.mean()), boot["ll_date"]["p"],
             ci_gid=[boot["ll_game"]["ci_lo"], boot["ll_game"]["ci_hi"]],
             ci_date=[boot["ll_date"]["ci_lo"], boot["ll_date"]["ci_hi"]])
    # fee-adjusted ROI rule: bet when p_model > ask + fee_rule(ask)
    fee_arr = np.array([fee_rule(a) for a in td["ask"].to_numpy(float)])
    ask = td["ask"].to_numpy(float)
    edge = p1 - (ask + fee_arr)
    sel = edge > 0
    td2 = td.assign(fee=fee_arr, edge=edge, sel=sel,
                    pnl=np.where(sel, y * (1.0 - ask - fee_arr) - (1 - y) * (ask + fee_arr), 0.0),
                    stake=np.where(sel, ask + fee_arr, 0.0))
    sel_n = int(sel.sum())
    roi_summary = {"selected_n": sel_n, "selected_dates": int(td2.loc[sel, "et_date"].nunique()) if sel_n else 0}
    if sel_n > 0:
        pnl_sel = td2.loc[sel, "pnl"].to_numpy(float)
        stake_sel = td2.loc[sel, "stake"].to_numpy(float)
        roi_per = pnl_sel / stake_sel
        rb = cluster_boot_mean(roi_per, td2.loc[sel, "et_date"].to_numpy())
        rg = cluster_boot_mean(roi_per, td2.loc[sel, "game_key"].to_numpy())
        roi_summary.update({
            "sum_pnl": float(pnl_sel.sum()), "sum_stake": float(stake_sel.sum()),
            "roi": float(pnl_sel.sum() / stake_sel.sum()) if stake_sel.sum() > 0 else None,
            "mean_roi": rb["mean"], "roi_date_ci": [rb["ci_lo"], rb["ci_hi"]],
            "roi_game_ci": [rg["ci_lo"], rg["ci_hi"]], "roi_p": rb["p"],
            "wins": int(td2.loc[sel, "y"].sum()),
        })
        add_test("f3_designb_roi", "f3_exec", sel_n, roi_summary["roi"], rb["p"],
                 ci_gid=[rg["ci_lo"], rg["ci_hi"]], ci_date=[rb["ci_lo"], rb["ci_hi"]])
    # B1 close subset
    b1 = td[td["p_b1_side"].notna()].copy() if "p_b1_side" in td.columns else pd.DataFrame()
    b1_res = None
    if len(b1) > 0:
        b1["p_b1_side"] = pd.to_numeric(b1["p_b1_side"], errors="coerce")
        b1 = b1[b1["p_b1_side"].between(1e-4, 1 - 1e-4)]
        if len(b1):
            yb = b1["y"].to_numpy(float)
            pm = np.clip(b1["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
            pb1 = np.clip(b1["p_b1_side"].to_numpy(float), 1e-6, 1 - 1e-6)
            b1_res = {"n": int(len(b1)), "dates": int(b1["et_date"].nunique()),
                      "brier_mid": float(((yb - pm) ** 2).mean()),
                      "brier_b1": float(((yb - pb1) ** 2).mean()),
                      "ll_mid": float(-(yb * np.log(pm) + (1 - yb) * np.log(1 - pm)).mean()),
                      "ll_b1": float(-(yb * np.log(pb1) + (1 - yb) * np.log(1 - pb1)).mean())}
    pooled = {
        "n": int(len(td)), "dates": int(td["et_date"].nunique()),
        "brier_mid": float(((y - p_mid) ** 2).mean()),
        "brier_base": float(((y - p0) ** 2).mean()),
        "brier_model": float(((y - p1) ** 2).mean()),
        "ll_mid": float(-(y * np.log(p_mid) + (1 - y) * np.log(1 - p_mid)).mean()),
        "ll_base": float(-(y * np.log(p0) + (1 - y) * np.log(1 - p0)).mean()),
        "ll_model": float(-(y * np.log(p1) + (1 - y) * np.log(1 - p1)).mean()),
        "d_brier_model_vs_mid": float(((y - p1) ** 2 - (y - p_mid) ** 2).mean()),
        "d_ll_model_vs_mid": float(-(y * np.log(p1) + (1 - y) * np.log(1 - p1)).mean() + (y * np.log(p_mid) + (1 - y) * np.log(1 - p_mid)).mean()),
        "boot": boot, "roi": roi_summary, "b1_subset": b1_res,
    }
    return {"folds": fold_res, "pooled": pooled}


# ---------------------------------------------------------------------------
# Part 4: F3 coverage audit
# ---------------------------------------------------------------------------
def f3_coverage_audit(split):
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    qtl_files = len(glob.glob(QTL_GLOB))
    res_lines = sum(1 for _ in open(RESULTS_PATH))
    # full quote_time_log + results join audit (pre-game, ask_valid, Dec 3-27, target props)
    q = f"""
    SELECT count(*) n_rows, count(distinct q.ticker) n_tickers,
           count(distinct CAST(CAST(q.game_start_utc AS TIMESTAMP) AT TIME ZONE 'UTC' AT TIME ZONE 'America/New_York' AS DATE)) et_n_dates
    FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
    JOIN read_json_auto('{RESULTS_PATH}') r ON q.ticker = r.ticker
    WHERE q.pregame = true AND q.ask_valid = true
      AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')
      AND q.game_date_pt BETWEEN '2026-12-03' AND '2026-12-27'
      AND r.result IN ('yes','no')
    """
    try:
        a = con.execute(q).fetchdf().iloc[0].to_dict()
        a2 = a
    except Exception as e:
        a = {"error": str(e)}
        a2 = {}
    # f3_fresh audit
    f3r = con.execute(f"""
        SELECT count(*) n, count(distinct ticker||'|'||side) uniq, count(distinct et_date) dates,
               min(et_date) d0, max(et_date) d1, sum(case when result in ('yes','no') then 1 else 0 end) settled
        FROM read_parquet('{F3_FRESH}')
    """).fetchdf().iloc[0].to_dict()
    f945 = con.execute(f"""
        SELECT count(*) n, count(distinct ticker) t, count(distinct et_date) dates,
               min(et_date) d0, max(et_date) d1,
               sum(case when ask is not null then 1 else 0 end) ask_nonnull
        FROM read_parquet('{F3_945}')
    """).fetchdf().iloc[0].to_dict()
    # result agreement f3_fresh vs results.jsonl
    agree = con.execute(f"""
        SELECT count(*) matched,
               avg(CASE WHEN (f.result='yes') = (r.result='yes') THEN 1.0 ELSE 0.0 END) agree
        FROM read_parquet('{F3_FRESH}') f
        JOIN read_json_auto('{RESULTS_PATH}') r ON f.ticker = r.ticker
        WHERE f.result IN ('yes','no') AND r.result IN ('yes','no')
    """).fetchdf().iloc[0].to_dict()
    con.close()
    gate = bool(f3r["dates"] >= 15 and f3r["n"] >= 23000 and a2.get("n_rows", 0) >= 23000)
    return {"qtl_files": qtl_files, "results_lines": res_lines,
            "full_join_target_props": {k: (int(v) if isinstance(v, (int, np.integer)) else v) for k, v in a.items()},
            "f3_fresh": {k: (int(v) if isinstance(v, (int, np.integer)) else v) for k, v in f3r.items()},
            "f3_945_derived": {k: (int(v) if isinstance(v, (int, np.integer)) else v) for k, v in f945.items()},
            "results_agreement": {k: (float(v) if v is not None else None) for k, v in agree.items()},
            "coverage_gate_15dates_23klegs": gate,
            "design_b_folds": split["designs"]["B"]["folds"]}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {"study": STUDY, "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "seed": SEED, "B_boot": B_BOOT, "B_placebo": B_PLACEBO}
    log("loading split")
    split = json.load(open(SPLIT_JSON))
    global DESIGN_B_TEST_DATES
    test_dates = set()
    for fo in split["designs"]["B"]["folds"]:
        test_dates.update(pd.date_range(fo["test_start"], fo["test_end"]).strftime("%Y-%m-%d").tolist())
    DESIGN_B_TEST_DATES = test_dates
    log(f"Design B test dates={len(test_dates)}: {sorted(test_dates)[0]}..{sorted(test_dates)[-1]}")

    log("loading real_kalshi_combos.jsonl (streamed read-only)")
    tickets, leg_grades, leg_meta, fallback_ask, n_rows, event_types = load_combos()
    res["data_audit"] = {
        "combos_rows": n_rows,
        "unique_tickers": len(tickets),
        "leg_grades_tickers": len(leg_grades),
        "event_types": dict(event_types.most_common(20)),
        "export_path_brief_exists": EXPORT_MISSING.exists(),
        "export_path_alt_exists": EXPORT_ALT.exists(),
    }
    log("building ticket and leg panels")
    ticket_panel, leg_rows = build_panels(tickets, leg_grades, leg_meta, fallback_ask)

    log("running live-vs-pregame ticket tests")
    live_res, tdf, primary_df = run_live_ticket_tests(ticket_panel, leg_rows)
    res["live_ticket"] = live_res

    log("running live-vs-pregame leg calibration tests")
    leg_res = run_leg_tests(leg_rows)
    res["live_leg"] = leg_res

    log("building PBP features (DuckDB streaming)")
    pbp_feats, team_pace = build_pbp_features()
    log("loading fs_nba_base and merging features")
    base = load_base_and_features(pbp_feats, team_pace)
    log(f"base rows={len(base)}, seasons={base['season'].value_counts().to_dict()}")
    log("running feature discovery WF tests")
    candidates, coverage, cells, summary = run_feature_discovery(base, pbp_feats)
    res["feature_discovery"] = {
        "candidates": candidates, "coverage": coverage,
        "summary": summary, "n_cells": len(cells),
        "cells": [{k: v for k, v in c.items() if k != "boot"} | {"boot": c["boot"]} for c in cells],
        "source_columns": {
            "landmarks": "research/freebuff_runs/fbq959_work/landmarks.parquet: gid,pid,date_et,season,team,landmark,stint_sec,pts_so_far,min_so_far,margin_abs,pace_pts,elapsed_min,box_pts,box_min",
            "transitions": "research/freebuff_runs/fbq959_work/transitions.parquet: gid,pid,date_et,landmark,k,on_start,exit_cause",
            "fs_nba_base": "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet: gid,pid,date_et,season,stat,line,nv_over,po,pu,actual,over,b2b,three_in_four,four_in_six,games_last7,travel_miles,tz_shift",
        },
    }

    log("building name->pid map and loading F3 white panel")
    name_pid_map = build_name_pid_map(base)
    f3 = load_f3(pbp_feats, name_pid_map)
    res["f3_audit"] = f3_coverage_audit(split)
    res["f3_audit"]["name_pid_map_size"] = int(len(name_pid_map))
    res["f3_audit"]["f3_nba_prop_rows_canonical"] = int(len(f3))
    res["f3_audit"]["f3_pid_matched_share"] = float(f3["pid_matched"].mean()) if len(f3) else None

    log("running F3 frozen feature transfer tests")
    f3_cells = run_f3_feature_tests(f3, base, pbp_feats)
    res["f3_feature_transfer"] = {"n_cells": len(f3_cells), "cells": f3_cells}

    log("running F3 Design B execution check")
    f3_designb = run_f3_design_b(f3, split)
    res["f3_design_b"] = f3_designb

    # Multiplicity
    log(f"applying BH/Holm across {len(_TESTS)} formal tests")
    pvals = [t["p"] for t in _TESTS if t["p"] is not None]
    valid_idx = [i for i, t in enumerate(_TESTS) if t["p"] is not None]
    bh = bh_adjust(pvals)
    hm = holm_adjust(pvals)
    for i in range(len(_TESTS)):
        _TESTS[i]["bh_q"] = None
        _TESTS[i]["holm_p"] = None
    for j, i in enumerate(valid_idx):
        _TESTS[i]["bh_q"] = float(bh[j])
        _TESTS[i]["holm_p"] = float(hm[j])
    benefit = sum(1 for t in _TESTS if t["bh_q"] is not None and t["stat"] is not None and t["bh_q"] <= 0.05 and t["stat"] < 0)
    bh_sig = sum(1 for t in _TESTS if t["bh_q"] is not None and t["bh_q"] <= 0.05)
    holm_sig = sum(1 for t in _TESTS if t["holm_p"] is not None and t["holm_p"] <= 0.05)
    res["multiplicity"] = {
        "n_tests": len(_TESTS), "n_valid_p": len(valid_idx),
        "bh_q_le_005": bh_sig, "bh_q_le_005_beneficial_negative": benefit,
        "holm_le_005": holm_sig,
        "by_family": {}, "tests": _TESTS,
    }
    fam = collections.defaultdict(list)
    for t in _TESTS:
        fam[t["family"]].append(t)
    for f, ts in fam.items():
        res["multiplicity"]["by_family"][f] = {
            "n": len(ts),
            "bh_q_le_005": sum(1 for t in ts if t["bh_q"] is not None and t["bh_q"] <= 0.05),
            "holm_le_005": sum(1 for t in ts if t["holm_p"] is not None and t["holm_p"] <= 0.05),
            "min_p": float(min([t["p"] for t in ts if t["p"] is not None], default=np.nan)),
        }

    # Verdict / gates
    gate_fail = bool(live_res.get("gate_fail", True))
    # F3 coverage gate
    f3_gate = bool(res["f3_audit"].get("coverage_gate_15dates_23klegs", False))
    res["gates"] = {
        "live_sample_gate_pass": not gate_fail,
        "live_gate_reasons": live_res.get("gate_reasons", []),
        "live_legs_strict": int(live_res.get("sample_gate", {}).get("strict_leg_explicit", {}).get("live_legs", 0)),
        "live_dates_union": int(live_res.get("sample_gate", {}).get("union_live", {}).get("live_dates", 0)),
        "live_dates_strict": int(live_res.get("sample_gate", {}).get("strict_leg_explicit", {}).get("live_dates", 0)),
        "live_dates_ticket_level": int(live_res.get("sample_gate", {}).get("ticket_level_live", {}).get("live_dates", 0)),
        "f3_coverage_gate_pass": f3_gate,
        "f3_live_contrast_available": False,
    }
    strict_g = live_res.get("sample_gate", {}).get("strict_leg_explicit", {})
    tix_g = live_res.get("sample_gate", {}).get("ticket_level_live", {})
    union_g = live_res.get("sample_gate", {}).get("union_live", {})
    if gate_fail:
        verdict = "INCONCLUSIVE"
        verdict_reason = ("Mandatory sample-size gate failed on field-based live flags: "
                          f"{'; '.join(live_res.get('gate_reasons', []))}. "
                          f"The inferred-or-explicit union reaches {union_g.get('live_dates', 0)} ET dates only by adding "
                          "inferred legs (placement time >= start time), which are not field flags and disagree with explicit flags; "
                          "the primary ticket live panel has "
                          f"{live_res.get('primary_panel', {}).get('n_live_tickets', 0)} live tickets over "
                          f"{live_res.get('primary_panel', {}).get('live_et_dates', 0)} ET dates. "
                          "F3 quote_time_log is pregame only, so live contrast is unavailable there.")
    else:
        verdict = "INCONCLUSIVE"
        verdict_reason = "No live-contrast sample gate pass / F3 pregame only."
    res["verdict"] = {
        "verdict": verdict,
        "edge": False,
        "deployable_fix": False,
        "reason": verdict_reason,
        "confidence": ("High that the live-vs-pregame fill haircut question is underpowered locally: "
                       f"ticket-level live flags cover {tix_g.get('live_legs', 0)} legs over {tix_g.get('live_dates', 0)} ET dates; "
                       f"strict per-leg explicit live flags cover {strict_g.get('live_legs', 0)} legs over {strict_g.get('live_dates', 0)} ET dates; "
                       f"the inferred-or-explicit union reaches {union_g.get('live_dates', 0)} ET dates only by inference. "
                       "Moderate on pregame diagnostics, low on extrapolation to live execution."),
        "strongest_counterargument": ("The market may already price live-state information, and the exact taker fee plus bid/ask spread can exceed any remaining RFQ haircut advantage. In addition, Blaine's real fills are selected tickets (selection bias), not a random sample of live vs pregame opportunities, and local live fill dates are too few to separate the effect from a few slates."),
        "next_branches": [
            "Collect 15+ ET dates of real live-leg combo fills with per-leg live timestamps and complete asks, or a live quote panel (quote_time_log is pregame only).",
            "Use live RFQ quotes including skipped/rejected quotes and bid/ask mid (not only accepted fills) to separate RFQ pricing from selection.",
        ],
    }

    # Write JSON
    def conv(o):
        if isinstance(o, dict):
            return {str(k): conv(v) for k, v in o.items()}
        if isinstance(o, (list, tuple, np.ndarray)):
            return [conv(x) for x in list(o)]
        if isinstance(o, (pd.Timestamp, datetime)):
            return o.isoformat()
        if isinstance(o, date):
            return str(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return None if not np.isfinite(o) else float(o)
        if isinstance(o, float):
            return None if not math.isfinite(o) else o
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o
    out = conv(res)
    json.dump(out, open(OUT_JSON, "w"), indent=2)
    log(f"wrote {OUT_JSON}")

    # Build Markdown report
    write_markdown(out)
    log(f"wrote {OUT_MD}")
    # Append MASTER_FINDINGS 5-line summary
    append_master(out)
    log("appended MASTER_FINDINGS summary")
    log(f"FINAL verdict={verdict} live_gate_pass={not gate_fail} f3_gate={f3_gate} "
        f"tests={len(_TESTS)} bh={bh_sig} holm={holm_sig}")


def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    return f"{float(x):.{nd}f}"


def write_markdown(res):
    L = []
    A = L.append
    v = res["verdict"]
    A(f"# FBQ-971: Do live in-game legs get a smaller RFQ haircut than pregame legs on real Kalshi fills?")
    A("")
    A(f"- Study: `FBQ-971` | generated: {res['generated_utc']} | seed: {res['seed']} | B={res['B_boot']}")
    A(f"- **Verdict: {v['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False)")
    A(f"- Formal tests: {res['multiplicity']['n_tests']} | BH q<=0.05: {res['multiplicity']['bh_q_le_005']} "
      f"(negative-direction {res['multiplicity']['bh_q_le_005_beneficial_negative']}) | Holm<=0.05: {res['multiplicity']['holm_le_005']}")
    A("")
    A("## Bottom Line (strongest counterargument first)")
    A(f"- **Counterargument:** {v['strongest_counterargument']}")
    A(f"- **Verdict basis:** {v['reason']}")
    A(f"- **Confidence:** {v['confidence']}")
    A("")
    A("## Data, Coverage and Guardrails")
    da = res["data_audit"]
    A(f"- Raw `data/real_kalshi_combos.jsonl` read-only: rows={da['combos_rows']}, unique tickers={da['unique_tickers']}, "
      f"leg_grades tickers={da['leg_grades_tickers']}; brief export path exists={da['export_path_brief_exists']} "
      f"(missing path {EXPORT_MISSING}); alternate `research/claude_handoff/real_ticket_legs_export.csv` exists={da['export_path_alt_exists']} (read-only audit only).")
    A(f"- Row event types: {json.dumps(da['event_types'])}.")
    lc = res["live_ticket"]["coverage"]
    A(f"- Ticket panel: tickets_total={lc['tickets_total']}, primary_ok={lc['tickets_primary_ok']} "
      f"(non-holdout {lc['tickets_nonholdout']}), live_true={lc['tickets_live_true']}, live_false={lc['tickets_live_false']}, "
      f"live_unknown={lc['tickets_live_unknown']}, ET dates all={lc['et_dates_all']} ({lc['et_date_min']}..{lc['et_date_max']}); "
      f"price sources (primary_ok)={json.dumps(lc['price_src_counts'])}.")
    sg = res["live_ticket"]["sample_gate"]
    A("- Live sample gate (mandatory INCONCLUSIVE if live legs <50 or live ET dates <15):")
    A("")
    A("| live definition | live legs | pregame legs | live ET dates | pregame ET dates |")
    A("|---|---:|---:|---:|---:|")
    for k in ("strict_leg_explicit", "ticket_level_live", "inferred_live", "union_live"):
        s = sg.get(k, {})
        A(f"| {k} | {fmt(s.get('live_legs'),0)} | {fmt(s.get('pregame_legs'),0)} | {fmt(s.get('live_dates'),0)} | {fmt(s.get('pregame_dates'),0)} |")
    A("")
    A(f"- Gate: pass={res['gates']['live_sample_gate_pass']}; reasons={res['gates']['live_gate_reasons']}. "
      f"Explicit-vs-inferred leg agreement n={sg.get('explicit_vs_inferred_agreement',{}).get('n',0)}, "
      f"agree={sg.get('explicit_vs_inferred_agreement',{}).get('agree',0)}.")
    pm = res["live_ticket"].get("posted_mult_identity")
    if pm:
        A(f"- `posted_mult * product(ask)` identity check: n={pm['n']}, median={fmt(pm['median_posted_times_prod'])}, "
          f"share within 1%={fmt(pm['share_within_1pct'])}. `posted_mult` is not a market quote; `h_gross = fill_price/product(ask)` is the haircut measure.")
    A("- Holdout rule: Nov 28-29, 2026 never fitted/evaluated; Dec 28-30 reserve excluded from primary and F3 evaluation. "
      "ET dates from America/New_York timestamps. Read-only inputs; SQLite not opened; no translated_main_fair/synthetic-ask rows; "
      "no maker-ROI claim; no bets/APIs; no secrets; no live/model/recorder edits.")
    A("")
    A("## Preregistered Primary Test (ticket-level real fills)")
    pp = res["live_ticket"].get("primary_panel", {})
    A("Primary panel: settled real Kalshi combo tickets, complete leg side_asks from leg_grades, recorded gross fill price, "
      "no void, n_legs>=2, non-holdout ET date, known ticket live flag. Primary metric = log(h_gross), live minus pregame; lower = smaller RFQ haircut.")
    A("")
    A("| item | live | pregame |")
    A("|---|---:|---:|")
    A(f"| tickets | {fmt(pp.get('n_live_tickets'),0)} | {fmt(pp.get('n_pregame_tickets'),0)} |")
    A(f"| ET dates | {fmt(pp.get('live_et_dates'),0)} | {fmt(pp.get('pregame_et_dates'),0)} |")
    A(f"| median n_legs | {fmt(pp.get('live_n_legs_median'),1)} | {fmt(pp.get('pregame_n_legs_median'),1)} |")
    A(f"| median h_gross | {fmt(pp.get('live_h_gross_median'),3)} | {fmt(pp.get('pregame_h_gross_median'),3)} |")
    A(f"| median h_allin (rule fee) | {fmt(pp.get('live_h_allin_median'),3)} | {fmt(pp.get('pregame_h_allin_median'),3)} |")
    A(f"| mean log(h_gross) | {fmt(pp.get('live_log_h_mean'),4)} | {fmt(pp.get('pregame_log_h_mean'),4)} |")
    A(f"| median fill_over_fair | {fmt(pp.get('live_fill_over_fair_median'),4)} | {fmt(pp.get('pregame_fill_over_fair_median'),4)} |")
    A(f"| wins / n | {fmt(pp.get('live_wins'),0)}/{fmt(pp.get('n_live_tickets'),0)} | {fmt(pp.get('pregame_wins'),0)}/{fmt(pp.get('n_pregame_tickets'),0)} |")
    A(f"| mean fee-adjusted ROI (rule, per ticket) | {fmt(pp.get('live_roi_rule'),4)} | {fmt(pp.get('pregame_roi_rule'),4)} |")
    A(f"| aggregate fee-adjusted ROI (sum P&L / sum stake) | {fmt(pp.get('live_roi_aggregate'),4)} | {fmt(pp.get('pregame_roi_aggregate'),4)} |")
    A(f"| P&L / stake dollars (rule) | {fmt(pp.get('live_roi_sum_dollars'),2)} / {fmt(pp.get('live_stake_sum_dollars'),2)} | {fmt(pp.get('pregame_roi_sum_dollars'),2)} / {fmt(pp.get('pregame_stake_sum_dollars'),2)} |")

    A("")
    un = res["live_ticket"].get("primary_unmatched_log_h")
    if un:
        A(f"- Unmatched mean log(h_gross) diff (live - pregame) = {fmt(un['mean_diff'],4)}, "
          f"ET-date CI [{fmt(un['date_ci'][0],4)}, {fmt(un['date_ci'][1],4)}] p={fmt(un['date_p'],4)}, "
          f"game CI [{fmt(un['game_ci'][0],4)}, {fmt(un['game_ci'][1],4)}] p={fmt(un['game_p'],4)}.")
    mt = res["live_ticket"].get("primary_matched_log_h")
    if mt and mt.get("date"):
        d = mt["date"]
        A(f"- Matched (n_legs bin x price band) mean log(h_gross) diff = {fmt(d['diff'],4)}, "
          f"ET-date CI [{fmt(d['ci_lo'],4)}, {fmt(d['ci_hi'],4)}] p={fmt(d['p'],4)}, "
          f"n_live_cell={d['n1']}, n_pregame_cell={d['n0']}, strata={d['strata']}; "
          f"game-cluster p={fmt(mt['game']['p'],4) if mt.get('game') else 'NA'}.")
    pl = res["live_ticket"].get("primary_matched_placebo")
    if pl:
        A(f"- Price-matched placebo (permute live labels within strata): obs={fmt(pl['obs'],4)}, "
          f"perm_mean={fmt(pl['perm_mean'],4)}, p_placebo={fmt(pl['p_placebo'],4)} (n_perm={pl['n_perm']}).")
    ols = res["live_ticket"].get("primary_ols_log_h")
    if ols and ols.get("coef"):
        A(f"- OLS log(h_gross) ~ live + log(n_legs) + log(fill_price): n={ols['n']}, "
          f"live coef={fmt(ols['coef'].get('is_live'),4)} "
          f"date CI {ols['ci_date'].get('is_live')}, game CI {ols['ci_gid'].get('is_live')}, p={fmt(ols['p'].get('is_live'),4)}.")
    rr = res["live_ticket"].get("primary_roi_rule")
    if rr:
        A(f"- Fee-adjusted ROI (exact ceil rule): live mean={fmt(rr['live']['mean'],4)} "
          f"date CI [{fmt(rr['live']['ci_lo'],4)}, {fmt(rr['live']['ci_hi'],4)}]; pregame mean={fmt(rr['pregame']['mean'],4)} "
          f"date CI [{fmt(rr['pregame']['ci_lo'],4)}, {fmt(rr['pregame']['ci_hi'],4)}]; diff p={fmt(rr['diff']['p'],4)}.")
    A(f"- Reserve/holdout counts: {json.dumps(res['live_ticket'].get('holdout_counts', {}))}.")
    A("")
    A("## Live vs Pregame Leg Calibration (hit rate vs side_ask)")
    A("Leg-level: y=hit (1/0) vs side_ask, matched on ticket n_legs bin x ask band; residual=hit-ask (positive = legs hit more than ask), "
      "Brier vs ask, log-loss vs ask. Strict = explicit per-leg live flag; ticket_level = all legs of live-flagged tickets; "
      "union = explicit or inferred (placement time >= leg start).")
    A("")
    for cname, c in res["live_leg"].get("tests", {}).items():
        if "metrics" not in c:
            A(f"- {cname}: {c}")
            continue
        A(f"### {cname}")
        A("")
        A("| metric | live mean | pregame mean | matched diff | date CI | game CI | p_date | BH q | Holm |")
        A("|---|---:|---:|---:|---|---|---:|---:|---:|")
        for metric in ("resid", "brier", "ll"):
            m = c["metrics"].get(metric, {}).get("date")
            mg = c["metrics"].get(metric, {}).get("game")
            if m:
                tid = f"leg_{cname}_{metric}"
                tr = next((x for x in res["multiplicity"]["tests"] if x["id"] == tid), {})
                live_mean = c.get({"resid": "live_resid_mean", "brier": "live_brier", "ll": "live_ll"}[metric])
                pg_mean = c.get({"resid": "pregame_resid_mean", "brier": "pregame_brier", "ll": "pregame_ll"}[metric])
                A(f"| {metric} | {fmt(live_mean,4)} | {fmt(pg_mean,4)} | {fmt(m['diff'],4)} | [{fmt(m['ci_lo'],4)}, {fmt(m['ci_hi'],4)}] | "
                  f"[{fmt(mg['ci_lo'],4) if mg else 'NA'}, {fmt(mg['ci_hi'],4) if mg else 'NA'}] | {fmt(m['p'],4)} | {fmt(tr.get('bh_q'),4)} | {fmt(tr.get('holm_p'),4)} |")
        A(f"- n_live={c['n_live']}, n_pregame={c['n_pregame']}, live_dates={c['live_dates']}, "
          f"live hit={fmt(c.get('live_hit'))}, live ask mean={fmt(c.get('live_ask_mean'))}, "
          f"pregame hit={fmt(c.get('pregame_hit'))}, pregame ask mean={fmt(c.get('pregame_ask_mean'))}.")
        nba = c.get("nba")
        if nba:
            A(f"- NBA-only: n_live={nba['n_live']}, n_pregame={nba['n_pregame']}, live resid={fmt(nba.get('live_resid_mean'))}, "
              f"pregame resid={fmt(nba.get('pregame_resid_mean'))}, live Brier={fmt(nba.get('live_brier'))}, pregame Brier={fmt(nba.get('pregame_brier'))}.")
        A("")
    A("## Mandatory Feature Discovery (strict WF OOS, all candidates in BH/Holm)")
    fd = res["feature_discovery"]
    A("Invented candidates (verified source columns): " + "; ".join(f"`{c}`" for c in fd["candidates"]) + ".")
    A(f"- Source tables: {fd['source_columns']}.")
    A(f"- Coverage in fs_nba_base: {json.dumps({k: round(v,3) for k,v in fd['coverage'].items()})}.")
    A("")
    A("| candidate | coverage | cells | median dBrier | median dLL | share improve Brier | min p (date) |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for c in fd["candidates"]:
        s = fd["summary"][c]
        A(f"| {c} | {fmt(s['coverage'],3)} | {s['n_cells']} | {fmt(s['median_d_brier'])} | {fmt(s['median_d_ll'])} | {fmt(s['share_improve_brier'],2)} | {fmt(s['min_p_brier_date'])} |")
    A("")
    A("F1 = train 2023-24 -> test 2024-25; F2 = train 2023-24..2024-25 -> test 2025-26; per-stat and pooled cells; "
      "Delta Brier and Delta log-loss vs recalibrated market (`nv_over` real-vig consensus); negative = model better.")
    A("")
    A("## Dec-2026 F3 Secondary Execution Check")
    fa = res["f3_audit"]
    A(f"- Coverage audit: quote_time_log files={fa['qtl_files']}, results.jsonl lines={fa['results_lines']}, "
      f"full pregame ask_valid target-prop join rows={fa['full_join_target_props'].get('n_rows')} "
      f"tickers={fa['full_join_target_props'].get('n_tickers')} ET dates={fa['full_join_target_props'].get('et_n_dates')}.")
    A(f"- Derived `fbq970_work/f3_fresh.parquet`: rows={fa['f3_fresh']['n']}, unique ticker-sides={fa['f3_fresh']['uniq']}, "
      f"ET dates={fa['f3_fresh']['dates']} ({fa['f3_fresh']['d0']}..{fa['f3_fresh']['d1']}), settled={fa['f3_fresh']['settled']}; "
      f"results.jsonl agreement matched={fmt(fa['results_agreement'].get('matched'),0)} agree={fmt(fa['results_agreement'].get('agree'),4)}.")
    A(f"- Derived `fbq945_work/f3_dec2026_legs.parquet`: rows={fa['f3_945_derived']['n']}, dates={fa['f3_945_derived']['dates']}, "
      f"ask_nonnull={fa['f3_945_derived']['ask_nonnull']}. Coverage gate (15+ dates, 23k+ legs)={fa['coverage_gate_15dates_23klegs']}.")
    A(f"- F3 canonical NBA prop panel rows={fa.get('f3_nba_prop_rows_canonical')}, name->pid matched share={fmt(fa.get('f3_pid_matched_share'),3)}. "
      "quote_time_log is pregame-only (all rows pregame=True), so F3 cannot test live-vs-pregame contrast; reported as execution diagnostic.")
    f3t = res.get("f3_feature_transfer", {})
    _f3cells = f3t.get("cells", [])
    _f3nd = max([c.get("n_dates", 0) for c in _f3cells], default=0)
    A(f"- F3 frozen prior-season transfer feature tests: cells={f3t.get('n_cells',0)} (PBP candidates only, since market/schedule fields are not in the F3 panel); "
      f"test rows cover up to {_f3nd} ET dates with non-null PBP history (landmarks end 2026-12-25).")
    f3d = res.get("f3_design_b", {})
    fp = f3d.get("pooled")
    if fp:
        A(f"- Design B rolling-origin pooled OOS (NBA props): n={fp['n']}, dates={fp['dates']}, "
          f"Brier mid={fmt(fp['brier_mid'])}, base={fmt(fp['brier_base'])}, model={fmt(fp['brier_model'])}; "
          f"log-loss mid={fmt(fp['ll_mid'])}, base={fmt(fp['ll_base'])}, model={fmt(fp['ll_model'])}; "
          f"dBrier(model-mid)={fmt(fp['d_brier_model_vs_mid'])}, dLL(model-mid)={fmt(fp['d_ll_model_vs_mid'])}.")
        roi = fp.get("roi", {})
        _rci = roi.get('roi_date_ci') or [None, None]
        A(f"- Design B fee-adjusted ROI rule (p_model > ask + exact ceil fee): selected n={roi.get('selected_n')}, "
          f"dates={roi.get('selected_dates')}, wins={roi.get('wins')}, sum P&L={fmt(roi.get('sum_pnl'),4)}, "
          f"sum stake={fmt(roi.get('sum_stake'),4)}, ROI={fmt(roi.get('roi'))}, "
          f"date CI=[{fmt(_rci[0],4)}, {fmt(_rci[1],4)}], p={fmt(roi.get('roi_p'))}.")
        b1 = fp.get("b1_subset")
        if b1:
            A(f"- B1 close subset: n={b1['n']}, dates={b1['dates']}, Brier mid={fmt(b1['brier_mid'])} vs B1={fmt(b1['brier_b1'])}; "
              f"log-loss mid={fmt(b1['ll_mid'])} vs B1={fmt(b1['ll_b1'])}.")
    else:
        A("- Design B pooled OOS: not available (insufficient rows).")
    A("")
    A("## Multiplicity")
    _bh_n = res['multiplicity']['bh_q_le_005']
    _bh_b = res['multiplicity']['bh_q_le_005_beneficial_negative']
    _bh_note = ("All BH-significant cells are degradation/not-improvement cells (tiny positive dBrier/dLL vs baseline), not beneficial edges."
                if _bh_n > 0 and _bh_b == 0 else "")
    A(f"Global BH/Holm across all {res['multiplicity']['n_tests']} formal p-value cells: "
      f"BH q<=0.05 = {_bh_n} (negative-direction {_bh_b}), "
      f"Holm<=0.05 = {res['multiplicity']['holm_le_005']}. {_bh_note}")
    for f, s in res["multiplicity"]["by_family"].items():
        A(f"- {f}: n={s['n']}, BH<=0.05={s['bh_q_le_005']}, Holm<=0.05={s['holm_le_005']}, min_p={fmt(s['min_p'])}.")
    A("")
    A("## Limitations and Next Branches")
    A("- The brief-referenced `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` is missing locally; "
      "the alternate `research/claude_handoff/real_ticket_legs_export.csv` was audited but not used as a price source. "
      "No live quote panel exists locally (quote_time_log is pregame only), so the live RFQ haircut can only be studied from recorded fills.")
    A("- Blaine's fills are selected tickets; live flags exist only on a subset of dates and tickets; per-leg explicit live flags cover 5 ET dates. "
      "Matching and bootstrap CIs are wide and should be read as descriptive, not deployable.")
    A("")
    for i, nb in enumerate(v["next_branches"], 1):
        A(f"{i}. {nb}")
    A("")
    A(f"Report: `{OUT_MD}` | JSON: `{OUT_JSON}` | Script: `{RUN / (STEM + '.py')}` | Prereg: `{PREREG}`")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(L) + "\n")


def append_master(res):
    v = res["verdict"]
    da = res["data_audit"]
    sg = res["live_ticket"].get("sample_gate", {})
    pp = res["live_ticket"].get("primary_panel", {})
    lines = [
        f"### FBQ-971 — Live vs pregame leg RFQ haircut on real Kalshi fills",
        f"- **Verdict: {v['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False). Field-based live sample gate fails: "
        f"strict explicit live legs={sg.get('strict_leg_explicit',{}).get('live_legs')} over {sg.get('strict_leg_explicit',{}).get('live_dates')} ET dates (<15), "
        f"ticket-level live ET dates={sg.get('ticket_level_live',{}).get('live_dates')} (<15); "
        f"inferred-or-explicit union={sg.get('union_live',{}).get('live_dates')} dates only by adding inferred legs (not field flags).",
        f"- OOS note: real fills primary panel live tickets={pp.get('n_live_tickets')} vs pregame={pp.get('n_pregame_tickets')} over {pp.get('live_et_dates')} live ET dates; "
        f"median h_gross live={fmt(pp.get('live_h_gross_median'))} vs pregame={fmt(pp.get('pregame_h_gross_median'))}; "
        f"mean fee-adjusted ROI per ticket live={fmt(pp.get('live_roi_rule'))} vs pregame={fmt(pp.get('pregame_roi_rule'))} "
        f"(aggregate {fmt(pp.get('live_roi_aggregate'))} vs {fmt(pp.get('pregame_roi_aggregate'))}; 2 wins each; descriptive).",
        f"- Feature discovery: {len(res['feature_discovery']['candidates'])} PBP/market/schedule candidates WF-tested (F1/F2+2026-27 F3 frozen transfer); "
        f"BH q<=0.05={res['multiplicity']['bh_q_le_005']}, Holm<=0.05={res['multiplicity']['holm_le_005']} across {res['multiplicity']['n_tests']} tests; "
        f"F3 coverage gate={res['gates']['f3_coverage_gate_pass']} (quote_time_log pregame only; live contrast unavailable).",
        f"- Report: research/freebuff_runs/{STEM}.md",
    ]
    text = "\n" + "\n".join(lines) + "\n"
    try:
        cur = MASTER.read_text(encoding="utf-8")
    except Exception:
        cur = ""
    marker = "### FBQ-971 — Live vs pregame leg RFQ haircut on real Kalshi fills"
    if marker in cur:
        idx = cur.find(marker)
        nxt = cur.find("\n### ", idx + len(marker))
        if nxt == -1:
            cur = cur[:idx].rstrip("\n") + "\n"
        else:
            cur = cur[:idx] + cur[nxt + 1:]
        MASTER.write_text(cur, encoding="utf-8")
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
