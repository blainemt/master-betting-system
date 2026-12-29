#!/usr/bin/env python3
"""
Exp 332 — IDEA-2026-12-25-400 (+ V-400a, V-400b):
Kalshi *PROT Series Structural Overpricing Audit, Paired STD-vs-PROT Basis vs Empirical Void Rate,
and Mirror PROT NO Test.

Paper-only / read-only analysis. Zero live orders, zero live wiring.
Excludes row_type == "leg_grades" from real_kalshi_combos.jsonl; lower-cases leg sides.
"""
import glob
import gzip
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.request
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pyarrow.parquet as pq

REPO = "/workspace/master-betting"
SPEC_PATH = os.path.join(REPO, "research/strategy_lab/exp332_idea400_spec.json")
OUT_JSON = os.path.join(REPO, "research/strategy_lab/exp332_idea400_prot_audit_results.json")
OUT_MD = os.path.join(REPO, "research/strategy_lab/exp332_idea400_prot_audit_REPORT.md")
API_BASE = "https://api.elections.kalshi.com/trade-api/v2"

NBA_PROT_SERIES = ["KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT", "KXNBAPRAPROT"]
NFL_PROT_SERIES = ["KXNFLRECPROT", "KXNFLRECYDSPROT", "KXNFLPASSYDSPROT", "KXNFLRSHYDSPROT", "KXNFLPASSTDSPROT"]
NHL_PROT_PROBE = ["KXNHLPTSPROT", "KXNHLASTPROT", "KXNHLGOALPROT", "KXNHLSOGPROT"]

MONTH_MAP = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}


def fee_ceil(p: float) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def parse_f(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except Exception:
        return None


def parse_date_from_ticker(ticker: str) -> str:
    # e.g. KXNBA3PTPROT-26DEC21PHXMIN-MINLBALL1-2 -> 2026-12-21
    parts = ticker.split("-")
    if len(parts) >= 2:
        m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", parts[1])
        if m:
            yy, mon, dd = m.groups()
            if mon in MONTH_MAP:
                return f"20{yy}-{MONTH_MAP[mon]}-{dd}"
    return ""


def parse_event_from_ticker(ticker: str) -> str:
    parts = ticker.split("-")
    return parts[1] if len(parts) >= 2 else ""


def parse_ts_utc(s: str):
    if not s:
        return None
    try:
        s2 = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s2)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).timestamp()
    except Exception:
        return None


def api_get(path: str, params: dict = None, retries: int = 3):
    url = API_BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "master-betting-research/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            if attempt == retries - 1:
                return {"_error": str(e)}
            time.sleep(0.4 * (attempt + 1))


def fetch_series_markets(series_ticker: str, status: str, max_pages: int = 12):
    out = []
    cursor = None
    for _ in range(max_pages):
        params = {"series_ticker": series_ticker, "status": status, "limit": 1000}
        if cursor:
            params["cursor"] = cursor
        data = api_get("/markets", params)
        if "_error" in data:
            break
        mkts = data.get("markets") or []
        out.extend(mkts)
        cursor = data.get("cursor")
        if not cursor or len(mkts) < 1000:
            break
    return out


def fetch_single_market(ticker: str):
    data = api_get(f"/markets/{urllib.parse.quote(ticker)}")
    return data.get("market")


def cluster_boot_mean(vals, clusters, B=2000, seed=20261225, null_val=0.0):
    vals = np.asarray(vals, dtype=float)
    n = len(vals)
    if n == 0:
        return {"n": 0, "n_clusters": 0, "mean": None, "ci95": [None, None], "p_two": 1.0}
    mean_obs = float(np.mean(vals))
    by_c = defaultdict(list)
    for v, c in zip(vals, clusters):
        by_c[c].append(v)
    c_keys = sorted(by_c.keys())
    k = len(c_keys)
    c_sums = np.array([sum(by_c[ck]) for ck in c_keys], dtype=float)
    c_cnts = np.array([len(by_c[ck]) for ck in c_keys], dtype=float)
    if k < 2:
        return {"n": n, "n_clusters": k, "mean": mean_obs, "ci95": [mean_obs, mean_obs], "p_two": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    b_means = np.sum(c_sums[idx], axis=1) / np.sum(c_cnts[idx], axis=1)
    lo, hi = float(np.percentile(b_means, 2.5)), float(np.percentile(b_means, 97.5))
    # Two-sided bootstrap p-value relative to null_val
    p_hi = float(np.mean(b_means <= null_val))
    p_lo = float(np.mean(b_means >= null_val))
    p_two = min(1.0, 2.0 * min(p_hi, p_lo))
    if p_two == 0.0:
        p_two = 1.0 / (B + 1)
    return {"n": n, "n_clusters": k, "mean": mean_obs, "ci95": [lo, hi], "p_two": p_two}


def cluster_boot_ratio(num_vals, den_vals, clusters, B=2000, seed=20261225, null_val=0.0):
    num_vals = np.asarray(num_vals, dtype=float)
    den_vals = np.asarray(den_vals, dtype=float)
    n = len(num_vals)
    if n == 0 or float(np.sum(den_vals)) == 0.0:
        return {"n": n, "n_clusters": 0, "roi": None, "ci95": [None, None], "p_two": 1.0}
    obs = float(np.sum(num_vals) / np.sum(den_vals))
    by_c_num = defaultdict(float)
    by_c_den = defaultdict(float)
    for nv, dv, c in zip(num_vals, den_vals, clusters):
        by_c_num[c] += float(nv)
        by_c_den[c] += float(dv)
    c_keys = sorted(by_c_num.keys())
    k = len(c_keys)
    c_num = np.array([by_c_num[ck] for ck in c_keys], dtype=float)
    c_den = np.array([by_c_den[ck] for ck in c_keys], dtype=float)
    if k < 2:
        return {"n": n, "n_clusters": k, "roi": obs, "ci95": [obs, obs], "p_two": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    b_rois = np.sum(c_num[idx], axis=1) / np.sum(c_den[idx], axis=1)
    lo, hi = float(np.percentile(b_rois, 2.5)), float(np.percentile(b_rois, 97.5))
    p_hi = float(np.mean(b_rois <= null_val))
    p_lo = float(np.mean(b_rois >= null_val))
    p_two = min(1.0, 2.0 * min(p_hi, p_lo))
    if p_two == 0.0:
        p_two = 1.0 / (B + 1)
    return {"n": n, "n_clusters": k, "roi": obs, "ci95": [lo, hi], "p_two": p_two}


def bh_adjust(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [1.0] * m
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        rank = rank_idx + 1
        val = min(prev, pvals[i] * m / rank)
        q[i] = val
        prev = val
    return q


def holm_adjust(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    prev = 0.0
    for rank_idx, i in enumerate(order):
        val = min(1.0, max(prev, pvals[i] * (m - rank_idx)))
        adj[i] = val
        prev = val
    return adj


def main():
    t_start = time.time()
    with open(SPEC_PATH, "rb") as f:
        spec_bytes = f.read()
    spec_sha = hashlib.sha256(spec_bytes).hexdigest()
    spec = json.loads(spec_bytes.decode("utf-8"))
    B = spec["bootstrap"]["B"]
    SEED = spec["bootstrap"]["seed"]

    print(f"[Exp 332] Spec SHA-256: {spec_sha}")

    # =========================================================================
    # PANEL A1: Live Simultaneous Paired Snapshot (NBA + NFL + NHL probe)
    # =========================================================================
    print("[Part A1] Fetching live open *PROT and STD markets from Kalshi public API...")
    nhl_prot_counts = {}
    for ser in NHL_PROT_PROBE:
        mkts = fetch_series_markets(ser, "open", max_pages=1)
        mkts_s = fetch_series_markets(ser, "settled", max_pages=1)
        nhl_prot_counts[ser] = {"open": len(mkts), "settled": len(mkts_s)}
    print("  NHL *PROT probe:", nhl_prot_counts)

    def build_live_pairs(prot_series_list):
        pairs = []
        raw_counts = {}
        for pser in prot_series_list:
            sser = pser[:-4]
            pmkts = fetch_series_markets(pser, "open", max_pages=6)
            smkts = fetch_series_markets(sser, "open", max_pages=6)
            raw_counts[pser] = {"prot_open": len(pmkts), "std_open": len(smkts)}
            smap = {m["ticker"]: m for m in smkts}
            for pm in pmkts:
                ptk = pm["ticker"]
                stk = ptk.replace("PROT-", "-", 1)
                sm = smap.get(stk)
                if not sm:
                    continue
                pb = parse_f(pm.get("yes_bid_dollars"))
                pa = parse_f(pm.get("yes_ask_dollars"))
                sb = parse_f(sm.get("yes_bid_dollars"))
                sa = parse_f(sm.get("yes_ask_dollars"))
                if None in (pb, pa, sb, sa):
                    continue
                if not (0.0 < pb < pa < 1.0 and 0.0 < sb < sa < 1.0):
                    continue
                pspr = pa - pb
                sspr = sa - sb
                if pspr > 0.20 or sspr > 0.20:
                    continue
                pmid = 0.5 * (pb + pa)
                smid = 0.5 * (sb + sa)
                p_no_ask = round(1.0 - pb, 4)
                s_no_ask = round(1.0 - sb, 4)
                pairs.append({
                    "series_prot": pser,
                    "series_std": sser,
                    "ticker_prot": ptk,
                    "ticker_std": stk,
                    "date": parse_date_from_ticker(ptk),
                    "game": parse_event_from_ticker(ptk),
                    "prot_bid": pb, "prot_ask": pa, "prot_mid": pmid, "prot_spread": pspr,
                    "std_bid": sb, "std_ask": sa, "std_mid": smid, "std_spread": sspr,
                    "ask_basis": pa - sa,
                    "mid_basis": pmid - smid,
                    "bid_basis": pb - sb,
                    "spread_diff": pspr - sspr,
                    "net_fee_ask_basis": (pa + fee_ceil(pa)) - (sa + fee_ceil(sa)),
                    "no_ask_basis": p_no_ask - s_no_ask,
                    "prot_vol": parse_f(pm.get("volume_fp")) or 0.0,
                    "std_vol": parse_f(sm.get("volume_fp")) or 0.0,
                })
        return pairs, raw_counts

    nba_live_pairs, nba_live_raw = build_live_pairs(NBA_PROT_SERIES)
    nfl_live_pairs, nfl_live_raw = build_live_pairs(NFL_PROT_SERIES)
    print(f"  Live pairs: NBA={len(nba_live_pairs)} ({len(set(r['game'] for r in nba_live_pairs))}g, {len(set(r['date'] for r in nba_live_pairs))}d), NFL={len(nfl_live_pairs)} ({len(set(r['game'] for r in nfl_live_pairs))}g, {len(set(r['date'] for r in nfl_live_pairs))}d)")

    # =========================================================================
    # PANEL A3: Empirical Void & 1H-Only Protection Rate Across ALL Settled *PROT
    # =========================================================================
    print("[Part A3] Fetching settled *PROT population from Kalshi public API...")
    def analyze_settled_pop(prot_series_list):
        settled_map = {}
        stats = Counter()
        by_date = defaultdict(Counter)
        prot_1h_vals = []
        dnp_vals = []
        for pser in prot_series_list:
            mkts = fetch_series_markets(pser, "settled", max_pages=12)
            for m in mkts:
                tk = m["ticker"]
                settled_map[tk] = m
                st = m.get("status", "")
                res = m.get("result", "")
                expv = (m.get("expiration_value") or "").lower()
                sv = parse_f(m.get("settlement_value_dollars"))
                dt = parse_date_from_ticker(tk)
                if st != "finalized":
                    stats["unfinalized"] += 1
                    continue
                if res == "yes":
                    stats["yes"] += 1
                    by_date[dt]["yes"] += 1
                elif res == "no":
                    stats["no"] += 1
                    by_date[dt]["no"] += 1
                elif res == "scalar":
                    if "protected" in expv:
                        stats["void_prot_1h"] += 1
                        by_date[dt]["void_prot_1h"] += 1
                        if sv is not None:
                            prot_1h_vals.append(sv)
                    else:
                        stats["void_dnp_other"] += 1
                        by_date[dt]["void_dnp_other"] += 1
                        if sv is not None:
                            dnp_vals.append(sv)
                else:
                    stats[f"other_{res}"] += 1
        fin_n = stats["yes"] + stats["no"] + stats["void_prot_1h"] + stats["void_dnp_other"]
        p_void_total = (stats["void_prot_1h"] + stats["void_dnp_other"]) / fin_n if fin_n else 0.0
        p_void_1h = stats["void_prot_1h"] / fin_n if fin_n else 0.0
        p_void_dnp = stats["void_dnp_other"] / fin_n if fin_n else 0.0
        mean_sv_1h = float(np.mean(prot_1h_vals)) if prot_1h_vals else 0.0
        return {
            "counts": dict(stats),
            "n_finalized": fin_n,
            "n_dates": len([d for d in by_date if d]),
            "dates": sorted([d for d in by_date if d]),
            "p_void_total": p_void_total,
            "p_void_prot_1h": p_void_1h,
            "p_void_dnp_other": p_void_dnp,
            "mean_sv_prot_1h": mean_sv_1h,
            "expected_1h_prot_value_at_90": p_void_1h * 0.90,
            "expected_total_void_value_at_90": p_void_total * 0.90,
        }, settled_map

    nba_pop, nba_settled_map = analyze_settled_pop(NBA_PROT_SERIES)
    nfl_pop, nfl_settled_map = analyze_settled_pop(NFL_PROT_SERIES)
    all_settled_map = {**nba_settled_map, **nfl_settled_map}
    print(f"  NBA settled *PROT pop: n={nba_pop['n_finalized']} ({nba_pop['n_dates']}d), P(void_total)={nba_pop['p_void_total']*100:.3f}%, P(void_1H_prot)={nba_pop['p_void_prot_1h']*100:.3f}% (mean sv={nba_pop['mean_sv_prot_1h']:.3f}), P(void_DNP)={nba_pop['p_void_dnp_other']*100:.3f}%")
    print(f"  NFL settled *PROT pop: n={nfl_pop['n_finalized']} ({nfl_pop['n_dates']}d), P(void_total)={nfl_pop['p_void_total']*100:.3f}%, P(void_1H_prot)={nfl_pop['p_void_prot_1h']*100:.3f}%, P(void_DNP)={nfl_pop['p_void_dnp_other']*100:.3f}%")

    # =========================================================================
    # LOAD real_kalshi_combos.jsonl (EXCLUDING row_type == "leg_grades")
    # =========================================================================
    print("[Part B] Loading data/real_kalshi_combos.jsonl (excluding leg_grades)...")
    prot_legs_all = []
    std_legs_all = []
    combos_path = os.path.join(REPO, "data/real_kalshi_combos.jsonl")
    with open(combos_path) as f:
        for line in f:
            r = json.loads(line)
            if r.get("row_type") == "leg_grades":
                continue
            ts_str = r.get("placed_at") or r.get("filled_at") or r.get("ts") or r.get("created_at") or ""
            ts_utc = parse_ts_utc(ts_str)
            for lg in r.get("legs", []):
                if not isinstance(lg, dict):
                    continue
                tk = lg.get("ticker") or lg.get("market_ticker") or ""
                if "-" not in tk:
                    continue
                ser = tk.split("-")[0]
                side = (lg.get("side") or "").strip().lower()
                if side not in ("yes", "no"):
                    continue
                ask = parse_f(lg.get("ask") if lg.get("ask") is not None else lg.get("side_ask"))
                bid = parse_f(lg.get("bid"))
                mid = parse_f(lg.get("mid"))
                if ask is None or not (0.0 < ask < 1.0):
                    continue
                if mid is None and bid is not None and 0.0 < bid < 1.0:
                    mid = 0.5 * (bid + ask)
                dt = parse_date_from_ticker(tk) or (r.get("date") or ts_str[:10])
                ev = parse_event_from_ticker(tk)
                rec = {
                    "ticker": tk,
                    "series": ser,
                    "sport": (lg.get("sport") or ("nba" if ser.startswith("KXNBA") else ("nfl" if ser.startswith("KXNFL") else "other"))).lower(),
                    "side": side,
                    "ask": ask,
                    "bid": bid,
                    "mid": mid,
                    "spread": (ask - bid) if (bid is not None and 0.0 < bid < ask) else None,
                    "date": dt,
                    "game": ev,
                    "ts_utc": ts_utc,
                    "ts_str": ts_str,
                    "player": lg.get("player") or "",
                    "line": lg.get("line"),
                }
                if ser.endswith("PROT"):
                    prot_legs_all.append(rec)
                elif ser.startswith("KXNBA") or ser.startswith("KXNFL"):
                    std_legs_all.append(rec)

    # Deduplicate to unique (ticker, side) keeping earliest placement quote (and count instances)
    def dedup_legs(rows):
        by_k = {}
        inst_cnt = Counter()
        for r in rows:
            k = (r["ticker"], r["side"])
            inst_cnt[k] += 1
            if k not in by_k:
                by_k[k] = dict(r)
            else:
                if (r["ts_utc"] or 9e18) < (by_k[k]["ts_utc"] or 9e18):
                    by_k[k] = dict(r)
        out = []
        for k, v in by_k.items():
            v["instances"] = inst_cnt[k]
            out.append(v)
        return out

    prot_unique = dedup_legs(prot_legs_all)
    std_unique = dedup_legs(std_legs_all)
    print(f"  Placed *PROT: {len(prot_legs_all)} instances -> {len(prot_unique)} unique (ticker, side)")
    print(f"  Placed STD (NBA/NFL): {len(std_legs_all)} instances -> {len(std_unique)} unique (ticker, side)")

    # Settle any missing *PROT tickers individually via Kalshi public API
    missing_prot = [r["ticker"] for r in prot_unique if r["ticker"] not in all_settled_map]
    print(f"  Fetching {len(missing_prot)} remaining *PROT tickers directly from Kalshi API...")
    for tk in missing_prot:
        m = fetch_single_market(tk)
        if m:
            all_settled_map[tk] = m

    # Attach finalized settlements to prot_unique
    prot_settled = []
    prot_unfinalized = 0
    prot_placed_void_stats = Counter()
    for r in prot_unique:
        m = all_settled_map.get(r["ticker"])
        if not m or m.get("status") != "finalized":
            prot_unfinalized += 1
            continue
        res = m.get("result", "")
        expv = (m.get("expiration_value") or "").lower()
        sv = parse_f(m.get("settlement_value_dollars"))
        if res == "yes":
            yes_payout = 1.0
            outcome_type = "yes"
        elif res == "no":
            yes_payout = 0.0
            outcome_type = "no"
        elif res == "scalar" and sv is not None:
            yes_payout = sv
            outcome_type = "void_prot_1h" if "protected" in expv else "void_dnp_other"
        else:
            prot_unfinalized += 1
            continue
        prot_placed_void_stats[(r["sport"], outcome_type)] += 1
        payout = yes_payout if r["side"] == "yes" else (1.0 - yes_payout)
        rr = dict(r)
        rr["outcome_type"] = outcome_type
        rr["yes_payout"] = yes_payout
        rr["payout"] = payout
        rr["is_void"] = outcome_type.startswith("void_")
        rr["fee_taker"] = fee_ceil(rr["ask"])
        rr["cost_taker"] = rr["ask"] + rr["fee_taker"]
        rr["pnl_taker"] = payout - rr["cost_taker"]
        rr["hit_minus_ask"] = payout - rr["ask"]
        rr["hit_minus_mid"] = (payout - rr["mid"]) if rr["mid"] is not None else None
        # Mirror NO (for PROT YES legs with valid bid)
        if rr["side"] == "yes" and rr["bid"] is not None and 0.0 < rr["bid"] < 1.0:
            no_ask = round(1.0 - rr["bid"], 4)
            no_mid = round(1.0 - rr["mid"], 4) if rr["mid"] is not None else None
            no_payout = 1.0 - yes_payout
            no_fee = fee_ceil(no_ask)
            rr["mirror_no_ask"] = no_ask
            rr["mirror_no_mid"] = no_mid
            rr["mirror_no_payout"] = no_payout
            rr["mirror_no_cost_taker"] = no_ask + no_fee
            rr["mirror_no_pnl_taker"] = no_payout - (no_ask + no_fee)
            rr["mirror_no_pnl_maker"] = (no_payout - no_mid) if no_mid is not None else None
        prot_settled.append(rr)

    print(f"  Settled placed *PROT: {len(prot_settled)} (unfinalized/missing={prot_unfinalized})")
    print(f"  Placed *PROT outcome breakdown: {dict(prot_placed_void_stats)}")

    # =========================================================================
    # PANEL A2: Historical Paired Basis (real_kalshi_combos *PROT vs quote_time_log STD)
    # =========================================================================
    print("[Part A2] Matching historical *PROT placement quotes to quote_time_log STD twins...")
    needed_std_tickers = {r["ticker"].replace("PROT-", "-", 1) for r in prot_unique if r["sport"] == "nba"}
    std_quote_index = defaultdict(list)  # std_ticker -> list of (ts_utc, yes_bid, yes_ask, mid)
    pq_files = sorted(glob.glob(os.path.join(REPO, "research/model_continuous/quote_time_log/log/snap_2026122*.parquet")))
    for pf in pq_files:
        try:
            tbl = pq.read_table(pf, columns=["ticker", "snapshot_ts_utc", "yes_bid", "yes_ask", "side"])
            tks = tbl["ticker"].to_pylist()
            tss = tbl["snapshot_ts_utc"].to_pylist()
            ybs = tbl["yes_bid"].to_pylist()
            yas = tbl["yes_ask"].to_pylist()
            sides = tbl["side"].to_pylist()
            seen_in_file = set()
            for tk, ts_s, yb, ya, sd in zip(tks, tss, ybs, yas, sides):
                if tk not in needed_std_tickers or tk in seen_in_file:
                    continue
                if yb is None or ya is None:
                    continue
                yb_f, ya_f = float(yb), float(ya)
                if not (0.0 < yb_f < ya_f < 1.0):
                    continue
                ts_u = parse_ts_utc(str(ts_s))
                if ts_u is not None:
                    seen_in_file.add(tk)
                    std_quote_index[tk].append((ts_u, yb_f, ya_f, 0.5 * (yb_f + ya_f)))
        except Exception:
            continue

    # Also add forward_tracker/log.jsonl STD quotes for any tickers missing from quote_time_log
    ft_log_path = os.path.join(REPO, "research/forward_tracker/log.jsonl")
    if os.path.exists(ft_log_path):
        with open(ft_log_path) as f:
            for line in f:
                r = json.loads(line)
                tk = r.get("ticker", "")
                if tk not in needed_std_tickers or (r.get("side") or "").lower() != "yes":
                    continue
                ya = parse_f(r.get("ask"))
                yb = parse_f(r.get("bid"))
                ts_u = parse_ts_utc(r.get("logged_at") or "")
                if ya and yb and ts_u and 0.0 < yb < ya < 1.0:
                    std_quote_index[tk].append((ts_u, yb, ya, 0.5 * (yb + ya)))

    hist_pairs_5m = []
    hist_pairs_30m = []
    hist_pairs_any = []
    for r in prot_unique:
        if r["sport"] != "nba" or r["side"] != "yes":
            continue
        if r["bid"] is None or r["mid"] is None or r["ts_utc"] is None:
            continue
        stk = r["ticker"].replace("PROT-", "-", 1)
        cands = std_quote_index.get(stk)
        if not cands:
            continue
        best = min(cands, key=lambda x: abs(x[0] - r["ts_utc"]))
        dt_min = abs(best[0] - r["ts_utc"]) / 60.0
        _, sb, sa, smid = best
        rec = {
            "ticker_prot": r["ticker"],
            "ticker_std": stk,
            "date": r["date"],
            "game": r["game"],
            "dt_min": dt_min,
            "prot_bid": r["bid"], "prot_ask": r["ask"], "prot_mid": r["mid"], "prot_spread": r["ask"] - r["bid"],
            "std_bid": sb, "std_ask": sa, "std_mid": smid, "std_spread": sa - sb,
            "ask_basis": r["ask"] - sa,
            "mid_basis": r["mid"] - smid,
            "bid_basis": r["bid"] - sb,
            "spread_diff": (r["ask"] - r["bid"]) - (sa - sb),
            "net_fee_ask_basis": (r["ask"] + fee_ceil(r["ask"])) - (sa + fee_ceil(sa)),
        }
        hist_pairs_any.append(rec)
        if dt_min <= 30.0:
            hist_pairs_30m.append(rec)
        if dt_min <= 5.0:
            hist_pairs_5m.append(rec)
    print(f"  Historical NBA paired *PROT vs STD: any={len(hist_pairs_any)}, <=30m={len(hist_pairs_30m)}, <=5m={len(hist_pairs_5m)}")

    # =========================================================================
    # LOAD STD CONTROLS (forward_tracker/log.jsonl + results.jsonl)
    # =========================================================================
    print("[Part B] Loading NBA STD control from forward_tracker (log.jsonl + results.jsonl)...")
    ft_results = {}
    with open(os.path.join(REPO, "research/forward_tracker/results.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
                ft_results[r["ticker"]] = r["result"]

    ft_std_latest = {}
    with open(ft_log_path) as f:
        for line in f:
            r = json.loads(line)
            tk = r.get("ticker", "")
            if not tk.startswith("KXNBA") or "PROT-" in tk:
                continue
            if tk not in ft_results:
                continue
            sd = (r.get("side") or "").lower()
            if sd not in ("yes", "no"):
                continue
            ask = parse_f(r.get("ask"))
            bid = parse_f(r.get("bid"))
            if ask is None or not (0.0 < ask < 1.0):
                continue
            k = (tk, sd)
            ts_s = r.get("logged_at") or ""
            if k not in ft_std_latest or ts_s > ft_std_latest[k]["ts_str"]:
                ft_std_latest[k] = {
                    "ticker": tk, "side": sd, "ask": ask, "bid": bid,
                    "mid": 0.5 * (bid + ask) if (bid and 0 < bid < ask) else ask,
                    "date": parse_date_from_ticker(tk),
                    "game": parse_event_from_ticker(tk),
                    "ts_str": ts_s,
                    "result": ft_results[tk],
                }
    ft_std_rows = []
    for v in ft_std_latest.values():
        payout = 1.0 if v["result"] == v["side"] else 0.0
        v["payout"] = payout
        v["fee_taker"] = fee_ceil(v["ask"])
        v["cost_taker"] = v["ask"] + v["fee_taker"]
        v["pnl_taker"] = payout - v["cost_taker"]
        v["hit_minus_ask"] = payout - v["ask"]
        v["hit_minus_mid"] = payout - v["mid"]
        ft_std_rows.append(v)
    print(f"  NBA STD forward_tracker settled unique (ticker, side): {len(ft_std_rows)} ({len(set(r['date'] for r in ft_std_rows))}d)")

    # =========================================================================
    # SUMMARIZE BANDS FOR PART A (LIVE & HIST PAIRED BASIS)
    # =========================================================================
    def summarize_pair_band(rows, label, lo_a=0.0, hi_a=1.0, v_1h_rate=0.0):
        sub = [r for r in rows if lo_a <= r["std_ask"] <= hi_a]
        if not sub:
            return {"label": label, "n": 0}
        mean_p0 = float(np.mean([r["std_mid"] for r in sub]))
        ev_1h_be = v_1h_rate * mean_p0
        ask_b = [r["ask_basis"] for r in sub]
        mid_b = [r["mid_basis"] for r in sub]
        bid_b = [r["bid_basis"] for r in sub]
        spr_d = [r["spread_diff"] for r in sub]
        net_b = [r["net_fee_ask_basis"] - ev_1h_be for r in sub]
        games = [r["game"] for r in sub]
        dates = [r["date"] for r in sub]
        return {
            "label": label,
            "n": len(sub),
            "n_games": len(set(games)),
            "n_dates": len(set(dates)),
            "mean_std_ask": float(np.mean([r["std_ask"] for r in sub])),
            "mean_prot_ask": float(np.mean([r["prot_ask"] for r in sub])),
            "mean_std_spread": float(np.mean([r["std_spread"] for r in sub])),
            "mean_prot_spread": float(np.mean([r["prot_spread"] for r in sub])),
            "mean_ask_basis": float(np.mean(ask_b)),
            "median_ask_basis": float(np.median(ask_b)),
            "mean_mid_basis": float(np.mean(mid_b)),
            "mean_bid_basis": float(np.mean(bid_b)),
            "mean_spread_diff": float(np.mean(spr_d)),
            "ev_1h_prot_breakeven": ev_1h_be,
            "mean_net_routing_edge": float(np.mean(net_b)),
            "boot_game_ask_basis": cluster_boot_mean(ask_b, games, B=B, seed=SEED, null_val=ev_1h_be),
            "boot_date_ask_basis": cluster_boot_mean(ask_b, dates, B=B, seed=SEED+1, null_val=ev_1h_be),
            "boot_game_mid_basis": cluster_boot_mean(mid_b, games, B=B, seed=SEED+2, null_val=ev_1h_be),
            "boot_game_net_edge": cluster_boot_mean(net_b, games, B=B, seed=SEED+3, null_val=0.0),
            "boot_date_net_edge": cluster_boot_mean(net_b, dates, B=B, seed=SEED+4, null_val=0.0),
        }

    bands = [
        ("ALL", 0.05, 0.99),
        ("0.05-0.20", 0.05, 0.20),
        ("0.80-0.85", 0.80, 0.85),
        ("0.85-0.90", 0.85, 0.90),
        ("0.90-0.95", 0.90, 0.95),
        ("0.95-0.99", 0.95, 0.99),
        ("0.80-0.95", 0.80, 0.95),
    ]
    nba_live_bands = {b[0]: summarize_pair_band(nba_live_pairs, f"NBA_LIVE_{b[0]}", b[1], b[2], nba_pop["p_void_prot_1h"]) for b in bands}
    nfl_live_bands = {b[0]: summarize_pair_band(nfl_live_pairs, f"NFL_LIVE_{b[0]}", b[1], b[2], nfl_pop["p_void_prot_1h"]) for b in bands}
    nba_hist30_bands = {b[0]: summarize_pair_band(hist_pairs_30m, f"NBA_HIST30_{b[0]}", b[1], b[2], nba_pop["p_void_prot_1h"]) for b in bands}
    nba_hist5_bands = {b[0]: summarize_pair_band(hist_pairs_5m, f"NBA_HIST5_{b[0]}", b[1], b[2], nba_pop["p_void_prot_1h"]) for b in bands}

    # Check PROT NO 0.80-0.95 live book friction
    nba_live_prot_no_80_95 = [r for r in nba_live_pairs if 0.80 <= (1.0 - r["prot_bid"]) <= 0.95]
    prot_no_live_summary = {
        "n": len(nba_live_prot_no_80_95),
        "mean_prot_no_ask": float(np.mean([1.0 - r["prot_bid"] for r in nba_live_prot_no_80_95])) if nba_live_prot_no_80_95 else None,
        "mean_std_no_ask": float(np.mean([1.0 - r["std_bid"] for r in nba_live_prot_no_80_95])) if nba_live_prot_no_80_95 else None,
        "mean_no_ask_basis": float(np.mean([r["no_ask_basis"] for r in nba_live_prot_no_80_95])) if nba_live_prot_no_80_95 else None,
        "mean_prot_spread": float(np.mean([r["prot_spread"] for r in nba_live_prot_no_80_95])) if nba_live_prot_no_80_95 else None,
        "mean_std_spread": float(np.mean([r["std_spread"] for r in nba_live_prot_no_80_95])) if nba_live_prot_no_80_95 else None,
    }

    # =========================================================================
    # HELPER FOR PART B & C CELLS
    # =========================================================================
    def eval_roi_cell(rows, mode="taker", seed_off=0):
        if not rows:
            return {"n": 0, "n_games": 0, "n_dates": 0}
        games = [r["game"] for r in rows]
        dates = [r["date"] for r in rows]
        if mode == "taker":
            pnls = [r["pnl_taker"] for r in rows]
            costs = [r["cost_taker"] for r in rows]
            hit_ask = [r["hit_minus_ask"] for r in rows]
            hit_mid = [r["hit_minus_mid"] for r in rows if r.get("hit_minus_mid") is not None]
            mean_ask = float(np.mean([r["ask"] for r in rows]))
            mean_hit = float(np.mean([r["payout"] for r in rows]))
            mean_fee = float(np.mean([r["fee_taker"] for r in rows]))
        elif mode == "mirror_taker":
            sub = [r for r in rows if r.get("mirror_no_pnl_taker") is not None]
            rows = sub
            games = [r["game"] for r in rows]
            dates = [r["date"] for r in rows]
            pnls = [r["mirror_no_pnl_taker"] for r in rows]
            costs = [r["mirror_no_cost_taker"] for r in rows]
            hit_ask = [r["mirror_no_payout"] - r["mirror_no_ask"] for r in rows]
            hit_mid = [r["mirror_no_payout"] - r["mirror_no_mid"] for r in rows if r.get("mirror_no_mid") is not None]
            mean_ask = float(np.mean([r["mirror_no_ask"] for r in rows]))
            mean_hit = float(np.mean([r["mirror_no_payout"] for r in rows]))
            mean_fee = float(np.mean([fee_ceil(r["mirror_no_ask"]) for r in rows]))
        elif mode == "mirror_maker":
            sub = [r for r in rows if r.get("mirror_no_pnl_maker") is not None]
            rows = sub
            games = [r["game"] for r in rows]
            dates = [r["date"] for r in rows]
            pnls = [r["mirror_no_pnl_maker"] for r in rows]
            costs = [r["mirror_no_mid"] for r in rows]
            hit_ask = [r["mirror_no_payout"] - r["mirror_no_ask"] for r in rows]
            hit_mid = [r["mirror_no_payout"] - r["mirror_no_mid"] for r in rows]
            mean_ask = float(np.mean([r["mirror_no_mid"] for r in rows]))
            mean_hit = float(np.mean([r["mirror_no_payout"] for r in rows]))
            mean_fee = 0.0
        else:
            raise ValueError(mode)
        bg = cluster_boot_ratio(pnls, costs, games, B=B, seed=SEED + seed_off)
        bd = cluster_boot_ratio(pnls, costs, dates, B=B, seed=SEED + seed_off + 100)
        return {
            "n": len(rows),
            "n_games": len(set(games)),
            "n_dates": len(set(dates)),
            "dates": sorted(set(dates)),
            "mean_price": mean_ask,
            "mean_payout": mean_hit,
            "mean_fee": mean_fee,
            "hit_minus_ask": float(np.mean(hit_ask)) if hit_ask else None,
            "hit_minus_mid": float(np.mean(hit_mid)) if hit_mid else None,
            "roi": bg["roi"],
            "boot_game": bg,
            "boot_date": bd,
            "n_voids": sum(1 for r in rows if r.get("is_void")),
        }

    nba_prot_yes = [r for r in prot_settled if r["sport"] == "nba" and r["side"] == "yes"]
    nba_prot_no_placed = [r for r in prot_settled if r["sport"] == "nba" and r["side"] == "no"]
    nfl_prot_yes = [r for r in prot_settled if r["sport"] == "nfl" and r["side"] == "yes"]

    nba_py_80_95 = [r for r in nba_prot_yes if 0.80 <= r["ask"] <= 0.95]
    nba_py_90_95 = [r for r in nba_prot_yes if 0.90 <= r["ask"] <= 0.95]
    nba_py_83_95 = [r for r in nba_prot_yes if 0.83 <= r["ask"] <= 0.95]
    nba_py_80_85 = [r for r in nba_prot_yes if 0.80 <= r["ask"] < 0.85]
    nba_py_85_90 = [r for r in nba_prot_yes if 0.85 <= r["ask"] < 0.90]
    nfl_py_80_95 = [r for r in nfl_prot_yes if 0.80 <= r["ask"] <= 0.95]

    ft_std_yes_90_95 = [r for r in ft_std_rows if r["side"] == "yes" and 0.90 <= r["ask"] <= 0.95]
    ft_std_yes_80_95 = [r for r in ft_std_rows if r["side"] == "yes" and 0.80 <= r["ask"] <= 0.95]
    ft_std_no_90_95 = [r for r in ft_std_rows if r["side"] == "no" and 0.90 <= r["ask"] <= 0.95]
    ft_std_no_80_95 = [r for r in ft_std_rows if r["side"] == "no" and 0.80 <= r["ask"] <= 0.95]

    # Part C: Blowout / LOGO / LODO sensitivity on NBA PROT YES 0.90-0.95
    nba_py_90_95_no_miabos = [r for r in nba_py_90_95 if r["game"] != "26DEC25MIABOS"]
    nba_py_90_95_miabos_only = [r for r in nba_py_90_95 if r["game"] == "26DEC25MIABOS"]

    # Per-game and per-date breakdown for NBA PROT YES 0.90-0.95
    by_game_90_95 = defaultdict(list)
    by_date_90_95 = defaultdict(list)
    for r in nba_py_90_95:
        by_game_90_95[r["game"]].append(r)
        by_date_90_95[r["date"]].append(r)

    game_breakdown = []
    for g, grp in sorted(by_game_90_95.items(), key=lambda x: -len(x[1])):
        game_breakdown.append({
            "game": g, "date": grp[0]["date"], "n": len(grp),
            "mean_ask": float(np.mean([x["ask"] for x in grp])),
            "mean_payout": float(np.mean([x["payout"] for x in grp])),
            "hit_minus_ask": float(np.mean([x["hit_minus_ask"] for x in grp])),
            "misses": sum(1 for x in grp if x["outcome_type"] == "no"),
            "voids": sum(1 for x in grp if x["is_void"]),
        })

    date_breakdown = []
    for d, grp in sorted(by_date_90_95.items()):
        date_breakdown.append({
            "date": d, "n": len(grp), "n_games": len(set(x["game"] for x in grp)),
            "mean_ask": float(np.mean([x["ask"] for x in grp])),
            "mean_payout": float(np.mean([x["payout"] for x in grp])),
            "hit_minus_ask": float(np.mean([x["hit_minus_ask"] for x in grp])),
            "misses": sum(1 for x in grp if x["outcome_type"] == "no"),
            "voids": sum(1 for x in grp if x["is_void"]),
        })

    # LOGO (Leave-One-Game-Out)
    logo_rows = []
    for g in sorted(by_game_90_95.keys()):
        rem = [r for r in nba_py_90_95 if r["game"] != g]
        if rem:
            hma = float(np.mean([x["hit_minus_ask"] for x in rem]))
            m_sub = [x for x in rem if x.get("mirror_no_pnl_taker") is not None]
            m_roi = float(sum(x["mirror_no_pnl_taker"] for x in m_sub) / sum(x["mirror_no_cost_taker"] for x in m_sub)) if m_sub else None
            logo_rows.append({"dropped_game": g, "n_rem": len(rem), "hit_minus_ask": hma, "mirror_no_roi": m_roi})

    # LODO (Leave-One-Date-Out)
    lodo_rows = []
    for d in sorted(by_date_90_95.keys()):
        rem = [r for r in nba_py_90_95 if r["date"] != d]
        if rem:
            hma = float(np.mean([x["hit_minus_ask"] for x in rem]))
            m_sub = [x for x in rem if x.get("mirror_no_pnl_taker") is not None]
            m_roi = float(sum(x["mirror_no_pnl_taker"] for x in m_sub) / sum(x["mirror_no_cost_taker"] for x in m_sub)) if m_sub else None
            lodo_rows.append({"dropped_date": d, "n_rem": len(rem), "hit_minus_ask": hma, "mirror_no_roi": m_roi})

    # B07: PROT YES 0.90-95 minus STD YES 0.90-95 hit-minus-ask gap (game-clustered diff bootstrap)
    prot_hma = [r["hit_minus_ask"] for r in nba_py_90_95]
    std_hma = [r["hit_minus_ask"] for r in ft_std_yes_90_95]
    rng = np.random.default_rng(SEED + 777)
    def diff_boot(vals_a, cl_a, vals_b, cl_b, B=B):
        ba = defaultdict(list)
        for v, c in zip(vals_a, cl_a): ba[c].append(v)
        bb = defaultdict(list)
        for v, c in zip(vals_b, cl_b): bb[c].append(v)
        ka, kb = sorted(ba.keys()), sorted(bb.keys())
        sa, na = np.array([sum(ba[k]) for k in ka]), np.array([len(ba[k]) for k in ka])
        sb, nb = np.array([sum(bb[k]) for k in kb]), np.array([len(bb[k]) for k in kb])
        obs = float(np.mean(vals_a) - np.mean(vals_b))
        ia = rng.integers(0, len(ka), size=(B, len(ka)))
        ib = rng.integers(0, len(kb), size=(B, len(kb)))
        bd = (np.sum(sa[ia], axis=1) / np.sum(na[ia], axis=1)) - (np.sum(sb[ib], axis=1) / np.sum(nb[ib], axis=1))
        lo, hi = float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))
        p_two = min(1.0, 2.0 * min(float(np.mean(bd <= 0)), float(np.mean(bd >= 0))))
        if p_two == 0.0: p_two = 1.0 / (B + 1)
        return {"diff": obs, "ci95": [lo, hi], "p_two": p_two, "n_a": len(vals_a), "n_b": len(vals_b), "cl_a": len(ka), "cl_b": len(kb)}

    b07_game = diff_boot(prot_hma, [r["game"] for r in nba_py_90_95], std_hma, [r["game"] for r in ft_std_yes_90_95])
    b07_date = diff_boot(prot_hma, [r["date"] for r in nba_py_90_95], std_hma, [r["date"] for r in ft_std_yes_90_95])

    # =========================================================================
    # ASSEMBLE ALL 18 FORMAL CELLS + BH / HOLM ADJUSTMENTS
    # =========================================================================
    b01 = eval_roi_cell(nba_py_80_95, "taker", 10)
    b02 = eval_roi_cell(nba_py_90_95, "taker", 20)
    b03 = eval_roi_cell(nba_py_83_95, "taker", 30)
    b04 = eval_roi_cell(nba_py_80_95, "mirror_taker", 40)
    b05 = eval_roi_cell(nba_py_90_95, "mirror_taker", 50)
    b06 = eval_roi_cell(nba_py_80_95, "mirror_maker", 60)
    b08 = eval_roi_cell(nfl_py_80_95, "taker", 80)
    c01 = eval_roi_cell(nba_py_90_95_no_miabos, "taker", 90)
    c02 = eval_roi_cell(nba_py_90_95_no_miabos, "mirror_taker", 100)

    # Worst LOGO (most negative or least negative dropped game -> report least negative gap = max hit_minus_ask)
    worst_logo = max(logo_rows, key=lambda x: x["hit_minus_ask"]) if logo_rows else None
    worst_logo_rem = [r for r in nba_py_90_95 if worst_logo and r["game"] != worst_logo["dropped_game"]]
    c03_boot = cluster_boot_mean([r["hit_minus_ask"] for r in worst_logo_rem], [r["game"] for r in worst_logo_rem], B=B, seed=SEED+110)

    lodo_neg_frac = sum(1 for x in lodo_rows if x["hit_minus_ask"] < 0) / len(lodo_rows) if lodo_rows else 0.0
    lodo_mirror_pos_frac = sum(1 for x in lodo_rows if (x["mirror_no_roi"] or -1) > 0) / len(lodo_rows) if lodo_rows else 0.0
    c04_boot = cluster_boot_mean([r["hit_minus_ask"] for r in nba_py_90_95], [r["date"] for r in nba_py_90_95], B=B, seed=SEED+120)

    formal_cells = [
        {
            "id": "A01_NBA_LIVE_ASK_BASIS_ALL",
            "metric": "net_routing_edge_c",
            "n": nba_live_bands["ALL"]["n"],
            "n_games": nba_live_bands["ALL"].get("n_games", 0),
            "n_dates": nba_live_bands["ALL"].get("n_dates", 0),
            "est": nba_live_bands["ALL"].get("mean_net_routing_edge"),
            "raw_basis": nba_live_bands["ALL"].get("mean_ask_basis"),
            "ci_game": nba_live_bands["ALL"].get("boot_game_net_edge", {}).get("ci95"),
            "ci_date": nba_live_bands["ALL"].get("boot_date_net_edge", {}).get("ci95"),
            "p_raw": nba_live_bands["ALL"].get("boot_game_net_edge", {}).get("p_two", 1.0),
        },
        {
            "id": "A02_NBA_LIVE_ASK_BASIS_80_95",
            "metric": "net_routing_edge_c",
            "n": nba_live_bands["0.80-0.95"]["n"],
            "n_games": nba_live_bands["0.80-0.95"].get("n_games", 0),
            "n_dates": nba_live_bands["0.80-0.95"].get("n_dates", 0),
            "est": nba_live_bands["0.80-0.95"].get("mean_net_routing_edge"),
            "raw_basis": nba_live_bands["0.80-0.95"].get("mean_ask_basis"),
            "ci_game": nba_live_bands["0.80-0.95"].get("boot_game_net_edge", {}).get("ci95"),
            "ci_date": nba_live_bands["0.80-0.95"].get("boot_date_net_edge", {}).get("ci95"),
            "p_raw": nba_live_bands["0.80-0.95"].get("boot_game_net_edge", {}).get("p_two", 1.0),
        },
        {
            "id": "A03_NBA_LIVE_ASK_BASIS_90_95",
            "metric": "net_routing_edge_c",
            "n": nba_live_bands["0.90-0.95"]["n"],
            "n_games": nba_live_bands["0.90-0.95"].get("n_games", 0),
            "n_dates": nba_live_bands["0.90-0.95"].get("n_dates", 0),
            "est": nba_live_bands["0.90-0.95"].get("mean_net_routing_edge"),
            "raw_basis": nba_live_bands["0.90-0.95"].get("mean_ask_basis"),
            "ci_game": nba_live_bands["0.90-0.95"].get("boot_game_net_edge", {}).get("ci95"),
            "ci_date": nba_live_bands["0.90-0.95"].get("boot_date_net_edge", {}).get("ci95"),
            "p_raw": nba_live_bands["0.90-0.95"].get("boot_game_net_edge", {}).get("p_two", 1.0),
        },
        {
            "id": "A04_NBA_LIVE_MID_BASIS_80_95",
            "metric": "mid_basis_minus_1h_be",
            "n": nba_live_bands["0.80-0.95"]["n"],
            "n_games": nba_live_bands["0.80-0.95"].get("n_games", 0),
            "n_dates": nba_live_bands["0.80-0.95"].get("n_dates", 0),
            "est": (nba_live_bands["0.80-0.95"].get("mean_mid_basis", 0) - nba_live_bands["0.80-0.95"].get("ev_1h_prot_breakeven", 0)) if nba_live_bands["0.80-0.95"]["n"] else None,
            "raw_basis": nba_live_bands["0.80-0.95"].get("mean_mid_basis"),
            "ci_game": nba_live_bands["0.80-0.95"].get("boot_game_mid_basis", {}).get("ci95"),
            "ci_date": None,
            "p_raw": nba_live_bands["0.80-0.95"].get("boot_game_mid_basis", {}).get("p_two", 1.0),
        },
        {
            "id": "A05_NBA_HIST_ASK_BASIS_80_95",
            "metric": "net_routing_edge_c",
            "n": nba_hist30_bands["0.80-0.95"]["n"],
            "n_games": nba_hist30_bands["0.80-0.95"].get("n_games", 0),
            "n_dates": nba_hist30_bands["0.80-0.95"].get("n_dates", 0),
            "est": nba_hist30_bands["0.80-0.95"].get("mean_net_routing_edge"),
            "raw_basis": nba_hist30_bands["0.80-0.95"].get("mean_ask_basis"),
            "ci_game": nba_hist30_bands["0.80-0.95"].get("boot_game_net_edge", {}).get("ci95"),
            "ci_date": nba_hist30_bands["0.80-0.95"].get("boot_date_net_edge", {}).get("ci95"),
            "p_raw": nba_hist30_bands["0.80-0.95"].get("boot_game_net_edge", {}).get("p_two", 1.0),
        },
        {
            "id": "A06_NFL_LIVE_ASK_BASIS_80_95",
            "metric": "net_routing_edge_c",
            "n": nfl_live_bands["0.80-0.95"]["n"],
            "n_games": nfl_live_bands["0.80-0.95"].get("n_games", 0),
            "n_dates": nfl_live_bands["0.80-0.95"].get("n_dates", 0),
            "est": nfl_live_bands["0.80-0.95"].get("mean_net_routing_edge"),
            "raw_basis": nfl_live_bands["0.80-0.95"].get("mean_ask_basis"),
            "ci_game": nfl_live_bands["0.80-0.95"].get("boot_game_net_edge", {}).get("ci95"),
            "ci_date": nfl_live_bands["0.80-0.95"].get("boot_date_net_edge", {}).get("ci95"),
            "p_raw": nfl_live_bands["0.80-0.95"].get("boot_game_net_edge", {}).get("p_two", 1.0),
        },
        {
            "id": "B01_NBA_PROT_YES_80_95_TAKER", "metric": "taker_roi",
            "n": b01["n"], "n_games": b01["n_games"], "n_dates": b01["n_dates"],
            "est": b01.get("roi"), "hit_minus_ask": b01.get("hit_minus_ask"),
            "ci_game": b01.get("boot_game", {}).get("ci95"), "ci_date": b01.get("boot_date", {}).get("ci95"),
            "p_raw": b01.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "B02_NBA_PROT_YES_90_95_TAKER", "metric": "taker_roi",
            "n": b02["n"], "n_games": b02["n_games"], "n_dates": b02["n_dates"],
            "est": b02.get("roi"), "hit_minus_ask": b02.get("hit_minus_ask"),
            "ci_game": b02.get("boot_game", {}).get("ci95"), "ci_date": b02.get("boot_date", {}).get("ci95"),
            "p_raw": b02.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "B03_NBA_PROT_YES_83_95_TAKER", "metric": "taker_roi",
            "n": b03["n"], "n_games": b03["n_games"], "n_dates": b03["n_dates"],
            "est": b03.get("roi"), "hit_minus_ask": b03.get("hit_minus_ask"),
            "ci_game": b03.get("boot_game", {}).get("ci95"), "ci_date": b03.get("boot_date", {}).get("ci95"),
            "p_raw": b03.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "B04_NBA_MIRROR_PROT_NO_05_20_TAKER", "metric": "taker_roi",
            "n": b04["n"], "n_games": b04["n_games"], "n_dates": b04["n_dates"],
            "est": b04.get("roi"), "hit_minus_ask": b04.get("hit_minus_ask"),
            "ci_game": b04.get("boot_game", {}).get("ci95"), "ci_date": b04.get("boot_date", {}).get("ci95"),
            "p_raw": b04.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "B05_NBA_MIRROR_PROT_NO_05_10_TAKER", "metric": "taker_roi",
            "n": b05["n"], "n_games": b05["n_games"], "n_dates": b05["n_dates"],
            "est": b05.get("roi"), "hit_minus_ask": b05.get("hit_minus_ask"),
            "ci_game": b05.get("boot_game", {}).get("ci95"), "ci_date": b05.get("boot_date", {}).get("ci95"),
            "p_raw": b05.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "B06_NBA_MIRROR_PROT_NO_05_20_MAKER", "metric": "maker_roi",
            "n": b06["n"], "n_games": b06["n_games"], "n_dates": b06["n_dates"],
            "est": b06.get("roi"), "hit_minus_mid": b06.get("hit_minus_mid"),
            "ci_game": b06.get("boot_game", {}).get("ci95"), "ci_date": b06.get("boot_date", {}).get("ci95"),
            "p_raw": b06.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "B07_NBA_PROT_MINUS_STD_YES_90_95", "metric": "hit_minus_ask_diff",
            "n": b07_game["n_a"], "n_games": b07_game["cl_a"], "n_dates": b07_date["cl_a"],
            "est": b07_game["diff"],
            "ci_game": b07_game["ci95"], "ci_date": b07_date["ci95"],
            "p_raw": b07_game["p_two"],
        },
        {
            "id": "B08_NFL_PROT_YES_80_95_TAKER", "metric": "taker_roi",
            "n": b08["n"], "n_games": b08["n_games"], "n_dates": b08["n_dates"],
            "est": b08.get("roi"), "hit_minus_ask": b08.get("hit_minus_ask"),
            "ci_game": b08.get("boot_game", {}).get("ci95"), "ci_date": b08.get("boot_date", {}).get("ci95"),
            "p_raw": b08.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "C01_NBA_PROT_YES_90_95_NO_MIABOS", "metric": "taker_roi",
            "n": c01["n"], "n_games": c01["n_games"], "n_dates": c01["n_dates"],
            "est": c01.get("roi"), "hit_minus_ask": c01.get("hit_minus_ask"),
            "ci_game": c01.get("boot_game", {}).get("ci95"), "ci_date": c01.get("boot_date", {}).get("ci95"),
            "p_raw": c01.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "C02_NBA_MIRROR_PROT_NO_05_10_NO_MIABOS", "metric": "taker_roi",
            "n": c02["n"], "n_games": c02["n_games"], "n_dates": c02["n_dates"],
            "est": c02.get("roi"), "hit_minus_ask": c02.get("hit_minus_ask"),
            "ci_game": c02.get("boot_game", {}).get("ci95"), "ci_date": c02.get("boot_date", {}).get("ci95"),
            "p_raw": c02.get("boot_game", {}).get("p_two", 1.0),
        },
        {
            "id": "C03_NBA_PROT_YES_90_95_WORST_LOGO", "metric": "hit_minus_ask",
            "n": c03_boot["n"], "n_games": c03_boot["n_clusters"], "n_dates": len(set(r["date"] for r in worst_logo_rem)),
            "est": c03_boot["mean"], "dropped_game": worst_logo["dropped_game"] if worst_logo else None,
            "ci_game": c03_boot["ci95"], "ci_date": None,
            "p_raw": c03_boot["p_two"],
        },
        {
            "id": "C04_NBA_PROT_YES_90_95_LODO", "metric": "hit_minus_ask",
            "n": c04_boot["n"], "n_games": len(set(r["game"] for r in nba_py_90_95)), "n_dates": c04_boot["n_clusters"],
            "est": c04_boot["mean"], "lodo_neg_frac": lodo_neg_frac, "lodo_mirror_pos_frac": lodo_mirror_pos_frac,
            "ci_game": None, "ci_date": c04_boot["ci95"],
            "p_raw": c04_boot["p_two"],
        },
    ]

    pvals = [c["p_raw"] for c in formal_cells]
    bh_qs = bh_adjust(pvals)
    holm_ps = holm_adjust(pvals)
    for c, q, hp in zip(formal_cells, bh_qs, holm_ps):
        c["bh_q"] = q
        c["holm_p"] = hp

    # Save JSON results
    results = {
        "exp_id": 332,
        "idea_id": "IDEA-2026-12-25-400",
        "spec_sha256": spec_sha,
        "run_at_pt": datetime.now(ZoneInfo("America/Los_Angeles")).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "nhl_prot_probe": nhl_prot_counts,
        "live_raw_counts": {"nba": nba_live_raw, "nfl": nfl_live_raw},
        "part_a_void_population": {"nba": nba_pop, "nfl": nfl_pop, "placed_combos": {f"{k[0]}|{k[1]}": v for k, v in prot_placed_void_stats.items()}},
        "part_a_live_bands_nba": nba_live_bands,
        "part_a_live_bands_nfl": nfl_live_bands,
        "part_a_hist30_bands_nba": nba_hist30_bands,
        "part_a_hist5_bands_nba": nba_hist5_bands,
        "part_a_prot_no_80_95_live_book": prot_no_live_summary,
        "part_b_placed_prot_no_n": len(nba_prot_no_placed),
        "part_b_std_controls": {
            "nba_std_yes_90_95": eval_roi_cell(ft_std_yes_90_95, "taker", 200),
            "nba_std_yes_80_95": eval_roi_cell(ft_std_yes_80_95, "taker", 210),
            "nba_std_no_90_95": eval_roi_cell(ft_std_no_90_95, "taker", 220),
            "nba_std_no_80_95": eval_roi_cell(ft_std_no_80_95, "taker", 230),
        },
        "part_b_subbands_nba_prot_yes": {
            "0.80-0.85": eval_roi_cell(nba_py_80_85, "taker", 240),
            "0.85-0.90": eval_roi_cell(nba_py_85_90, "taker", 250),
            "0.90-0.95": b02,
            "0.80-0.95": b01,
        },
        "part_c_miabos_only": eval_roi_cell(nba_py_90_95_miabos_only, "taker", 260),
        "part_c_game_breakdown_90_95": game_breakdown,
        "part_c_date_breakdown_90_95": date_breakdown,
        "part_c_logo": logo_rows,
        "part_c_lodo": lodo_rows,
        "formal_cells": formal_cells,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n=== FORMAL 18 CELLS SUMMARY (elapsed {results['elapsed_s']}s) ===")
    for c in formal_cells:
        est_s = f"{c['est']*100:+.2f}%" if c["est"] is not None else "None"
        cg = c["ci_game"]
        cd = c["ci_date"]
        cg_s = f"[{cg[0]*100:+.2f}%, {cg[1]*100:+.2f}%]" if cg and cg[0] is not None else "None"
        cd_s = f"[{cd[0]*100:+.2f}%, {cd[1]*100:+.2f}%]" if cd and cd[0] is not None else "None"
        print(f"  {c['id']:<40} n={c['n']:>4} ({c['n_games']:>2}g,{c['n_dates']:>2}d) est={est_s:>8} CI_g={cg_s:<20} CI_d={cd_s:<20} p={c['p_raw']:.4f} BH={c['bh_q']:.4f} Holm={c['holm_p']:.4f}")

    print("\n=== PART C: DATE BREAKDOWN (NBA PROT YES 0.90-0.95) ===")
    for d in date_breakdown:
        print(f"  {d['date']}: n={d['n']:>3} ({d['n_games']}g) ask={d['mean_ask']:.3f} hit={d['mean_payout']*100:.2f}% gap={d['hit_minus_ask']*100:+.2f}pp misses={d['misses']} voids={d['voids']}")
    print("\n=== PART C: TOP GAMES (NBA PROT YES 0.90-0.95) ===")
    for g in game_breakdown[:12]:
        print(f"  {g['game']:<16} ({g['date']}): n={g['n']:>2} ask={g['mean_ask']:.3f} hit={g['mean_payout']*100:.2f}% gap={g['hit_minus_ask']*100:+.2f}pp misses={g['misses']} voids={g['voids']}")

if __name__ == "__main__":
    main()
