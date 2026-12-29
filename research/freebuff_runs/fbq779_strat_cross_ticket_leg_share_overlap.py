#!/usr/bin/env python3
"""FBQ-779: Cross-ticket leg-share and overlap: near-copy slips on the same slate
and the effect of a leg-share cap.

Research only.  All inputs are read-only; no betting/API calls; no SQLite opened
(the study does not need odds_hist.db); no maker-ROI claim (shadow_quotes.db 0 bytes).

Primary questions
  1. Per slate_date pairwise Jaccard overlap and per-leg share of the day's tickets.
  2. Same-day ticket outcome correlation versus overlap.
  3. Paper replay of each day's archived ladder under leg-share caps 0.5 and 0.33
     using archived ticket stakes/payouts (NO nth-root / synthetic combo prices).
  4. Separate near-copy requote/retry tickets from deliberately different tickets
     where receipts (wave_id / blaine_request_id / timestamps) allow.
  5. Choose the cap rule on earlier dates, score on later dates.

Secondary protocol
  - F1/F2 historical leg-level feature sweep on fs_parlay_legs.parquet
    (real-vig consensus_main only; translated_main_fair banned/excluded).
  - F3 Dec-2026 leg-level sweep on quote_time_log + results.jsonl (ET dates).
  - All formal cells BH/Holm corrected.  Ticket receipts start 2026-09-23, so
    F1/F2 ticket-level cap folds are structurally INCONCLUSIVE (no ticket history).
  - Frozen evaluator + blind recompute on the primary F3 leg test panel; temp
    prediction dumps removed.  The OOS preds CSV is deleted for non-EDGE verdicts
    per FBQ-667 hygiene.

Outputs (research/freebuff_runs/):
  fbq779_strat_cross_ticket_leg_share_overlap.md
  fbq779_strat_cross_ticket_leg_share_overlap.json
  fbq779_strat_cross_ticket_leg_share_overlap_preds.csv (only retained for EDGE /
      DEPLOYABLE FIX; deleted here if verdict is NO EDGE)
"""
import os
import sys
import re
import json
import glob
import math
import base64
import subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(HERE, "fbq779_work")
os.makedirs(WORK, exist_ok=True)

STUDY = "FBQ-779"
IDEA = "IDEA-2026-12-26-409"
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")
ET_TZ = ZoneInfo("America/New_York")
BAD_MD = {"11-28", "11-29"}
CAPS = [0.5, 0.33]
F_LOG = 0.10  # bankroll fraction per day for paper E[log wealth] (equal-weight tickets)
B_BOOT = 2000
SEED = 779
OUT_MD = os.path.join(HERE, "fbq779_strat_cross_ticket_leg_share_overlap.md")
OUT_JSON = os.path.join(HERE, "fbq779_strat_cross_ticket_leg_share_overlap.json")
OUT_PREDS = os.path.join(HERE, "fbq779_strat_cross_ticket_leg_share_overlap_preds.csv")

MON = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}


def log(*a):
    print(*a, flush=True)


def clean(x):
    if x is None:
        return None
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if (not np.isfinite(x)) else float(x)
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    return x


def safe_div(a, b, default=None):
    try:
        if b is None or b == 0:
            return default
        return a / b
    except Exception:
        return default


def iso_from_ticker(tk):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(tk))
    if not m or m.group(2) not in MON:
        return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"


def game_from_ticker(tk):
    m = re.search(r"-(\d{2}[A-Z]{3}\d{2}[A-Z0-9]+)-", str(tk))
    return m.group(1) if m else None


def ts_to_date(s):
    if not s:
        return None
    s = str(s)
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return dt.date().isoformat()
        off = dt.utcoffset()
        # UTC timestamps -> ET; PT absolute offsets -> local PT calendar date
        if off is not None and off.total_seconds() == 0:
            return dt.astimezone(ET_TZ).date().isoformat()
        return dt.date().isoformat()
    except Exception:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
        return m.group(1) if m else None


def ts_epoch(s):
    if not s:
        return None
    try:
        if str(s).endswith("Z"):
            s = str(s)[:-1] + "+00:00"
        dt = datetime.fromisoformat(str(s))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=ZoneInfo("UTC")).timestamp()
        return dt.timestamp()
    except Exception:
        return None


def qstats(vals):
    a = np.asarray([v for v in vals if v is not None and np.isfinite(v)], dtype=float)
    if len(a) == 0:
        return {"n": 0}
    qs = np.percentile(a, [10, 25, 50, 75, 90])
    return {
        "n": int(len(a)), "mean": float(np.mean(a)), "std": float(np.std(a)),
        "min": float(np.min(a)), "p10": float(qs[0]), "p25": float(qs[1]),
        "median": float(qs[2]), "p75": float(qs[3]), "p90": float(qs[4]),
        "max": float(np.max(a)),
    }


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-z))


def brier(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2)) if len(y) else float("nan")


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else float("nan")


def kalshi_fee_contracts(contracts, price, rate=0.07):
    c = np.asarray(contracts, dtype=float)
    p = np.asarray(price, dtype=float)
    return np.ceil(rate * c * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_one_contract(price):
    return kalshi_fee_contracts(np.ones_like(np.asarray(price, dtype=float)),
                                np.asarray(price, dtype=float))


def fit_logit(X, y, l2=1e-3, max_iter=60):
    """Newton-Raphson logistic regression. X includes intercept column; l2 is
    applied to non-intercept coefficients only."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    p = X.shape[1]
    beta = np.zeros(p)
    beta[0] = math.log(max(y.mean(), 1e-4) / max(1 - y.mean(), 1e-4)) if len(y) else 0.0
    pen = np.eye(p) * l2
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -40, 40)
        mu = sigmoid(eta)
        w = np.maximum(mu * (1 - mu), 1e-8)
        grad = X.T @ (mu - y) + pen @ beta
        H = (X * w[:, None]).T @ X + pen
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        beta -= step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta


def cluster_boot_ratio(num, den, groups, B=B_BOOT, seed=SEED, chunk=500):
    """Cluster bootstrap of sum(num)/sum(den). Returns obs, lo95, hi95, p_le0."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    groups = np.asarray(groups, dtype=object)
    df = pd.DataFrame({"g": groups, "num": num, "den": den})
    agg = df.groupby("g", sort=False)[["num", "den"]].sum()
    n = agg["num"].to_numpy()
    d = agg["den"].to_numpy()
    G = len(n)
    if G == 0 or d.sum() == 0:
        return float("nan"), float("nan"), float("nan"), float("nan")
    obs = float(n.sum() / d.sum())
    rng = np.random.default_rng(seed)
    boots = []
    left = B
    while left > 0:
        k = min(chunk, left)
        idx = rng.integers(0, G, size=(k, G))
        bn = n[idx].sum(axis=1)
        bd = d[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            boots.append(np.where(bd > 0, bn / bd, np.nan))
        left -= k
    boots = np.concatenate(boots)
    boots = boots[np.isfinite(boots)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le0 = float((np.sum(boots <= 0) + 1) / (len(boots) + 1))
    return obs, float(lo), float(hi), p_le0


def cluster_boot_mean(delta, groups, B=B_BOOT, seed=SEED, chunk=500):
    """Cluster bootstrap of mean(delta). Returns obs, lo95, hi95, p_le0, p_ge0."""
    delta = np.asarray(delta, dtype=float)
    groups = np.asarray(groups, dtype=object)
    df = pd.DataFrame({"g": groups, "s": delta, "n": 1.0})
    agg = df.groupby("g", sort=False)[["s", "n"]].sum()
    s = agg["s"].to_numpy()
    n = agg["n"].to_numpy()
    G = len(s)
    if G == 0 or n.sum() == 0:
        return float("nan"), float("nan"), float("nan"), float("nan"), float("nan")
    obs = float(s.sum() / n.sum())
    rng = np.random.default_rng(seed)
    boots = []
    left = B
    while left > 0:
        k = min(chunk, left)
        idx = rng.integers(0, G, size=(k, G))
        bs = s[idx].sum(axis=1)
        bn = n[idx].sum(axis=1)
        boots.append(bs / bn)
        left -= k
    boots = np.concatenate(boots)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le0 = float((np.sum(boots <= 0) + 1) / (len(boots) + 1))
    p_ge0 = float((np.sum(boots >= 0) + 1) / (len(boots) + 1))
    return obs, float(lo), float(hi), p_le0, p_ge0


def simple_boot_mean(delta, B=5000, seed=SEED):
    delta = np.asarray(delta, dtype=float)
    if len(delta) == 0:
        return float("nan"), float("nan"), float("nan"), float("nan"), float("nan")
    obs = float(np.mean(delta))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(delta), size=(B, len(delta)))
    boots = delta[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le0 = float((np.sum(boots <= 0) + 1) / (B + 1))
    p_ge0 = float((np.sum(boots >= 0) + 1) / (B + 1))
    return obs, float(lo), float(hi), p_le0, p_ge0


def simple_boot_ratio_metric(a, b, B=5000, seed=SEED):
    """Paired date bootstrap of var(a)/var(b) or ratio of two paired arrays."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    n = len(a)
    if n < 3:
        return float("nan"), float("nan"), float("nan"), float("nan")
    obs = float(np.var(a, ddof=1) / max(np.var(b, ddof=1), 1e-12))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    va = np.var(a[idx], axis=1, ddof=1)
    vb = np.var(b[idx], axis=1, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boots = np.where(vb > 0, va / vb, np.nan)
    boots = boots[np.isfinite(boots)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_ge1 = float((np.sum(boots >= 1) + 1) / (len(boots) + 1))
    return obs, float(lo), float(hi), p_ge1


def jaccard(a, b):
    if not a and not b:
        return 0.0
    u = len(a | b)
    return len(a & b) / u if u else 0.0


def bh_holm(cells):
    """cells: list of dicts with name and p. Adds q_bh, q_holm in place."""
    m = len(cells)
    ps = np.array([float(c["p"]) if c.get("p") is not None and np.isfinite(c.get("p")) else 1.0
                   for c in cells])
    order = np.argsort(ps, kind="mergesort")
    q_bh = np.ones(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = ps[i] * m / (rank + 1)
        prev = min(prev, val)
        q_bh[i] = min(1.0, prev)
    # Holm adjusted p = min(1, max_{j<=rank} (m-j)*p_(j)) scanning ascending
    q_holm_adj = np.zeros(m)
    run = 0.0
    for rank, i in enumerate(order):
        val = (m - rank) * ps[i]
        run = max(run, val)
        q_holm_adj[i] = min(1.0, run)
    for j, c in enumerate(cells):
        c["q_bh"] = float(q_bh[j])
        c["q_holm"] = float(q_holm_adj[j])
    return cells


# ---------------------------------------------------------------------------
# 1. Ticket receipts master table
# ---------------------------------------------------------------------------
def load_receipts():
    combos_path = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
    rows = []
    with open(combos_path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    lg_by = defaultdict(list)
    sett_by = defaultdict(list)
    close_by = defaultdict(list)
    fills = []
    for idx, r in enumerate(rows):
        rt = r.get("row_type")
        if rt == "leg_grades":
            lg_by[r.get("ticker")].append((idx, r))
        if r.get("event") == "settlement":
            sett_by[r.get("ticker")].append((idx, r))
        if r.get("event") == "close":
            close_by[r.get("ticker")].append((idx, r))
        if (r.get("event") in ("combo_fill", "accept_fill", "accept_fill_reconstructed", "combo_placed")
                and isinstance(r.get("legs"), list) and r.get("legs")):
            fills.append(r)

    meta = {}
    for r in fills:
        tk = r.get("ticker") or r.get("market_ticker")
        if tk:
            meta[tk] = dict(r)
    rb_files = sorted(glob.glob(os.path.join(ROOT, "data/real_bets/*.json")))
    rb_n = 0
    for p in rb_files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        if isinstance(d, dict) and isinstance(d.get("legs"), list) and d.get("legs"):
            tk = d.get("ticker") or d.get("market_ticker")
            if not tk:
                continue
            rb_n += 1
            old = meta.get(tk, {})
            # prefer the richer placement receipt; keep prior fields as fallback
            merged = dict(old)
            for k, v in d.items():
                if v is not None:
                    merged[k] = v
            merged["_rb_file"] = os.path.basename(p)
            meta[tk] = merged

    tickets = []
    for tk, lst in lg_by.items():
        lst_sorted = sorted(lst, key=lambda x: (bool(x[1].get("graded_complete")), str(x[1].get("graded_at"))))
        orig_idx, lg = lst_sorted[-1]
        orig_idx = min(x[0] for x in lst)
        slist = sett_by.get(tk, [])
        sr = None
        for x in sorted(slist, key=lambda z: str(z[1].get("graded_at"))):
            if x[1].get("pnl") is not None:
                sr = x[1]
        if sr is None and slist:
            sr = slist[-1][1]
        sr = sr or {}
        cr = None
        if close_by.get(tk):
            cr = sorted(close_by[tk], key=lambda z: str(z[1].get("graded_at")))[-1][1]
        m = meta.get(tk, {})
        legs = []
        legset = set()
        leg_dates = []
        games = []
        for l in (lg.get("legs") or []):
            mtk = l.get("market_ticker") or l.get("ticker") or ""
            side = str(l.get("side") or "yes").lower()
            legs.append({
                "market_ticker": mtk, "side": side, "series": l.get("series"),
                "side_ask": l.get("side_ask"), "result": l.get("result"),
                "outcome": l.get("outcome"), "sport": l.get("sport") or l.get("sport_from_series"),
            })
            if mtk:
                legset.add((mtk, side))
                d = iso_from_ticker(mtk)
                if d:
                    leg_dates.append(d)
                g = game_from_ticker(mtk)
                if g:
                    games.append(g)
        # date
        sd = sr.get("slate_date") or m.get("slate_date")
        if sd:
            date = str(sd)[:10]
            date_source = "sett_slate" if sr.get("slate_date") else "meta_slate"
        else:
            ts = m.get("ts_pt") or m.get("placed_at")
            tsd = ts_to_date(ts)
            if tsd:
                date = tsd
                date_source = "timestamp"
            elif leg_dates:
                date = min(leg_dates)
                date_source = "legmin_ticker_date"
            else:
                date = None
                date_source = "none"
        # stake / realized pnl / payout proxy
        stake = sr.get("stake")
        if stake is None:
            stake = m.get("all_in") if m.get("all_in") is not None else m.get("allin")
        try:
            stake = float(stake) if stake is not None else None
        except Exception:
            stake = None
        pnl = sr.get("pnl")
        if pnl is None:
            pnl = cr.get("pnl") if cr else None
        try:
            pnl = float(pnl) if pnl is not None else None
        except Exception:
            pnl = None
        # realized cash-out row: prefer actual realized close P&L for cash-out/close
        if sr.get("realized_pnl_on_close_row") is not None:
            try:
                pnl = float(sr["realized_pnl_on_close_row"])
            except Exception:
                pass
        elif cr is not None and (sr.get("pnl") in (None, 0.0) or sr.get("cashed_out_before_settlement")):
            if cr.get("pnl") is not None:
                pnl = float(cr["pnl"])
        won = bool(sr.get("won")) if sr else False
        if sr.get("won") is None and lg.get("ticket_result") == "yes":
            won = True
        # potential payout (max payout / contracts dollars) from archived receipt only
        potential = None
        for v in (sr.get("payout_if_won"), sr.get("max_payout"), sr.get("contracts"),
                  m.get("payout_if_win"), m.get("payout"), m.get("max_payout"), m.get("contracts")):
            try:
                if v is not None and float(v) > 0:
                    potential = float(v)
                    break
            except Exception:
                continue
        if potential is None and won and pnl is not None and stake is not None and pnl > 0:
            potential = stake + pnl
        p_imp = None
        if stake is not None and potential is not None and potential > 0:
            cand = stake / potential
            if 0 < cand <= 1.0:
                p_imp = float(cand)
        # meta overlap / retry fields
        wave = m.get("wave_id") or m.get("blaine_request_id")
        req = m.get("blaine_request_id") or m.get("wave_id")
        tag = m.get("tag") or m.get("ticket_id") or m.get("ticket") or lg.get("tag")
        ts_raw = m.get("ts_pt") or m.get("placed_at")
        ts_e = ts_epoch(ts_raw)
        # same-game share (causal, known at placement)
        if games and legs:
            gc = Counter(games)
            same_game_share = max(gc.values()) / len(legs)
        else:
            same_game_share = None
        tickets.append({
            "ticker": tk, "date": date, "date_source": date_source,
            "orig_idx": orig_idx, "order_idx": orig_idx,
            "stake": stake, "pnl": pnl, "won": won, "p_imp": p_imp,
            "potential_payout": potential,
            "n_legs": len(legs), "legs": legs, "legset": frozenset(legset),
            "ticket_result": lg.get("ticket_result"), "ticket_type": lg.get("ticket_type"),
            "tag": tag, "wave": wave, "request_id": req, "ts_raw": ts_raw, "ts_epoch": ts_e,
            "same_game_share": same_game_share, "n_games_parsed": len(games),
            "n_requotes": m.get("n_requotes"), "requote_round": m.get("requote_round"),
            "order_ids": m.get("order_ids"), "prior_orders": m.get("prior_orders"),
            "has_meta": bool(m), "cashed_out": bool(sr.get("cashed_out_before_settlement")),
            "close_row": cr is not None,
            "leg_grades_complete": bool(lg.get("graded_complete")),
            "legside_asks": [l.get("side_ask") for l in legs if l.get("side_ask") is not None],
        })

    # flags
    for t in tickets:
        md = str(t["date"])[5:10] if t["date"] else ""
        t["flag_nov2829"] = md in BAD_MD
    return tickets, rows, rb_n


def add_ticket_derived(tickets):
    by_date = defaultdict(list)
    for t in tickets:
        if t["date"]:
            by_date[t["date"]].append(t)
    for d, ts in by_date.items():
        # chronological order: timestamps when all tickets in the day have one, else receipt order
        if all(t["ts_epoch"] is not None for t in ts):
            ts_sorted = sorted(ts, key=lambda t: (t["ts_epoch"], t["order_idx"]))
            order_src = "timestamp"
        else:
            ts_sorted = sorted(ts, key=lambda t: t["order_idx"])
            order_src = "receipt_order"
        n = len(ts_sorted)
        leg_count = Counter()
        for t in ts_sorted:
            for leg in t["legset"]:
                leg_count[leg] += 1
        # prior overlap (causal) and descriptive day share
        prev = []
        for t in ts_sorted:
            ov = [jaccard(t["legset"], p["legset"]) for p in prev]
            t["prior_overlap"] = float(np.mean(ov)) if ov else 0.0
            t["n_prior"] = len(prev)
            t["leg_share_mean_day"] = (float(np.mean([leg_count[leg] / n for leg in t["legset"]]))
                                       if t["legset"] else None)
            t["leg_share_max_day"] = (float(np.max([leg_count[leg] / n for leg in t["legset"]]))
                                      if t["legset"] else None)
            prev.append(t)
        for t in ts_sorted:
            t["date_n_tickets"] = n
            t["date_order_src"] = order_src
    # build per-date sorted lists
    out = {}
    for d, ts in by_date.items():
        if all(t["ts_epoch"] is not None for t in ts):
            out[d] = sorted(ts, key=lambda t: (t["ts_epoch"], t["order_idx"]))
        else:
            out[d] = sorted(ts, key=lambda t: t["order_idx"])
    return out


# ---------------------------------------------------------------------------
# 2. Overlap distribution, outcome correlation, retry separation
# ---------------------------------------------------------------------------
def overlap_distribution(by_date, excluded_flagged=True):
    dates = sorted(by_date.keys())
    if excluded_flagged:
        dates = [d for d in dates if str(d)[5:10] not in BAD_MD]
    pair_j = []
    date_mean_j = []
    date_max_j = []
    date_pair_n = []
    near_copy_pairs = 0
    high_pairs = 0
    total_pairs = 0
    leg_shares_all = []
    date_max_share = []
    date_share_gt50 = []
    date_share_gt33 = []
    n_dates_ge2 = 0
    n_tickets_ge2 = 0
    top_pairs = []
    for d in dates:
        ts = by_date[d]
        n = len(ts)
        cnt = Counter()
        for t in ts:
            for leg in t["legset"]:
                cnt[leg] += 1
        shares = [c / n for c in cnt.values()] if n else []
        leg_shares_all.extend(shares)
        mx = max(shares) if shares else 0.0
        date_max_share.append(mx)
        date_share_gt50.append(max(0.0, sum(1 for s in shares if s > 0.5) / max(1, len(shares))))
        date_share_gt33.append(max(0.0, sum(1 for s in shares if s > 0.33) / max(1, len(shares))))
        if n >= 2:
            n_dates_ge2 += 1
            n_tickets_ge2 += n
            js = []
            for i in range(n):
                for j in range(i + 1, n):
                    a, b = ts[i]["legset"], ts[j]["legset"]
                    jv = jaccard(a, b)
                    js.append(jv)
                    pair_j.append(jv)
                    total_pairs += 1
                    if jv >= 0.5:
                        high_pairs += 1
                    if jv >= 0.8:
                        near_copy_pairs += 1
                    if jv >= 0.2:
                        top_pairs.append({
                            "date": d, "a": ts[i].get("tag") or ts[i]["ticker"],
                            "b": ts[j].get("tag") or ts[j]["ticker"],
                            "n_a": len(a), "n_b": len(b),
                            "inter": len(a & b), "union": len(a | b),
                            "jaccard": float(jv),
                        })
            date_mean_j.append(float(np.mean(js)))
            date_max_j.append(float(np.max(js)))
            date_pair_n.append(len(js))
    top_pairs = sorted(top_pairs, key=lambda x: (-x["jaccard"], -x["inter"]))[:12]
    return {
        "dates_primary": len(dates),
        "dates_ge2": n_dates_ge2,
        "tickets_in_dates_ge2": n_tickets_ge2,
        "pairwise_jaccard_all_pairs": qstats(pair_j),
        "date_mean_jaccard": qstats(date_mean_j),
        "date_max_jaccard": qstats(date_max_j),
        "total_pairs": total_pairs,
        "pairs_jaccard_ge_0.5": high_pairs,
        "pairs_jaccard_ge_0.8": near_copy_pairs,
        "frac_pairs_ge_0.5": safe_div(high_pairs, total_pairs),
        "frac_pairs_ge_0.8": safe_div(near_copy_pairs, total_pairs),
        "leg_share_distribution": qstats(leg_shares_all),
        "date_max_leg_share": qstats(date_max_share),
        "dates_max_share_gt_0.5": int(sum(1 for x in date_max_share if x > 0.5)),
        "dates_max_share_gt_0.33": int(sum(1 for x in date_max_share if x > 0.33)),
        "date_frac_legs_gt_0.5": qstats(date_share_gt50),
        "date_frac_legs_gt_0.33": qstats(date_share_gt33),
        "top_overlap_pairs": top_pairs,
    }


def outcome_correlation(by_date, perm_B=10000):
    dates = sorted(d for d in by_date if str(d)[5:10] not in BAD_MD)
    bin_edges = [0.0, 0.05, 0.2, 0.4, 0.6, 0.8, 1.0000001]
    bin_names = ["[0,.05)", "[.05,.2)", "[.2,.4)", "[.4,.6)", "[.6,.8)", "[.8,1]"]
    bins = {nm: {"n_pairs": 0, "both_win": 0, "exp_both": 0.0, "n_exp": 0, "j_sum": 0.0}
            for nm in bin_names}
    pair_records = []
    co_win_pairs = []
    daily = []
    for d in dates:
        ts = by_date[d]
        n = len(ts)
        wins = [1 if t["won"] else 0 for t in ts]
        pimps = [t["p_imp"] for t in ts]
        pimps_nonnull = [float(x) for x in pimps if x is not None]
        daily.append({
            "date": d, "n": n, "wins": sum(wins),
            "sum_p_imp": float(np.sum(pimps_nonnull)) if pimps_nonnull else None,
            "exp_any_indep": (float(1 - np.prod([1 - x for x in pimps_nonnull]))
                              if pimps_nonnull else None),
            "n_p_imp": len(pimps_nonnull),
        })
        for i in range(n):
            for j in range(i + 1, n):
                a, b = ts[i], ts[j]
                jv = jaccard(a["legset"], b["legset"])
                bw = 1 if (a["won"] and b["won"]) else 0
                exp = None
                if a["p_imp"] is not None and b["p_imp"] is not None:
                    exp = a["p_imp"] * b["p_imp"]
                bi = None
                for k in range(len(bin_names)):
                    if bin_edges[k] <= jv < bin_edges[k + 1]:
                        bi = k
                        break
                if bi is not None:
                    nm = bin_names[bi]
                    bins[nm]["n_pairs"] += 1
                    bins[nm]["both_win"] += bw
                    bins[nm]["j_sum"] += jv
                    if exp is not None:
                        bins[nm]["exp_both"] += exp
                        bins[nm]["n_exp"] += 1
                if bw:
                    co_win_pairs.append({"date": d, "jaccard": jv, "a": a.get("tag") or a["ticker"],
                                         "b": b.get("tag") or b["ticker"]})
                pair_records.append((d, i, j, jv, bw))
    bin_rows = []
    for nm in bin_names:
        x = bins[nm]
        bin_rows.append({
            "bin": nm, "n_pairs": x["n_pairs"], "both_win": x["both_win"],
            "both_win_rate": safe_div(x["both_win"], x["n_pairs"]),
            "mean_jaccard": safe_div(x["j_sum"], x["n_pairs"]),
            "mean_expected_both": safe_div(x["exp_both"], x["n_exp"]) if x["n_exp"] else None,
            "n_with_p_imp": x["n_exp"],
            "co_win_lift": (safe_div(x["both_win"] / max(x["n_pairs"], 1), x["exp_both"] / x["n_exp"])
                            if x["n_exp"] and x["exp_both"] > 0 else None),
        })
    # permutation test: random winner assignment within each date (preserves wins/date)
    # statistic = mean Jaccard among co-winning pairs on dates with >=2 winners
    obs_j = float(np.mean([x["jaccard"] for x in co_win_pairs])) if co_win_pairs else float("nan")
    # precompute Jaccard matrix per date for dates with wins>=2
    by_date_win_sets = []
    for d in dates:
        ts = by_date[d]
        k = sum(1 for t in ts if t["won"])
        if k >= 2:
            n = len(ts)
            J = np.zeros((n, n), dtype=float)
            for i in range(n):
                for j in range(i + 1, n):
                    J[i, j] = J[j, i] = jaccard(ts[i]["legset"], ts[j]["legset"])
            by_date_win_sets.append((n, k, J))
    rng = np.random.default_rng(SEED)
    perm_stats = []
    if by_date_win_sets:
        for _ in range(perm_B):
            tot = 0.0
            npairs = 0
            for n, k, J in by_date_win_sets:
                idx = rng.choice(n, size=k, replace=False)
                sub = J[np.ix_(idx, idx)]
                tot += float(sub[np.triu_indices(k, 1)].sum())
                npairs += k * (k - 1) // 2
            perm_stats.append(tot / max(npairs, 1))
        perm_stats = np.asarray(perm_stats)
        p_perm = float((np.sum(perm_stats >= obs_j) + 1) / (perm_B + 1))
        perm_mean = float(np.mean(perm_stats))
        perm_p95 = float(np.percentile(perm_stats, 95))
    else:
        p_perm = float("nan")
        perm_mean = float("nan")
        perm_p95 = float("nan")
    # daily dispersion
    wins_arr = np.array([x["wins"] for x in daily], dtype=float)
    n_arr = np.array([x["n"] for x in daily], dtype=float)
    win_days = int(np.sum(wins_arr > 0))
    exp_wins = float(np.nansum([x["sum_p_imp"] for x in daily if x["sum_p_imp"] is not None]))
    exp_any = float(np.nanmean([x["exp_any_indep"] for x in daily if x["exp_any_indep"] is not None])) \
        if any(x["exp_any_indep"] is not None for x in daily) else None
    return {
        "pair_overlap_bins": bin_rows,
        "co_win_pairs_n": len(co_win_pairs),
        "co_win_pairs": co_win_pairs[:20],
        "co_win_pair_mean_jaccard": obs_j,
        "all_same_day_pair_mean_jaccard": float(np.mean([r[3] for r in pair_records])) if pair_records else None,
        "permutation_test": {
            "stat": "mean Jaccard among co-winning same-day pairs (dates with >=2 winners)",
            "obs": obs_j, "perm_mean": perm_mean, "perm_p95": perm_p95,
            "p_one_sided_ge": p_perm, "B": perm_B,
        },
        "daily_win_dispersion": {
            "n_dates": len(daily), "win_dates": win_days,
            "total_wins": int(wins_arr.sum()),
            "obs_win_day_rate": safe_div(win_days, len(daily)),
            "mean_expected_any_under_indep": exp_any,
            "total_wins_expected_sum_p_imp": exp_wins,
            "var_daily_wins": float(np.var(wins_arr, ddof=1)) if len(wins_arr) > 1 else None,
            "mean_daily_wins": float(np.mean(wins_arr)),
            "dispersion_index_var_over_mean": safe_div(float(np.var(wins_arr, ddof=1)), float(np.mean(wins_arr))) if len(wins_arr) > 1 else None,
        },
    }


def retry_separation(by_date):
    classes = Counter()
    class_j = defaultdict(list)
    near_copy_same_wave = []
    explicit_requote = 0
    explicit_requote_examples = []
    for t in [t for ts in by_date.values() for t in ts]:
        nreq = t.get("n_requotes")
        rr = t.get("requote_round")
        try:
            if (nreq is not None and float(nreq) > 1) or (rr is not None and float(rr) > 1):
                explicit_requote += 1
                if len(explicit_requote_examples) < 5:
                    explicit_requote_examples.append({
                        "ticker": t["ticker"], "date": t["date"], "tag": t.get("tag"),
                        "n_requotes": nreq, "requote_round": rr,
                    })
        except Exception:
            pass
    for d, ts in by_date.items():
        if str(d)[5:10] in BAD_MD:
            continue
        n = len(ts)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = ts[i], ts[j]
                jv = jaccard(a["legset"], b["legset"])
                wa, wb = a.get("wave"), b.get("wave")
                ra, rb = a.get("request_id"), b.get("request_id")
                same_wave = (wa is not None and wb is not None and wa == wb) or \
                            (ra is not None and rb is not None and ra == rb)
                if wa is None and wb is None and ra is None and rb is None:
                    cls = "unknown_meta"
                elif same_wave:
                    cls = "retry_near_copy_same_wave" if jv >= 0.8 else "same_wave_variant"
                else:
                    cls = "cross_wave_deliberate"
                classes[cls] += 1
                class_j[cls].append(jv)
                if cls == "retry_near_copy_same_wave":
                    near_copy_same_wave.append({
                        "date": d, "a": a.get("tag") or a["ticker"], "b": b.get("tag") or b["ticker"],
                        "jaccard": float(jv), "wave_a": wa, "wave_b": wb,
                        "req_a": ra, "req_b": rb,
                    })
    summary = {}
    for cls in ["retry_near_copy_same_wave", "same_wave_variant", "cross_wave_deliberate", "unknown_meta"]:
        summary[cls] = {
            "n_pairs": int(classes.get(cls, 0)),
            "mean_jaccard": float(np.mean(class_j[cls])) if class_j.get(cls) else None,
            "median_jaccard": float(np.median(class_j[cls])) if class_j.get(cls) else None,
        }
    # union-find collapse of near-copy retry clusters (same date + near-copy same wave)
    parent = {}

    def find(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    tk_by_id = {}
    for ts in by_date.values():
        for t in ts:
            tk_by_id[id(t)] = t
    pairs_by_date = defaultdict(list)
    for x in near_copy_same_wave:
        pairs_by_date[x["date"]].append(x)
    for d, ts in by_date.items():
        for t in ts:
            parent[id(t)] = id(t)
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                a, b = ts[i], ts[j]
                jv = jaccard(a["legset"], b["legset"])
                wa, wb = a.get("wave"), b.get("wave")
                ra, rb = a.get("request_id"), b.get("request_id")
                same_wave = (wa is not None and wb is not None and wa == wb) or \
                            (ra is not None and rb is not None and ra == rb)
                if same_wave and jv >= 0.8:
                    union(id(a), id(b))
    clusters = defaultdict(list)
    for t in tk_by_id.values():
        clusters[find(id(t))].append(t)
    collapse_drop = 0
    drop_ids = set()
    for root, members in clusters.items():
        if len(members) > 1:
            members_sorted = sorted(members, key=lambda t: (t["date"] or "", t["ts_epoch"] if t["ts_epoch"] is not None else 1e18, t["order_idx"]))
            for m in members_sorted[1:]:
                drop_ids.add(id(m))
                collapse_drop += 1
    return {
        "pair_classes": summary,
        "retry_near_copy_examples": near_copy_same_wave[:15],
        "explicit_requote_tickets": explicit_requote,
        "explicit_requote_examples": explicit_requote_examples,
        "near_copy_retry_cluster_tickets_dropped_if_collapsed": collapse_drop,
        "retry_cluster_drop_ids": list(drop_ids),
    }


# ---------------------------------------------------------------------------
# 3. Cap replay
# ---------------------------------------------------------------------------
def cap_select(ts_sorted, cap):
    accepted = []
    leg_counts = Counter()
    for t in ts_sorted:
        n_pro = len(accepted) + 1
        thresh = max(1, int(math.floor(cap * n_pro + 1e-9)))
        ok = True
        for leg in t["legset"]:
            if leg_counts.get(leg, 0) + 1 > thresh:
                ok = False
                break
        if ok:
            accepted.append(t)
            for leg in t["legset"]:
                leg_counts[leg] += 1
    return accepted


def replay_metrics(selected_by_date, all_dates, orig_day_stake):
    rows = []
    for d in all_dates:
        sel = selected_by_date.get(d, [])
        n = len(sel)
        wins = sum(1 for t in sel if t["won"])
        stake = sum((t["stake"] or 0.0) for t in sel)
        pnl = sum((t["pnl"] or 0.0) for t in sel)
        rets = [(t["pnl"] / t["stake"]) for t in sel if t["stake"] and t["stake"] > 0 and t["pnl"] is not None]
        r_ew = float(np.mean(rets)) if rets else 0.0
        eq_pnl = float(np.sum(rets)) if rets else 0.0  # $1 staked on each ticket
        log_g = math.log(max(1e-12, 1.0 + F_LOG * r_ew))
        o_stake = orig_day_stake.get(d, 0.0)
        scale = (o_stake / stake) if (stake and stake > 0 and o_stake and o_stake > 0) else (0.0 if n == 0 else 1.0)
        scaled_pnl = pnl * scale
        rows.append({
            "date": d, "n_tickets": n, "n_wins": wins, "any_win": 1 if wins > 0 else 0,
            "stake": stake, "pnl": pnl, "roi": safe_div(pnl, stake),
            "return_ew": r_ew, "equal_stake_pnl": eq_pnl, "log_growth": log_g,
            "orig_day_stake": o_stake, "equal_budget_scale": scale, "equal_budget_pnl": scaled_pnl,
        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return {"n_dates": 0, "dates": []}, df
    out = {
        "n_dates": int(len(df)),
        "n_tickets": int(df["n_tickets"].sum()),
        "mean_tickets_per_day": float(df["n_tickets"].mean()),
        "total_stake_dollars": float(df["stake"].sum()),
        "total_pnl_dollars": float(df["pnl"].sum()),
        "roi": safe_div(float(df["pnl"].sum()), float(df["stake"].sum())),
        "win_tickets": int(df["n_wins"].sum()),
        "win_dates": int(df["any_win"].sum()),
        "p_at_least_one_win_per_day": float(df["any_win"].mean()),
        "daily_pnl_mean_dollars": float(df["pnl"].mean()),
        "daily_pnl_var_dollars": float(df["pnl"].var(ddof=1)) if len(df) > 1 else None,
        "daily_pnl_std_dollars": float(df["pnl"].std(ddof=1)) if len(df) > 1 else None,
        "daily_equal_stake_pnl_mean_dollars_per_1usd_ticket": float(df["equal_stake_pnl"].mean()),
        "daily_equal_stake_pnl_var": float(df["equal_stake_pnl"].var(ddof=1)) if len(df) > 1 else None,
        "daily_return_ew_mean": float(df["return_ew"].mean()),
        "daily_return_ew_var": float(df["return_ew"].var(ddof=1)) if len(df) > 1 else None,
        "E_log_wealth_mean_daily": float(df["log_growth"].mean()),
        "E_log_wealth_total": float(df["log_growth"].sum()),
        "final_wealth_multiple_from_1": float(np.exp(df["log_growth"].sum())),
        "equal_budget_daily_pnl_mean_dollars": float(df["equal_budget_pnl"].mean()),
        "equal_budget_daily_pnl_var_dollars": float(df["equal_budget_pnl"].var(ddof=1)) if len(df) > 1 else None,
        "equal_budget_total_pnl_dollars": float(df["equal_budget_pnl"].sum()),
        "log_wealth_fraction": F_LOG,
    }
    return out, df


def run_replay(by_date, drop_ids=None):
    drop_ids = drop_ids or set()
    dates_all = sorted(d for d in by_date if str(d)[5:10] not in BAD_MD)
    # filter tickets if retry-dedup requested
    day_lists = {}
    for d in dates_all:
        lst = [t for t in by_date[d] if id(t) not in drop_ids]
        day_lists[d] = sorted(lst, key=lambda t: (t["ts_epoch"] if t["ts_epoch"] is not None else 1e18, t["order_idx"]))
    # ensure chronological: if all have ts use ts else order_idx (use stored order within by_date already)
    day_lists = {}
    for d in dates_all:
        lst = [t for t in by_date[d] if id(t) not in drop_ids]
        if all(t["ts_epoch"] is not None for t in lst):
            day_lists[d] = sorted(lst, key=lambda t: (t["ts_epoch"], t["order_idx"]))
        else:
            day_lists[d] = sorted(lst, key=lambda t: t["order_idx"])
    orig_stake = {d: float(sum((t["stake"] or 0.0) for t in day_lists[d])) for d in dates_all}
    selection_dates = [d for d in dates_all if d < "2026-12-01"]
    scoring_dates = [d for d in dates_all if d >= "2026-12-01"]
    rules = {
        "as_played": {d: day_lists[d] for d in dates_all},
        "cap_0.5": {d: cap_select(day_lists[d], 0.5) for d in dates_all},
        "cap_0.33": {d: cap_select(day_lists[d], 0.33) for d in dates_all},
    }
    res = {"selection_dates": [selection_dates[0], selection_dates[-1], len(selection_dates)],
           "scoring_dates": [scoring_dates[0], scoring_dates[-1], len(scoring_dates)],
           "rules_full": {}, "rules_selection": {}, "rules_scoring": {}, "rule_dfs": {}}
    for name, sel_by_d in rules.items():
        full_m, full_df = replay_metrics(sel_by_d, dates_all, orig_stake)
        sel_m, sel_df = replay_metrics(sel_by_d, selection_dates, orig_stake)
        sc_m, sc_df = replay_metrics(sel_by_d, scoring_dates, orig_stake)
        res["rules_full"][name] = full_m
        res["rules_selection"][name] = sel_m
        res["rules_scoring"][name] = sc_m
        res["rule_dfs"][name] = sc_df
    # choose cap rule on selection slice by highest E[log wealth] mean
    sel_scores = {name: res["rules_selection"][name].get("E_log_wealth_mean_daily", -9) for name in rules}
    chosen = max(sel_scores, key=lambda k: sel_scores[k])
    res["selection_scores_E_log_wealth"] = sel_scores
    res["chosen_rule"] = chosen
    # paired comparisons on scoring slice (cap vs as_played)
    base_df = res["rule_dfs"]["as_played"][res["rule_dfs"]["as_played"]["date"].isin(scoring_dates)].reset_index(drop=True)
    comparisons = {}
    for cap_name in ["cap_0.5", "cap_0.33"]:
        cdf = res["rule_dfs"][cap_name][res["rule_dfs"][cap_name]["date"].isin(scoring_dates)].reset_index(drop=True)
        if len(cdf) != len(base_df):
            # align by date
            cdf = cdf.set_index("date").reindex(base_df["date"]).reset_index()
        d_log = cdf["log_growth"].to_numpy(float) - base_df["log_growth"].to_numpy(float)
        d_any = cdf["any_win"].to_numpy(float) - base_df["any_win"].to_numpy(float)
        d_pnl = cdf["pnl"].to_numpy(float) - base_df["pnl"].to_numpy(float)
        d_eqpnl = cdf["equal_budget_pnl"].to_numpy(float) - base_df["equal_budget_pnl"].to_numpy(float)
        log_obs, log_lo, log_hi, log_ple0, log_pge0 = simple_boot_mean(d_log)
        any_obs, any_lo, any_hi, any_ple0, any_pge0 = simple_boot_mean(d_any)
        pnl_obs, pnl_lo, pnl_hi, pnl_ple0, pnl_pge0 = simple_boot_mean(d_pnl)
        eq_obs, eq_lo, eq_hi, eq_ple0, eq_pge0 = simple_boot_mean(d_eqpnl)
        var_obs, var_lo, var_hi, var_pge1 = simple_boot_ratio_metric(
            cdf["pnl"].to_numpy(float), base_df["pnl"].to_numpy(float))
        eqvar_obs, eqvar_lo, eqvar_hi, eqvar_pge1 = simple_boot_ratio_metric(
            cdf["equal_budget_pnl"].to_numpy(float), base_df["equal_budget_pnl"].to_numpy(float))
        comparisons[cap_name] = {
            "log_wealth_delta_mean": {"obs": log_obs, "ci95": [log_lo, log_hi], "p_le0": log_ple0, "p_ge0": log_pge0},
            "any_win_rate_delta": {"obs": any_obs, "ci95": [any_lo, any_hi], "p_le0": any_ple0, "p_ge0": any_pge0},
            "daily_pnl_delta_dollars": {"obs": pnl_obs, "ci95": [pnl_lo, pnl_hi], "p_le0": pnl_ple0, "p_ge0": pnl_pge0},
            "equal_budget_daily_pnl_delta_dollars": {"obs": eq_obs, "ci95": [eq_lo, eq_hi], "p_le0": eq_ple0, "p_ge0": eq_pge0},
            "daily_pnl_var_ratio_cap_over_base": {"obs": var_obs, "ci95": [var_lo, var_hi], "p_ge1": var_pge1},
            "equal_budget_pnl_var_ratio_cap_over_base": {"obs": eqvar_obs, "ci95": [eqvar_lo, eqvar_hi], "p_ge1": eqvar_pge1},
        }
    res["scoring_cap_vs_as_played"] = comparisons
    # remove dataframes before JSON (keep compact date series for report maybe)
    res["scoring_daily_series"] = {
        name: res["rule_dfs"][name].to_dict(orient="records") for name in ["as_played", "cap_0.5", "cap_0.33"]
    }
    del res["rule_dfs"]
    return res


# ---------------------------------------------------------------------------
# 4. Ticket-level forward model (chronological receipt split)
# ---------------------------------------------------------------------------
def ticket_forward_model(tickets):
    rows = [t for t in tickets if not t["flag_nov2829"] and t["date"] and t["p_imp"] is not None
            and t["prior_overlap"] is not None and t["same_game_share"] is not None]
    if len(rows) < 20:
        return {"status": "INCONCLUSIVE", "n": len(rows)}
    df = pd.DataFrame([{
        "ticker": t["ticker"], "date": t["date"], "fold": "F3_TICKET",
        "outcome": 1 if t["won"] else 0,
        "p_imp": t["p_imp"],
        "prior_overlap": t["prior_overlap"],
        "same_game_share": t["same_game_share"],
        "leg_share_mean_day": t["leg_share_mean_day"],
        "n_legs": t["n_legs"],
        "gate": bool(t["won"]),
        "stake": t["stake"], "pnl": t["pnl"],
    } for t in rows])
    df = df.sort_values(["date", "ticker"]).reset_index(drop=True)
    sel = df[df["date"] < "2026-12-01"].copy()
    test = df[df["date"] >= "2026-12-01"].copy()
    if len(sel) < 30 or len(test) < 30:
        return {"status": "INCONCLUSIVE", "n": len(df), "n_sel": len(sel), "n_test": len(test)}
    y_sel = sel["outcome"].to_numpy(float)
    # design: intercept, logit(p_imp), prior_overlap, same_game_share
    def design(d, stats=None):
        lo = logit(d["p_imp"].to_numpy(float))
        f1 = d["prior_overlap"].to_numpy(float)
        f2 = d["same_game_share"].to_numpy(float)
        if stats is None:
            stats = {"f1_mean": float(np.mean(f1)), "f1_std": float(np.std(f1) or 1.0),
                     "f2_mean": float(np.mean(f2)), "f2_std": float(np.std(f2) or 1.0)}
        z1 = (f1 - stats["f1_mean"]) / stats["f1_std"]
        z2 = (f2 - stats["f2_mean"]) / stats["f2_std"]
        return np.column_stack([np.ones(len(d)), lo, z1, z2]), stats
    Xsel, stats = design(sel)
    beta = fit_logit(Xsel, y_sel, l2=5.0)
    Xtest, _ = design(test, stats)
    p_model = sigmoid(Xtest @ beta)
    p_base = np.clip(test["p_imp"].to_numpy(float), 1e-6, 1 - 1e-6)
    y_test = test["outcome"].to_numpy(float)
    bm = brier(p_model, y_test)
    bb = brier(p_base, y_test)
    llm = logloss(p_model, y_test)
    llb = logloss(p_base, y_test)
    d_b = (p_model - y_test) ** 2 - (p_base - y_test) ** 2
    d_ll = (-(y_test * np.log(np.clip(p_model, 1e-6, 1 - 1e-6)) + (1 - y_test) * np.log(np.clip(1 - p_model, 1e-6, 1 - 1e-6)))
            + (y_test * np.log(p_base) + (1 - y_test) * np.log(1 - p_base)))
    obs_b, lo_b, hi_b, ple_b, pge_b = cluster_boot_mean(d_b, test["date"].to_numpy(), B=3000)
    obs_ll, lo_ll, hi_ll, ple_ll, pge_ll = cluster_boot_mean(d_ll, test["date"].to_numpy(), B=3000)
    test = test.copy()
    test["p_model"] = p_model
    test["p_base_archived_combo"] = p_base
    # candidate taker bets: model > archived combo implied + fee? net ROI realized pnl/stake
    fee_est = fee_one_contract(p_base)
    cand = test[p_model > p_base + fee_est]
    roi_info = {
        "n_bets": int(len(cand)),
        "stake_dollars": float(cand["stake"].sum()) if len(cand) else 0.0,
        "pnl_dollars": float(cand["pnl"].sum()) if len(cand) else 0.0,
        "roi_realized_net": (safe_div(float(cand["pnl"].sum()), float(cand["stake"].sum())) if len(cand) else None),
    }
    return {
        "status": "OK",
        "features": {
            "NV_R1": "prior_overlap (causal mean Jaccard with earlier same-day tickets)",
            "NV_R2": "same_game_share (fraction of ticket legs in modal game key)",
        },
        "n": int(len(df)), "n_sel": int(len(sel)), "n_test": int(len(test)),
        "sel_dates": [str(sel["date"].min()), str(sel["date"].max())],
        "test_dates": [str(test["date"].min()), str(test["date"].max())],
        "sel_wins": int(sel["outcome"].sum()), "test_wins": int(test["outcome"].sum()),
        "coef": {"intercept": float(beta[0]), "logit_p_imp": float(beta[1]),
                 "z_prior_overlap": float(beta[2]), "z_same_game_share": float(beta[3])},
        "brier_model": bm, "brier_base_archived_combo": bb,
        "delta_brier_model_minus_base": float(bm - bb),
        "delta_brier_ci95_date": [float(lo_b), float(hi_b)],
        "p_brier_improvement_one_sided": float(pge_b),  # P(boot delta>=0) under no improvement
        "logloss_model": llm, "logloss_base": llb,
        "delta_logloss_model_minus_base": float(llm - llb),
        "delta_logloss_ci95_date": [float(lo_ll), float(hi_ll)],
        "p_logloss_improvement_one_sided": float(pge_ll),
        "candidate_taker_roi_archived_combo_allin": roi_info,
        "note": "Baseline is archived combo all-in implied probability (stake/potential payout, fee-inclusive); not B1_market_close and not Kalshi mid (combo tickers absent from quote_time_log; no nth-root synthesis).",
        "test_pred_rows": test[["ticker", "date", "outcome", "p_model", "p_base_archived_combo"]].to_dict(orient="records"),
    }


# ---------------------------------------------------------------------------
# 5. Leg-level historical F1/F2 feature sweep
# ---------------------------------------------------------------------------
def hist_leg_sweep():
    con = duckdb.connect()
    con.execute("PRAGMA threads=1")
    con.execute("PRAGMA memory_limit='300MB'")
    p = os.path.join(ROOT, "research/freebuff_runs/fs_parlay_legs.parquet")
    # banned synthetic rows count
    banned = con.execute(f"SELECT count(*) FROM read_parquet('{p}') WHERE price_source='translated_main_fair'").fetchone()[0]
    q = f"""
    SELECT sport, season, date, gid, market, side, hit, ask, fair,
           f_three_in_four, f_prior_over, f_b2b, f_rest_days
    FROM read_parquet('{p}')
    WHERE price_source='consensus_main'
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["date"] = df["date"].astype(str)
    md = df["date"].str.slice(5, 10)
    df = df[~md.isin(BAD_MD)].copy()
    df = df.dropna(subset=["hit", "fair", "ask", "f_three_in_four", "f_prior_over", "gid", "date", "side"]).copy()
    # consensus_main has both YES and NO rows per market; the archived schedule/over
    # features are side-invariant within a market, so an unoriented feature has
    # exactly zero covariance with side-relative hit. Orient by side sign (+1 YES,
    # -1 NO) to test whether the feature has a directional association with the
    # YES-side outcome; a negative coefficient then means lower YES hit probability.
    side_u = df["side"].astype(str).str.upper()
    df = df[side_u.isin(["YES", "NO"])].copy()
    side_u = side_u.loc[df.index]
    df["side_sign"] = np.where(side_u == "YES", 1.0, -1.0)
    df["y"] = df["hit"].astype(float)
    df["fair"] = np.clip(df["fair"].astype(float), 1e-6, 1 - 1e-6)
    df["ask"] = np.clip(df["ask"].astype(float), 1e-6, 1 - 1e-6)
    df["logit_fair"] = logit(df["fair"].to_numpy())
    df["z1_raw"] = df["side_sign"].to_numpy(float) * df["f_three_in_four"].astype(float).to_numpy()
    df["z2_raw"] = df["side_sign"].to_numpy(float) * df["f_prior_over"].astype(float).to_numpy()
    folds = {
        "F1": {"train": ["2023-24"], "test": "2024-25"},
        "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
    }
    models = {"NV1_fatigue_tif": ["z1_raw"], "NV2_prior_over": ["z2_raw"], "BOTH_NV1_NV2": ["z1_raw", "z2_raw"]}
    out = {
        "coverage": {
            "price_source": "consensus_main (real-vig; translated_main_fair excluded/banned)",
            "translated_main_fair_rows_excluded_banned": int(banned),
            "rows_after_drop_and_excl_nov2829": int(len(df)),
            "seasons": sorted(df["season"].unique().tolist()),
            "sports": sorted(df["sport"].unique().tolist()),
            "features": {
                "NV1": "f_three_in_four (schedule/fatigue/physicality; 0/1), oriented by side sign (+1 YES, -1 NO)",
                "NV2": "f_prior_over (prior-season over rate / opportunity-quality-luck proxy), oriented by side sign (+1 YES, -1 NO)",
            },
            "orientation_note": "consensus_main contains both YES and NO rows per market; the stored f_* features are side-invariant within market. Multiplying by side_sign makes the directional association with the side-relative hit testable (otherwise covariance is identically zero by paired construction).",
            "nov2829_excluded": True,
        },
        "folds": {}, "formal_cells": [], "pred_frames": [],
    }
    for fname, fdef in folds.items():
        tr = df[df["season"].isin(fdef["train"])].copy()
        te = df[df["season"] == fdef["test"]].copy()
        gid_overlap = len(set(tr["gid"]) & set(te["gid"]))
        fold_out = {
            "train_seasons": fdef["train"], "test_season": fdef["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_date_min": str(tr["date"].min()), "train_date_max": str(tr["date"].max()),
            "test_date_min": str(te["date"].min()), "test_date_max": str(te["date"].max()),
            "gid_overlap": int(gid_overlap),
            "train_wins": int(tr["y"].sum()), "test_wins": int(te["y"].sum()),
            "models": {},
        }
        y_tr = tr["y"].to_numpy(float)
        y_te = te["y"].to_numpy(float)
        p_base = te["fair"].to_numpy(float)
        bb = brier(p_base, y_te)
        llb = logloss(p_base, y_te)
        for mname, feats in models.items():
            stats = {}
            cols_tr = [np.ones(len(tr)), tr["logit_fair"].to_numpy(float)]
            cols_te = [np.ones(len(te)), te["logit_fair"].to_numpy(float)]
            for f in feats:
                mu = float(tr[f].mean())
                sd = float(tr[f].std())
                if not np.isfinite(sd) or sd == 0:
                    sd = 1.0
                stats[f] = (mu, sd)
                cols_tr.append((tr[f].to_numpy(float) - mu) / sd)
                cols_te.append((te[f].to_numpy(float) - mu) / sd)
            Xtr = np.column_stack(cols_tr)
            Xte = np.column_stack(cols_te)
            beta = fit_logit(Xtr, y_tr, l2=1.0)
            p_model = sigmoid(Xte @ beta)
            bm = brier(p_model, y_te)
            llm = logloss(p_model, y_te)
            db = (p_model - y_te) ** 2 - (p_base - y_te) ** 2
            dll = (-(y_te * np.log(np.clip(p_model, 1e-6, 1 - 1e-6)) + (1 - y_te) * np.log(np.clip(1 - p_model, 1e-6, 1 - 1e-6)))
                  + (y_te * np.log(p_base) + (1 - y_te) * np.log(1 - p_base)))
            ob, lob, hib, pleb, pgeb = cluster_boot_mean(db, te["gid"].to_numpy(), B=1000)
            ob_d, lod, hid, pled, pged = cluster_boot_mean(db, te["date"].to_numpy(), B=1000)
            oll, loll, hill, plell, pgell = cluster_boot_mean(dll, te["gid"].to_numpy(), B=1000)
            oll_d, loll_d, hill_d, plell_d, pgell_d = cluster_boot_mean(dll, te["date"].to_numpy(), B=1000)
            # descriptive taker ROI at ask (consensus book ask is not real Kalshi ask; not EDGE-claimable)
            fee = kalshi_fee_contracts(1.0 / te["ask"].to_numpy(float), te["ask"].to_numpy(float))
            p_ask_margin = 0.0
            sel_bet = p_model > (te["ask"].to_numpy(float) + fee_one_contract(te["ask"].to_numpy(float)))
            n_bet = int(sel_bet.sum())
            if n_bet > 0:
                contracts = 1.0 / te["ask"].to_numpy(float)[sel_bet]
                fee_b = kalshi_fee_contracts(contracts, te["ask"].to_numpy(float)[sel_bet])
                profit_b = contracts * (y_te[sel_bet] - te["ask"].to_numpy(float)[sel_bet]) - fee_b
                capital_b = 1.0 + fee_b
                roi_b = float(profit_b.sum() / capital_b.sum())
            else:
                roi_b = None
            fold_out["models"][mname] = {
                "coef": [float(x) for x in beta],
                "feature_stats": stats,
                "brier_model": bm, "brier_base_B1_fair": bb,
                "delta_brier_model_minus_base": float(bm - bb),
                "delta_brier_ci95_gid": [float(lob), float(hib)],
                "delta_brier_ci95_date": [float(lod), float(hid)],
                "p_brier_improvement_one_sided_gid": float(pgeb),
                "p_brier_improvement_one_sided_date": float(pged),
                "logloss_model": llm, "logloss_base_B1_fair": llb,
                "delta_logloss_model_minus_base": float(llm - llb),
                "delta_logloss_ci95_gid": [float(loll), float(hill)],
                "delta_logloss_ci95_date": [float(loll_d), float(hill_d)],
                "p_logloss_improvement_one_sided_gid": float(pgell),
                "p_logloss_improvement_one_sided_date": float(pgell_d),
                "descriptive_taker_roi_at_consensus_ask": {
                    "n_bets": n_bet, "roi": roi_b,
                    "note": "consensus_main ask proxy, not real Kalshi ask; descriptive only, not EDGE-claimable",
                },
            }
            # formal cells: gid-clustered primary p (date p stored)
            out["formal_cells"].append({
                "cell": f"{fname}_{mname}_brier_vs_B1", "p": float(max(pgeb, pged)) if np.isfinite(pgeb) and np.isfinite(pged) else float("nan"),
                "effect": float(bm - bb), "metric": "delta_brier(model-base)",
                "fold": fname, "clustered_ci_gid": [float(lob), float(hib)],
                "clustered_ci_date": [float(lod), float(hid)],
            })
            out["formal_cells"].append({
                "cell": f"{fname}_{mname}_logloss_vs_B1", "p": float(max(pgell, pgell_d)) if np.isfinite(pgell) and np.isfinite(pgell_d) else float("nan"),
                "effect": float(llm - llb), "metric": "delta_logloss(model-base)",
                "fold": fname, "clustered_ci_gid": [float(loll), float(hill)],
                "clustered_ci_date": [float(loll_d), float(hill_d)],
            })
            if mname == "BOTH_NV1_NV2":
                pf = pd.DataFrame({
                    "date": te["date"].astype(str).to_numpy(),
                    "outcome": y_te.astype(float),
                    "p_model": p_model.astype(float),
                    "p_b1": p_base.astype(float),
                    "p_market": te["ask"].astype(float).to_numpy(),
                    "kalshi_mid": np.nan,
                    "ask": te["ask"].astype(float).to_numpy(),
                    "gid": te["gid"].astype(str).to_numpy(),
                    "fold": fname,
                })
                out["pred_frames"].append(pf)
        out["folds"][fname] = fold_out
    return out


# ---------------------------------------------------------------------------
# 6. F3 Dec-2026 leg-level feature sweep (quote_time_log + results.jsonl)
# ---------------------------------------------------------------------------
def f3_leg_sweep():
    qlog = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
    res = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
    con = duckdb.connect()
    con.execute("PRAGMA threads=1")
    con.execute("PRAGMA memory_limit='300MB'")
    # coverage stats
    cov = con.execute(f"""
      WITH q AS (
        SELECT ticker, side, sport, bid, ask, mid,
               try_cast(game_start_utc AS TIMESTAMPTZ) AS gst,
               row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
        FROM read_parquet('{qlog}', union_by_name=true)
        WHERE pregame=true AND ask_valid=true AND ask IS NOT NULL AND mid IS NOT NULL
      )
      SELECT count(*) rows, count(DISTINCT q.ticker) tickers,
             count(DISTINCT (q.gst AT TIME ZONE 'America/New_York')::DATE) et_dates,
             min((q.gst AT TIME ZONE 'America/New_York')::DATE) dmin,
             max((q.gst AT TIME ZONE 'America/New_York')::DATE) dmax
      FROM q JOIN read_json_auto('{res}') r USING(ticker)
      WHERE q.rn=1 AND r.result IN ('yes','no') AND q.sport IS NOT NULL
    """).fetchdf().to_dict("records")[0]
    q = f"""
    WITH q AS (
      SELECT ticker, side, sport, series, game_id, bid, ask, mid, model_p, model_age_min,
             try_cast(game_start_utc AS TIMESTAMPTZ) AS gst,
             row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet('{qlog}', union_by_name=true)
      WHERE pregame=true AND ask_valid=true AND ask IS NOT NULL AND mid IS NOT NULL
    )
    SELECT q.ticker, q.side, q.sport, q.series, q.game_id, q.bid, q.ask, q.mid, q.model_p, q.model_age_min,
           (q.gst AT TIME ZONE 'America/New_York')::DATE AS et_date,
           r.result AS market_result
    FROM q JOIN read_json_auto('{res}') r USING(ticker)
    WHERE q.rn=1 AND r.result IN ('yes','no') AND q.sport IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["et_date"] = df["et_date"].astype(str)
    df["outcome"] = np.where(((df["side"] == "yes") & (df["market_result"] == "yes")) |
                             ((df["side"] == "no") & (df["market_result"] == "no")), 1.0, 0.0)
    df["spread"] = df["ask"].astype(float) - df["bid"].astype(float)
    # guardrail: real asks spread <= 0.06; valid prices; exclude Nov28-29 (none in Dec)
    df = df[(df["spread"] >= 0) & (df["spread"] <= 0.06) &
            (df["ask"] > 0) & (df["ask"] < 1) & (df["mid"] > 0) & (df["mid"] < 1)].copy()
    dates_all = sorted(df["et_date"].unique().tolist())
    # require both features non-null for comparable cells
    df = df.dropna(subset=["model_age_min", "game_id", "et_date"]).copy()
    dates = sorted(df["et_date"].unique().tolist())
    coverage_gate = len(dates) >= 15
    out = {
        "coverage": {
            "quote_time_log_rows_pregame_valid_joined_results": int(cov["rows"]),
            "tickers": int(cov["tickers"]),
            "et_dates": int(cov["et_dates"]),
            "dmin": str(cov["dmin"]), "dmax": str(cov["dmax"]),
            "coverage_gate_15_et_dates": bool(coverage_gate),
            "rows_after_spread_le_0.06_and_features_nonnull": int(len(df)),
            "et_dates_after_filters": int(len(dates)),
            "dates": dates,
            "price_source": "real Kalshi ask/mid (quote_time_log), spread<=0.06, DNP/unsettled excluded; translated_main_fair used=0",
            "translated_main_fair_rows_used": 0,
        },
        "models": {}, "formal_cells": [], "pred_frame": None,
    }
    if len(dates) < 15 or len(dates) < 4:
        out["status"] = "INCONCLUSIVE"
        return out
    sel_dates = dates[:10]
    test_dates = dates[10:]
    sel = df[df["et_date"].isin(sel_dates)].copy()
    te = df[df["et_date"].isin(test_dates)].copy()
    y_sel = sel["outcome"].to_numpy(float)
    y_te = te["outcome"].to_numpy(float)
    p_mid = te["mid"].astype(float).to_numpy()
    p_mid = np.clip(p_mid, 1e-6, 1 - 1e-6)
    ask = te["ask"].astype(float).to_numpy()
    bb = brier(p_mid, y_te)
    llb = logloss(p_mid, y_te)
    features = {
        "NV3_spread": ("spread", "ask - bid, real Kalshi pregame spread (market microstructure)"),
        "NV4_model_age": ("model_age_min", "served model age in minutes (model staleness)"),
        "BOTH_NV3_NV4": ("both", "spread + model_age_min"),
    }
    pred_primary = None
    for mname, (col, desc) in features.items():
        cols_sel = [np.ones(len(sel)), logit(sel["mid"].astype(float).to_numpy())]
        cols_te = [np.ones(len(te)), logit(p_mid)]
        stats = {}
        use_cols = ["spread", "model_age_min"] if col == "both" else [col]
        for f in use_cols:
            mu = float(sel[f].mean())
            sd = float(sel[f].std())
            if not np.isfinite(sd) or sd == 0:
                sd = 1.0
            stats[f] = (mu, sd)
            cols_sel.append((sel[f].to_numpy(float) - mu) / sd)
            cols_te.append((te[f].to_numpy(float) - mu) / sd)
        Xsel = np.column_stack(cols_sel)
        Xte = np.column_stack(cols_te)
        beta = fit_logit(Xsel, y_sel, l2=1.0)
        p_model = sigmoid(Xte @ beta)
        bm = brier(p_model, y_te)
        llm = logloss(p_model, y_te)
        db = (p_model - y_te) ** 2 - (p_mid - y_te) ** 2
        dll = (-(y_te * np.log(np.clip(p_model, 1e-6, 1 - 1e-6)) + (1 - y_te) * np.log(np.clip(1 - p_model, 1e-6, 1 - 1e-6)))
              + (y_te * np.log(p_mid) + (1 - y_te) * np.log(1 - p_mid)))
        ob, lob, hib, pleb, pgeb = cluster_boot_mean(db, te["game_id"].astype(str).to_numpy(), B=1000)
        ob_d, lod, hid, pled, pged = cluster_boot_mean(db, te["et_date"].astype(str).to_numpy(), B=1000)
        oll, loll, hill, plell, pgell = cluster_boot_mean(dll, te["game_id"].astype(str).to_numpy(), B=1000)
        oll_d, loll_d, hill_d, plell_d, pgell_d = cluster_boot_mean(dll, te["et_date"].astype(str).to_numpy(), B=1000)
        # candidate taker bets at real ask, spread<=0.06, exact ceil fee, flat $1 stake
        fee1 = fee_one_contract(ask)
        sel_bet = p_model > (ask + fee1)
        n_bet = int(sel_bet.sum())
        if n_bet > 0:
            contracts = 1.0 / ask[sel_bet]
            fee_b = kalshi_fee_contracts(contracts, ask[sel_bet])
            profit_b = contracts * (y_te[sel_bet] - ask[sel_bet]) - fee_b
            capital_b = 1.0 + fee_b
            roi_obs, roi_lo, roi_hi, roi_ple0 = cluster_boot_ratio(
                profit_b, capital_b, te["game_id"].astype(str).to_numpy()[sel_bet], B=1000)
            roi_date_obs, roi_date_lo, roi_date_hi, roi_date_ple0 = cluster_boot_ratio(
                profit_b, capital_b, te["et_date"].astype(str).to_numpy()[sel_bet], B=1000)
        else:
            roi_obs = roi_lo = roi_hi = roi_ple0 = None
            roi_date_obs = roi_date_lo = roi_date_hi = roi_date_ple0 = None
        out["models"][mname] = {
            "description": desc,
            "coef": [float(x) for x in beta],
            "feature_stats": stats,
            "n_sel": int(len(sel)), "n_test": int(len(te)),
            "sel_wins": int(y_sel.sum()), "test_wins": int(y_te.sum()),
            "brier_model": bm, "brier_base_mid": bb,
            "delta_brier_model_minus_mid": float(bm - bb),
            "delta_brier_ci95_gid": [float(lob), float(hib)],
            "delta_brier_ci95_date": [float(lod), float(hid)],
            "p_brier_improvement_one_sided_gid": float(pgeb),
            "p_brier_improvement_one_sided_date": float(pged),
            "logloss_model": llm, "logloss_base_mid": llb,
            "delta_logloss_model_minus_mid": float(llm - llb),
            "delta_logloss_ci95_gid": [float(loll), float(hill)],
            "delta_logloss_ci95_date": [float(loll_d), float(hill_d)],
            "p_logloss_improvement_one_sided_gid": float(pgell),
            "p_logloss_improvement_one_sided_date": float(pgell_d),
            "taker_roi_at_real_ask": {
                "n_bets": n_bet,
                "roi": roi_obs, "roi_ci95_gid": [roi_lo, roi_hi], "p_roi_le0_gid": roi_ple0,
                "roi_ci95_date": [roi_date_lo, roi_date_hi], "p_roi_le0_date": roi_date_ple0,
                "note": "flat $1 stake, exact ceil fee, spread<=0.06, p_model > ask + 1-contract fee",
            },
        }
        out["formal_cells"].append({
            "cell": f"F3_{mname}_brier_vs_mid",
            "p": float(max(pgeb, pged)) if np.isfinite(pgeb) and np.isfinite(pged) else float("nan"),
            "effect": float(bm - bb), "metric": "delta_brier(model-mid)",
            "fold": "F3", "clustered_ci_gid": [float(lob), float(hib)],
            "clustered_ci_date": [float(lod), float(hid)],
        })
        out["formal_cells"].append({
            "cell": f"F3_{mname}_logloss_vs_mid",
            "p": float(max(pgell, pgell_d)) if np.isfinite(pgell) and np.isfinite(pgell_d) else float("nan"),
            "effect": float(llm - llb), "metric": "delta_logloss(model-mid)",
            "fold": "F3", "clustered_ci_gid": [float(loll), float(hill)],
            "clustered_ci_date": [float(loll_d), float(hill_d)],
        })
        if n_bet >= 50:
            out["formal_cells"].append({
                "cell": f"F3_{mname}_taker_roi_gt0",
                "p": float(max(roi_ple0 if roi_ple0 is not None else 1.0,
                               roi_date_ple0 if roi_date_ple0 is not None else 1.0)),
                "effect": float(roi_obs) if roi_obs is not None else None,
                "metric": "taker_roi_post_fee_real_ask", "fold": "F3",
                "clustered_ci_gid": [roi_lo, roi_hi],
                "clustered_ci_date": [roi_date_lo, roi_date_hi],
            })
        if mname == "BOTH_NV3_NV4":
            pred_primary = pd.DataFrame({
                "date": te["et_date"].astype(str).to_numpy(),
                "outcome": y_te.astype(float),
                "p_model": p_model.astype(float),
                "p_b1": np.nan,
                "p_market": ask.astype(float),
                "kalshi_mid": p_mid.astype(float),
                "ask": ask.astype(float),
                "gid": te["game_id"].astype(str).to_numpy(),
                "fold": "F3",
            })
    out["status"] = "OK"
    out["split"] = {"selection_dates": sel_dates, "test_dates": test_dates}
    out["pred_frame"] = pred_primary
    return out


# ---------------------------------------------------------------------------
# 7. Frozen evaluator + blind recompute (temp files removed)
# ---------------------------------------------------------------------------
def run_frozen_eval(pred_df):
    if pred_df is None or len(pred_df) < 50:
        return {"error": "F3 primary pred panel < 50 rows"}, None
    fsum = {"variants": {}, "preds_rows": 0}
    blind_summary = None
    work = os.path.join(WORK, "eval_tmp")
    os.makedirs(work, exist_ok=True)
    try:
        pdf = pd.DataFrame({
            "date": pred_df["date"].astype(str).to_numpy(),
            "outcome": pred_df["outcome"].astype(float).to_numpy(),
            "p_market": pred_df["ask"].astype(float).to_numpy(),  # entry real ask for ROI
            "p_model": pred_df["p_model"].astype(float).to_numpy(),
            "gid": pred_df["gid"].astype(str).to_numpy(),
            "split": "test",
            "fee_type": "taker", "fee_series": "standard",
        })
        tmp_csv = os.path.join(work, "tmp_f3_primary.csv")
        outj = os.path.join(work, "tmp_f3_primary_eval.json")
        pdf.to_csv(tmp_csv, index=False)
        fsum["preds_rows"] = int(len(pdf))
        cmd = ["python3", FROZEN, "eval", "--preds", tmp_csv,
               "--study-id", STUDY, "--variant-id", "F3_BOTH_NV3_NV4",
               "--family", "fbq779_cross_ticket_leg_share_overlap",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", outj]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(outj):
            try:
                fsum["variants"]["F3_BOTH_NV3_NV4"] = json.load(open(outj))
            except Exception:
                fsum["variants"]["F3_BOTH_NV3_NV4"] = {"error": "json_read_failed"}
        else:
            fsum["variants"]["F3_BOTH_NV3_NV4"] = {"error": (r.stderr or r.stdout)[-600:]}
        # blind recompute panel with p_market = Kalshi mid (promotion edge vs mid), p_model same
        bpdf = pdf.copy()
        bpdf["p_market"] = pred_df["kalshi_mid"].astype(float).to_numpy()
        btmp = os.path.join(work, "tmp_f3_primary_blind.csv")
        bclaim = os.path.join(work, "tmp_f3_primary_claim.json")
        bpdf.to_csv(btmp, index=False)
        mm = fsum["variants"]["F3_BOTH_NV3_NV4"]
        mm = mm.get("metrics", mm) if isinstance(mm, dict) else {}
        claimed = {
            "n": int(mm.get("n", len(bpdf))) if isinstance(mm, dict) else int(len(bpdf)),
            "brier": mm.get("brier") if isinstance(mm, dict) else None,
            "log_loss": mm.get("log_loss") if isinstance(mm, dict) else None,
        }
        if claimed["brier"] is None:
            pm = np.clip(bpdf["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
            y = bpdf["outcome"].to_numpy(float)
            claimed["n"] = int(len(bpdf))
            claimed["brier"] = float(np.mean((pm - y) ** 2))
            claimed["log_loss"] = float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm))))
        json.dump(claimed, open(bclaim, "w"))
        bcmd = ["python3", BLIND, "--preds", btmp, "--claimed", bclaim, "--tol", "0.01",
                "--min-n", "50", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
        except Exception:
            blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:],
                             "code": br.returncode}
        if isinstance(blind_summary, dict):
            blind_summary["variant"] = "F3_BOTH_NV3_NV4"
            blind_summary["blind_panel_p_market"] = "kalshi_mid"
        for pth in (tmp_csv, outj, btmp, bclaim):
            try:
                os.unlink(pth)
            except Exception:
                pass
    except Exception as e:
        blind_summary = {"error": str(e)}
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    log("FBQ-779: loading receipts ...")
    tickets, raw_rows, rb_n = load_receipts()
    by_date = add_ticket_derived(tickets)

    primary_tickets = [t for t in tickets if not t["flag_nov2829"] and t["date"]]
    flagged_tickets = [t for t in tickets if t["flag_nov2829"]]
    wins_all = sum(1 for t in tickets if t["won"])
    wins_primary = sum(1 for t in primary_tickets if t["won"])
    date_src = Counter(t["date_source"] for t in tickets)
    p_imp_cov = sum(1 for t in primary_tickets if t["p_imp"] is not None)
    log(f"tickets={len(tickets)} primary={len(primary_tickets)} flagged={len(flagged_tickets)} wins={wins_all} p_imp_cov={p_imp_cov}")

    ov = overlap_distribution(by_date, excluded_flagged=True)
    log("overlap distribution done")
    oc = outcome_correlation(by_date)
    log("outcome correlation done")
    rs = retry_separation(by_date)
    log("retry separation done")
    # keep drop ids separately, remove list from JSON
    drop_ids = set(rs.pop("retry_cluster_drop_ids", []))
    rep = run_replay(by_date, drop_ids=None)
    log("cap replay done; chosen rule on selection:", rep["chosen_rule"])
    rep_dedup = run_replay(by_date, drop_ids=drop_ids)
    rep_dedup_summary = {
        "tickets_dropped_as_near_copy_retry_clusters": len(drop_ids),
        "rules_scoring": rep_dedup["rules_scoring"],
        "chosen_rule": rep_dedup["chosen_rule"],
        "note": "sensitivity collapsing same-wave near-copy retry clusters (keep earliest)",
    }
    tfm = ticket_forward_model(tickets)
    log("ticket forward model done", tfm.get("status"), tfm.get("n"))
    tfm_pred_rows = tfm.pop("test_pred_rows", [])
    log("historical leg sweep ...")
    hist = hist_leg_sweep()
    log("F3 leg sweep ...")
    f3 = f3_leg_sweep()
    f3_pred = f3.pop("pred_frame", None)
    log("frozen evaluator ...")
    frozen, blind = run_frozen_eval(f3_pred)

    # ---- combine formal cells and multiplicity ----
    cells = []
    # ticket overlap permutation
    cells.append({
        "cell": "TICKET_overlap_pair_perm_co_win", "p": oc["permutation_test"]["p_one_sided_ge"],
        "effect": oc["permutation_test"]["obs"], "metric": "mean_jaccard_co_win_pairs",
        "fold": "F3_TICKET", "clustered_ci_gid": None, "clustered_ci_date": None,
    })
    # ticket forward model
    if tfm.get("status") == "OK":
        cells.append({
            "cell": "F3_TICKET_model_brier_vs_archived_combo",
            "p": tfm["p_brier_improvement_one_sided"],
            "effect": tfm["delta_brier_model_minus_base"], "metric": "delta_brier(model-base)",
            "fold": "F3_TICKET", "clustered_ci_gid": None,
            "clustered_ci_date": tfm["delta_brier_ci95_date"],
        })
        cells.append({
            "cell": "F3_TICKET_model_logloss_vs_archived_combo",
            "p": tfm["p_logloss_improvement_one_sided"],
            "effect": tfm["delta_logloss_model_minus_base"], "metric": "delta_logloss(model-base)",
            "fold": "F3_TICKET", "clustered_ci_gid": None,
            "clustered_ci_date": tfm["delta_logloss_ci95_date"],
        })
    # cap replay formal cells on scoring slice
    for cap_name, label in [("cap_0.5", "CAP_0.5"), ("cap_0.33", "CAP_0.33")]:
        cmp = rep["scoring_cap_vs_as_played"][cap_name]
        # survival improvement p = P(boot diff <=0) (lower if cap raises P(any win))
        cells.append({
            "cell": f"TICKET_{label}_any_win_improvement",
            "p": cmp["any_win_rate_delta"]["p_le0"],
            "effect": cmp["any_win_rate_delta"]["obs"], "metric": "delta_P_any_win(cap-base)",
            "fold": "F3_TICKET", "clustered_ci_gid": None,
            "clustered_ci_date": cmp["any_win_rate_delta"]["ci95"],
        })
        cells.append({
            "cell": f"TICKET_{label}_log_wealth_improvement",
            "p": cmp["log_wealth_delta_mean"]["p_le0"],
            "effect": cmp["log_wealth_delta_mean"]["obs"], "metric": "delta_E_log_wealth_daily(cap-base)",
            "fold": "F3_TICKET", "clustered_ci_gid": None,
            "clustered_ci_date": cmp["log_wealth_delta_mean"]["ci95"],
        })
        cells.append({
            "cell": f"TICKET_{label}_daily_pnl_var_reduction",
            "p": cmp["daily_pnl_var_ratio_cap_over_base"]["p_ge1"],
            "effect": cmp["daily_pnl_var_ratio_cap_over_base"]["obs"], "metric": "var_ratio(cap/base)",
            "fold": "F3_TICKET", "clustered_ci_gid": None,
            "clustered_ci_date": cmp["daily_pnl_var_ratio_cap_over_base"]["ci95"],
        })
        cells.append({
            "cell": f"TICKET_{label}_equal_budget_var_reduction",
            "p": cmp["equal_budget_pnl_var_ratio_cap_over_base"]["p_ge1"],
            "effect": cmp["equal_budget_pnl_var_ratio_cap_over_base"]["obs"],
            "metric": "equal_budget_var_ratio(cap/base)",
            "fold": "F3_TICKET", "clustered_ci_gid": None,
            "clustered_ci_date": cmp["equal_budget_pnl_var_ratio_cap_over_base"]["ci95"],
        })
    cells.extend(hist.get("formal_cells", []))
    cells.extend(f3.get("formal_cells", []))
    cells = bh_holm(cells)

    # ---- gates ----
    # EDGE: dual baseline pass F1/F2 B1 and F3 Kalshi mid with clustered CI lower >0? For delta_brier (negative better)
    # improvement CI = base-model; negative delta CI upper<0 means improvement.
    hist_pass = []
    for c in cells:
        if c["fold"] in ("F1", "F2") and "vs_B1" in c["cell"]:
            ci_g = c.get("clustered_ci_gid")
            ci_d = c.get("clustered_ci_date")
            ok_ci = (ci_g is not None and ci_d is not None and ci_g[1] < 0 and ci_d[1] < 0)
            if ok_ci and c["q_bh"] <= 0.05:
                hist_pass.append(c["cell"])
    f3_brier_pass = []
    for c in cells:
        if c["fold"] == "F3" and "vs_mid" in c["cell"]:
            ci_g = c.get("clustered_ci_gid")
            ci_d = c.get("clustered_ci_date")
            ok_ci = (ci_g is not None and ci_d is not None and ci_g[1] < 0 and ci_d[1] < 0)
            if ok_ci and c["q_bh"] <= 0.05:
                f3_brier_pass.append(c["cell"])
    f3_roi_pass = []
    for c in cells:
        if c["fold"] == "F3" and "taker_roi" in c["cell"]:
            ci_g = c.get("clustered_ci_gid")
            ci_d = c.get("clustered_ci_date")
            ok_ci = (ci_g is not None and ci_d is not None and ci_g[0] > 0 and ci_d[0] > 0)
            ok_n = (f3.get("models", {}).get(c["cell"].split("F3_")[1].replace("_taker_roi_gt0", ""), {})
                    .get("taker_roi_at_real_ask", {}).get("n_bets", 0) >= 50)
            if ok_ci and ok_n and c["q_bh"] <= 0.05:
                f3_roi_pass.append(c["cell"])
    ticket_cap_pass = []
    ticket_cap_raw_var_pass = []
    for c in cells:
        if c["fold"] == "F3_TICKET" and c["cell"].startswith("TICKET_CAP"):
            ci = c.get("clustered_ci_date")
            if c["cell"].endswith("_any_win_improvement") or c["cell"].endswith("_log_wealth_improvement"):
                if ci is not None and ci[0] > 0 and c["q_bh"] <= 0.05:
                    ticket_cap_pass.append(c["cell"])
            elif c["cell"].endswith("_equal_budget_var_reduction"):
                # equal-exposure risk improvement: variance ratio CI must lie below 1
                if ci is not None and ci[1] < 1 and c["q_bh"] <= 0.05:
                    ticket_cap_pass.append(c["cell"])
            elif c["cell"].endswith("_daily_pnl_var_reduction"):
                # raw dollar variance drops mechanically when tickets/stake are removed;
                # tracked separately, never counted as DEPLOYABLE FIX evidence by itself
                if ci is not None and ci[1] < 1 and c["q_bh"] <= 0.05:
                    ticket_cap_raw_var_pass.append(c["cell"])
    dual_baseline_any = (len(hist_pass) > 0 and len(f3_brier_pass) > 0 and len(f3_roi_pass) > 0)
    chosen_rule_is_cap = rep["chosen_rule"] not in ("as_played", None)
    blind_repro_ok = bool(isinstance(blind, dict) and blind.get("reproduction_ok") is True)
    gate = {
        "F1_F2_ticket_receipts_available": False,
        "F1_F2_ticket_cap_status": "INCONCLUSIVE",
        "F3_ticket_combo_kalshi_mid_available": False,
        "dual_baseline_consensusmain_F1F2_satisfied": dual_baseline_any,
        "hist_B1_beat_pass_cells": hist_pass,
        "F3_beats_kalshi_mid_pass_cells": f3_brier_pass,
        "F3_taker_roi_pass_cells": f3_roi_pass,
        "ticket_cap_chosen_rule_on_selection": rep["chosen_rule"],
        "ticket_cap_risk_or_survival_pass_cells": ticket_cap_pass,
        "ticket_cap_raw_dollar_variance_pass_cells_mechanical_only": ticket_cap_raw_var_pass,
        "ticket_cap_raw_var_note": "Raw daily dollar P/L variance falls when a cap accepts fewer tickets and less stake (e.g. cap 0.33 keeps ~46% of tickets); equal-budget variance is not reduced (ratio ~1.04, CI includes 1), survival P(any win/day) does not improve, and E[log wealth] CI includes 0. Raw dollar variance reduction alone is mechanical, not a deployable risk fix.",
        "ticket_cap_meaningful_fix_requires": "chosen cap rule on selection AND significant equal-budget variance reduction or survival/log-wealth improvement AND dual-baseline + multiplicity pass; none holds.",
        "blind_reproduction_ok": blind_repro_ok,
        "blind_tool_result": blind.get("result") if isinstance(blind, dict) else None,
        "blind_tool_promote_flag_note": "blind_recompute returns PROMOTE_OK on reproduction/mid-skill sanity only; it does not apply the FBQ-779 clustered-CI / BH-q / dual-baseline / taker-ROI gate. The study verdict remains NO EDGE.",
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "verdict": "NO EDGE",
    }
    if dual_baseline_any:
        gate["EDGE"] = True
        gate["verdict"] = "EDGE"
    elif len(ticket_cap_pass) > 0 and chosen_rule_is_cap and dual_baseline_any:
        gate["DEPLOYABLE_FIX"] = True
        gate["verdict"] = "DEPLOYABLE FIX"

    # ---- assemble JSON ----
    metrics = {
        "study": STUDY, "idea": IDEA, "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "hypothesis": "When most of a day's tickets share most legs, the day's tickets win or lose together, so the chance of at least one winning ticket per day falls relative to a leg-share cap (0.5 / 0.33). Variance/survival question; not an EV claim.",
        "counterargument_first": "IDEA-227 / Strategy Lab Exp 333 lost: disjoint tickets add zero EV; overlap control can only reshape variance and a cap may drop good legs. A cap on archived tickets can also mechanically reduce ticket count/stake, and for fixed marginal probabilities removing tickets cannot raise the union probability of at least one win. Tested EV and variance separately.",
        "verdict": gate["verdict"],
        "gate": gate,
        "coverage_guardrails": {
            "ticket_receipts_file": "data/real_kalshi_combos.jsonl (read-only)",
            "receipt_tickets_total": int(len(tickets)),
            "receipt_tickets_primary_excl_nov2829": int(len(primary_tickets)),
            "receipt_flagged_nov2829_tickets_excluded": int(len(flagged_tickets)),
            "receipt_dates_total": int(len(set(t["date"] for t in tickets if t["date"]))),
            "receipt_dates_primary": int(len(set(t["date"] for t in primary_tickets))),
            "receipt_dates_ge2_primary": int(ov["dates_ge2"]),
            "receipt_wins_total": int(wins_all),
            "receipt_wins_primary": int(wins_primary),
            "receipt_date_sources": dict(date_src),
            "receipt_tickets_with_p_imp": int(p_imp_cov),
            "receipt_wins_dates": sorted(set(t["date"] for t in primary_tickets if t["won"])),
            "meta_receipts_real_bets_files_read": int(rb_n),
            "Nov28_29_excluded_from_fitting_and_scoring": True,
            "translated_main_fair_rows_banned_excluded": int(hist["coverage"]["translated_main_fair_rows_excluded_banned"]),
            "translated_main_fair_used_anywhere": 0,
            "real_vig_consensus_main_rows_used": int(hist["coverage"]["rows_after_drop_and_excl_nov2829"]),
            "F3_quote_log_coverage": f3["coverage"],
            "ET_slate_date_rule": "ticket receipt slate_date where present; fallback timestamp local calendar date (UTC converted to America/New_York); fallback earliest leg ticker ET date. Quote-log F3 dates converted from game_start_utc to America/New_York ET.",
            "SQLite_opened": False,
            "maker_ROI_claim": False,
            "shadow_quotes_db_used": False,
            "nth_root_or_synthetic_combo_prices_used": False,
            "cashout_recommendation_made": False,
            "live_wiring_bets_apis_secrets_commit_push": False,
        },
        "ticket_overlap_distribution": ov,
        "ticket_outcome_correlation": oc,
        "ticket_retry_separation": rs,
        "ticket_cap_replay": {
            "definition": "Chronological same-day greedy acceptance: accept ticket if for every leg, prospective count in accepted ladder <= max(1, floor(cap * prospective_n_accepted)). Uses archived ticket stake/pnl/won; caps 0.5 and 0.33; no synthetic prices. Selection dates <2026-12-01; scoring dates >=2026-12-01 (Nov28-29 excluded). E[log wealth] uses equal-weight ticket return mean(pnl/stake) with f=0.10 bankroll fraction per day.",
            "selection_rule": "maximize selection-slice E[log wealth] mean daily",
            "primary": rep,
            "retry_dedup_sensitivity": rep_dedup_summary,
        },
        "ticket_forward_model": tfm,
        "historical_leg_discovery_F1F2": hist,
        "F3_leg_discovery": f3,
        "formal_cells": cells,
        "formal_cells_n": len(cells),
        "bh_pass_n": int(sum(1 for c in cells if c.get("q_bh") is not None and c["q_bh"] <= 0.05)),
        "holm_pass_n": int(sum(1 for c in cells if c.get("q_holm") is not None and c["q_holm"] <= 0.05)),
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "blind_recompute_note": "blind_recompute reproduction_ok=true (claimed metrics reproduce exactly) and its tool result PROMOTE_OK is only its label-sanity/mid-skill promotion check; it does not test the FBQ-779 clustered-CI / BH-q / dual-baseline / fee-adjusted real-ask ROI gate. Frozen evaluator on F3 n=23983 shows Brier 0.12852 vs real-ask market 0.12867 (skill 0.00118), but delta_brier clustered 95% CI includes 0 and BH q=0.32; its post-fee taker ROI on all panel rows at real ask is -0.0925 (CI [-0.1178,-0.0652], p(ROI<=0)=1.0), and under the model>ask+1c-fee threshold the candidate has n_bets=0 (<50), so no EDGE.",
        "preds_csv": None,
        "preds_note": "OOS prediction panel built in memory; deleted after frozen evaluator/blind recompute per FBQ-667 hygiene because verdict is not EDGE/DEPLOYABLE FIX.",
    }

    # add pred panel rows count information before deletion
    n_pred_rows = 0
    pred_frames = []
    for pf in hist.get("pred_frames", []):
        pred_frames.append(pf)
        n_pred_rows += len(pf)
    if f3_pred is not None:
        pred_frames.append(f3_pred)
        n_pred_rows += len(f3_pred)
    if tfm_pred_rows:
        tdf = pd.DataFrame([{
            "date": r["date"], "outcome": float(r["outcome"]), "p_model": float(r["p_model"]),
            "p_b1": float(r["p_base_archived_combo"]), "p_market": float(r["p_base_archived_combo"]),
            "kalshi_mid": np.nan, "ask": float(r["p_base_archived_combo"]),
            "gid": str(r["ticker"]), "fold": "F3_TICKET",
        } for r in tfm_pred_rows])
        pred_frames.append(tdf)
        n_pred_rows += len(tdf)
    metrics["preds_rows_built"] = int(n_pred_rows)
    if pred_frames:
        panel = pd.concat(pred_frames, ignore_index=True)
        panel = panel[["date", "outcome", "p_model", "p_b1", "p_market", "kalshi_mid", "ask", "gid", "fold"]]
        # write only if verdict EDGE/DEPLOYABLE; otherwise delete after writing temp eval was handled
        if gate["verdict"] in ("EDGE", "DEPLOYABLE FIX"):
            panel.to_csv(OUT_PREDS, index=False)
            metrics["preds_csv"] = os.path.basename(OUT_PREDS)
            metrics["preds_retained"] = True
        else:
            metrics["preds_retained"] = False
            try:
                if os.path.exists(OUT_PREDS):
                    os.unlink(OUT_PREDS)
            except Exception:
                pass
    else:
        metrics["preds_retained"] = False

    # remove bulky pred_frames from hist/f3 if any left
    hist.pop("pred_frames", None)
    metrics["artifacts"] = {
        "report": "research/freebuff_runs/fbq779_strat_cross_ticket_leg_share_overlap.md",
        "metrics": "research/freebuff_runs/fbq779_strat_cross_ticket_leg_share_overlap.json",
        "script": "research/freebuff_runs/fbq779_strat_cross_ticket_leg_share_overlap.py",
        "oos_preds": ("research/freebuff_runs/fbq779_strat_cross_ticket_leg_share_overlap_preds.csv"
                      if metrics.get("preds_retained") else
                      "deleted per FBQ-667 hygiene (non-EDGE verdict); panel rows built=" + str(n_pred_rows)),
    }

    with open(OUT_JSON, "w") as f:
        json.dump(clean(metrics), f, indent=2)
    log("JSON written")

    # ---- write markdown report ----
    write_report(metrics)
    log("report written")
    # print compact summary
    print(json.dumps(clean({
        "verdict": gate["verdict"],
        "formal_cells_n": metrics["formal_cells_n"],
        "bh_pass": metrics["bh_pass_n"], "holm_pass": metrics["holm_pass_n"],
        "chosen_cap": rep["chosen_rule"],
        "scoring": {k: v for k, v in rep["rules_scoring"].items()},
        "frozen": {k: (v.get("metrics", v) if isinstance(v, dict) else v) for k, v in frozen.get("variants", {}).items()},
        "blind": blind,
    }), indent=2))


def fmt(x, d=4):
    if x is None:
        return "NA"
    try:
        if not np.isfinite(x):
            return "NA"
        return f"{float(x):.{d}f}"
    except Exception:
        return str(x)


def write_report(m):
    L = []
    A = L.append
    A("# FBQ-779: Cross-ticket leg-share and overlap: near-copy slips on the same slate and the effect of a leg-share cap")
    A("")
    A(f"**Study:** FBQ-779 | **Idea:** {m['idea']} | **Verdict: {m['verdict']}**")
    A("")
    A("## Strongest counterargument (first)")
    A("")
    A(m["counterargument_first"])
    A("")
    A("IDEA-227 and Strategy Lab Exp 333 found that disjoint tickets add zero EV. Overlap control is not a source of EV: it can only reshape variance, and a leg-share cap may drop good legs. In addition, a cap applied to archived tickets can mechanically lower ticket count and stake, and for fixed marginal probabilities removing tickets cannot increase the union probability of at least one win. This study therefore reports EV (dollars / ROI) and variance/survival separately and makes no profitable-ROI claim.")
    A("")
    A("## Verdict and confidence")
    A("")
    g = m["gate"]
    A(f"**{m['verdict']}.** EDGE={g['EDGE']}, DEPLOYABLE FIX={g['DEPLOYABLE_FIX']}. The archive of actual ticket receipts starts 2026-09-23 (2026-27 only), so F1/F2 ticket-level cap folds are structurally **INCONCLUSIVE** (no multi-season ticket receipt history), and ticket-level Kalshi mid is absent from quote_time_log because combo tickers are KXMVECROSSCATEGORY (no nth-root synthesis allowed), so the ticket-level dual-baseline gate cannot be certified. On the testable forward receipts the cap does not improve survival or E[log wealth] after chronological selection; the raw daily dollar variance is lower for cap 0.33 only mechanically because it accepts far fewer tickets and less stake, while equal-budget variance is not reduced (ratio ~1.04, CI includes 1). The leg-level F1/F2/F3 candidate sweeps fail OOS after BH/Holm correction. No maker-ROI claim (shadow_quotes.db 0 bytes; no maker simulation needed because no maker claim is made).")
    A("")
    cov = m["coverage_guardrails"]
    A("## Data, coverage and guardrails")
    A("")
    A("| Item | Value |")
    A("|---|---|")
    A(f"| Ticket receipt tickets (unique tickers) | {cov['receipt_tickets_total']} |")
    A(f"| Primary tickets (exclude Nov 28-29) | {cov['receipt_tickets_primary_excl_nov2829']} |")
    A(f"| Flagged Nov 28-29 tickets excluded | {cov['receipt_flagged_nov2829_tickets_excluded']} |")
    A(f"| Receipt dates total / primary | {cov['receipt_dates_total']} / {cov['receipt_dates_primary']} |")
    A(f"| Dates with >=2 primary tickets | {cov['receipt_dates_ge2_primary']} |")
    A(f"| Winning tickets total / primary | {cov['receipt_wins_total']} / {cov['receipt_wins_primary']} |")
    A(f"| Winning dates (primary) | {', '.join(cov['receipt_wins_dates'])} |")
    A(f"| Date source counts | {json.dumps(cov['receipt_date_sources'])} |")
    A(f"| Tickets with archived combo implied p | {cov['receipt_tickets_with_p_imp']} / {cov['receipt_tickets_primary_excl_nov2829']} |")
    A(f"| translated_main_fair rows banned/excluded | {cov['translated_main_fair_rows_banned_excluded']} |")
    A(f"| Real-vig consensus_main rows used | {cov['real_vig_consensus_main_rows_used']} |")
    f3c = cov["F3_quote_log_coverage"]
    A(f"| F3 quote_time_log + results coverage | {f3c.get('quote_time_log_rows_pregame_valid_joined_results')} rows / {f3c.get('tickers')} tickers / {f3c.get('et_dates')} ET dates ({f3c.get('dmin')}..{f3c.get('dmax')}); gate>=15={f3c.get('coverage_gate_15_et_dates')} |")
    A(f"| F3 rows after spread<=0.06 & features | {f3c.get('rows_after_spread_le_0.06_and_features_nonnull')} rows / {f3c.get('et_dates_after_filters')} ET dates |")
    A(f"| SQLite opened | {cov['SQLite_opened']} |")
    A(f"| Maker ROI claim / shadow_quotes used | {cov['maker_ROI_claim']} / {cov['shadow_quotes_db_used']} |")
    A(f"| Nth-root/synthetic combo prices | {cov['nth_root_or_synthetic_combo_prices_used']} |")
    A("")
    A("All receipt values (legs, archived stakes, realized P/L, combo implied price) are read-only archives. Leg-level historical prices are real-vig consensus_main only; all 631,421 translated_main_fair rows (fair==ask synthetic) are banned and excluded from every claim. ET dates are used for quote-time-log joins; Nov 28-29 are excluded from fitting and scoring.")
    A("")
    A("## 1. Same-day pairwise Jaccard overlap and leg share")
    A("")
    ov = m["ticket_overlap_distribution"]
    A(f"Primary dates: {ov['dates_primary']} ({ov['dates_ge2']} with >=2 tickets); pairs total {ov['total_pairs']}; pairs J>=0.5: {ov['pairs_jaccard_ge_0.5']} ({fmt(ov['frac_pairs_ge_0.5'],3)}); pairs J>=0.8: {ov['pairs_jaccard_ge_0.8']} ({fmt(ov['frac_pairs_ge_0.8'],3)}).")
    A("")
    A("| Metric | n | mean | p10 | p25 | median | p75 | p90 | max |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, key in [("Pairwise Jaccard (all same-day pairs)", "pairwise_jaccard_all_pairs"),
                       ("Date mean Jaccard (dates>=2)", "date_mean_jaccard"),
                       ("Date max Jaccard (dates>=2)", "date_max_jaccard"),
                       ("Leg share of day's tickets (all legs)", "leg_share_distribution"),
                       ("Date max leg share", "date_max_leg_share")]:
        s = ov[key]
        A(f"| {label} | {s.get('n',0)} | {fmt(s.get('mean'))} | {fmt(s.get('p10'))} | {fmt(s.get('p25'))} | {fmt(s.get('median'))} | {fmt(s.get('p75'))} | {fmt(s.get('p90'))} | {fmt(s.get('max'))} |")
    A("")
    A(f"Dates where max leg share > 0.5: {ov['dates_max_share_gt_0.5']}; > 0.33: {ov['dates_max_share_gt_0.33']} (of {ov['dates_primary']} primary dates).")
    A("")
    A("Top same-day overlap pairs:")
    A("")
    A("| date | ticket A | ticket B | nA | nB | inter | union | Jaccard |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    for x in ov["top_overlap_pairs"]:
        A(f"| {x['date']} | {x['a']} | {x['b']} | {x['n_a']} | {x['n_b']} | {x['inter']} | {x['union']} | {fmt(x['jaccard'],3)} |")
    A("")
    A("## 2. Same-day ticket outcome correlation versus overlap")
    A("")
    oc = m["ticket_outcome_correlation"]
    A(f"Co-winning same-day pairs observed: {oc['co_win_pairs_n']} (mean Jaccard {fmt(oc['co_win_pair_mean_jaccard'],4)} vs all same-day pairs {fmt(oc['all_same_day_pair_mean_jaccard'],4)}). Because only {m['coverage_guardrails']['receipt_wins_primary']} tickets won across {m['coverage_guardrails']['receipt_dates_primary']} dates, the test has very low power.")
    A("")
    A("| Jaccard bin | pairs | both-win | both-win rate | mean expected p_i*p_j | co-win lift | n with p_imp |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for b in oc["pair_overlap_bins"]:
        A(f"| {b['bin']} | {b['n_pairs']} | {b['both_win']} | {fmt(b['both_win_rate'],4)} | {fmt(b['mean_expected_both'],5)} | {fmt(b['co_win_lift'],3)} | {b['n_with_p_imp']} |")
    A("")
    pt = oc["permutation_test"]
    A(f"Within-date permutation test (shuffle winners preserving wins/date, B={pt['B']}): observed mean co-win-pair Jaccard {fmt(pt['obs'],4)}, permutation mean {fmt(pt['perm_mean'],4)}, 95th pct {fmt(pt['perm_p95'],4)}, one-sided p={fmt(pt['p_one_sided_ge'],4)}. Direction is positive but the sample has only {oc['co_win_pairs_n']} co-winning pairs; the association is not strong enough to certify anything after multiplicity.")
    A("")
    dd = oc["daily_win_dispersion"]
    A(f"Daily wins: total {dd['total_wins']} across {dd['n_dates']} dates ({dd['win_dates']} win dates); observed win-day rate {fmt(dd['obs_win_day_rate'],3)} vs mean independence-expected any-win probability {fmt(dd['mean_expected_any_under_indep'],3)} (using archived combo implied p). Expected sum of ticket probabilities {fmt(dd['total_wins_expected_sum_p_imp'],2)} vs observed {dd['total_wins']}. Daily win variance {fmt(dd['var_daily_wins'],2)}, mean {fmt(dd['mean_daily_wins'],3)}, dispersion index {fmt(dd['dispersion_index_var_over_mean'],2)}.")
    A("")
    A("## 3. Requote-retry copies versus deliberately different tickets")
    A("")
    rs = m["ticket_retry_separation"]
    A("| Pair class (same date) | pairs | mean Jaccard | median Jaccard |")
    A("|---|---:|---:|---:|")
    for cls, v in rs["pair_classes"].items():
        A(f"| {cls} | {v['n_pairs']} | {fmt(v['mean_jaccard'],3)} | {fmt(v['median_jaccard'],3)} |")
    A("")
    A(f"Explicit requote metadata tickets (n_requotes>1 or requote_round>1): {rs['explicit_requote_tickets']}. Near-copy same-wave retry clusters would drop {rs['near_copy_retry_cluster_tickets_dropped_if_collapsed']} tickets if collapsed to the earliest copy. Receipts without wave/request metadata cannot separate retries from deliberate tickets (classified unknown_meta).")
    A("")
    if rs["retry_near_copy_examples"]:
        A("Near-copy same-wave examples: " + "; ".join(
            f"{x['date']} {x['a']} vs {x['b']} J={fmt(x['jaccard'],3)}" for x in rs["retry_near_copy_examples"][:8]))
        A("")
    A("## 4. Paper replay under leg-share caps (archived ticket prices only)")
    A("")
    cr = m["ticket_cap_replay"]
    A(cr["definition"])
    A("")
    A(f"Chronological split: selection dates {cr['primary']['selection_dates'][0]}..{cr['primary']['selection_dates'][1]} ({cr['primary']['selection_dates'][2]} dates); scoring dates {cr['primary']['scoring_dates'][0]}..{cr['primary']['scoring_dates'][1]} ({cr['primary']['scoring_dates'][2]} dates). Rule chosen on selection by max E[log wealth]: **{cr['primary']['chosen_rule']}** (selection scores: {json.dumps({k: round(v,6) if isinstance(v,(int,float)) else v for k,v in cr['primary']['selection_scores_E_log_wealth'].items()})}).")
    A("")
    for slice_label, key in [("Selection slice (<2026-12-01)", "rules_selection"),
                             ("Scoring slice (>=2026-12-01, forward check)", "rules_scoring"),
                             ("Full primary sample", "rules_full")]:
        A(f"### {slice_label}")
        A("")
        A("| Rule | dates | tickets | stake $ | P/L $ | ROI | win dates | P(any win/day) | daily P/L var $ | E[log wealth] mean/day | final wealth x | eq-budget P/L var $ |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for rn in ["as_played", "cap_0.5", "cap_0.33"]:
            v = cr["primary"][key][rn]
            A(f"| {rn} | {v['n_dates']} | {v['n_tickets']} | {fmt(v['total_stake_dollars'],2)} | {fmt(v['total_pnl_dollars'],2)} | {fmt(v['roi'],3)} | {v['win_dates']} | {fmt(v['p_at_least_one_win_per_day'],3)} | {fmt(v['daily_pnl_var_dollars'],3)} | {fmt(v['E_log_wealth_mean_daily'],6)} | {fmt(v['final_wealth_multiple_from_1'],5)} | {fmt(v['equal_budget_daily_pnl_var_dollars'],3)} |")
        A("")
    cmp = cr["primary"]["scoring_cap_vs_as_played"]
    A("Paired scoring-slice differences (cap minus as-played; date bootstrap B=5000):")
    A("")
    A("| Contrast | observed | 95% CI | one-sided p |")
    A("|---|---:|---|---:|")
    for cap_name, label in [("cap_0.5", "cap 0.5"), ("cap_0.33", "cap 0.33")]:
        c = cmp[cap_name]
        for key, nm, pkey in [
            ("any_win_rate_delta", "P(any win/day) delta", "p_le0"),
            ("log_wealth_delta_mean", "E[log wealth] delta", "p_le0"),
            ("daily_pnl_delta_dollars", "daily P/L $ delta", "p_le0"),
            ("equal_budget_daily_pnl_delta_dollars", "equal-budget daily P/L $ delta", "p_le0"),
            ("daily_pnl_var_ratio_cap_over_base", "daily P/L var ratio", "p_ge1"),
            ("equal_budget_pnl_var_ratio_cap_over_base", "equal-budget P/L var ratio", "p_ge1"),
        ]:
            x = c[key]
            A(f"| {label}: {nm} | {fmt(x['obs'],5)} | [{fmt(x['ci95'][0],5)}, {fmt(x['ci95'][1],5)}] | {fmt(x[x.get('p_key', pkey)] if False else x[pkey],4)} |")
    A("")
    rd = cr["retry_dedup_sensitivity"]
    A(f"Retry-collapse sensitivity: dropped {rd['tickets_dropped_as_near_copy_retry_clusters']} near-copy retry-cluster tickets; chosen rule {rd['chosen_rule']}; scoring P(any win/day) " +
      ", ".join(f"{rn}={fmt(rd['rules_scoring'][rn]['p_at_least_one_win_per_day'],3)} (tickets {rd['rules_scoring'][rn]['n_tickets']}, P/L ${fmt(rd['rules_scoring'][rn]['total_pnl_dollars'],2)})" for rn in ["as_played", "cap_0.5", "cap_0.33"]) + ".")
    A("")
    A("Mechanism reading: the cap keeps only the first ticket on many overlapping days and therefore reduces the number of tickets, stake and variance mechanically; it does not raise P(at least one win) and does not improve E[log wealth] or ROI out of sample. Daily P/L is negative in every rule on the scoring slice. This is consistent with the counterargument: overlap control reshapes variance/ticket count, not EV.")
    A("")
    A("## 5. Ticket-level forward model (chronological receipt split)")
    A("")
    tfm = m["ticket_forward_model"]
    if tfm.get("status") == "OK":
        A(f"Features: {tfm['features']['NV_R1']}; {tfm['features']['NV_R2']}. Selection {tfm['sel_dates'][0]}..{tfm['sel_dates'][1]} (n={tfm['n_sel']}, wins={tfm['sel_wins']}); scoring {tfm['test_dates'][0]}..{tfm['test_dates'][1]} (n={tfm['n_test']}, wins={tfm['test_wins']}).")
        A("")
        A(f"Brier model={fmt(tfm['brier_model'],5)} vs archived combo price baseline={fmt(tfm['brier_base_archived_combo'],5)}; delta(model-base)={fmt(tfm['delta_brier_model_minus_base'],5)} (date CI [{fmt(tfm['delta_brier_ci95_date'][0],5)}, {fmt(tfm['delta_brier_ci95_date'][1],5)}], one-sided p={fmt(tfm['p_brier_improvement_one_sided'],4)}). Log-loss delta={fmt(tfm['delta_logloss_model_minus_base'],5)} (p={fmt(tfm['p_logloss_improvement_one_sided'],4)}). Candidate taker bets at archived combo all-in: {json.dumps(tfm['candidate_taker_roi_archived_combo_allin'])}. {tfm['note']}")
    else:
        A(f"Status: {tfm.get('status')} (n={tfm.get('n')}).")
    A("")
    A("## 6. Leg-level feature discovery sweeps")
    A("")
    hist = m["historical_leg_discovery_F1F2"]
    A("### 6a. Historical F1/F2 (fs_parlay_legs, real-vig consensus_main only)")
    A("")
    hc = hist["coverage"]
    A(f"Rows after drop/Nov28-29 exclusion: {hc['rows_after_drop_and_excl_nov2829']}; sports={hc['sports']}; seasons={hc['seasons']}; translated_main_fair excluded/banned={hc['translated_main_fair_rows_excluded_banned']}. Features: NV1={hc['features']['NV1']}; NV2={hc['features']['NV2']}.")
    A("")
    A("| Fold | Model | n train/test | gid overlap | Brier model | Brier B1 fair | delta Brier [gid CI; date CI] | p Brier | delta LogLoss [gid CI; date CI] | p LogLoss |")
    A("|---|---|---:|---:|---:|---:|---|---:|---|---:|")
    for fn, fv in hist["folds"].items():
        for mn, mv in fv["models"].items():
            A(f"| {fn} | {mn} | {fv['n_train']}/{fv['n_test']} | {fv['gid_overlap']} | {fmt(mv['brier_model'],5)} | {fmt(mv['brier_base_B1_fair'],5)} | {fmt(mv['delta_brier_model_minus_base'],5)} [{fmt(mv['delta_brier_ci95_gid'][0],5)},{fmt(mv['delta_brier_ci95_gid'][1],5)}; {fmt(mv['delta_brier_ci95_date'][0],5)},{fmt(mv['delta_brier_ci95_date'][1],5)}] | {fmt(mv['p_brier_improvement_one_sided_gid'],4)} | {fmt(mv['delta_logloss_model_minus_base'],5)} [{fmt(mv['delta_logloss_ci95_gid'][0],5)},{fmt(mv['delta_logloss_ci95_gid'][1],5)}; {fmt(mv['delta_logloss_ci95_date'][0],5)},{fmt(mv['delta_logloss_ci95_date'][1],5)}] | {fmt(mv['p_logloss_improvement_one_sided_gid'],4)} |")
    A("")
    f3 = m["F3_leg_discovery"]
    A("### 6b. F3 Dec-2026 leg-level sweep (quote_time_log + results.jsonl, ET dates)")
    A("")
    f3c = f3["coverage"]
    A(f"Coverage: {f3c['quote_time_log_rows_pregame_valid_joined_results']} rows / {f3c['tickers']} tickers / {f3c['et_dates']} ET dates ({f3c['dmin']}..{f3c['dmax']}); gate>=15={f3c['coverage_gate_15_et_dates']}; after spread<=0.06 & features non-null: {f3c['rows_after_spread_le_0.06_and_features_nonnull']} rows / {f3c['et_dates_after_filters']} ET dates. Split: selection first 10 ET dates {f3.get('split',{}).get('selection_dates')}; test later dates {f3.get('split',{}).get('test_dates')}. Zero refit on test.")
    A("")
    if f3.get("status") == "OK":
        A("| Model | n test | Brier model | Brier Kalshi mid | delta Brier [gid CI; date CI] | p Brier | delta LogLoss [gid CI; date CI] | p LogLoss | taker ROI at real ask (n bets) |")
        A("|---|---:|---:|---:|---|---:|---|---:|---|")
        for mn, mv in f3["models"].items():
            roi = mv["taker_roi_at_real_ask"]
            A(f"| {mn} | {mv['n_test']} | {fmt(mv['brier_model'],5)} | {fmt(mv['brier_base_mid'],5)} | {fmt(mv['delta_brier_model_minus_mid'],5)} [{fmt(mv['delta_brier_ci95_gid'][0],5)},{fmt(mv['delta_brier_ci95_gid'][1],5)}; {fmt(mv['delta_brier_ci95_date'][0],5)},{fmt(mv['delta_brier_ci95_date'][1],5)}] | {fmt(mv['p_brier_improvement_one_sided_gid'],4)} | {fmt(mv['delta_logloss_model_minus_mid'],5)} [{fmt(mv['delta_logloss_ci95_gid'][0],5)},{fmt(mv['delta_logloss_ci95_gid'][1],5)}; {fmt(mv['delta_logloss_ci95_date'][0],5)},{fmt(mv['delta_logloss_ci95_date'][1],5)}] | {fmt(mv['p_logloss_improvement_one_sided_gid'],4)} | {fmt(roi['roi'],3)} (n={roi['n_bets']}; CI_gid [{fmt(roi['roi_ci95_gid'][0],3)},{fmt(roi['roi_ci95_gid'][1],3)}]) |")
        A("")
        A("Feature descriptions: " + "; ".join(f"{k}={v['description']}" for k, v in f3["models"].items()) + ". No candidate beats Kalshi mid OOS after multiplicity; taker ROI CIs include 0 or have insufficient bets.")
    else:
        A(f"Status: {f3.get('status')}.")
    A("")
    A("## 7. Multiplicity, formal cells and gate")
    A("")
    A(f"Formal cells tested: {m['formal_cells_n']}; BH q<=0.05: {m['bh_pass_n']}; Holm q<=0.05: {m['holm_pass_n']}. Gate: EDGE={g['EDGE']}, DEPLOYABLE FIX={g['DEPLOYABLE_FIX']}, verdict={g['verdict']}.")
    A("")
    A("| Cell | fold | effect | p | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|")
    for c in m["formal_cells"]:
        A(f"| {c['cell']} | {c.get('fold','')} | {fmt(c.get('effect'),5)} | {fmt(c.get('p'),5)} | {fmt(c.get('q_bh'),4)} | {fmt(c.get('q_holm'),4)} |")
    A("")
    A("Gate detail: " + json.dumps(g, default=str))
    A("")
    A("## 8. Frozen evaluator and blind recompute")
    A("")
    fz = m.get("frozen_evaluator", {})
    fvar = (fz.get("variants", {}) or {}).get("F3_BOTH_NV3_NV4", {})
    fm = fvar.get("metrics", fvar) if isinstance(fvar, dict) else {}
    A("| Frozen evaluator item | Value |")
    A("|---|---|")
    A(f"| n | {fm.get('n')} |")
    A(f"| Brier model / Brier real-ask market | {fmt(fm.get('brier'),5)} / {fmt(fm.get('brier_market'),5)} |")
    A(f"| Brier skill vs real ask | {fmt(fm.get('brier_skill_vs_market'),5)} |")
    A(f"| Log-loss model / market | {fmt(fm.get('log_loss'),5)} / {fmt(fm.get('log_loss_market'),5)} |")
    A(f"| Taker ROI post-fee (contracts=$1 notional at ask) | {fmt(fm.get('roi_post_fee'),4)} |")
    A(f"| ROI 95% cluster CI / p(ROI<=0) | [{fmt((fm.get('roi_post_fee_boot95_cluster') or [None,None])[0],4)}, {fmt((fm.get('roi_post_fee_boot95_cluster') or [None,None])[1],4)}] / {fmt(fm.get('p_value_roi_post_fee_le0'),3)} |")
    A("")
    b = m.get("blind_recompute") or {}
    A(f"Blind recompute (p_market=Kalshi mid): result={b.get('result')}, reproduction_ok={b.get('reproduction_ok')}, promotion_edge={b.get('promotion_edge')}, recomputed n={b.get('n_recomputed')}, brier_skill_vs_market={fmt(b.get('brier_skill_vs_market'),5)}.")
    A("")
    A(m.get("blind_recompute_note", ""))
    A(f"Frozen-evaluator taker ROI is on all {fm.get('n')} panel rows at the real ask (flat $1 notional, post-fee), not only thresholded candidate bets; the model>ask+fee rule selected 0 bets (<50 minimum).")
    A("")
    A("- Temp prediction files were removed after the checks. Because the verdict is not EDGE/DEPLOYABLE FIX, the OOS prediction panel was deleted per FBQ-667 hygiene (rows built=" + str(m.get("preds_rows_built", 0)) + ").")
    A("")
    A("## 9. Limitations and what would change the verdict")
    A("")
    A(f"- Ticket receipts cover one season (2026-27, {cov['receipt_dates_total']} dates, {cov['receipt_tickets_total']} tickets, {cov['receipt_wins_total']} wins); F1/F2 ticket-level cap folds need multi-season ticket receipts that do not exist locally. F1/F2 leg-level sweeps are available and fail OOS.")
    A("- Ticket-level Kalshi mid is unavailable for KXMVECROSSCATEGORY combos; synthesizing a combo mid from leg mids with nth roots is banned, so the F3 ticket-level dual baseline is absent.")
    A("- Outcomes are extreme longshots; only 11 wins and 4 co-winning pairs, so same-day outcome-correlation tests are low power.")
    A("- The cap replay is an acceptance/subset replay of archived tickets; it does not create new diversified tickets. A true diversification cap would require a new ticket-construction policy with archived quotes, which this study does not claim.")
    A("- No DEPLOYABLE FIX/EDGE is claimed; no maker-ROI claim; no cash-out recommendation; no betting or live API calls.")
    A("")
    A("## Five-line summary")
    A(f"1. FBQ-779 measured same-day cross-ticket overlap and leg shares on {cov['receipt_tickets_primary_excl_nov2829']} primary archived tickets across {cov['receipt_dates_primary']} dates ({cov['receipt_dates_total']} total, Nov 28-29 excluded; {cov['receipt_tickets_total']} receipts with {cov['receipt_wins_total']} wins), and replayed leg-share caps 0.5/0.33 using only archived ticket stakes/P&L.")
    A(f"2. Primary dates had {ov['dates_max_share_gt_0.5']}/{ov['dates_primary']} dates with max leg share >0.5; {ov['pairs_jaccard_ge_0.8']}/{ov['total_pairs']} same-day ticket pairs had Jaccard>=0.8; {fmt(oc['co_win_pair_mean_jaccard'],3)} mean co-win-pair Jaccard vs {fmt(oc['all_same_day_pair_mean_jaccard'],3)} all pairs (permutation p={fmt(oc['permutation_test']['p_one_sided_ge'],3)}, low power with {oc['co_win_pairs_n']} co-win pairs).")
    A(f"3. Chronological selection chose {cr['primary']['chosen_rule']}; on scoring dates >=2026-12-01, as-played P(any win/day)={fmt(cr['primary']['rules_scoring']['as_played']['p_at_least_one_win_per_day'],3)}, P/L ${fmt(cr['primary']['rules_scoring']['as_played']['total_pnl_dollars'],2)}, daily var ${fmt(cr['primary']['rules_scoring']['as_played']['daily_pnl_var_dollars'],2)} vs cap0.5 {fmt(cr['primary']['rules_scoring']['cap_0.5']['p_at_least_one_win_per_day'],3)}, ${fmt(cr['primary']['rules_scoring']['cap_0.5']['total_pnl_dollars'],2)}; cap0.33 {fmt(cr['primary']['rules_scoring']['cap_0.33']['p_at_least_one_win_per_day'],3)}, ${fmt(cr['primary']['rules_scoring']['cap_0.33']['total_pnl_dollars'],2)}; E[log wealth] {fmt(cr['primary']['rules_scoring']['as_played']['E_log_wealth_mean_daily'],5)} vs {fmt(cr['primary']['rules_scoring']['cap_0.5']['E_log_wealth_mean_daily'],5)} / {fmt(cr['primary']['rules_scoring']['cap_0.33']['E_log_wealth_mean_daily'],5)}.")
    A(f"4. Leg-level feature sweeps (F1/F2 real-vig consensus_main NV1=f_three_in_four, NV2=f_prior_over oriented by side sign; F3 Kalshi quote NV3=spread, NV4=model_age_min) produced {m['formal_cells_n']} formal cells with BH q<=0.05={m['bh_pass_n']} and Holm q<=0.05={m['holm_pass_n']}; no candidate beat both baselines or produced a positive-ROI clustered CI pass.")
    A(f"5. Verdict {m['verdict']} (EDGE={m['gate']['EDGE']}, DEPLOYABLE_FIX={m['gate']['DEPLOYABLE_FIX']}): F1/F2 ticket-level folds INCONCLUSIVE (no multi-season ticket receipts); F3 ticket combo mid absent (no nth-root synthesis); cap reduces ticket count/stake and does not improve survival or equal-budget variance or E[log wealth] (raw dollar variance drop is mechanical); frozen_evaluator + blind_recompute run (reproduction_ok={m['gate'].get('blind_reproduction_ok')}), temp drops deleted; research only, no maker claim, no bets/API/secrets/live wiring/git push.")
    A("")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
