#!/usr/bin/env python3
"""Backtest 05 Phase B — V1-CORR: Rerun with corrected 8 held Protected NBA dates.

ONLY change from V1 (bt05_phase_b_history_test.py):
  HELD_DATES_ALL adds "2026-11-10" and "2026-12-20" (8 dates total instead of 6).
  Original V1 script and results JSON are preserved untouched.

Also exports per-market CSV (strictly 2026-11-04 <= sdate <= 2026-12-26; Dec 27+ NEVER opened)
for independent verification of all averages, weights, and clustered standard errors.
"""
import csv
import datetime
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

BASE = "https://api.elections.kalshi.com/trade-api/v2"
OUT_DIR = "/workspace/master-betting/research/backtest05_prot_pairs"
PAIRS_PATH = os.path.join(OUT_DIR, "bt05_phase_a_pairs_nov04_dec26.jsonl")
STEP1_PATH = os.path.join(OUT_DIR, "bt05_step1_filtered_counts_2026-12-26.json")
STEP2_PATH = os.path.join(OUT_DIR, "bt05_step2_price_check_2026-12-26.json")
V1_RESULTS_PATH = os.path.join(OUT_DIR, "bt05_history_test_nov04_dec26_results.json")

PROT_TO_REG = {
    "KXNBAPTSPROT": "KXNBAPTS",
    "KXNBAREBPROT": "KXNBAREB",
    "KXNBAASTPROT": "KXNBAAST",
    "KXNBA3PTPROT": "KXNBA3PT",
    "KXNBAPRAPROT": "KXNBAPRA",
}
SERIES_5 = list(PROT_TO_REG.keys())
REG_SERIES_5 = list(PROT_TO_REG.values())

# V1 (original 6 dates) kept strictly for side-by-side reproducibility check
HELD_DATES_V1_6 = {
    "2026-11-27", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26"
}
# V1-CORR (corrected 8 dates from real_ticket_legs_export.csv; adds Nov 10 and Dec 20)
HELD_DATES_ALL = {
    "2026-11-10", "2026-11-27", "2026-12-20",
    "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26"
}
HELD_DATES_DEC_ONLY = {
    "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26"
}

DATE_MIN = "2026-11-04"
DATE_MAX = "2026-12-26"

def get_json(url, retries=5):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bt05-phase-b-v1-corr/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < retries - 1:
                time.sleep(1.5 * (2 ** i))
                continue
            body = ""
            try:
                body = e.read().decode()[:200]
            except Exception:
                pass
            raise RuntimeError(f"HTTP {e.code}: {body}")
        except Exception:
            if i < retries - 1:
                time.sleep(1.0 * (i + 1))
                continue
            raise

def fetch_settled_map(series_list):
    """Fetch settlement info for markets with ticker date <= 2026-12-26 ONLY.
    NEVER records or exposes any data for 2026-12-27+."""
    out = {}
    for ser in series_list:
        cursor = ""
        n_ser = 0
        n_skipped_future = 0
        for _ in range(150):
            u = f"{BASE}/markets?series_ticker={ser}&status=settled&limit=1000" + (
                f"&cursor={urllib.parse.quote(cursor)}" if cursor else ""
            )
            d = get_json(u)
            ms = d.get("markets", [])
            for m in ms:
                tk = m.get("ticker", "")
                if not tk.startswith(ser + "-"):
                    continue
                parts = tk.split("-")
                if len(parts) < 2:
                    continue
                ev = parts[1]
                # Guard: never read/store Dec 27+ results!
                if ev.startswith("27") or (ev.startswith("26DEC") and len(ev) >= 7 and ev[5:7].isdigit() and int(ev[5:7]) >= 27):
                    n_skipped_future += 1
                    continue
                out[tk] = {
                    "status": m.get("status", ""),
                    "result": m.get("result", ""),
                    "settlement_value_dollars": m.get("settlement_value_dollars"),
                    "expiration_value": m.get("expiration_value"),
                }
                n_ser += 1
            cursor = d.get("cursor") or ""
            if not cursor or not ms:
                break
        print(f"  settled {ser}: {n_ser} markets (skipped_dec27+={n_skipped_future})", flush=True)
    return out

def parse_settlement(info):
    if not info:
        return ("unsettled", None)
    status = (info.get("status") or "").lower()
    res = (info.get("result") or "").lower()
    svd = info.get("settlement_value_dollars")
    if status in ("void", "refunded", "canceled", "cancelled") or res in ("void", "refunded", "canceled", "cancelled"):
        return ("void_cancelled", None)
    if svd is not None and svd != "":
        try:
            return ("ok", float(svd))
        except Exception:
            pass
    if res == "yes":
        return ("ok", 1.0)
    if res == "no":
        return ("ok", 0.0)
    return ("unsettled", None)

def fee_formula(p):
    return 0.07 * p * (1.0 - p)

def cluster_stats(rows, val_fn, weight_mode="psg"):
    if not rows:
        return {"n_markets": 0, "n_psg": 0, "n_games": 0, "n_dates": 0}
    psg_counts = defaultdict(int)
    for r in rows:
        psg_counts[r["psg"]] += 1
    ws, vs, gs, ds = [], [], [], []
    for r in rows:
        w = (1.0 / psg_counts[r["psg"]]) if weight_mode == "psg" else 1.0
        ws.append(w)
        vs.append(val_fn(r))
        gs.append(r["game_code"])
        ds.append(r["sdate"])
    W = sum(ws)
    mu = sum(w * v for w, v in zip(ws, vs)) / W

    def cl_se(clusters):
        by_c = defaultdict(float)
        for w, v, c in zip(ws, vs, clusters):
            by_c[c] += w * (v - mu)
        G = len(by_c)
        if G < 2:
            return None
        var = (G / (G - 1.0)) * sum(s * s for s in by_c.values()) / (W * W)
        return math.sqrt(var)

    se_g = cl_se(gs)
    se_d = cl_se(ds)
    ses = [x for x in (se_g, se_d) if x is not None]
    se_max = max(ses) if ses else None
    t_stat = (mu / se_max) if (se_max is not None and se_max > 0) else None
    ci_lo = (mu - 1.96 * se_max) if se_max is not None else None
    ci_hi = (mu + 1.96 * se_max) if se_max is not None else None
    return {
        "n_markets": len(rows),
        "n_psg": len(psg_counts),
        "n_games": len(set(gs)),
        "n_dates": len(set(ds)),
        "mean": round(mu, 6),
        "mean_cents": round(mu * 100.0, 4),
        "se_game_cents": round(se_g * 100.0, 4) if se_g is not None else None,
        "se_date_cents": round(se_d * 100.0, 4) if se_d is not None else None,
        "se_max_cents": round(se_max * 100.0, 4) if se_max is not None else None,
        "t_stat": round(t_stat, 3) if t_stat is not None else None,
        "ci95_lo_cents": round(ci_lo * 100.0, 4) if ci_lo is not None else None,
        "ci95_hi_cents": round(ci_hi * 100.0, 4) if ci_hi is not None else None,
    }

def full_price_block(rows):
    if not rows:
        return {"n_markets": 0}
    partials = [r for r in rows if 1e-6 < r["prot_settle"] < 1.0 - 1e-6]
    n_yes = sum(1 for r in rows if r["prot_settle"] >= 1.0 - 1e-6)
    n_no = sum(1 for r in rows if r["prot_settle"] <= 1e-6)
    return {
        "n_markets": len(rows),
        "n_psg": len({r["psg"] for r in rows}),
        "n_games": len({r["game_code"] for r in rows}),
        "n_dates": len({r["sdate"] for r in rows}),
        "settlement_mix": {"yes_1": n_yes, "no_0": n_no, "partial_scalar": len(partials)},
        "partial_avg_settle_cents": round(100.0 * sum(r["prot_settle"] for r in partials) / len(partials), 3) if partials else None,
        "partial_avg_ask_cents": round(100.0 * sum(r["prot_ask"] for r in partials) / len(partials), 3) if partials else None,
        "avg_prot_ask_cents": round(100.0 * sum(r["prot_ask"] for r in rows) / len(rows), 3),
        "avg_prot_settle_cents": round(100.0 * sum(r["prot_settle"] for r in rows) / len(rows), 3),
        "avg_fee_cents": round(100.0 * sum(fee_formula(r["prot_ask"]) for r in rows) / len(rows), 3),
        "before_fee_psg_weighted": cluster_stats(rows, lambda r: r["prot_settle"] - r["prot_ask"], "psg"),
        "after_fee_psg_weighted": cluster_stats(rows, lambda r: r["prot_settle"] - r["prot_ask"] - fee_formula(r["prot_ask"]), "psg"),
        "before_fee_unweighted": cluster_stats(rows, lambda r: r["prot_settle"] - r["prot_ask"], "unweighted"),
        "after_fee_unweighted": cluster_stats(rows, lambda r: r["prot_settle"] - r["prot_ask"] - fee_formula(r["prot_ask"]), "unweighted"),
    }

def full_pair_cost_value_block(rows):
    if not rows:
        return {"n_markets": 0}
    n = len(rows)
    diff_rows = [r for r in rows if abs(r["prot_settle"] - r["reg_settle"]) > 1e-6]
    diff_partial = [r for r in diff_rows if 1e-6 < r["prot_settle"] < 1.0 - 1e-6]
    diff_full_prot_gt_reg = [r for r in diff_rows if r["prot_settle"] >= 1.0 - 1e-6 and r["reg_settle"] <= 1e-6]
    diff_full_reg_gt_prot = [r for r in diff_rows if r["reg_settle"] >= 1.0 - 1e-6 and r["prot_settle"] <= 1e-6]
    diff_other = len(diff_rows) - len(diff_partial) - len(diff_full_prot_gt_reg) - len(diff_full_reg_gt_prot)

    p_spreads = sorted(r["prot_ask"] - r["prot_bid"] for r in rows)
    r_spreads = sorted(r["reg_same_ask"] - r["reg_same_bid"] for r in rows)
    p_mid = lambda r: 0.5 * (r["prot_ask"] + r["prot_bid"])
    r_mid = lambda r: 0.5 * (r["reg_same_ask"] + r["reg_same_bid"])

    return {
        "n_markets": n,
        "n_psg": len({r["psg"] for r in rows}),
        "n_games": len({r["game_code"] for r in rows}),
        "n_dates": len({r["sdate"] for r in rows}),
        "spread_summary_cents": {
            "prot_mean": round(100.0 * sum(p_spreads) / n, 3),
            "prot_median": round(100.0 * p_spreads[n // 2], 3),
            "reg_mean": round(100.0 * sum(r_spreads) / n, 3),
            "reg_median": round(100.0 * r_spreads[n // 2], 3),
        },
        "cost_ask_gap_prot_minus_reg_psg": cluster_stats(rows, lambda r: r["prot_ask"] - r["reg_same_ask"], "psg"),
        "cost_ask_gap_prot_minus_reg_unw": cluster_stats(rows, lambda r: r["prot_ask"] - r["reg_same_ask"], "unweighted"),
        "cost_mid_gap_prot_minus_reg_psg": cluster_stats(rows, lambda r: p_mid(r) - r_mid(r), "psg"),
        "cost_mid_gap_prot_minus_reg_unw": cluster_stats(rows, lambda r: p_mid(r) - r_mid(r), "unweighted"),
        "settlement_diffs": {
            "n_differ": len(diff_rows),
            "pct_differ": round(100.0 * len(diff_rows) / n, 3),
            "n_partial_scalar_prot": len(diff_partial),
            "n_full_prot1_reg0": len(diff_full_prot_gt_reg),
            "n_full_prot0_reg1": len(diff_full_reg_gt_prot),
            "n_other": diff_other,
        },
        "value_settle_diff_prot_minus_reg_psg": cluster_stats(rows, lambda r: r["prot_settle"] - r["reg_settle"], "psg"),
        "value_settle_diff_prot_minus_reg_unw": cluster_stats(rows, lambda r: r["prot_settle"] - r["reg_settle"], "unweighted"),
        "net_prot_minus_reg_ask_before_fee_psg": cluster_stats(
            rows, lambda r: (r["prot_settle"] - r["prot_ask"]) - (r["reg_settle"] - r["reg_same_ask"]), "psg"
        ),
        "net_prot_minus_reg_ask_after_fee_psg": cluster_stats(
            rows,
            lambda r: (r["prot_settle"] - r["prot_ask"] - fee_formula(r["prot_ask"]))
            - (r["reg_settle"] - r["reg_same_ask"] - fee_formula(r["reg_same_ask"])),
            "psg",
        ),
        "net_prot_minus_reg_ask_after_fee_unw": cluster_stats(
            rows,
            lambda r: (r["prot_settle"] - r["prot_ask"] - fee_formula(r["prot_ask"]))
            - (r["reg_settle"] - r["reg_same_ask"] - fee_formula(r["reg_same_ask"])),
            "unweighted",
        ),
        "reg_after_fee_psg": cluster_stats(
            rows, lambda r: r["reg_settle"] - r["reg_same_ask"] - fee_formula(r["reg_same_ask"]), "psg"
        ),
        "prot_after_fee_psg": cluster_stats(
            rows, lambda r: r["prot_settle"] - r["prot_ask"] - fee_formula(r["prot_ask"]), "psg"
        ),
    }

def price_band(ask_c):
    if 80 <= ask_c <= 84: return "0.80-0.84"
    if 85 <= ask_c <= 89: return "0.85-0.89"
    if 90 <= ask_c <= 94: return "0.90-0.94"
    if 95 <= ask_c <= 97: return "0.95-0.97"
    return "other"

def main():
    s1 = json.load(open(STEP1_PATH))
    s2 = json.load(open(STEP2_PATH))
    v1_ref = json.load(open(V1_RESULTS_PATH))
    assert s1.get("step1_gate_pass") and s2.get("step2_gate_pass"), "Phase A gates must pass"

    pairs = []
    with open(PAIRS_PATH) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            assert DATE_MIN <= r["sdate"] <= DATE_MAX, f"Date out of bounds: {r['sdate']}"
            pairs.append(r)
    print(f"Loaded {len(pairs)} doc05 rows ({sum(1 for r in pairs if r['in_main'])} main filter).", flush=True)

    print("Fetching settled market records (strictly excluding 2026-12-27+)...", flush=True)
    prot_settled = fetch_settled_map(SERIES_5)
    reg_settled = fetch_settled_map(REG_SERIES_5)

    # Export per-market CSV covering ALL doc05 rows (strictly <= 2026-12-26)
    csv_path = os.path.join(OUT_DIR, "bt05_per_market_nov04_dec26_v1_corr.csv")
    csv_cols = [
        "ticker", "reg_ticker", "series", "sdate", "game_code", "player", "psg", "line",
        "sched_ts", "t60",
        "prot_candle_end_ts", "prot_age_s", "prot_bid", "prot_ask", "prot_bid_c", "prot_ask_c", "prot_spread_c", "prot_vol_fp",
        "reg_same_end_ts", "reg_same_bid", "reg_same_ask", "reg_same_bid_c", "reg_same_ask_c", "reg_same_vol_fp",
        "reg_latest_end_ts", "reg_latest_age_s", "reg_latest_bid", "reg_latest_ask",
        "prot_settle_kind", "prot_settle", "reg_settle_kind", "reg_settle",
        "in_doc05", "in_bid_gt0", "in_spread_le10", "in_main", "has_same_min_twin", "pair_reg_bid_gt0",
        "held_v1_6dates", "held_v1corr_8dates",
        "price_band", "fee_prot_ask", "fee_reg_same_ask",
    ]
    main_rows = []
    doc05_rows = []
    pair_main_rows = []
    pair_main_bidgt0_rows = []

    prot_void_main = prot_unsettled_main = prot_void_doc05 = prot_unsettled_doc05 = 0
    pair_reg_void_main = pair_reg_unsettled_main = pair_prot_void_main = pair_prot_unsettled_main = 0
    csv_rows_written = 0

    with open(csv_path, "w", newline="") as cf:
        w = csv.DictWriter(cf, fieldnames=csv_cols)
        w.writeheader()
        for r in pairs:
            assert DATE_MIN <= r["sdate"] <= DATE_MAX
            pk, pv = parse_settlement(prot_settled.get(r["ticker"]))
            rk, rv = parse_settlement(reg_settled.get(r["reg_ticker"]))
            p_bid = r.get("prot_bid")
            p_ask = r.get("prot_ask")
            r_same_ask = r.get("reg_same_ask")
            w.writerow({
                "ticker": r["ticker"],
                "reg_ticker": r["reg_ticker"],
                "series": r["series"],
                "sdate": r["sdate"],
                "game_code": r["game_code"],
                "player": r["player"],
                "psg": r["psg"],
                "line": r["line"],
                "sched_ts": r["sched_ts"],
                "t60": r["t60"],
                "prot_candle_end_ts": r.get("candle_end_ts", ""),
                "prot_age_s": r.get("age_s", ""),
                "prot_bid": p_bid if p_bid is not None else "",
                "prot_ask": p_ask if p_ask is not None else "",
                "prot_bid_c": r.get("prot_bid_c", ""),
                "prot_ask_c": r.get("prot_ask_c", ""),
                "prot_spread_c": r.get("spread_c", ""),
                "prot_vol_fp": r.get("vol_fp", ""),
                "reg_same_end_ts": r.get("reg_same_end_ts", ""),
                "reg_same_bid": r.get("reg_same_bid", ""),
                "reg_same_ask": r_same_ask if r_same_ask is not None else "",
                "reg_same_bid_c": r.get("reg_same_bid_c", ""),
                "reg_same_ask_c": r.get("reg_same_ask_c", ""),
                "reg_same_vol_fp": r.get("reg_same_vol_fp", ""),
                "reg_latest_end_ts": r.get("reg_latest_end_ts", ""),
                "reg_latest_age_s": r.get("reg_latest_age_s", ""),
                "reg_latest_bid": r.get("reg_latest_bid", ""),
                "reg_latest_ask": r.get("reg_latest_ask", ""),
                "prot_settle_kind": pk,
                "prot_settle": "" if pv is None else pv,
                "reg_settle_kind": rk,
                "reg_settle": "" if rv is None else rv,
                "in_doc05": int(bool(r.get("in_doc05"))),
                "in_bid_gt0": int(bool(r.get("in_bid_gt0"))),
                "in_spread_le10": int(bool(r.get("in_spread_le10"))),
                "in_main": int(bool(r.get("in_main"))),
                "has_same_min_twin": int(bool(r.get("has_same_min_twin"))),
                "pair_reg_bid_gt0": int(bool(r.get("has_same_min_twin") and r.get("reg_same_bid_c", 0) > 0)),
                "held_v1_6dates": int(r["sdate"] in HELD_DATES_V1_6),
                "held_v1corr_8dates": int(r["sdate"] in HELD_DATES_ALL),
                "price_band": price_band(r["prot_ask_c"]),
                "fee_prot_ask": round(fee_formula(p_ask), 6) if p_ask is not None else "",
                "fee_reg_same_ask": round(fee_formula(r_same_ask), 6) if r_same_ask is not None else "",
            })
            csv_rows_written += 1

            if pk == "void_cancelled":
                if r["in_doc05"]: prot_void_doc05 += 1
                if r["in_main"]: prot_void_main += 1
            elif pk == "unsettled":
                if r["in_doc05"]: prot_unsettled_doc05 += 1
                if r["in_main"]: prot_unsettled_main += 1
            else:
                r2 = dict(r)
                r2["prot_settle"] = pv
                doc05_rows.append(r2)
                if r["in_main"]:
                    main_rows.append(r2)
                if r.get("has_same_min_twin"):
                    if rk == "ok":
                        r3 = dict(r2)
                        r3["reg_settle"] = rv
                        if r["in_main"]:
                            pair_main_rows.append(r3)
                            if r.get("reg_same_bid_c", 0) > 0:
                                pair_main_bidgt0_rows.append(r3)
                    elif rk == "void_cancelled" and r["in_main"]:
                        pair_reg_void_main += 1
                    elif rk == "unsettled" and r["in_main"]:
                        pair_reg_unsettled_main += 1
            if r["in_main"] and r.get("has_same_min_twin") and pk == "void_cancelled":
                pair_prot_void_main += 1
            if r["in_main"] and r.get("has_same_min_twin") and pk == "unsettled":
                pair_prot_unsettled_main += 1

    print(f"Wrote per-market CSV: {csv_path} ({csv_rows_written} rows)", flush=True)

    def split_dates(rows, held_set):
        return (
            [r for r in rows if r["sdate"] not in held_set],
            [r for r in rows if r["sdate"] in held_set],
        )

    # Reproducibility check with V1 6 dates
    v1_check_main_nh, v1_check_main_h = split_dates(main_rows, HELD_DATES_V1_6)
    v1_check_pair_nh, v1_check_pair_h = split_dates(pair_main_rows, HELD_DATES_V1_6)
    v1_repro = {
        "n_main_all": len(main_rows),
        "n_main_nonheld_6": len(v1_check_main_nh),
        "v1_stored_n_main_nonheld_6": v1_ref["price_test_main_filter"]["NON_HELD_MAIN_HISTORY_FIGURE"]["n_markets"],
        "main_nonheld_6_after_fee_psg": full_price_block(v1_check_main_nh)["after_fee_psg_weighted"],
        "v1_stored_main_nonheld_6_after_fee_psg": v1_ref["price_test_main_filter"]["NON_HELD_MAIN_HISTORY_FIGURE"]["after_fee_psg_weighted"],
        "pair_nonheld_6_net_after_fee_psg": full_pair_cost_value_block(v1_check_pair_nh)["net_prot_minus_reg_ask_after_fee_psg"],
        "v1_stored_pair_nonheld_6_net_after_fee_psg": v1_ref["paired_cost_and_value_main_same_min_both_le10m"]["NON_HELD_DATES"]["net_prot_minus_reg_ask_after_fee_psg"],
    }
    print("V1 6-date repro check:",
          "n_nh=", v1_repro["n_main_nonheld_6"], "vs stored", v1_repro["v1_stored_n_main_nonheld_6"],
          "| mean=", v1_repro["main_nonheld_6_after_fee_psg"]["mean_cents"], "vs stored", v1_repro["v1_stored_main_nonheld_6_after_fee_psg"]["mean_cents"],
          flush=True)

    # V1-CORR with 8 held dates
    main_nonheld, main_held = split_dates(main_rows, HELD_DATES_ALL)
    main_nonheld_dec, _ = split_dates(main_rows, HELD_DATES_DEC_ONLY)
    doc05_nonheld, doc05_held = split_dates(doc05_rows, HELD_DATES_ALL)
    pair_main_nonheld, pair_main_held = split_dates(pair_main_rows, HELD_DATES_ALL)
    pair_main_b0_nonheld, _ = split_dates(pair_main_bidgt0_rows, HELD_DATES_ALL)

    # Also compute the 2 newly-moved dates individually + paired vs unpaired diagnostic (descriptive only!)
    nov10_main = [r for r in main_rows if r["sdate"] == "2026-11-10"]
    dec20_main = [r for r in main_rows if r["sdate"] == "2026-12-20"]
    nov10_pair = [r for r in pair_main_rows if r["sdate"] == "2026-11-10"]
    dec20_pair = [r for r in pair_main_rows if r["sdate"] == "2026-12-20"]

    pair_tk_set = {r["ticker"] for r in pair_main_nonheld}
    main_nh_paired = [r for r in main_nonheld if r["ticker"] in pair_tk_set]
    main_nh_unpaired = [r for r in main_nonheld if r["ticker"] not in pair_tk_set]

    by_series_main_nonheld = {s: full_price_block([r for r in main_nonheld if r["series"] == s]) for s in SERIES_5}
    bands = ["0.80-0.84", "0.85-0.89", "0.90-0.94", "0.95-0.97"]
    by_band_main_nonheld = {b: full_price_block([r for r in main_nonheld if price_band(r["prot_ask_c"]) == b]) for b in bands}
    pair_by_series_nonheld = {s: full_pair_cost_value_block([r for r in pair_main_nonheld if r["series"] == s]) for s in SERIES_5}
    pair_by_band_nonheld = {b: full_pair_cost_value_block([r for r in pair_main_nonheld if price_band(r["prot_ask_c"]) == b]) for b in bands}

    m_nh_block = full_price_block(main_nonheld)
    d_nh_block = full_price_block(doc05_nonheld)
    m_nh_af = m_nh_block["after_fee_psg_weighted"]
    d_nh_af = d_nh_block["after_fee_psg_weighted"]
    m_sign = "neg" if m_nh_af["mean"] < 0 else "pos"
    d_sign = "neg" if d_nh_af["mean"] < 0 else "pos"
    m_sig = "below_minus_2se" if m_nh_af["t_stat"] < -2 else ("above_plus_2se" if m_nh_af["t_stat"] > 2 else "includes_zero")
    d_sig = "below_minus_2se" if d_nh_af["t_stat"] < -2 else ("above_plus_2se" if d_nh_af["t_stat"] > 2 else "includes_zero")
    rules_agree = (m_sign == d_sign) and (m_sig == d_sig)
    blaine_warning = (m_nh_af["t_stat"] is not None and m_nh_af["t_stat"] < -2.0)

    out = {
        "meta": {
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "test_id": "BT05-HIST-NOV04-DEC26-MAIN-V1-CORR-HELD8",
            "supersedes": "BT05-HIST-NOV04-DEC26-MAIN-V1",
            "change_summary": "Added 2026-11-10 and 2026-12-20 to HELD_DATES_ALL (8 dates total instead of 6). No other logic changed.",
            "date_range": [DATE_MIN, DATE_MAX],
            "dec27_plus_results_opened": False,
            "odds_hist_db_opened": False,
            "protected_live_dbs_touched": False,
            "held_dates_v1_6": sorted(HELD_DATES_V1_6),
            "held_dates_strict_excl_8": sorted(HELD_DATES_ALL),
            "held_dates_dec_only_6": sorted(HELD_DATES_DEC_ONLY),
            "fee_formula": "0.07 * P * (1 - P)",
            "clustering": "max(SE_game, SE_date) with G/(G-1) finite-sample factor",
            "primary_weight": "player-stat-game (series, game_code, player) = 1 split evenly across lines",
            "per_market_csv": csv_path,
            "per_market_csv_rows": csv_rows_written,
        },
        "v1_6date_reproducibility_check": v1_repro,
        "exclusions": {
            "postponed_date_mismatch_games": s1["drops_and_diagnostics"]["postponed_date_mismatch_games"],
            "no_espn_match_games": s1["drops_and_diagnostics"]["no_espn_match_games"],
            "prot_cancelled_void_main": prot_void_main,
            "prot_unsettled_main": prot_unsettled_main,
            "prot_cancelled_void_doc05": prot_void_doc05,
            "prot_unsettled_doc05": prot_unsettled_doc05,
            "pair_reg_cancelled_void_main": pair_reg_void_main,
            "pair_reg_unsettled_main": pair_reg_unsettled_main,
            "pair_prot_cancelled_void_main": pair_prot_void_main,
            "pair_prot_unsettled_main": pair_prot_unsettled_main,
        },
        "moved_dates_breakdown": {
            "2026-11-10_main": full_price_block(nov10_main),
            "2026-12-20_main": full_price_block(dec20_main),
            "2026-11-10_paired": full_pair_cost_value_block(nov10_pair),
            "2026-12-20_paired": full_pair_cost_value_block(dec20_pair),
        },
        "price_test_main_filter": {
            "NON_HELD_MAIN_HISTORY_FIGURE": m_nh_block,
            "HELD_DATES_EXCL_STRICT_8": full_price_block(main_held),
            "ALL_DATES_NOV04_DEC26": full_price_block(main_rows),
            "NON_HELD_EXCL_DEC20_26_ONLY_CHECK": full_price_block(main_nonheld_dec),
        },
        "price_test_doc05_original_rule": {
            "NON_HELD_DATES": d_nh_block,
            "HELD_DATES": full_price_block(doc05_held),
            "ALL_DATES_NOV04_DEC26": full_price_block(doc05_rows),
        },
        "rule_comparison_main_vs_doc05": {
            "main_nonheld_after_fee_psg": {"mean_cents": m_nh_af["mean_cents"], "se_max_cents": m_nh_af["se_max_cents"], "t_stat": m_nh_af["t_stat"], "regime": m_sig},
            "doc05_nonheld_after_fee_psg": {"mean_cents": d_nh_af["mean_cents"], "se_max_cents": d_nh_af["se_max_cents"], "t_stat": d_nh_af["t_stat"], "regime": d_sig},
            "agree_sign_and_significance": rules_agree,
        },
        "paired_cost_and_value_main_same_min_both_le10m": {
            "NON_HELD_DATES": full_pair_cost_value_block(pair_main_nonheld),
            "HELD_DATES": full_pair_cost_value_block(pair_main_held),
            "ALL_DATES_NOV04_DEC26": full_pair_cost_value_block(pair_main_rows),
            "TWO_SIDED_REG_BID_GT0_NON_HELD": full_pair_cost_value_block(pair_main_b0_nonheld),
        },
        "descriptive_paired_vs_unpaired_main_nonheld": {
            "paired_in_same_min": full_price_block(main_nh_paired),
            "unpaired_no_same_min_twin": full_price_block(main_nh_unpaired),
        },
        "descriptive_by_series_main_nonheld": by_series_main_nonheld,
        "descriptive_by_band_main_nonheld": by_band_main_nonheld,
        "descriptive_paired_by_series_nonheld": pair_by_series_nonheld,
        "descriptive_paired_by_band_nonheld": pair_by_band_nonheld,
        "interpretation_flags": {
            "main_history_below_minus_2se_alert_blaine": blaine_warning,
            "main_history_regime": m_sig,
            "promotion_eligible": False,
        },
    }

    res_path = os.path.join(OUT_DIR, "bt05_history_test_nov04_dec26_v1_corr_results.json")
    with open(res_path, "w") as f:
        json.dump(out, f, indent=2)

    ledger_path = os.path.join(OUT_DIR, "bt05_multiple_testing_ledger.jsonl")
    entry = {
        "entry_id": "BT05-HIST-NOV04-DEC26-MAIN-V1-CORR-HELD8",
        "supersedes": "BT05-HIST-NOV04-DEC26-MAIN-V1",
        "change_reason": "Held dates corrected from 6 to 8 (added 2026-11-10 and 2026-12-20 per real_ticket_legs_export.csv). No other spec change.",
        "recorded_utc": out["meta"]["generated_utc"],
        "spec_source": "Jetpost q241kjdhy1 (Round 3 addendum — correction to V1)",
        "date_range": [DATE_MIN, DATE_MAX],
        "dec27_plus_untouched": True,
        "n_main_nonheld_markets": m_nh_af["n_markets"],
        "n_main_nonheld_psg": m_nh_af["n_psg"],
        "n_main_nonheld_games": m_nh_af["n_games"],
        "n_main_nonheld_dates": m_nh_af["n_dates"],
        "main_nonheld_after_fee_psg_mean_cents": m_nh_af["mean_cents"],
        "main_nonheld_after_fee_psg_se_max_cents": m_nh_af["se_max_cents"],
        "main_nonheld_after_fee_psg_t": m_nh_af["t_stat"],
        "main_history_regime": m_sig,
        "alert_blaine": blaine_warning,
        "results_file": res_path,
        "per_market_csv": csv_path,
    }
    existing_ids = set()
    if os.path.exists(ledger_path):
        for line in open(ledger_path):
            try:
                existing_ids.add(json.loads(line).get("entry_id"))
            except Exception:
                pass
    if entry["entry_id"] not in existing_ids:
        with open(ledger_path, "a") as lf:
            lf.write(json.dumps(entry) + "\n")

    print("\n=== BT05 V1-CORR (8 HELD DATES) COMPLETE ===", flush=True)
    print("MAIN NON-HELD (after fee, PSG-wt):", m_nh_af, flush=True)
    print("MAIN NON-HELD (before fee, PSG-wt):", m_nh_block["before_fee_psg_weighted"], flush=True)
    print("DOC05 NON-HELD (after fee, PSG-wt):", d_nh_af, flush=True)
    pv = out["paired_cost_and_value_main_same_min_both_le10m"]["NON_HELD_DATES"]
    print(f"PAIRED NON-HELD n={pv['n_markets']} | ask_gap={pv['cost_ask_gap_prot_minus_reg_psg']['mean_cents']}c | mid_gap={pv['cost_mid_gap_prot_minus_reg_psg']['mean_cents']}c | val_diff={pv['value_settle_diff_prot_minus_reg_psg']['mean_cents']}c ({pv['settlement_diffs']['n_differ']}/{pv['n_markets']} = {pv['settlement_diffs']['pct_differ']}%) | net_after_fee={pv['net_prot_minus_reg_ask_after_fee_psg']['mean_cents']}c (t={pv['net_prot_minus_reg_ask_after_fee_psg']['t_stat']})", flush=True)
    print(f"Saved: {res_path}", flush=True)

if __name__ == "__main__":
    main()
