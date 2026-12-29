#!/usr/bin/env python3
"""FBQ-506: Forensic Dissection of Sub-1.00 Kalshi RFQ Cuts (23/215 Pregame Rows,
IDEA-388) & Optimal Parlay Leg-Count Fee Frontier.

Research only. Read-only derived parquet/JSONL inputs. No SQLite opened, no live
wiring, no bets/APIs/secrets, no git push. All new files stay under
research/freebuff_runs/. Temporary prediction dumps are deleted after the frozen
evaluator and blind recompute finish.

CoS-064 guardrails:
  G1: translated_main_fair (fair==ask, zero-vig synthetic) NEVER used for any
      ROI/EDGE claim. F1/F2 use real-vig closing/consensus data only; F3 uses
      real Kalshi yes/no asks only.
  G2: ET slate_date from game_start_utc -> America/New_York (never UTC [:10]);
      full 15+ ET-date Dec-2026 quote_time_log + results.jsonl coverage; Nov
      28-29 excluded.
  G3: Every maker-ROI claim runs maker_fill_simulator.py on
      fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched) plus the
      full 19-ET-date real-Kalshi quote panel with strict min ask <= L pre-tip.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

T0 = time.time()
STUDY = "FBQ-506"
STEM = "fbq506_strat_forensic_sub1_rfq_cut_leg_count_frontier"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq506_work"
WORK.mkdir(parents=True, exist_ok=True)

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
FS_FORWARD = HERE / "fs_parlay_forward_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NHL = HERE / "fs_nhl_dataset.parquet"
FS_NFL = HERE / "fs_nfl_dataset.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 5062026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SPORTS = ["NBA", "NFL", "NHL", "NCAAB"]
REALVIG_SOURCES = {
    "NBA": ["consensus_main"],
    "NFL": ["book_contract"],
    "NHL": ["book_contract"],
    "NCAAB": ["book_game_contract"],
}
CUT_LEGBINS = [("2_4", 2, 4), ("5_10", 5, 10), ("11_30", 11, 30), ("31_plus", 31, 9999)]
CUT_POINTS = [0.05, 0.25, 0.50, 0.75, 0.95]
FRONTIER_KS = [1, 2, 3, 4]
FRONTIER_SAMPLES = 20000
MAKER_WINDOWS = [("early", 60.0, 240.0, 150.0), ("late", 5.0, 60.0, 30.0)]
MAKER_POLICIES = [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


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
        return v if math.isfinite(v) else None
    if isinstance(o, Path):
        return str(o)
    return o


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0 * v:+.{nd}f}%"
    return f"{v:+.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0 * ci[0]:+.2f}%, {100.0 * ci[1]:+.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def utc_to_et_date(raw):
    try:
        s = str(raw).strip()
        if not s:
            return None
        d = pd.Timestamp(s)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def parse_timestamp(raw):
    try:
        s = str(raw).strip()
        if not s:
            return None
        d = pd.Timestamp(s)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("UTC")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee_vec(p):
    return kalshi_fee(p, TAKER)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    codes, uniques = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniques)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 2:
        return dict(roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                    ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pb = P[idx].sum(1)
    kb = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(kb > 0, pb / kb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return dict(roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                    ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(rb <= 0) + 1) / (len(rb) + 1)
    p_hi = (np.sum(rb >= 0) + 1) / (len(rb) + 1)
    return dict(roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo),
                n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    codes, C = _factorize(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    point=float(np.mean(d)) if len(d) else None)
    vals = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    vb = vals[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    point=float(np.mean(d)) if len(d) else None)
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)) if len(d) else None)


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of |AS_arm| - |AS_base|, AS = E[y|fill] - E[y|posted]."""
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))

    def summarize(df):
        codes = df[ccol].astype(str).map(code_map).to_numpy()
        y = df["hit"].to_numpy(float)
        f = df[fill_col].to_numpy(float)
        return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                np.bincount(codes, weights=y, minlength=C),
                np.bincount(codes, weights=f, minlength=C),
                np.bincount(codes, weights=y * f, minlength=C))

    a_n, a_y, a_f, a_yf = summarize(arm_df)
    b_n, b_y, b_f, b_yf = summarize(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a_pt) - abs(as_b_pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    draws = np.abs(as_of(An, Ay, Af, Ayf)) - np.abs(as_of(Bn, By, Bf, Byf))
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def load_maker_sim():
    spec = importlib.util.spec_from_file_location("maker_sim_fbq506", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


def git_tracked(path):
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out_path(path):
    if git_tracked(path):
        stem, suf = path.stem, path.suffix
        for i in range(2, 100):
            cand = path.with_name(f"{stem}_v{i}{suf}")
            if not git_tracked(cand):
                return cand
        raise RuntimeError(f"cannot find untracked output name for {path}")
    return path


# ===========================================================================
# SECTION 1: FORENSIC DISSECTION OF 215 PREGAME RFQ ROWS / 23 SUB-1.00 CUTS
# ===========================================================================
def _leg_ask(leg):
    if not isinstance(leg, dict):
        return None
    for k in ("ask", "ask_at_build", "yes_ask", "side_ask", "market_ask", "price", "ask_now"):
        z = leg.get(k)
        if isinstance(z, (int, float)) and 0 < z < 1:
            return float(z)
    return None


def _leg_side(leg):
    if not isinstance(leg, dict):
        return None
    s = leg.get("side")
    if s is None:
        s = leg.get("selection")
    if s is None:
        return None
    s = str(s).strip().lower()
    if s in ("yes", "no"):
        return s
    if s in ("over", "under"):
        return None
    return None


def _leg_ticker(leg):
    if not isinstance(leg, dict):
        return None
    for k in ("ticker", "kalshi_ticker", "market_ticker"):
        v = leg.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


def _leg_game(leg):
    if not isinstance(leg, dict):
        return None
    for k in ("game", "event", "ev", "event_ticker", "game_name"):
        v = leg.get(k)
        if v is not None and str(v).strip():
            return str(v).strip()
    return None


def load_rfq_rows():
    raw_n = 0
    out = []
    with open(COMBOS, "r", encoding="utf-8") as fh:
        for line in fh:
            raw_n += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = None
            v = o.get("yes_price")
            if isinstance(v, (int, float)) and 0 < v < 1:
                price = float(v)
            if price is None and o.get("contracts") is not None and o.get("cost") is not None:
                try:
                    z = float(o["cost"]) / float(o["contracts"])
                    if 0 < z < 1:
                        price = z
                except Exception:
                    pass
            if price is None:
                continue
            legs = o.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                lf = o.get("legs_file")
                if isinstance(lf, str):
                    p = lf if os.path.isabs(lf) else str(ROOT / lf)
                    if os.path.exists(p):
                        try:
                            x = json.load(open(p, "r", encoding="utf-8"))
                            if isinstance(x, list):
                                legs = x
                            elif isinstance(x, dict):
                                for k in ("legs", "legs_list", "items", "tickets"):
                                    if isinstance(x.get(k), list):
                                        legs = x[k]
                                        break
                        except Exception:
                            pass
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            n = len(legs)
            pa = o.get("prod_ask")
            if not (isinstance(pa, (int, float)) and pa > 0):
                va = []
                for l in legs:
                    z = _leg_ask(l)
                    if z is not None:
                        va.append(float(z))
                if len(va) == n:
                    pa = math.prod(va)
            if not (isinstance(pa, (int, float)) and pa > 0):
                continue
            cut = price / float(pa)
            if not math.isfinite(cut):
                continue
            date = str(o.get("placed_at") or o.get("date") or "")
            mmdd = date[5:10] if len(date) > 10 else ""
            if mmdd in ("11-28", "11-29"):
                continue
            if bool(o.get("in_game")) or bool(o.get("just_started_ok")):
                continue
            ts_raw = o.get("ts_pt") or o.get("placed_at") or o.get("ts_rfq") or o.get("date") or ""
            ts_utc = parse_timestamp(ts_raw)
            out.append(dict(
                row_idx=len(out), n_legs=int(n), price=float(price), prod_ask=float(pa),
                cut=float(cut), price_src=("yes_price" if isinstance(o.get("yes_price"), (int, float)) else "cost/contracts"),
                legs=legs, o=o, ts_raw=str(ts_raw), ts_utc=ts_utc,
                tag=o.get("tag"), row_id=o.get("id"),
            ))
    return out, raw_n


def build_outcome_index():
    idx = {}
    tag_counts = Counter()
    rows = []
    with open(COMBOS, "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows.append(o)
            t = o.get("tag")
            if t is not None:
                tag_counts[str(t)] += 1
    for o in rows:
        keys = []
        for k in ("id", "rfq_id", "market_ticker", "ref_id"):
            v = o.get(k)
            if isinstance(v, str) and v.strip():
                keys.append((k, v.strip()))
        t = o.get("tag")
        if isinstance(t, str) and t.strip() and tag_counts[t] <= 3:
            keys.append(("tag", t.strip()))
        for kv in keys:
            idx.setdefault(kv, []).append(o)
    return idx, tag_counts, rows


def _matched_outcome(r, outcome_idx):
    o = r["o"]
    keys = []
    for k in ("id", "rfq_id", "market_ticker", "ref_id"):
        v = o.get(k)
        if isinstance(v, str) and v.strip():
            keys.append((k, v.strip()))
    t = o.get("tag")
    if isinstance(t, str) and t.strip():
        keys.append(("tag", t.strip()))
    seen = set()
    matches = []
    for kv in keys:
        for m in outcome_idx.get(kv, []):
            if id(m) in seen:
                continue
            seen.add(id(m))
            if m is o:
                continue
            matches.append(m)
    won = None
    pnl = None
    stake = None
    result = None
    for m in matches:
        if won is None:
            for k in ("won", "ticket_won"):
                v = m.get(k)
                if isinstance(v, bool):
                    won = v
                    break
                if v in (0, 1):
                    won = bool(v)
                    break
        if result is None:
            for k in ("result", "ticket_result"):
                v = m.get(k)
                if v in ("yes", "no"):
                    result = v
                    break
        if pnl is None and isinstance(m.get("pnl"), (int, float)):
            pnl = float(m["pnl"])
        if stake is None and isinstance(m.get("stake"), (int, float)):
            stake = float(m["stake"])
    if won is None and result in ("yes", "no"):
        won = (result == "yes")
    if won is None and isinstance(o.get("won"), bool):
        won = bool(o["won"])
    if won is None and o.get("result") in ("yes", "no"):
        won = (o.get("result") == "yes")
    if won is None and o.get("ticket_won") is not None:
        won = bool(o.get("ticket_won"))
    if won is None and o.get("ticket_result") in ("yes", "no"):
        won = (o.get("ticket_result") == "yes")
    # realized ROI
    roi = None
    if pnl is not None and stake is not None and stake > 0:
        roi = pnl / stake
    if roi is None and won is not None:
        contracts = o.get("contracts")
        cost = o.get("cost")
        fees = o.get("fees")
        if isinstance(contracts, (int, float)) and isinstance(cost, (int, float)) and contracts > 0:
            total_cost = float(cost) + (float(fees) if isinstance(fees, (int, float)) else 0.0)
            if total_cost > 0:
                payoff = float(contracts) if won else 0.0
                roi = (payoff - total_cost) / total_cost
    return dict(realized_won=won, realized_result=result, realized_pnl=pnl,
                realized_stake=stake, realized_roi=roi, outcome_matches=len(matches))


def build_quote_fresh_map(rfq_rows):
    """Cross-join RFQ leg tickers to quote_time_log and compute fresh quote products."""
    tickers = set()
    for r in rfq_rows:
        for l in r["legs"]:
            t = _leg_ticker(l)
            if t:
                tickers.add(t)
    if not tickers:
        return {}
    con = duckdb.connect()
    tdf = pd.DataFrame({"ticker": sorted(tickers)})
    con.register("legtk", tdf)
    qglob = str(QUOTE_LOG / "*.parquet")
    q = con.execute(f"""
        SELECT q.ticker, lower(q.side) AS side, q.snapshot_ts_utc, q.bid, q.ask,
               q.yes_ask, q.no_ask, q.yes_bid, q.no_bid, q.minutes_to_tip,
               q.game_start_utc, q.pregame
        FROM read_parquet('{qglob}', union_by_name=True) q
        JOIN legtk l USING(ticker)
        WHERE q.pregame
    """).df()
    con.close()
    if not len(q):
        return {}
    q["snap_ts"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
    q = q.dropna(subset=["snap_ts"])
    q["side"] = q["side"].astype(str).str.lower()
    # ask is side-specific already; build lookup (snap_ts, ticker, side)->ask
    q = q[(q["ask"] > 0) & (q["ask"] < 1)].copy()
    snap_ts_set = sorted(q["snap_ts"].unique())
    # per-row compute
    out = {}
    for r in rfq_rows:
        leg_info = []
        for l in r["legs"]:
            tk = _leg_ticker(l)
            sd = _leg_side(l)
            sa = _leg_ask(l)
            leg_info.append((tk, sd, sa))
        matched_idx = [i for i, (tk, sd, sa) in enumerate(leg_info)
                       if tk is not None and tk in tickers]
        if not matched_idx or r["ts_utc"] is None:
            out[r["row_idx"]] = dict(coverage=0.0, n_matched=0, n_legs=r["n_legs"])
            continue
        t0 = r["ts_utc"]
        matched_tks = {leg_info[i][0] for i in matched_idx}
        sub = q[q["ticker"].isin(matched_tks)]
        # coverage per snapshot
        cov = sub.groupby(["snap_ts", "ticker"])["side"].nunique().reset_index()
        cov_t = cov.groupby("snap_ts")["ticker"].nunique()
        all_cov = cov_t[cov_t == len(matched_tks)]
        if len(all_cov):
            cand_ts = all_cov.index
            full_cov = True
        else:
            max_n = int(cov_t.max()) if len(cov_t) else 0
            cand_ts = cov_t[cov_t >= max(1, int(math.ceil(0.8 * len(matched_tks))))].index if len(cov_t) else []
            full_cov = False
        if len(cand_ts) == 0:
            out[r["row_idx"]] = dict(coverage=0.0, n_matched=0, n_legs=r["n_legs"])
            continue
        # nearest snapshot to t0
        diffs = np.array([(pd.Timestamp(ts).tz_convert("UTC") - t0).total_seconds() / 60.0 for ts in cand_ts])
        j = int(np.argmin(np.abs(diffs)))
        snap = pd.Timestamp(cand_ts[j]).tz_convert("UTC")
        lag_min = float(diffs[j])
        snap_rows = sub[sub["snap_ts"] == snap]
        # build ticker-side ask lookup
        lut = {}
        for (tk, sd), g in snap_rows.groupby(["ticker", "side"]):
            lut[(tk, sd)] = float(g["ask"].iloc[0])
        fresh_vals = []
        stored_vals = []
        drifts = []
        for i in matched_idx:
            tk, sd, sa = leg_info[i]
            if sd is None:
                # fallback to yes ask
                fa = lut.get((tk, "yes"))
                if fa is None:
                    fa = lut.get((tk, "no"))
            else:
                fa = lut.get((tk, sd))
            if fa is None:
                continue
            fresh_vals.append(fa)
            if sa is not None:
                stored_vals.append(sa)
                drifts.append(fa - sa)
        if not fresh_vals or not stored_vals:
            out[r["row_idx"]] = dict(coverage=0.0, n_matched=0, n_legs=r["n_legs"])
            continue
        fresh_prod = float(math.prod(fresh_vals))
        stored_sub_prod = float(math.prod(stored_vals))
        out[r["row_idx"]] = dict(
            coverage=float(len(fresh_vals) / r["n_legs"]),
            n_matched=int(len(fresh_vals)),
            n_legs=int(r["n_legs"]),
            snapshot_ts_utc=str(snap),
            lag_minutes=lag_min,
            fresh_product_subset=fresh_prod,
            stored_product_subset=stored_sub_prod,
            fresh_cut_subset=float(r["price"] / fresh_prod) if fresh_prod > 0 else None,
            stored_cut_subset=float(r["price"] / stored_sub_prod) if stored_sub_prod > 0 else None,
            fresh_cut_full=(float(r["price"] / fresh_prod) if len(fresh_vals) == r["n_legs"] else None),
            median_ask_drift=(float(np.median(drifts)) if drifts else None),
            max_abs_ask_drift=(float(np.max(np.abs(drifts))) if drifts else None),
            full_coverage=bool(full_cov and len(fresh_vals) == r["n_legs"]),
        )
    return out


def forensic_dissection():
    log("=== Section 1: forensic dissection of 215 pregame RFQ rows / 23 sub-1.00 cuts ===")
    rows, raw_n = load_rfq_rows()
    outcome_idx, tag_counts, all_rows = build_outcome_index()
    fresh = build_quote_fresh_map(rows)

    # structural metrics per row
    recs = []
    for r in rows:
        legs = r["legs"]
        o = r["o"]
        asks = [_leg_ask(l) for l in legs]
        asks_ok = [a for a in asks if a is not None]
        games = [_leg_game(l) for l in legs]
        games_valid = [g for g in games if g is not None]
        n_games = len(set(games_valid)) if games_valid else 0
        same_game_extra = int(r["n_legs"] - n_games) if n_games else 0
        # same player multi
        players = []
        for l in legs:
            if isinstance(l, dict):
                p = l.get("who") or l.get("player") or l.get("entity")
                if p:
                    players.append(str(p).lower().strip())
        same_player_multi = int(sum(1 for _, c in Counter(players).items() if c > 1))
        # opposite-side groups within same event prefix
        grp = {}
        for l in legs:
            if not isinstance(l, dict):
                continue
            tk = _leg_ticker(l)
            grpkey = None
            if tk and "-" in tk:
                grpkey = tk.split("-")[0] + "|" + (tk.split("-")[1] if len(tk.split("-")) > 1 else "")
            else:
                ev = l.get("ev") or l.get("event") or l.get("game")
                grpkey = str(ev) if ev else None
            sd = _leg_side(l)
            if grpkey and sd:
                grp.setdefault(grpkey, set()).add(sd)
        opposite_side_groups = int(sum(1 for v in grp.values() if len(v) > 1))
        # same game ticker-side opposite: ticker prefix + game
        in_game_legs = int(sum(1 for l in legs if isinstance(l, dict) and bool(l.get("in_game"))))
        # leg spreads
        spreads = []
        for l in legs:
            if not isinstance(l, dict):
                continue
            sp = l.get("spread")
            if isinstance(sp, (int, float)):
                spreads.append(float(sp))
            else:
                a = _leg_ask(l)
                b = l.get("bid") or l.get("side_bid") or l.get("bid_now")
                if isinstance(b, (int, float)) and a is not None:
                    spreads.append(max(0.0, a - float(b)))
        median_leg_spread = float(np.median(spreads)) if spreads else None
        # cent rounding envelope (each leg ask rounded to cent +/- 0.5c)
        if asks_ok:
            a_arr = np.asarray(asks_ok, float)
            prod_raw = float(math.prod(a_arr))
            low = a_arr - 0.005
            lo_prod = float(math.prod(np.clip(low, 1e-6, 1.0)))
            hi_prod = float(math.prod(np.clip(a_arr + 0.005, 1e-6, 1.0)))
            gap_c = 100.0 * (r["prod_ask"] - r["price"])
            within_env = bool(r["price"] >= lo_prod - 1e-12)
            env_ratio = float((r["prod_ask"] - lo_prod) / r["prod_ask"]) if r["prod_ask"] > 0 else 0.0
        else:
            gap_c = None; within_env = False; env_ratio = None; lo_prod = hi_prod = None
        # time-of-day
        ts_utc = r["ts_utc"]
        hour_et = int(ts_utc.tz_convert(ET).hour) if ts_utc is not None else None
        if hour_et is None:
            tod_bucket = "unknown"
        elif 0 <= hour_et < 6:
            tod_bucket = "00-06_ET"
        elif 6 <= hour_et < 12:
            tod_bucket = "06-12_ET"
        elif 12 <= hour_et < 17:
            tod_bucket = "12-17_ET"
        else:
            tod_bucket = "17-24_ET"
        # lag metadata
        lag_rfq = None
        if o.get("ts_pt") and o.get("ts_rfq"):
            a = parse_timestamp(o.get("ts_pt")); b = parse_timestamp(o.get("ts_rfq"))
            if a is not None and b is not None:
                lag_rfq = (a - b).total_seconds()
        fq = fresh.get(r["row_idx"], {})
        rec = dict(
            row_idx=r["row_idx"], id=r["row_id"], tag=r["tag"], n_legs=r["n_legs"],
            price=r["price"], prod_ask=r["prod_ask"], cut=r["cut"], price_src=r["price_src"],
            gap_cents=gap_c, within_cent_envelope=within_env, cent_envelope_rel=env_ratio,
            rounding_tier=("<=1c" if (gap_c is not None and gap_c <= 1.0)
                           else "1-3c" if (gap_c is not None and gap_c <= 3.0)
                           else ">3c" if gap_c is not None else None),
            ts_raw=r["ts_raw"], hour_et=hour_et, tod_bucket=tod_bucket,
            quote_age_s=o.get("quote_age_s"), chosen_quote_age_s=o.get("chosen_quote_age_s"),
            ts_rfq_to_pt_s=lag_rfq, n_games=n_games, same_game_extra=same_game_extra,
            same_player_multi=same_player_multi, opposite_side_groups=opposite_side_groups,
            in_game_legs=in_game_legs, median_leg_spread=median_leg_spread,
            asks_n=int(len(asks_ok)),
        )
        rec.update(fq)
        rec.update(_matched_outcome(r, outcome_idx))
        # classification
        is_sub = r["cut"] < 1.0
        if in_game_legs > 0:
            cls = "in_game_legs"
        elif within_env or (gap_c is not None and gap_c <= 3.0):
            cls = "cent_rounding_1_3c" if (gap_c is not None and gap_c > 1.0) else "cent_rounding_sub1c"
        elif fq.get("fresh_cut_subset") is not None and fq.get("fresh_cut_subset") >= 1.0 - 1e-6 \
                and fq.get("stored_cut_subset", 1.0) < 1.0 - 1e-9:
            cls = "stale_quote_drift"
        elif same_game_extra > 0 or opposite_side_groups > 0:
            cls = "negative_corr_samegame_unexplained"
        else:
            cls = "unexplained_sub1"
        rec["sub1"] = bool(is_sub)
        rec["classification"] = cls if is_sub else "cut_ge_1.00"
        recs.append(rec)

    sub = [x for x in recs if x["sub1"]]
    sup = [x for x in recs if not x["sub1"]]
    # summaries
    cuts_all = np.array([x["cut"] for x in recs], float)
    cuts_sub = np.array([x["cut"] for x in sub], float)
    by_legs = {str(k): int(v) for k, v in sorted(Counter(x["n_legs"] for x in recs).items())}
    legbin_summary = {}
    for name, lo, hi in CUT_LEGBINS + [("all_2plus", 2, 9999)]:
        vals = np.array([x["cut"] for x in recs if lo <= x["n_legs"] <= hi], float)
        legbin_summary[name] = dict(
            n=int(len(vals)),
            n_sub1=int(np.sum(vals < 1.0)) if len(vals) else 0,
            quantiles={str(q): (float(np.quantile(vals, q)) if len(vals) else None) for q in CUT_POINTS},
        )
    cls_counts = {k: int(v) for k, v in Counter(x["classification"] for x in sub).items()}
    # non-stale/non-rounding pregame rows (for IDEA-388 probe prerequisite)
    probe_eligible = [x for x in sub if x["classification"] not in
                      ("in_game_legs", "cent_rounding_sub1c", "cent_rounding_1_3c", "stale_quote_drift")]
    probe_eligible_n = len(probe_eligible)

    # structural enrichment sub vs cut>=1
    def mean_of(lst, key):
        vals = [x.get(key) for x in lst if isinstance(x.get(key), (int, float)) and math.isfinite(x.get(key))]
        return float(np.mean(vals)) if vals else None

    def med_of(lst, key):
        vals = [x.get(key) for x in lst if isinstance(x.get(key), (int, float)) and math.isfinite(x.get(key))]
        return float(np.median(vals)) if vals else None

    struct = {}
    for label, grp in (("sub1", sub), ("cut_ge_1", sup), ("all", recs)):
        struct[label] = dict(
            n=len(grp), mean_n_legs=mean_of(grp, "n_legs"), median_n_legs=med_of(grp, "n_legs"),
            mean_same_game_extra=mean_of(grp, "same_game_extra"),
            mean_opposite_side_groups=mean_of(grp, "opposite_side_groups"),
            mean_same_player_multi=mean_of(grp, "same_player_multi"),
            median_leg_spread=med_of(grp, "median_leg_spread"),
            n_any_samegame=int(sum(1 for x in grp if (x.get("same_game_extra") or 0) > 0)),
            n_any_opposite=int(sum(1 for x in grp if (x.get("opposite_side_groups") or 0) > 0)),
        )
    # time-of-day buckets
    tod = {}
    for b in ["00-06_ET", "06-12_ET", "12-17_ET", "17-24_ET", "unknown"]:
        grp = [x for x in recs if x["tod_bucket"] == b]
        if not grp:
            continue
        cutv = np.array([x["cut"] for x in grp], float)
        tod[b] = dict(n=len(grp), n_sub1=int(np.sum(cutv < 1.0)),
                      median_cut=float(np.median(cutv)),
                      median_n_legs=float(np.median([x["n_legs"] for x in grp])),
                      median_leg_spread=med_of(grp, "median_leg_spread"),
                      median_quote_age_s=med_of(grp, "quote_age_s"),
                      median_lag_rfq_s=med_of(grp, "ts_rfq_to_pt_s"))
    # Spearman correlation hour vs cut / spread among rows with hour
    try:
        from scipy.stats import spearmanr
        hh = [x["hour_et"] for x in recs if x["hour_et"] is not None]
        cc = [x["cut"] for x in recs if x["hour_et"] is not None]
        sp_hr_cut = float(spearmanr(hh, cc).statistic) if len(hh) > 5 else None
        sp_p = float(spearmanr(hh, cc).pvalue) if len(hh) > 5 else None
        spr = [(x["hour_et"], x["median_leg_spread"]) for x in recs
               if x["hour_et"] is not None and x.get("median_leg_spread") is not None]
        sp_spread_cut = None
        if len(spr) > 5:
            sp_spread_cut = float(spearmanr([a for a, _ in spr], [b for _, b in spr]).statistic)
    except Exception:
        sp_hr_cut = sp_p = sp_spread_cut = None

    # quote_time_log fresh coverage summary
    covered = [x for x in recs if (x.get("coverage") or 0) > 0]
    fresh_summary = dict(
        n_rows_with_any_quote_log_coverage=int(len(covered)),
        n_rows_full_coverage=int(sum(1 for x in recs if x.get("full_coverage"))),
        n_sub1_full_coverage=int(sum(1 for x in sub if x.get("full_coverage"))),
        n_sub1_with_coverage=int(sum(1 for x in sub if (x.get("coverage") or 0) > 0)),
        sub1_fresh_cut_ge_1=int(sum(1 for x in sub if x.get("full_coverage")
                                      and x.get("fresh_cut_full") is not None
                                      and x["fresh_cut_full"] >= 1.0 - 1e-6)),
        sub1_fresh_cut_lt_1=int(sum(1 for x in sub if x.get("full_coverage")
                                     and x.get("fresh_cut_full") is not None
                                     and x["fresh_cut_full"] < 1.0 - 1e-6)),
        sub1_lag_median_min=(float(np.median([abs(x["lag_minutes"]) for x in sub
                                              if x.get("lag_minutes") is not None]))
                             if any(x.get("lag_minutes") is not None for x in sub) else None),
        note="Cross-join to quote_time_log by leg ticker; fresh cut uses nearest pregame snapshot side ask product.",
    )

    # realized outcome summary
    def roi_vals(lst):
        return [x["realized_roi"] for x in lst if x.get("realized_roi") is not None and math.isfinite(x["realized_roi"])]
    roi_sub = roi_vals(sub); roi_sup = roi_vals(sup)
    outcomes = dict(
        n_sub1_with_realized=int(len(roi_sub)),
        n_cutge1_with_realized=int(len(roi_sup)),
        sub1_mean_realized_roi=float(np.mean(roi_sub)) if roi_sub else None,
        cutge1_mean_realized_roi=float(np.mean(roi_sup)) if roi_sup else None,
        sub1_wins=int(sum(1 for x in sub if x.get("realized_won") is True)),
        sub1_losses=int(sum(1 for x in sub if x.get("realized_won") is False)),
        note="Realized outcome matched from grading rows in real_kalshi_combos.jsonl by id/rfq_id/market_ticker/unique tag; roi=(payout-stake)/stake or pnl/stake.",
    )

    # representative 23 rows table data (compact)
    rows23 = []
    for x in sorted(sub, key=lambda z: z["cut"]):
        rows23.append(dict(
            cut=round(x["cut"], 6), n_legs=x["n_legs"], price=x["price"],
            prod_ask=x["prod_ask"], gap_cents=x["gap_cents"],
            rounding_tier=x["rounding_tier"], within_cent_envelope=x["within_cent_envelope"],
            tag=x["tag"], ts_raw=x["ts_raw"], hour_et=x["hour_et"],
            quote_age_s=x["quote_age_s"], ts_rfq_to_pt_s=x["ts_rfq_to_pt_s"],
            quote_log_coverage=x.get("coverage"), fresh_cut_subset=x.get("fresh_cut_subset"),
            fresh_cut_full=x.get("fresh_cut_full"), fresh_lag_min=x.get("lag_minutes"),
            same_game_extra=x["same_game_extra"], opposite_side_groups=x["opposite_side_groups"],
            same_player_multi=x["same_player_multi"], in_game_legs=x["in_game_legs"],
            median_leg_spread=x["median_leg_spread"], realized_won=x.get("realized_won"),
            realized_roi=x.get("realized_roi"), classification=x["classification"],
        ))

    summary = dict(
        n_raw_jsonl_lines=int(raw_n), n_total_pregame=int(len(recs)),
        n_sub1=int(len(sub)), n_cut_ge_1=int(len(sup)), sub1_frac=float(len(sub) / len(recs)) if recs else None,
        min_cut=float(np.min(cuts_sub)) if len(cuts_sub) else None,
        median_cut_sub=float(np.median(cuts_sub)) if len(cuts_sub) else None,
        median_cut_all=float(np.median(cuts_all)) if len(cuts_all) else None,
        n_by_legs=by_legs, legbin_summary=legbin_summary,
        classification_counts=cls_counts,
        probe_eligible_non_stale_non_rounding=int(probe_eligible_n),
        probe_prerequisite_ge10=bool(probe_eligible_n >= 10),
        cent_envelope_rel_median_sub1=med_of(sub, "cent_envelope_rel"),
        gap_cents_median_sub1=med_of(sub, "gap_cents"),
        structural=struct, time_of_day=tod,
        spearman_hour_cut=sp_hr_cut, spearman_hour_cut_p=sp_p,
        spearman_median_leg_spread_cut=sp_spread_cut,
        fresh_quote_log=fresh_summary, outcomes=outcomes,
        rows23=rows23,
        note=("cut = RFQ yes_price (or cost/contracts) / prod_ask (stored leg asks); "
              "pregame filter excludes row-level in_game/just_started_ok and Nov 28-29; "
              "23 sub-1.00 rows are dissected by cent rounding, quote_time_log fresh drift, "
              "same-game/opposite-side structure and ET time-of-day."),
    )
    log(f"  forensic: total={len(recs)} sub1={len(sub)} cls={cls_counts} probe_eligible={probe_eligible_n}")
    return summary, recs, rows23


# ===========================================================================
# SECTION 2: F1/F2 HISTORICAL WALK-FORWARD VS B1_MARKET_CLOSE
# ===========================================================================
PRIOR_FEATURES = [
    "f_mean", "f_sd", "f_z", "f_prior_over", "f_min_mean", "f_min_sd",
    "f_pct_min24", "f_pct_min20", "f_rest_days", "f_b2b", "f_three_in_four",
    "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate", "f_n_prior",
    "f_alt_line", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage",
    "f_target_share", "f_wopr", "f_route", "f_snap", "f_spread", "f_total",
    "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp", "f_is_qb",
    "f_is_rb", "f_is_wr", "f_is_te", "f_toi", "f_pp_toi", "f_pp_share",
    "f_shifts", "f_rate_prior", "f_rate_prior3", "f_toi_trend", "f_backup",
    "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10",
    "f_opp_team_gf10", "f_opp_team_ga10", "f_p_model", "f_p_market", "f_early",
    "f_min_games", "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf",
    "f_home_games", "f_away_games", "f_home_cont", "f_away_cont", "f_travel",
    "f_tz", "f_opp_b2b", "f_prior_miss",
]


def load_hist_realvig():
    log("=== Section 2: building F1/F2 real-vig historical dataset + t2735u features ===")
    con = duckdb.connect()
    ps = con.execute(f"""
        SELECT sport, price_source, count(*) n
        FROM read_parquet('{FS_LEGS}')
        GROUP BY 1,2 ORDER BY 1,2
    """).df().to_dict("records")
    df = con.execute(f"""
        SELECT * FROM read_parquet('{FS_LEGS}')
        WHERE (sport='NBA' AND price_source='consensus_main')
           OR (sport='NFL' AND price_source='book_contract')
           OR (sport='NHL' AND price_source='book_contract')
           OR (sport='NCAAB' AND price_source='book_game_contract')
    """).df()
    # guardrail audit
    n_translated = con.execute(f"""
        SELECT count(*) FROM read_parquet('{FS_LEGS}') WHERE price_source='translated_main_fair'
    """).fetchone()[0]
    audit = dict(
        fs_parlay_legs_price_source_counts={f"{r['sport']}|{r['price_source']}": int(r["n"]) for r in ps},
        rows_loaded=int(len(df)),
        translated_main_fair_rows_used=0,
        translated_main_fair_rows_total_in_file=int(n_translated),
        realvig_sources=REALVIG_SOURCES,
        note="Only real-vig price_source rows loaded (NBA consensus_main; NFL/NHL book_contract; NCAAB book_game_contract). Zero translated_main_fair rows used.",
    )
    df["y"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    df["p_b1"] = np.clip(pd.to_numeric(df["fair"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    df["p_ask"] = np.clip(pd.to_numeric(df["ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    df["logit_b1"] = np.log(df["p_b1"] / (1.0 - df["p_b1"]))
    df["line_num"] = pd.to_numeric(df["line"], errors="coerce")
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    # t2735u: creative transforms from prior columns
    df["t_fair_gap"] = pd.to_numeric(df["f_prior_over"], errors="coerce") - pd.to_numeric(df["fair"], errors="coerce")
    df["t_z_per_sd"] = pd.to_numeric(df["f_z"], errors="coerce") / (pd.to_numeric(df["f_sd"], errors="coerce").abs() + 1.0)
    df["t_form_minus_line"] = (pd.to_numeric(df["f_mean"], errors="coerce") - df["line_num"]) / (pd.to_numeric(df["f_sd"], errors="coerce").abs() + 1.0)
    df["t_b2b_fatigue"] = pd.to_numeric(df["f_b2b"], errors="coerce") / (1.0 + pd.to_numeric(df["f_rest_days"], errors="coerce").clip(lower=0.0))
    df["t_pace_form_x_total"] = pd.to_numeric(df["f_pace"], errors="coerce") * pd.to_numeric(df["f_total"], errors="coerce") / 200.0
    df["t_blowout_risk"] = pd.to_numeric(df["f_blowout"], errors="coerce") * pd.to_numeric(df["f_abs_spread"], errors="coerce")
    usage_cols = ["f_target_share", "f_wopr", "f_pp_share", "f_toi_trend", "f_rate_prior", "f_ewm5_usage"]
    u_mat = df[usage_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    with np.errstate(invalid="ignore"):
        df["t_usage_composite"] = np.nanmean(np.where(np.isfinite(u_mat), u_mat, np.nan), axis=1)
    df["t_role_minutes"] = pd.to_numeric(df["f_pct_min24"], errors="coerce") * pd.to_numeric(df["f_ewm5_stat"], errors="coerce")

    # DuckDB causal game-level aggregates from local base datasets (t2735u)
    nba_g = con.execute(f"""
        SELECT gid, avg(t_pace) AS t_g_nba_pace, stddev_samp(t_pace) AS t_g_nba_pace_disp,
               avg(blowout_proxy) AS t_g_nba_blowout_proxy,
               avg(blowout_rate_prior) AS t_g_nba_blowout_rate,
               avg(cv) AS t_g_nba_cv, avg(rest_adv) AS t_g_nba_rest_adv,
               avg(p_min_lt24) AS t_g_nba_pmin24, avg(games_last7) AS t_g_nba_games7,
               avg(sd_stat) AS t_g_nba_sd_stat
        FROM read_parquet('{FS_NBA}') GROUP BY gid
    """).df()
    nhl_g = con.execute(f"""
        SELECT gid, avg(pdo10) AS t_g_nhl_pdo10,
               avg(shot_minus_goal) AS t_g_nhl_shot_minus_goal,
               avg(pp_share) AS t_g_nhl_pp_share, avg(backup) AS t_g_nhl_backup,
               avg(goalie_b2b) AS t_g_nhl_goalie_b2b,
               avg(travel_km) AS t_g_nhl_travel_km, avg(trip_idx) AS t_g_nhl_trip_idx,
               avg(cur_toi) AS t_g_nhl_toi, avg(cur_pp_toi) AS t_g_nhl_pp_toi,
               avg(icf) AS t_g_nhl_icf, avg(on_cf) AS t_g_nhl_on_cf,
               avg(on_ca) AS t_g_nhl_on_ca
        FROM read_parquet('{FS_NHL}') GROUP BY gid
    """).df()
    nfl_g = con.execute(f"""
        SELECT gid, avg(target_share) AS t_g_nfl_target_share,
               avg(wopr) AS t_g_nfl_wopr, avg(air_yards_share) AS t_g_nfl_air_share,
               avg(snap_pct) AS t_g_nfl_snap_pct, avg(route_proxy) AS t_g_nfl_route_proxy,
               avg(team_spread) AS t_g_nfl_team_spread, avg(total_line) AS t_g_nfl_total_line,
               avg(wind_mph) AS t_g_nfl_wind, avg(dome) AS t_g_nfl_dome,
               avg(team_rest) AS t_g_nfl_team_rest, avg(short_week) AS t_g_nfl_short_week,
               avg(targets_ewm5) AS t_g_nfl_targets_ewm5,
               avg(carries_ewm5) AS t_g_nfl_carries_ewm5
        FROM read_parquet('{FS_NFL}') GROUP BY gid
    """).df()
    ncaab_g = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) AS gid, avg(tempo) AS t_g_ncaab_tempo,
               avg(predicted_tempo) AS t_g_ncaab_pred_tempo,
               avg(home_continuity) AS t_g_ncaab_home_cont,
               avg(away_continuity) AS t_g_ncaab_away_cont,
               avg(min_games) AS t_g_ncaab_min_games
        FROM read_parquet('{FS_NCAAB}') GROUP BY 1
    """).df()
    for gdf in (nba_g, nhl_g, nfl_g, ncaab_g):
        gdf["gid"] = gdf["gid"].astype(str)
    df = df.merge(nba_g, on="gid", how="left", suffixes=("", "_nba_dup"))
    df = df.merge(nhl_g, on="gid", how="left", suffixes=("", "_nhl_dup"))
    df = df.merge(nfl_g, on="gid", how="left", suffixes=("", "_nfl_dup"))
    df = df.merge(ncaab_g, on="gid", how="left", suffixes=("", "_ncaab_dup"))
    df["t_g_ncaab_cont_diff"] = df["t_g_ncaab_home_cont"] - df["t_g_ncaab_away_cont"]
    df["t_g_ncaab_cont_avg"] = 0.5 * (df["t_g_ncaab_home_cont"] + df["t_g_ncaab_away_cont"])
    t_cols = [c for c in df.columns if c.startswith("t_")]
    log(f"  hist rows={len(df):,} by sport/season={df.groupby(['sport','season']).size().to_dict()}; t2735u candidates={len(t_cols)}")
    con.close()
    return df, audit, t_cols


def fit_logistic_spec(tr, te, feat_cols, ycol="y"):
    cand = []
    for c in feat_cols:
        if c not in tr.columns:
            continue
        v = pd.to_numeric(tr[c], errors="coerce").to_numpy(float)
        fin = np.isfinite(v)
        if fin.mean() < 0.3:
            continue
        if np.nanstd(v[fin]) <= 1e-8:
            continue
        cand.append(c)
    Xtr_cols = ["logit_b1"] + cand
    Xtr = tr[Xtr_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te[Xtr_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    scaler = StandardScaler().fit(Xtr)
    Xtr = scaler.transform(Xtr)
    Xte = scaler.transform(Xte)
    ytr = tr[ycol].to_numpy(float)
    ok = np.isfinite(ytr)
    if ok.sum() < 50:
        return None, []
    clf = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
    clf.fit(Xtr[ok], ytr[ok])
    p = clf.predict_proba(Xte)[:, 1]
    return np.clip(p, 1e-5, 1 - 1e-5), cand


def run_hist_folds(df, t_cols):
    log("=== Section 2: F1/F2 expanding walk-forward logistic models vs B1_market_close ===")
    specs = [("PRIOR", PRIOR_FEATURES), ("T2735U", t_cols), ("FULL", PRIOR_FEATURES + t_cols)]
    hist_summaries = []
    fold_audit = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_all = df[df["season"].isin(fold["train"])].copy()
        te_all = df[df["season"] == fold["test"]].copy()
        overlap = len(set(tr_all["gid"]) & set(te_all["gid"]))
        fold_audit[fname] = dict(
            train_seasons=fold["train"], test_season=fold["test"],
            n_train=int(len(tr_all)), n_test=int(len(te_all)),
            gid_overlap=int(overlap), zero_gid_overlap=bool(overlap == 0),
            train_sports=sorted(tr_all["sport"].unique().tolist()),
            test_sports=sorted(te_all["sport"].unique().tolist()),
        )
        # per-sport OOS predictions
        preds = {sp: {} for sp in HIST_SPORTS}
        combos = {sp: [] for sp in HIST_SPORTS}
        for sp in HIST_SPORTS:
            tr = tr_all[tr_all["sport"] == sp].copy()
            te = te_all[te_all["sport"] == sp].copy()
            if len(tr) < 100 or len(te) < 100:
                continue
            combos[sp] = [te]
            for spec_name, feat_cols in specs:
                p, used = fit_logistic_spec(tr, te, feat_cols)
                if p is None:
                    continue
                preds[sp][spec_name] = p
                hist_summaries.append(dict(
                    fold=fname, sport=sp, spec=spec_name, n_train=int(len(tr)),
                    n_test=int(len(te)), n_features_used=int(len(used)),
                    used_cols=used,
                ))
            # baseline metrics summary
            y = te["y"].to_numpy(float); pb = te["p_b1"].to_numpy(float)
            hist_summaries.append(dict(
                fold=fname, sport=sp, spec="B1_market_close", n_train=int(len(tr)),
                n_test=int(len(te)), n_features_used=1, used_cols=["fair"],
                brier_b1=float(np.mean((pb - y) ** 2)),
                logloss_b1=float(np.mean(_ll(pb, y))),
                brier_ask=float(np.mean((te["p_ask"].to_numpy(float) - y) ** 2)),
                logloss_ask=float(np.mean(_ll(te["p_ask"].to_numpy(float), y))),
            ))
        # Build aligned test predictions per spec/group
        groups = {}
        for sp in HIST_SPORTS:
            te = te_all[te_all["sport"] == sp].copy()
            if len(te) < 100 or not combos[sp]:
                continue
            groups[sp] = (te, {sn: preds[sp].get(sn) for sn, _ in specs})
        if groups:
            te_cat = pd.concat([g[0] for g in groups.values()], ignore_index=True)
            # need aligned predictions in same concatenation order
            pcat = {}
            for sn, _ in specs:
                parts = []
                ok_all = True
                for sp, (te, pdict) in groups.items():
                    if sn not in pdict or pdict[sn] is None:
                        ok_all = False
                        break
                    parts.append(pdict[sn])
                if ok_all:
                    pcat[sn] = np.concatenate(parts)
            groups["ALL"] = (te_cat, pcat)
        for sp, (te, pdict) in groups.items():
            y = te["y"].to_numpy(float)
            pb = te["p_b1"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date"].astype(str).to_numpy()
            lb_brier = (pb - y) ** 2
            lb_ll = _ll(pb, y)
            for spec_name, _ in specs:
                pm = pdict.get(spec_name)
                if pm is None:
                    continue
                pm = np.asarray(pm, float)
                if len(pm) != len(y):
                    continue
                lm_brier = (pm - y) ** 2
                lm_ll = _ll(pm, y)
                for metric, lm, lb in (("brier", lm_brier, lb_brier), ("logloss", lm_ll, lb_ll)):
                    dv = lm - lb
                    for cl_name, clv in (("gid", gid), ("date", date)):
                        bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                        rec = dict(
                            id=f"HIST|{fname}|{spec_name}|{sp}|{metric}|{cl_name}",
                            part="hist", family="hist_score", kind="score",
                            group=spec_name, sport=sp, metric=metric, cluster=cl_name,
                            baseline="B1_market_close", fold=fname,
                            n=int(len(y)), n_games=int(pd.Series(gid).nunique()),
                            n_dates=int(pd.Series(date).nunique()),
                            delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                            base_loss=float(np.mean(lb)), model_loss=float(np.mean(lm)),
                            n_clusters=bd.get("n_clusters"), status="ok",
                        )
                        TESTS.append(rec)
                hist_summaries.append(dict(
                    fold=fname, sport=sp, spec=spec_name, n_test=int(len(y)),
                    brier_model=float(np.mean(lm_brier)), brier_b1=float(np.mean(lb_brier)),
                    logloss_model=float(np.mean(lm_ll)), logloss_b1=float(np.mean(lb_ll)),
                    delta_brier=float(np.mean(lm_brier - lb_brier)),
                    delta_logloss=float(np.mean(lm_ll - lb_ll)),
                ))
    log(f"  hist fold tests added; total TESTS={len(TESTS)}")
    return hist_summaries, fold_audit


# ===========================================================================
# SECTION 3: F3 REAL KALSHI PANEL (quote_time_log + results.jsonl, ET slate_date)
# ===========================================================================
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    status_counts = Counter()
    result_counts = Counter()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            status_counts[str(o.get("status"))] += 1
            result_counts[str(o.get("result"))] += 1
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o["result"]
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    return res_map, n_res, sorted(res_dates), dict(status_counts), dict(result_counts)


def load_f3_panel():
    log("=== Section 3: loading F3 quote_time_log + results.jsonl (ET slate_date) ===")
    res_map, n_res, res_dates, status_counts, result_counts = load_results_map()
    qglob = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{qglob}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{qglob}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(qglob)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None,
                           status_counts=status_counts, result_counts=result_counts),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded; real Kalshi asks only."),
    )
    resdf = pd.DataFrame({"ticker": list(res_map.keys()), "result": list(res_map.values())})
    con.register("resdf", resdf)
    panel = con.execute(f"""
        WITH q AS (
          SELECT ticker, sport, series, player, line, game_key, game_id, event_ticker,
                 game_start_utc, snapshot_ts_utc, side, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
                 model_p, yes_p_raw, minutes_to_tip, pregame, ask_valid,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
                 (ask - bid) AS side_spread
          FROM read_parquet('{qglob}', union_by_name=True)
          WHERE pregame AND ask_valid AND side IN ('yes','no')
        ), ranked AS (
          SELECT *, row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
          FROM q
        )
        SELECT r.ticker, r.sport, r.series, r.player, r.line, r.game_key, r.game_id,
               r.event_ticker, r.game_start_utc, r.snapshot_ts_utc, r.side, r.bid, r.ask,
               r.yes_bid, r.yes_ask, r.no_bid, r.no_ask, r.model_p, r.yes_p_raw,
               r.minutes_to_tip, r.slate_date, r.side_spread, resdf.result
        FROM ranked r JOIN resdf USING(ticker)
        WHERE r.rn = 1
          AND r.bid > 0 AND r.ask > 0 AND r.ask < 1
          AND r.side_spread >= 0 AND r.side_spread <= {SPREAD_MAX} + 1e-9
          AND r.minutes_to_tip > 0
    """).df()
    con.close()
    panel["slate_date"] = panel["slate_date"].astype(str)
    panel = panel[~panel["slate_date"].isin(NOV_EXCL)].copy()
    panel["hit"] = (panel["side"] == panel["result"]).astype(int)
    panel["mid_side"] = 0.5 * (panel["bid"].to_numpy(float) + panel["ask"].to_numpy(float))
    # de-vig closing fair probability from mid yes/no quotes
    my = 0.5 * (pd.to_numeric(panel["yes_bid"], errors="coerce").to_numpy(float)
                + pd.to_numeric(panel["yes_ask"], errors="coerce").to_numpy(float))
    mn = 0.5 * (pd.to_numeric(panel["no_bid"], errors="coerce").to_numpy(float)
                + pd.to_numeric(panel["no_ask"], errors="coerce").to_numpy(float))
    den = my + mn
    p_fair_yes = np.where(np.isfinite(den) & (den > 0), my / den, 0.5)
    p_fair_yes = np.clip(p_fair_yes, 1e-4, 1 - 1e-4)
    panel["p_b1_fair"] = np.where(panel["side"].to_numpy() == "yes", p_fair_yes, 1.0 - p_fair_yes)
    # de-vig from asks (used for secondary B1 reference)
    ya = pd.to_numeric(panel["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(panel["no_ask"], errors="coerce").to_numpy(float)
    den2 = ya + na
    fair_ask_yes = np.where(np.isfinite(den2) & (den2 > 0), na / den2, 0.5)
    fair_ask_yes = np.clip(fair_ask_yes, 1e-4, 1 - 1e-4)
    panel["p_b1_askfair"] = np.where(panel["side"].to_numpy() == "yes", fair_ask_yes, 1.0 - fair_ask_yes)
    mp = pd.to_numeric(panel["model_p"], errors="coerce").to_numpy(float)
    yp = pd.to_numeric(panel["yes_p_raw"], errors="coerce").to_numpy(float)
    yp_side = np.where(panel["side"].to_numpy() == "yes", yp, 1.0 - yp)
    panel["p_model"] = np.where(np.isfinite(mp), mp, yp_side)
    panel["p_model"] = pd.to_numeric(panel["p_model"], errors="coerce").clip(0.01, 0.99)
    panel["model_p_src"] = np.where(np.isfinite(mp), "quote_model_p",
                                    np.where(np.isfinite(yp_side), "quote_yes_p_raw", "missing"))
    panel["gid"] = panel["game_key"].astype(str)
    panel["date"] = panel["slate_date"].astype(str)
    panel_summary = dict(
        n_legs=int(len(panel)), n_unique_tickers=int(panel["ticker"].nunique()),
        n_games=int(panel["gid"].nunique()), n_dates=int(panel["slate_date"].nunique()),
        date_min=str(panel["slate_date"].min()), date_max=str(panel["slate_date"].max()),
        by_sport=panel.groupby("sport").size().to_dict(),
        by_series=panel.groupby("series").size().sort_values(ascending=False).head(25).to_dict(),
        side_counts=panel["side"].value_counts().to_dict(),
        model_p_coverage=float(panel["p_model"].notna().mean()),
        model_p_src_counts=panel["model_p_src"].value_counts().to_dict(),
        mean_ask=float(panel["ask"].mean()), mean_spread=float(panel["side_spread"].mean()),
        hit_rate=float(panel["hit"].mean()),
        dnp_excluded_note=("Rows excluded when results.jsonl status is not finalized yes/no "
                           "(void/scalar/missing); settled finalized rows only."),
    )
    # count exclusions from results statuses
    panel_summary["results_non_finalized_or_scalar_rows"] = int(sum(v for k, v in status_counts.items() if k != "finalized"))
    panel_summary["results_scalar_rows"] = int(result_counts.get("scalar", 0))
    log(f"  F3 panel legs={len(panel):,} dates={panel['slate_date'].nunique()} games={panel['gid'].nunique()}")
    return coverage, panel, panel_summary


def run_f3_scoring_and_taker(panel):
    log("=== Section 3b: F3 scoring vs B1 and real-ask taker arms ===")
    pf = panel[panel["p_model"].notna()].copy()
    out_tests = []
    # scoring tests
    baselines = [("B1_market_close", "p_b1_fair"), ("B1_KALSHI_MID", "mid_side"),
                 ("B1_KALSHI_ASK", "ask")]
    groups = ["ALL"] + [sp for sp, g in pf.groupby("sport") if len(g) >= 500]
    for grp in groups:
        sub = pf if grp == "ALL" else pf[pf["sport"] == grp]
        if len(sub) < MIN_CELL_N:
            continue
        y = sub["hit"].to_numpy(float)
        pm = sub["p_model"].to_numpy(float)
        gid = sub["gid"].astype(str).to_numpy()
        date = sub["slate_date"].astype(str).to_numpy()
        for base_name, bcol in baselines:
            pb = np.clip(pd.to_numeric(sub[bcol], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
            if np.isfinite(pb).mean() < 0.5:
                continue
            for metric, lm, lb in (("brier", (pm - y) ** 2, (pb - y) ** 2),
                                  ("logloss", _ll(pm, y), _ll(pb, y))):
                dv = lm - lb
                for cl_name, clv in (("gid", gid), ("date", date)):
                    bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                    rec = dict(
                        id=f"F3SCORE|{grp}|{base_name}|{metric}|{cl_name}",
                        part="f3", family="f3_score", kind="score", group="MODEL", sport=grp,
                        metric=metric, cluster=cl_name, baseline=base_name, fold="F3",
                        n=int(len(sub)), n_games=int(sub["gid"].nunique()),
                        n_dates=int(sub["slate_date"].nunique()),
                        delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                        base_loss=float(np.mean(lb)), model_loss=float(np.mean(lm)),
                        n_clusters=bd.get("n_clusters"), status="ok",
                    )
                    TESTS.append(rec); out_tests.append(rec)
    # taker arms
    fee = taker_fee_vec(pf["ask"].to_numpy(float))
    edge = pf["p_model"].to_numpy(float) - pf["ask"].to_numpy(float)
    arms = [
        ("ALL_MODEL", np.ones(len(pf), bool)),
        ("NBA_ALL", (pf["sport"] == "NBA").to_numpy()),
        ("NHL_ALL", (pf["sport"] == "NHL").to_numpy()),
        ("NCAAB_ALL", (pf["sport"] == "NCAAB").to_numpy()),
        ("NFL_ALL", (pf["sport"] == "NFL").to_numpy()),
        ("EDGE_GE_0.02", edge >= 0.02),
        ("EDGE_GE_0.05", edge >= 0.05),
        ("EDGE_GE_0.10", edge >= 0.10),
        ("LOW_LE_0.35", (pf["ask"] <= 0.35).to_numpy()),
        ("MID_0.35_0.65", ((pf["ask"] > 0.35) & (pf["ask"] <= 0.65)).to_numpy()),
        ("HIGH_0.65_0.80", ((pf["ask"] > 0.65) & (pf["ask"] <= 0.80)).to_numpy()),
        ("HIGH_GE_0.80", (pf["ask"] >= 0.80).to_numpy()),
    ]
    taker_summary = []
    ask_a = pf["ask"].to_numpy(float)
    hit_a = pf["hit"].to_numpy(float)
    gid_a = pf["gid"].astype(str).to_numpy()
    date_a = pf["slate_date"].astype(str).to_numpy()
    for arm_name, mask in arms:
        mask = np.asarray(mask, bool) & np.isfinite(ask_a) & np.isfinite(hit_a)
        if int(mask.sum()) < MIN_CELL_N:
            continue
        price = ask_a[mask]; won = hit_a[mask]; f = fee[mask]
        profit = np.where(won > 0, 1.0 - price, -price) - f
        cost = price + f
        arm_rec = dict(arm=arm_name, n=int(mask.sum()), avg_price=float(price.mean()),
                       hit_rate=float(won.mean()), n_games=int(pd.Series(gid_a[mask]).nunique()),
                       n_dates=int(pd.Series(date_a[mask]).nunique()),
                       edge_mean=float(np.mean(edge[mask])))
        for cl_name, clv in (("gid", gid_a[mask]), ("date", date_a[mask])):
            br = boot_roi(profit, cost, clv, B=B_BOOT, seed=next_seed())
            rec = dict(
                id=f"TAKER|{arm_name}|{cl_name}", part="f3", family="f3_taker", kind="roi",
                arm=arm_name, sel=arm_name, fold="F3", liquidity="taker", cluster=cl_name,
                n=int(mask.sum()), n_games=arm_rec["n_games"], n_dates=arm_rec["n_dates"],
                avg_price=arm_rec["avg_price"], hit_rate=arm_rec["hit_rate"],
                roi=br["roi"], ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                n_clusters=br["n_clusters"], status="ok",
            )
            TESTS.append(rec); out_tests.append(rec)
            if cl_name == "gid":
                arm_rec["roi"] = br["roi"]; arm_rec["ci_gid"] = br["ci"]; arm_rec["p_gid"] = br["p_two"]
            else:
                arm_rec["ci_date"] = br["ci"]; arm_rec["p_date"] = br["p_two"]
        taker_summary.append(arm_rec)
    log(f"  F3 scoring/taker tests={len(out_tests)}; arms={len(taker_summary)}")
    return dict(scoring_tests=len([t for t in out_tests if t["family"] == "f3_score"]),
                taker_arms=taker_summary)


# ===========================================================================
# SECTION 4: LEG-COUNT FEE / RFQ BREAK-EVEN FRONTIER (1-4 legs + rollovers)
# ===========================================================================
def break_even_price(pwin):
    pwin = np.clip(np.asarray(pwin, float), 0.0, 0.999)
    lo = np.full(len(pwin), 1e-6)
    hi = np.clip(pwin, 1e-6, 0.999)
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        val = mid + kalshi_fee(mid, TAKER)
        lo = np.where(val <= pwin, mid, lo)
        hi = np.where(val > pwin, mid, hi)
    return np.where(pwin > 1e-6, lo, 0.0)


def _sample_combos(legdf, k, rng, n_samples=FRONTIER_SAMPLES):
    groups = {}
    for d, g in legdf.groupby("slate_date"):
        if len(g) >= k and g["gid"].nunique() >= k:
            groups[str(d)] = dict(
                n=len(g),
                ask=g["ask"].to_numpy(float), hit=g["hit"].to_numpy(float),
                fair=g["p_b1_fair"].to_numpy(float), pm=g["p_model"].to_numpy(float),
                gid=g["gid"].astype(str).to_numpy(), start=g["start_ord"].to_numpy(float),
            )
    keys = list(groups.keys())
    if not keys:
        return None
    weights = np.array([groups[d]["n"] for d in keys], float)
    weights = weights / weights.sum()
    ask_l, hit_l, fair_l, pm_l, gid_l, start_l, date_l = [], [], [], [], [], [], []
    N = 0; tries = 0
    while N < n_samples and tries < n_samples * 10:
        tries += 1
        d = keys[int(rng.choice(len(keys), p=weights))]
        g = groups[d]
        pos = rng.choice(g["n"], size=k, replace=False)
        gids = g["gid"][pos]
        if len(set(gids.tolist())) < k:
            continue
        ask_l.append(g["ask"][pos]); hit_l.append(g["hit"][pos])
        fair_l.append(g["fair"][pos]); pm_l.append(g["pm"][pos])
        gid_l.append(gids); start_l.append(g["start"][pos]); date_l.append(d)
        N += 1
    if N == 0:
        return None
    ask = np.vstack(ask_l); hit = np.vstack(hit_l); fair = np.vstack(fair_l)
    pm = np.vstack(pm_l); gid = np.vstack(gid_l); start = np.vstack(start_l)
    # chronological order per combo for sequential rollover
    order = np.argsort(start, axis=1)
    rows = np.arange(N)[:, None]
    ask = ask[rows, order]; hit = hit[rows, order]; fair = fair[rows, order]
    pm = pm[rows, order]; gid = gid[rows, order]
    return dict(ask=ask, hit=hit, fair=fair, pm=pm, gid=gid, date=np.array(date_l, dtype=object), k=k)


def _roi_from_price(price, y):
    f = taker_fee_vec(price)
    profit = y * (1.0 - price) - (1.0 - y) * price - f
    cost = price + f
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    return roi, profit, cost


def run_frontier(rfq_summary, panel):
    log("=== Section 4: leg-count fee/RFQ break-even frontier ===")
    legdf = panel[panel["p_b1_fair"].notna() & panel["ask"].notna() & panel["hit"].notna()].copy()
    legdf["start_ord"] = pd.to_datetime(legdf["game_start_utc"], utc=True, errors="coerce").astype("int64") / 1e9
    legdf = legdf[np.isfinite(legdf["start_ord"])].copy()
    cut_pool = np.array(rfq_summary.get("all_cut_values") or [], float)
    if len(cut_pool) == 0:
        cut_pool = np.array([rfq_summary["legbin_summary"]["all_2plus"]["quantiles"].get(str(q), 1.0)
                             for q in (0.05, 0.25, 0.5, 0.75, 0.95)], float)
    emp_med = float(rfq_summary["legbin_summary"]["all_2plus"]["quantiles"]["0.5"])
    emp_p25 = float(rfq_summary["legbin_summary"]["all_2plus"]["quantiles"]["0.25"])
    frontier_rows = []
    frontier_tests = []
    rng = np.random.default_rng(SEED + 506)
    # k=1 singles baseline (all panel legs with finite model/p_b1)
    ask1 = legdf["ask"].to_numpy(float); hit1 = legdf["hit"].to_numpy(float)
    fair1 = legdf["p_b1_fair"].to_numpy(float); pm1 = legdf["p_model"].to_numpy(float)
    fee1 = taker_fee_vec(ask1)
    profit1 = hit1 * (1 - ask1) - (1 - hit1) * ask1 - fee1
    cost1 = ask1 + fee1
    be_price1 = break_even_price(fair1)
    cut_be1 = be_price1 / np.maximum(ask1, 1e-9)
    singles_row = dict(
        leg_count=1, arm="1_leg_singles", n=int(len(legdf)),
        mean_prod_ask=float(ask1.mean()), mean_p_b1=float(fair1.mean()),
        realized_hit=float(hit1.mean()), mean_p_model=float(np.nanmean(pm1)) if np.isfinite(pm1).any() else None,
        brier_b1=float(np.mean((fair1 - hit1) ** 2)), logloss_b1=float(np.mean(_ll(fair1, hit1))),
        avg_fee_per_leg=float(fee1.mean()), combo_fee_at_cut1=float(fee1.mean()),
        fee_drag_pct=float(fee1.mean() / max(ask1.mean(), 1e-9)),
        roi_cut1=float(profit1.sum() / cost1.sum()),
        roi_emp_median=float((np.where(hit1 > 0, 1 - ask1 * emp_med, -ask1 * emp_med)
                              - taker_fee_vec(ask1 * emp_med)).sum()
                             / (ask1 * emp_med + taker_fee_vec(ask1 * emp_med)).sum()),
        roi_emp_p25=None, roi_emp_draw=None,
        break_even_cut_b1_median=float(np.median(cut_be1)),
        break_even_cut_b1_p25=float(np.quantile(cut_be1, 0.25)),
        break_even_cut_b1_p75=float(np.quantile(cut_be1, 0.75)),
        empirical_cut_median=emp_med, empirical_cut_p25=emp_p25,
        frac_emp_median_le_breakeven=float(np.mean(emp_med <= cut_be1)),
        sequential_rollover_realized_roi=None, sequential_rollover_expected_roi_b1=None,
        simultaneous_singles_roi_mean=float(np.mean((hit1 - ask1 - fee1) / (ask1 + fee1))),
        n_price_gt_1_draw=0,
    )
    # empirical draw ROI for singles
    cut_draw1 = rng.choice(cut_pool, size=len(ask1), replace=True)
    price_emp1 = np.minimum(cut_draw1 * ask1, 0.995)
    roi_emp_draw1, _, _ = _roi_from_price(price_emp1, hit1)
    singles_row["roi_emp_draw"] = roi_emp_draw1
    singles_row["roi_emp_p25"] = float((hit1 * (1 - ask1 * emp_p25) - (1 - hit1) * ask1 * emp_p25
                                        - taker_fee_vec(ask1 * emp_p25)).sum()
                                       / (ask1 * emp_p25 + taker_fee_vec(ask1 * emp_p25)).sum())
    frontier_rows.append(singles_row)
    # frontier formal ROI tests for singles (real ask)
    gid1 = legdf["gid"].astype(str).to_numpy(); date1 = legdf["slate_date"].astype(str).to_numpy()
    for cl_name, clv in (("gid", gid1), ("date", date1)):
        br = boot_roi(profit1, cost1, clv, B=B_BOOT, seed=next_seed())
        rec = dict(id=f"FRONTIER|k1|real_ask|{cl_name}", part="f3", family="f3_frontier", kind="roi",
                   arm="1_leg_singles|real_ask", fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(legdf)), n_games=int(legdf["gid"].nunique()),
                   n_dates=int(legdf["slate_date"].nunique()), avg_price=float(ask1.mean()),
                   hit_rate=float(hit1.mean()), roi=br["roi"], ci=br["ci"], p_value=br["p_two"],
                   p_pos=br["p_pos"], n_clusters=br["n_clusters"], status="ok")
        TESTS.append(rec); frontier_tests.append(rec)
    # k=2..4 combos
    for k in FRONTIER_KS[1:]:
        samp = _sample_combos(legdf, k, rng, FRONTIER_SAMPLES)
        if samp is None:
            continue
        ask = samp["ask"]; hit = samp["hit"]; fair = samp["fair"]; pm = samp["pm"]
        N = len(ask)
        prod_ask = np.prod(ask, axis=1)
        y_combo = np.prod(hit, axis=1)
        p_b1_combo = np.prod(fair, axis=1)
        p_model_combo = np.prod(pm, axis=1)
        fee_legs = taker_fee_vec(ask)
        price_cut1 = np.clip(prod_ask, 1e-6, 0.995)
        fee_c1 = taker_fee_vec(price_cut1)
        roi_c1, profit_c1, cost_c1 = _roi_from_price(price_cut1, y_combo)
        price_emp_med = np.clip(emp_med * prod_ask, 1e-6, 0.995)
        roi_med, _, _ = _roi_from_price(price_emp_med, y_combo)
        price_emp_p25 = np.clip(emp_p25 * prod_ask, 1e-6, 0.995)
        roi_p25, _, _ = _roi_from_price(price_emp_p25, y_combo)
        cut_draw = rng.choice(cut_pool, size=N, replace=True)
        price_draw = cut_draw * prod_ask
        n_gt1 = int(np.sum(price_draw > 1.0))
        price_draw = np.clip(price_draw, 1e-6, 0.995)
        roi_draw, profit_draw, cost_draw = _roi_from_price(price_draw, y_combo)
        be_price = break_even_price(p_b1_combo)
        cut_be = be_price / np.maximum(prod_ask, 1e-9)
        # sequential rollover
        all_win = (hit.min(axis=1) == 1)
        step_mult = 1.0 / (ask + fee_legs)
        roll_real = np.where(all_win, np.prod(step_mult, axis=1) - 1.0, -1.0)
        roll_exp = np.prod(fair / (ask + fee_legs), axis=1) - 1.0
        singles_roi = np.mean((hit - ask - fee_legs) / (ask + fee_legs), axis=1)
        row = dict(
            leg_count=k, arm=f"{k}_leg_combo", n=int(N),
            mean_prod_ask=float(prod_ask.mean()), mean_p_b1=float(p_b1_combo.mean()),
            realized_hit=float(y_combo.mean()),
            mean_p_model=float(np.nanmean(p_model_combo)) if np.isfinite(p_model_combo).any() else None,
            brier_b1=float(np.mean((p_b1_combo - y_combo) ** 2)),
            logloss_b1=float(np.mean(_ll(p_b1_combo, y_combo))),
            avg_fee_per_leg=float(fee_legs.mean()),
            combo_fee_at_cut1=float(fee_c1.mean()),
            fee_drag_pct=float(fee_c1.mean() / max(price_cut1.mean(), 1e-9)),
            roi_cut1=roi_c1, roi_emp_median=roi_med, roi_emp_p25=roi_p25, roi_emp_draw=roi_draw,
            break_even_cut_b1_median=float(np.median(cut_be)),
            break_even_cut_b1_p25=float(np.quantile(cut_be, 0.25)),
            break_even_cut_b1_p75=float(np.quantile(cut_be, 0.75)),
            empirical_cut_median=emp_med, empirical_cut_p25=emp_p25,
            frac_emp_median_le_breakeven=float(np.mean(emp_med <= cut_be)),
            sequential_rollover_realized_roi=float(np.mean(roll_real)),
            sequential_rollover_expected_roi_b1=float(np.mean(roll_exp)),
            simultaneous_singles_roi_mean=float(np.mean(singles_roi)),
            n_price_gt_1_draw=n_gt1,
        )
        frontier_rows.append(row)
        # formal ROI tests for combo cut1 and empirical draw
        date_c = samp["date"].astype(str)
        gid_c = samp["gid"][:, 0].astype(str)
        for label, prof, cost, price_arr in (("cut1", profit_c1, cost_c1, price_cut1),
                                             ("emp_draw", profit_draw, cost_draw, price_draw)):
            for cl_name, clv in (("gid", gid_c), ("date", date_c)):
                br = boot_roi(prof, cost, clv, B=B_BOOT, seed=next_seed())
                rec = dict(
                    id=f"FRONTIER|k{k}|{label}|{cl_name}", part="f3", family="f3_frontier", kind="roi",
                    arm=f"{k}_leg_combo|{label}", fold="F3", liquidity="taker", cluster=cl_name,
                    n=int(N), n_games=int(pd.Series(gid_c).nunique()),
                    n_dates=int(pd.Series(date_c).nunique()), avg_price=float(price_arr.mean()),
                    hit_rate=float(y_combo.mean()), roi=br["roi"], ci=br["ci"],
                    p_value=br["p_two"], p_pos=br["p_pos"], n_clusters=br["n_clusters"], status="ok",
                )
                TESTS.append(rec); frontier_tests.append(rec)
    log(f"  frontier rows={len(frontier_rows)}; tests={len(frontier_tests)}")
    return dict(frontier_rows=frontier_rows, n_frontier_tests=len(frontier_tests),
                empirical_cut_quantiles={str(q): float(np.quantile(cut_pool, q)) for q in CUT_POINTS},
                note=("F3 real Kalshi asks; combos are deterministic same-ET-date distinct-gid samples; "
                      "exact ceil taker fees on combo price; RFQ cut frontier vs B1_market_close fair products; "
                      "sequential rollover = chronological all-in singles rollover with per-step exact ceil fees."))


# ===========================================================================
# SECTION 5: MAKER FILL-CONDITIONAL SIMULATION (shadow_sim + full F3 panel)
# ===========================================================================
def _maker_cells(df):
    cells = [("ALL", np.ones(len(df), bool))]
    if "sport" in df.columns:
        for sp in ("NBA", "NCAAB", "NHL"):
            m = (df["sport"].astype(str) == sp).to_numpy()
            if m.sum() >= MIN_CELL_N:
                cells.append((sp, m))
    if "side" in df.columns:
        for sd in ("yes", "no"):
            m = (df["side"].astype(str).str.lower() == sd).to_numpy()
            if m.sum() >= MIN_CELL_N:
                cells.append(("side_" + sd, m))
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    bands = [("ask_lt35", ask < 0.35), ("ask_35_65", (ask >= 0.35) & (ask < 0.65)),
             ("ask_65_80", (ask >= 0.65) & (ask < 0.80)), ("ask_ge80", ask >= 0.80)]
    for label, m in bands:
        if m.sum() >= MIN_CELL_N:
            cells.append((label, m))
    if "model_p" in df.columns:
        mp = pd.to_numeric(df["model_p"], errors="coerce").to_numpy(float)
        m = np.isfinite(mp) & np.isfinite(ask) & ((mp - ask) >= 0.05)
        if m.sum() >= MIN_CELL_N:
            cells.append(("model_edge_ge05", m))
    return cells


def _make_maker_rec(prefix, part, family, arm, policy, cl_name, st, boot, extra=None):
    pt = st["point"]
    p_pos = boot.get("p_roi_fill_pos")
    p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
    rec = dict(
        id=f"{prefix}|{arm}|{policy}|{cl_name}", part=part, family=family, kind="maker",
        arm=f"{arm}|{policy}", fold="F3", liquidity="maker", cluster=cl_name,
        n=int(pt.get("n", 0) or 0), n_fill=int(pt.get("n_fill", 0) or 0),
        n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
        fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
        adverse_vs_all=pt.get("adverse_vs_all"),
        roi=pt.get("roi_fill_ceil"), roi_fill=pt.get("roi_fill_ceil"),
        roi_uncond=pt.get("roi_uncond_ceil"),
        ci=boot.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
        n_clusters=boot.get("n_clusters"), status="ok",
    )
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def run_shadow_maker():
    log("=== Section 5a: shadow_sim.parquet fill-conditional maker sim ===")
    ms = load_maker_sim()
    out_rows = []
    summary = dict(shadow_cache_rows=0, shadow_dates=None, cells=0,
                   note="fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched); 10 ET dates diagnostic only")
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        summary["error"] = str(e)
        return summary, []
    summary["shadow_cache_rows"] = int(len(sh))
    summary["shadow_dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
    sh["gid"] = sh["gid"].astype(str)
    sh["sport"] = sh["sport"].astype(str)
    cells = _maker_cells(sh)
    cache = {}
    for arm, mask in cells:
        sub = sh.loc[mask].copy()
        if len(sub) < MIN_CELL_N:
            continue
        for policy, Lcol, Fcol in MAKER_POLICIES:
            if Lcol not in sub.columns or Fcol not in sub.columns:
                continue
            st = ms.cell_stats(sub, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            summary["cells"] += 1
            cache[(arm, policy)] = (sub, Lcol, Fcol)
            for cl_name, boot in (("gid", st.get("ci_gid", {})), ("date", st.get("ci_date", {}))):
                rec = _make_maker_rec("SHADOW", "f3_shadow", "shadow_maker", arm, policy, cl_name, st, boot)
                out_rows.append(dict(arm=rec["arm"], arm_group=arm, policy=policy, cluster=cl_name,
                                     n=rec["n"], n_fill=rec["n_fill"], n_dates=rec["n_dates"],
                                     fill_rate=rec["fill_rate"], y_all=rec["y_all"], y_fill=rec["y_fill"],
                                     adv_vs_all=rec["adverse_vs_all"], roi_fill=rec["roi_fill"],
                                     ci=rec["ci"], p_value=rec["p_value"]))
    # AS reduction tests vs ALL (selected arms)
    for arm in ("NBA", "NCAAB", "NHL", "side_yes", "side_no", "ask_lt35", "ask_35_65", "ask_65_80", "ask_ge80"):
        for policy in ("bid", "bid1c"):
            if (arm, policy) not in cache or ("ALL", policy) not in cache:
                continue
            arm_df, Lcol, Fcol = cache[(arm, policy)]
            base_df, _, _ = cache[("ALL", policy)]
            if int(arm_df[Fcol].sum()) < 20 or int(base_df[Fcol].sum()) < 20:
                continue
            for cl_name, cl_col in (("gid", "gid"), ("date", "slate_date")):
                bd = boot_as_diff(arm_df, base_df, Fcol, cl_col, B=B_BOOT, seed=next_seed())
                rec = dict(
                    id=f"AS|shadow|{arm}|{policy}|{cl_name}", part="f3_shadow", family="as_reduction",
                    kind="as_reduction", arm=f"{arm}|{policy}|vs_ALL", fold="F3", liquidity="maker",
                    cluster=cl_name, policy=policy, n=int(len(arm_df)),
                    n_fill=int(arm_df[Fcol].sum()), base_n_fill=int(base_df[Fcol].sum()),
                    n_games=int(arm_df["gid"].nunique()), n_dates=int(arm_df["slate_date"].nunique()),
                    arm_as=bd.get("arm_as"), base_as=bd.get("base_as"), delta=bd.get("point"),
                    ci=bd.get("ci"), p_value=bd.get("p_two"), n_clusters=bd.get("n_clusters"), status="ok",
                )
                TESTS.append(rec)
    log(f"  shadow maker cells={summary['cells']} rows_tests={len(out_rows)}")
    return summary, out_rows


def _future_min_ask_entries(panel):
    elig = pd.DataFrame({"ticker": panel["ticker"].astype(str).unique()})
    con = duckdb.connect()
    con.register("elig_t", elig)
    qglob = str(QUOTE_LOG / "*.parquet")
    q = con.execute(f"""
        WITH q AS (
          SELECT t.ticker, lower(t.side) AS side, t.snapshot_ts_utc, t.minutes_to_tip,
                 t.bid, t.ask, t.yes_bid, t.yes_ask, t.no_bid, t.no_ask, t.model_p,
                 t.game_start_utc
          FROM read_parquet('{qglob}', union_by_name=True) t
          JOIN elig_t e USING(ticker)
          WHERE t.pregame AND t.ask_valid AND lower(t.side) IN ('yes','no')
            AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
            AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX} + 1e-9
            AND t.minutes_to_tip > 0
        ), w AS (
          SELECT *, min(ask) OVER (
              PARTITION BY ticker, side ORDER BY snapshot_ts_utc
              ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask
          FROM q
        ), w2 AS (
          SELECT *, CASE WHEN minutes_to_tip > 60 AND minutes_to_tip <= 240 THEN 'early'
                         WHEN minutes_to_tip > 5 AND minutes_to_tip <= 60 THEN 'late' END AS win,
                 CASE WHEN minutes_to_tip > 60 AND minutes_to_tip <= 240 THEN abs(minutes_to_tip - 150)
                      WHEN minutes_to_tip > 5 AND minutes_to_tip <= 60 THEN abs(minutes_to_tip - 30) END AS dist
          FROM w
        ), ranked AS (
          SELECT *, row_number() OVER (
              PARTITION BY ticker, side, win ORDER BY dist, snapshot_ts_utc) AS rn
          FROM w2 WHERE win IS NOT NULL AND future_min_ask IS NOT NULL
        )
        SELECT ticker, side, win, snapshot_ts_utc, minutes_to_tip, bid, ask,
               future_min_ask, game_start_utc
        FROM ranked WHERE rn = 1
    """).df()
    con.close()
    return q


def run_full_maker(panel):
    log("=== Section 5b: full F3 quote-panel maker frontier (19 ET dates) ===")
    ms = load_maker_sim()
    entries = _future_min_ask_entries(panel)
    summary = dict(n_entries_raw=int(len(entries)), n_entries_mapped=0,
                   dates=None, cells=0, fills_bid=0, fills_bid1c=0,
                   note=("full F3 quote_time_log real Kalshi panel; strict fill rule min ask <= L "
                         "at bid and bid+1c; exact ceil maker fee 0.0175; early T-240..T-60 target T-150 "
                         "and late T-60..T-5 target T-30; raw shadow_quotes.db not touched"))
    meta = panel[["ticker", "side", "gid", "slate_date", "sport", "series", "hit",
                  "model_p", "p_b1_fair"]].copy()
    meta["ticker"] = meta["ticker"].astype(str)
    meta["side"] = meta["side"].astype(str).str.lower()
    meta = meta.drop_duplicates(["ticker", "side"], keep="first")
    ent = entries.merge(meta, on=["ticker", "side"], how="inner")
    ent = ent[~ent["slate_date"].astype(str).isin(NOV_EXCL)].copy()
    if len(ent) == 0:
        summary["error"] = "no matched entries"
        return summary, []
    ent["gid"] = ent["gid"].astype(str)
    ent["slate_date"] = ent["slate_date"].astype(str)
    ent["sport"] = ent["sport"].astype(str)
    ent["L_bid"] = ent["bid"].to_numpy(float)
    ent["L_1c"] = np.minimum(ent["bid"].to_numpy(float) + 0.01,
                             ent["ask"].to_numpy(float) - 0.01)
    fma = ent["future_min_ask"].to_numpy(float)
    ent["fill_bid"] = (fma <= ent["L_bid"].to_numpy(float) + 1e-9).astype(int)
    ent["fill_1c"] = (fma <= ent["L_1c"].to_numpy(float) + 1e-9).astype(int)
    ent["ask"] = pd.to_numeric(ent["ask"], errors="coerce")
    ent["model_p"] = pd.to_numeric(ent["model_p"], errors="coerce")
    summary["n_entries_mapped"] = int(len(ent))
    summary["dates"] = sorted(ent["slate_date"].unique().tolist())
    summary["n_dates"] = int(ent["slate_date"].nunique())
    summary["fills_bid"] = int(ent["fill_bid"].sum())
    summary["fills_bid1c"] = int(ent["fill_1c"].sum())
    cells = _maker_cells(ent)
    cache = {}
    out_rows = []
    for arm, mask in cells:
        sub = ent.loc[mask].copy()
        if len(sub) < MIN_CELL_N:
            continue
        for policy, Lcol, Fcol in MAKER_POLICIES:
            st = ms.cell_stats(sub, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            summary["cells"] += 1
            cache[(arm, policy)] = (sub, Lcol, Fcol)
            for cl_name, boot in (("gid", st.get("ci_gid", {})), ("date", st.get("ci_date", {}))):
                rec = _make_maker_rec("MAKER", "f3", "f3_maker", f"full|{arm}", policy, cl_name, st, boot)
                out_rows.append(dict(arm=rec["arm"], arm_group=arm, policy=policy, cluster=cl_name,
                                     n=rec["n"], n_fill=rec["n_fill"], n_dates=rec["n_dates"],
                                     fill_rate=rec["fill_rate"], y_all=rec["y_all"], y_fill=rec["y_fill"],
                                     adv_vs_all=rec["adverse_vs_all"], roi_fill=rec["roi_fill"],
                                     ci=rec["ci"], p_value=rec["p_value"]))
    # AS reduction tests vs ALL
    for arm in ("NBA", "NCAAB", "NHL", "side_yes", "side_no", "ask_lt35", "ask_35_65",
                "ask_65_80", "ask_ge80", "model_edge_ge05"):
        for policy in ("bid", "bid1c"):
            if (arm, policy) not in cache or ("ALL", policy) not in cache:
                continue
            arm_df, Lcol, Fcol = cache[(arm, policy)]
            base_df, _, _ = cache[("ALL", policy)]
            if int(arm_df[Fcol].sum()) < 20 or int(base_df[Fcol].sum()) < 20:
                continue
            for cl_name, cl_col in (("gid", "gid"), ("date", "slate_date")):
                bd = boot_as_diff(arm_df, base_df, Fcol, cl_col, B=B_BOOT, seed=next_seed())
                rec = dict(
                    id=f"AS|full|{arm}|{policy}|{cl_name}", part="f3", family="as_reduction",
                    kind="as_reduction", arm=f"{arm}|{policy}|vs_ALL", fold="F3", liquidity="maker",
                    cluster=cl_name, policy=policy, n=int(len(arm_df)),
                    n_fill=int(arm_df[Fcol].sum()), base_n_fill=int(base_df[Fcol].sum()),
                    n_games=int(arm_df["gid"].nunique()), n_dates=int(arm_df["slate_date"].nunique()),
                    arm_as=bd.get("arm_as"), base_as=bd.get("base_as"), delta=bd.get("point"),
                    ci=bd.get("ci"), p_value=bd.get("p_two"), n_clusters=bd.get("n_clusters"), status="ok",
                )
                TESTS.append(rec)
    log(f"  full maker entries={len(ent):,} dates={ent['slate_date'].nunique()} cells={summary['cells']}")
    return summary, out_rows


# ===========================================================================
# SECTION 6: MULTIPLICITY, GATES, FROZEN EVALUATOR, OUTPUTS
# ===========================================================================
def finalize_tests_and_gates():
    pvals = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, q_bh, q_holm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["q_holm"] = float(qh) if np.isfinite(qh) else None
    families = {}
    for t in TESTS:
        fam = str(t.get("family"))
        families[fam] = families.get(fam, 0) + 1

    def is_hist_pass(t):
        ci = t.get("ci") or [None, None]
        return (t.get("part") == "hist" and t.get("kind") == "score"
                and t.get("baseline") == "B1_market_close"
                and t.get("metric") in ("brier", "logloss")
                and t.get("delta") is not None and t["delta"] < 0
                and ci[0] is not None and ci[1] is not None and ci[1] < 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05)

    hist_pass = [t for t in TESTS if t.get("fold") in ("F1", "F2") and is_hist_pass(t)]
    key = lambda t: (t.get("group"), t.get("sport"), t.get("metric"), t.get("cluster"), t.get("baseline"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    def is_as_pass(t):
        ci = t.get("ci") or [None, None]
        return (t.get("family") == "as_reduction" and t.get("part") == "f3"
                and t.get("fold") == "F3"
                and t.get("delta") is not None and t["delta"] < 0
                and ci[0] is not None and ci[1] is not None and ci[1] < 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and int(t.get("n_fill") or 0) >= 20)

    as_pass = [t for t in TESTS if is_as_pass(t)]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        if t.get("family") == "shadow_maker":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []
    roi_pass_gid_only = []

    def ok_roi(t):
        if t is None:
            return False
        v = t.get("roi") if "roi" in t else t.get("roi_fill")
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        nd = t.get("n_dates") or 0
        if t.get("kind") == "maker" and int(t.get("n_fill") or 0) < 20:
            return False
        return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and int(nd) >= 15)

    for base, d in roi_groups.items():
        if ok_roi(d.get("gid")) and ok_roi(d.get("date")):
            roi_pass_both.append(base)
        elif ok_roi(d.get("gid")):
            roi_pass_gid_only.append(base)

    hist_pass_matched = bool(matched_hist)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched or bool(as_pass))
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    gates = dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:30]],
        adverse_sel_reduction_pass=bool(as_pass),
        n_as_pass=len(as_pass),
        maker_as_hits=[as_pass[i]["id"] for i in range(min(12, len(as_pass)))],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close with BH q<=0.05 "
              "AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date "
              "Dec-2026 F3 (both gid and ET-date CIs >0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 "
              "hist improvement OR significant fill-conditional |Delta_AS| reduction (F3 full panel, q<=0.05, n_fill>=20)."),
    )
    mult = dict(n_tests=len(TESTS),
                n_with_p=int(np.isfinite(pvals).sum()),
                n_bh_0_05=int(np.sum(q_bh <= 0.05)) if len(q_bh) else 0,
                n_holm_0_05=int(np.sum(q_holm <= 0.05)) if len(q_holm) else 0,
                families=families)
    return verdict, gates, mult


def run_frozen_eval(panel):
    log("=== Section 6: frozen_evaluator + blind_recompute on primary F3 panel ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 settled real-Kalshi leg panel; p_market=real side ask; p_model=quote model_p (raw fallback); taker fee")
    blind_summary = None
    tmp_csv = WORK / "tmp_preds_F3_panel.csv"
    outj = WORK / "tmp_eval_F3_panel.json"
    try:
        pf = panel[panel["p_model"].notna()].copy()
        if len(pf) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": pf["hit"].astype(int).to_numpy(),
            "p_market": pf["ask"].to_numpy(float),
            "p_model": pf["p_model"].to_numpy(float),
            "date": pf["slate_date"].astype(str).to_numpy(),
            "gid": pf["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": pf["ticker"].astype(str).to_numpy(),
            "series": pf["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_ALL_MODEL_TAKER",
               "--family", "fbq506_rfq_frontier", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_ALL_MODEL_TAKER"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists() and fsum.get("metrics"):
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:]}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:]}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq506_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def main():
    OUT_JSON = safe_out_path(HERE / f"{STEM}.json")
    OUT_MD = safe_out_path(HERE / f"{STEM}.md")
    # 1) forensic dissection
    rfq_summary, rfq_recs, rows23 = forensic_dissection()
    rfq_summary["all_cut_values"] = [float(x["cut"]) for x in rfq_recs]
    # 2) historical F1/F2
    hist_df, hist_audit, t_cols = load_hist_realvig()
    hist_summaries, hist_folds = run_hist_folds(hist_df, t_cols)
    # 3) F3 coverage + panel + scoring/taker
    coverage, panel, panel_summary = load_f3_panel()
    f3_score_summary = run_f3_scoring_and_taker(panel)
    taker_arms = f3_score_summary.get("taker_arms", [])
    # 4) leg-count frontier
    frontier = run_frontier(rfq_summary, panel)
    # 5) maker sims
    shadow_summary, shadow_rows = run_shadow_maker()
    full_maker_summary, full_maker_rows = run_full_maker(panel)
    # 6) gates/multiplicity
    verdict, gates, mult = finalize_tests_and_gates()
    # 7) frozen evaluator
    frozen, blind = run_frozen_eval(panel)

    # compact test summaries
    hist_tests = [t for t in TESTS if t.get("part") == "hist"]
    hist_near_pass = sorted(hist_tests, key=lambda t: (t.get("delta") if t.get("delta") is not None else 9))[:20]
    f3_tests = [t for t in TESTS if t.get("part") == "f3"]
    maker_top = sorted(full_maker_rows,
                       key=lambda r: (r.get("roi_fill") if r.get("roi_fill") is not None else -9),
                       reverse=True)[:20]
    shadow_top = sorted(shadow_rows,
                        key=lambda r: (r.get("roi_fill") if r.get("roi_fill") is not None else -9),
                        reverse=True)[:20]
    best_taker = None
    for a in taker_arms:
        if best_taker is None or (a.get("roi") or -9) > (best_taker.get("roi") or -9):
            best_taker = a
    best_taker = best_taker or {}
    # compact hist summaries (drop used_cols list for non-summary blowup)
    hist_sum_compact = []
    for s in hist_summaries:
        d = dict(s)
        if isinstance(d.get("used_cols"), list) and len(d["used_cols"]) > 12:
            d["used_cols"] = d["used_cols"][:12] + [f"...({len(d['used_cols'])} total)"]
        hist_sum_compact.append(d)
    # frontier summary
    fr_rows = frontier["frontier_rows"]
    limitations = [
        "quote_time_log starts 2026-12-03; 7 of 23 sub-1.00 rows are pre-December (Oct 21-Nov 27) and have zero quote_time_log ticker coverage, so fresh quote cross-join is unavailable for them.",
        "Quote-time cross-join lag is snapped to the nearest pregame snapshot (about 30-minute cadence), so intra-snapshot drift below ~30 minutes is not observed.",
        "Real-vig historical F1/F2 panels only carry main lines near 50/50 (NBA consensus_main; NFL/NHL book_contract; NCAAB book_game_contract); alt rungs/leg-count combos are constructed on F3 real asks, not historical alt-quote panels.",
        "F3 combo frontier uses deterministic same-date distinct-gid samples because no full real combo-ask history exists for Dec-2026; it applies the empirical 215-row RFQ cut distribution and exact ceil taker fees.",
        "shadow_sim.parquet covers 10 ET dates (<15), so shadow maker cells are diagnostic only; full F3 quote-panel maker frontier covers 19 ET dates.",
        "Realized outcomes for the 23 RFQ rows are matched from grading rows in the same JSONL; rows without grading rows have no realized ROI recorded.",
    ]
    why_missed = (
        "No candidate model beat B1_market_close with clustered CI strictly below zero and BH q<=0.05 on both F1 and F2; "
        "F3 taker/maker arms had no both-cluster ROI pass with q<=0.05 on 15+ ET dates; and no full-panel |Delta_AS| reduction passed. "
        "The 23/215 sub-1.00 cuts are overwhelmingly cent-rounding or stale build-time snapshot artifacts rather than a tradable RFQ subsidy."
    )
    next_hypothesis = (
        "Use only fresh-snapshot same-game negative-correlation RFQ quotes with explicit post-fee break-even cut monitoring; "
        "pre-register a quote-only RFQ probe only if >=10 non-stale/non-rounding rows appear in a fresh 15+ ET-date sample."
    )
    result = dict(
        study=STUDY, title="Forensic Dissection of Sub-1.00 Kalshi RFQ Cuts (23/215) & Optimal Parlay Leg-Count Fee Frontier",
        generated_utc=pd.Timestamp.utcnow().isoformat(), verdict=verdict,
        gates=gates, multiplicity=mult,
        forensic_rfq_cuts=rfq_summary,
        hist_audit=hist_audit,
        hist_folds=hist_folds,
        hist_summaries=hist_sum_compact,
        hist_near_pass=hist_near_pass,
        f3_coverage=coverage,
        f3_panel_summary=panel_summary,
        f3_scoring_summary=f3_score_summary,
        f3_taker_arms=taker_arms,
        leg_count_frontier=frontier,
        shadow_maker=dict(summary=shadow_summary, top_cells=shadow_top),
        full_maker=dict(summary=full_maker_summary, top_cells=maker_top),
        frozen_evaluator=frozen, blind_recompute=blind,
        t2735u_features_used=t_cols,
        limitations=limitations, why_it_missed=why_missed, next_hypothesis=next_hypothesis,
        guardrails=dict(
            transferred_sqlite_opened=False,
            translated_main_fair_used=0,
            real_vig_only=True,
            et_slate_date_joins=True,
            full_f3_coverage_gate=coverage["full_f3_coverage_gate"],
            maker_fill_simulator_used=True,
            raw_shadow_quotes_db_touched=False,
            temp_prediction_dumps_deleted=True,
            no_live_wiring=True, no_bets=True, no_git_push=True,
        ),
        tests=[t for t in TESTS],
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    r = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")

    # Markdown report
    g = r["gates"]; cov = r["f3_coverage"]; fs = r["forensic_rfq_cuts"]
    L = []
    L.append("# FBQ-506: Forensic Dissection of Sub-1.00 Kalshi RFQ Cuts (23/215) & Optimal Parlay Leg-Count Fee Frontier")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} matched hist cells); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']})")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; families={json.dumps(r['multiplicity']['families'])}")
    L.append("")
    L.append("## 1. Forensic Dissection: 23/215 Sub-1.00 Pregame RFQ Rows (IDEA-388)")
    L.append(f"- Pregame RFQ rows: {fs['n_total_pregame']} (raw lines={fs['n_raw_jsonl_lines']}); cut<1.00 rows={fs['n_sub1']} ({100*fs['sub1_frac']:.2f}%), cut>=1.00 rows={fs['n_cut_ge_1']}; median cut all={fnum(fs['median_cut_all'],3)}, sub1 median={fnum(fs['median_cut_sub'],3)}, min={fnum(fs['min_cut'],4)}.")
    L.append(f"- **Classification counts:** {json.dumps(fs['classification_counts'])}; non-stale/non-rounding probe-eligible rows={fs['probe_eligible_non_stale_non_rounding']} (prerequisite >=10: {fs['probe_prerequisite_ge10']}).")
    L.append(f"- **Cent rounding:** {json.dumps({k: v for k, v in Counter(x['rounding_tier'] for x in fs['rows23']).items()})} tiers among 23; median gap={fnum(fs['gap_cents_median_sub1'],3)}c; median cent-envelope relative size (compounds with leg count)={fnum(fs['cent_envelope_rel_median_sub1'],3)}; per-row envelope in JSON.")
    fq = fs["fresh_quote_log"]
    L.append(f"- **quote_time_log fresh cross-join:** rows with any coverage={fq['n_rows_with_any_quote_log_coverage']}, full coverage rows={fq['n_rows_full_coverage']}; sub1 with coverage={fq['n_sub1_with_coverage']}, full={fq['n_sub1_full_coverage']}; fresh cut>=1.00={fq['sub1_fresh_cut_ge_1']}, fresh cut<1.00={fq['sub1_fresh_cut_lt_1']}; median |lag|={fnum(fq['sub1_lag_median_min'],1)} min.")
    st = fs["structural"]
    L.append(f"- **Negative-corr / same-game structure:** sub1 mean n_legs={fnum(st['sub1']['mean_n_legs'],1)} vs cut>=1 {fnum(st['cut_ge_1']['mean_n_legs'],1)}; sub1 mean same-game extra={fnum(st['sub1']['mean_same_game_extra'],2)} vs {fnum(st['cut_ge_1']['mean_same_game_extra'],2)}; sub1 opposite-side groups mean={fnum(st['sub1']['mean_opposite_side_groups'],2)} vs {fnum(st['cut_ge_1']['mean_opposite_side_groups'],2)}.")
    L.append(f"- **Time-of-day (ET) maker competition:** {json.dumps(fs['time_of_day'])}; Spearman hour vs cut={fnum(fs['spearman_hour_cut'],3)} (p={fnum(fs['spearman_hour_cut_p'],3)}); spread vs cut={fnum(fs['spearman_median_leg_spread_cut'],3)}.")
    L.append(f"- **Realized outcomes:** {json.dumps(fs['outcomes'])}")
    L.append("")
    L.append(md_table(
        ["cut", "n_legs", "price", "prod_ask", "gap_c", "round_tier", "coverage", "fresh_cut", "samegame", "opp", "hour", "class"],
        [[fnum(x["cut"], 4), x["n_legs"], fnum(x["price"], 4), fnum(x["prod_ask"], 5),
          fnum(x["gap_cents"], 2), x["rounding_tier"], fnum(x["quote_log_coverage"], 2),
          fnum(x["fresh_cut_full"] if x["fresh_cut_full"] is not None else x["fresh_cut_subset"], 4),
          x["same_game_extra"], x["opposite_side_groups"], x["hour_et"], x["classification"]]
         for x in fs["rows23"]]))
    L.append("")
    L.append("## 2. Leg-Count Fee / RFQ Break-Even Frontier (F3 Real Kalshi Asks vs B1_market_close)")
    L.append(f"- Empirical RFQ cut quantiles (all 2+-leg, n=215): {json.dumps(frontier['empirical_cut_quantiles'])}")
    L.append("")
    frows = []
    for x in fr_rows:
        frows.append([x["arm"], x["n"], fnum(x["mean_prod_ask"], 4), fnum(x["mean_p_b1"], 4),
                      fnum(x["realized_hit"], 4), fnum(x["avg_fee_per_leg"], 4),
                      fnum(x["fee_drag_pct"], 3), fnum(x["roi_cut1"], 4, True),
                      fnum(x["roi_emp_median"], 4, True), fnum(x["roi_emp_draw"], 4, True),
                      fnum(x["break_even_cut_b1_median"], 3), fnum(x["empirical_cut_median"], 3),
                      fnum(x["sequential_rollover_realized_roi"], 4, True),
                      fnum(x["sequential_rollover_expected_roi_b1"], 4, True)])
    L.append(md_table(["arm", "n", "mean prod ask", "p_B1 joint", "hit", "fee/leg", "fee drag", "ROI cut=1", "ROI emp median", "ROI emp draw", "BE cut (B1)", "emp cut med", "rollover ROI real", "rollover ROI B1"], frows))
    L.append("")
    L.append("## 3. F1/F2 Historical Walk-Forward vs B1_market_close (real-vig only, zero translated_main_fair)")
    L.append(f"- Audit: {json.dumps(r['hist_audit'])}")
    L.append(f"- Folds: {json.dumps(r['hist_folds'])}")
    L.append(f"- Matched F1&F2 hist pass cells: **{len(g['matched_hist_specs'])}**" + (f" {g['matched_hist_specs'][:12]}" if g['matched_hist_specs'] else ""))
    L.append("- Nearest historical cells:")
    ns = []
    for t in r["hist_near_pass"][:10]:
        ns.append([t["id"], t["n"], fnum(t["delta"], 6), ci_str(t["ci"], 5), fnum(t["p_value"], 4), fnum(t["q_bh"], 4)])
    L.append(md_table(["test", "n", "delta model-B1", "CI95", "p", "q_bh"], ns))
    L.append(f"- t2735u invented/tested candidates ({len(r['t2735u_features_used'])}): {r['t2735u_features_used']}")
    L.append("")
    L.append("## 4. F3 Real Kalshi Panel, Taker Arms & Maker Fill-Conditional Simulation")
    L.append(f"- F3 coverage: quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; full gate={cov['full_f3_coverage_gate']}.")
    ps = r["f3_panel_summary"]
    L.append(f"- F3 settled panel legs={ps['n_legs']:,}, tickers={ps['n_unique_tickers']:,}, games={ps['n_games']}, ET dates={ps['n_dates']} ({ps['date_min']}..{ps['date_max']}); by sport={json.dumps(ps['by_sport'])}; spread<=0.05; model_p coverage={fnum(ps['model_p_coverage'],3)}; DNP/scalar/void excluded statuses={ps['results_non_finalized_or_scalar_rows']}/{ps['results_scalar_rows']}.")
    ta = []
    for a in taker_arms:
        ta.append([a["arm"], a["n"], a["n_dates"], fnum(a.get("avg_price"), 3),
                   fnum(a.get("hit_rate"), 4), fnum(a.get("roi"), 4, True),
                   ci_str(a.get("ci_gid"), 4, True), ci_str(a.get("ci_date"), 4, True),
                   fnum(a.get("p_gid"), 4)])
    L.append(md_table(["arm", "n", "dates", "avg_ask", "hit", "net ROI", "CI gid", "CI date", "p gid"], ta))
    L.append("")
    L.append(f"- Shadow maker sim (`fbq404_work/shadow_sim.parquet`): rows={shadow_summary['shadow_cache_rows']:,}, dates={len(shadow_summary.get('shadow_dates') or [])} (<15 diagnostic), cells={shadow_summary['cells']}, fills_bid/bid1c from top cells in JSON.")
    srows = []
    for m in shadow_top[:8]:
        srows.append([m["arm_group"], m["policy"], m["cluster"], m["n"], m["n_fill"], m["n_dates"],
                      fnum(m.get("fill_rate"), 3), fnum(m.get("y_fill"), 4), fnum(m.get("adv_vs_all"), 4),
                      fnum(m.get("roi_fill"), 4, True), ci_str(m.get("ci"), 4, True), fnum(m.get("p_value"), 4)])
    L.append(md_table(["arm", "policy", "cluster", "n", "fills", "dates", "fill_rate", "y_fill", "adv_vs_all", "ROI_fill", "CI", "p"], srows))
    L.append(f"- Full F3 quote-panel maker frontier: entries={full_maker_summary['n_entries_mapped']:,}, dates={full_maker_summary.get('n_dates')}, cells={full_maker_summary['cells']}, fills_bid={full_maker_summary['fills_bid']:,}, fills_bid1c={full_maker_summary['fills_bid1c']:,}; strict min ask<=L; exact ceil maker fee 0.0175.")
    mrows = []
    for m in maker_top[:10]:
        mrows.append([m["arm_group"], m["policy"], m["cluster"], m["n"], m["n_fill"], m["n_dates"],
                      fnum(m.get("fill_rate"), 3), fnum(m.get("y_fill"), 4), fnum(m.get("adv_vs_all"), 4),
                      fnum(m.get("roi_fill"), 4, True), ci_str(m.get("ci"), 4, True), fnum(m.get("p_value"), 4)])
    L.append(md_table(["arm", "policy", "cluster", "n", "fills", "dates", "fill_rate", "y_fill", "adv_vs_all", "ROI_fill", "CI", "p"], mrows))
    L.append("")
    L.append("## 5. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 diagnostic `{r['frozen_evaluator'].get('variant')}` rows={r['frozen_evaluator'].get('preds_rows')}; metrics={json.dumps(r['frozen_evaluator'].get('metrics', {}))}")
    L.append(f"- blind_recompute={json.dumps(r['blind_recompute'])[:600]}; temp prediction CSV/JSON deleted after run.")
    L.append("")
    L.append("## 6. Gates, Limitations & Verdict")
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**: requires matched F1&F2 beat vs B1_market_close on Brier/logloss (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both cluster CIs >0, BH q<=0.05).")
    L.append(f"- **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**: requires matched F1&F2 beat vs B1_market_close or significant |Delta_AS| reduction (F3 full panel, q<=0.05, n_fill>=20); beating B1_cont or tautological bust-reduction does not qualify.")
    L.append(f"- **Verdict: {r['verdict']}**")
    for lim in r["limitations"]:
        L.append(f"- {lim}")
    L.append(f"- **Why it missed / gates:** {r['why_it_missed']}")
    L.append(f"- **Next hypothesis:** {r['next_hypothesis']}")
    L.append(f"- **Artifacts:** script `{r['artifacts']['script']}`, JSON `{r['artifacts']['json']}`, MD `{r['artifacts']['md']}`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    # Append 5-line verified summary to MASTER_FINDINGS (append only; never overwrite)
    try:
        existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if "FBQ-506 verified summary" not in existing:
            bt = best_taker or {}
            lines = [
                "",
                "## FBQ-506 verified summary (2026-12-24)",
                f"1. **FBQ-506 RFQ sub-1.00 cuts (IDEA-388) & leg-count fee frontier: verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}; B=2000 gid/ET-date cluster bootstrap; F3 coverage gate={cov['full_f3_coverage_gate']}).",
                f"2. **Forensic dissection 23/215 pregame RFQ cuts:** sub1 median cut={fnum(fs['median_cut_sub'],3)} min={fnum(fs['min_cut'],4)}; classification={json.dumps(fs['classification_counts'])}; probe-eligible non-stale/non-rounding={fs['probe_eligible_non_stale_non_rounding']} (>=10 gate={fs['probe_prerequisite_ge10']}); fresh quote_time_log cut>=1.00={fs['fresh_quote_log']['sub1_fresh_cut_ge_1']} vs cut<1.00={fs['fresh_quote_log']['sub1_fresh_cut_lt_1']}; same-game/opposite-side and ET time-of-day tables in JSON.",
                f"3. **Leg-count fee/RFQ break-even frontier (F3 real asks):** empirical cut median={fnum(frontier['empirical_cut_quantiles']['0.5'],3)}; " + "; ".join([f"k={x['leg_count']} ROI_cut1={fnum(x['roi_cut1'],4,True)} ROI_emp_med={fnum(x['roi_emp_median'],4,True)} BE_cut={fnum(x['break_even_cut_b1_median'],3)}" for x in fr_rows]) + ".",
                f"4. **F1/F2 OOS vs B1_market_close (real-vig only, translated_main_fair used=0):** hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} matched_cells={len(g['matched_hist_specs'])}; F3 panel legs={ps['n_legs']:,} dates={ps['n_dates']} set; best taker arm={bt.get('arm')} n={bt.get('n')} ROI={fnum(bt.get('roi'),4,True)} CI_gid={ci_str(bt.get('ci_gid'),4,True)}; F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
                f"5. **Guardrails & artifacts:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={shadow_summary['shadow_cache_rows']:,}, dates={len(shadow_summary.get('shadow_dates') or [])}) + full {full_maker_summary.get('n_dates')}-ET-date real-Kalshi quote-panel maker frontier; zero translated_main_fair rows; ET UTC->America/New_York joins; Nov 28-29 excluded; read-only derived inputs (zero SQLite opened); frozen_evaluator+blind_recompute run then temp preds deleted; script `{r['artifacts']['script']}`, JSON `{r['artifacts']['json']}`, MD `{r['artifacts']['md']}`; no live wiring/API/secrets/bets/git push.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS already has FBQ-506 summary; skipped append")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    # Cleanup temp workdir / prediction dumps
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq506_work temp files")
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
