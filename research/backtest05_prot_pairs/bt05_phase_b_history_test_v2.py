#!/usr/bin/env python3
"""Backtest 05 Phase B (V2 — Corrected Held Dates): Nov 4 - Dec 26, 2026 History Test.

Correction to V1 (BT05-HIST-NOV04-DEC26-MAIN-V1) per Claude audit on Jetpost q241kjdhy1:
- ONLY change to test logic: move 2026-11-10 (16 NBA Prot legs / 3 tickets) and
  2026-12-20 (77 NBA Prot legs / 3 tickets) from non-held to HELD_DATES_ALL.
  2026-11-27 remains in HELD_DATES_ALL (KXNBA2DPROT only; kept per instruction).
- Total held dates: 8 (2026-11-10, 2026-11-27, 2026-12-20, 2026-12-21, 2026-12-22,
  2026-12-23, 2026-12-25, 2026-12-26).
- Exports full row-level CSVs (all doc05 rows + main same-minute pairs) through
  2026-12-26 ONLY so every average, SE, and t-stat can be independently recomputed.
- Computes side-by-side V1 vs V2 comparison.
- Appends correction record to bt05_multiple_testing_ledger.jsonl without altering V1.
- Strictly guards against opening any 2026-12-27+ market settlement or result!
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

# V1 held dates (kept strictly for audit flag & comparison)
HELD_DATES_V1 = {"2026-11-27", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26"}
# V2 corrected held dates: adds 2026-11-10 and 2026-12-20 (8 game dates total)
HELD_DATES_V2 = {
    "2026-11-10",
    "2026-11-27",
    "2026-12-20",
    "2026-12-21",
    "2026-12-22",
    "2026-12-23",
    "2026-12-25",
    "2026-12-26",
}
HELD_DATES_DEC_ONLY = {"2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26"}

DATE_MIN = "2026-11-04"
DATE_MAX = "2026-12-26"

MONTH_MAP = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}

def is_dec27_or_later_ticker(tk):
    parts = tk.split("-")
    if len(parts) < 2:
        return True
    ev = parts[1]
    if len(ev) < 7:
        return True
    yy, mon, dd = ev[0:2], ev[2:5], ev[5:7]
    if not (yy.isdigit() and dd.isdigit() and mon in MONTH_MAP):
        return True
    iso = f"20{yy}-{MONTH_MAP[mon]}-{dd}"
    return iso > DATE_MAX

def get_json(url, retries=5):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bt05-phase-b-v2/1.0"})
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
                if is_dec27_or_later_ticker(tk):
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
    """Return (kind, value) where kind in ('ok', 'void_cancelled', 'unsettled').
    Scores partial/scalar settlements at exact settlement_value_dollars."""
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
    """Pre-registered Kalshi fee formula: 0.07 * P * (1 - P)."""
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
    n_partial = sum(1 for r in rows if 1e-6 < r["prot_settle"] < 1.0 - 1e-6)
    n_yes = sum(1 for r in rows if r["prot_settle"] >= 1.0 - 1e-6)
    n_no = sum(1 for r in rows if r["prot_settle"] <= 1e-6)
    partial_rows = [r for r in rows if 1e-6 < r["prot_settle"] < 1.0 - 1e-6]
    binary_rows = [r for r in rows if not (1e-6 < r["prot_settle"] < 1.0 - 1e-6)]
    return {
        "n_markets": len(rows),
        "n_psg": len({r["psg"] for r in rows}),
        "n_games": len({r["game_code"] for r in rows}),
        "n_dates": len({r["sdate"] for r in rows}),
        "settlement_mix": {
            "yes_1": n_yes,
            "no_0": n_no,
            "partial_scalar": n_partial,
            "partial_avg_settle_cents": round(100.0 * sum(r["prot_settle"] for r in partial_rows) / len(partial_rows), 3) if partial_rows else None,
            "partial_avg_ask_cents": round(100.0 * sum(r["prot_ask"] for r in partial_rows) / len(partial_rows), 3) if partial_rows else None,
            "binary_only_before_fee_unw_cents": round(100.0 * sum(r["prot_settle"] - r["prot_ask"] for r in binary_rows) / len(binary_rows), 4) if binary_rows else None,
        },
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
    if not s1.get("step1_gate_pass") or not s2.get("step2_gate_pass"):
        print("ABORT: Phase A gate did not pass!", flush=True)
        sys.exit(2)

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

    # Row-level export (ALL 14,702 doc05 rows <= Dec 26)
    csv_cols = [
        "ticker", "reg_ticker", "series", "sdate", "game_code", "player", "psg", "line",
        "sched_ts", "t60", "candle_end_ts", "age_s",
        "prot_bid", "prot_ask", "prot_bid_c", "prot_ask_c", "spread_c", "vol_fp",
        "in_doc05", "in_bid_gt0", "in_spread_le10", "in_main",
        "has_same_min_twin", "reg_has_any_90m",
        "reg_same_end_ts", "reg_same_bid", "reg_same_ask", "reg_same_bid_c", "reg_same_ask_c", "reg_same_vol_fp",
        "reg_latest_end_ts", "reg_latest_age_s", "reg_latest_bid", "reg_latest_ask", "reg_latest_bid_c", "reg_latest_ask_c",
        "prot_settle_kind", "prot_settle", "prot_status", "prot_result", "prot_expiration_value",
        "reg_settle_kind", "reg_settle", "reg_status", "reg_result", "reg_expiration_value",
        "fee_prot_formula", "fee_reg_same_formula",
        "is_held_v1", "is_held_v2", "is_held_dec_only", "in_pair_main_ok",
        "price_band",
    ]
    all_csv_path = os.path.join(OUT_DIR, "bt05_phase_b_rows_nov04_dec26_v2.csv")
    pairs_csv_path = os.path.join(OUT_DIR, "bt05_phase_b_pairs_main_nov04_dec26_v2.csv")

    prot_void_main = prot_unsettled_main = prot_void_doc05 = prot_unsettled_doc05 = 0
    pair_reg_void_main = pair_reg_unsettled_main = pair_prot_void_main = pair_prot_unsettled_main = 0

    main_rows, doc05_rows, pair_main_rows, pair_main_bidgt0_rows, pair_doc05_rows = [], [], [], [], []
    exported_all = []
    exported_pairs = []

    for r in pairs:
        assert DATE_MIN <= r["sdate"] <= DATE_MAX
        pi = prot_settled.get(r["ticker"]) or {}
        ri = reg_settled.get(r["reg_ticker"]) or {}
        pk, pv = parse_settlement(pi)
        rk, rv = parse_settlement(ri)
        in_pair_main_ok = bool(r["in_main"] and r.get("has_same_min_twin") and pk == "ok" and rk == "ok")

        row_out = {
            "ticker": r["ticker"],
            "reg_ticker": r["reg_ticker"],
            "series": r["series"],
            "sdate": r["sdate"],
            "game_code": r["game_code"],
            "player": r["player"],
            "psg": r["psg"],
            "line": r["line"],
            "sched_ts": r.get("sched_ts"),
            "t60": r.get("t60"),
            "candle_end_ts": r.get("candle_end_ts"),
            "age_s": r.get("age_s"),
            "prot_bid": r.get("prot_bid"),
            "prot_ask": r.get("prot_ask"),
            "prot_bid_c": r.get("prot_bid_c"),
            "prot_ask_c": r.get("prot_ask_c"),
            "spread_c": r.get("spread_c"),
            "vol_fp": r.get("vol_fp"),
            "in_doc05": r.get("in_doc05"),
            "in_bid_gt0": r.get("in_bid_gt0"),
            "in_spread_le10": r.get("in_spread_le10"),
            "in_main": r.get("in_main"),
            "has_same_min_twin": r.get("has_same_min_twin"),
            "reg_has_any_90m": r.get("reg_has_any_90m"),
            "reg_same_end_ts": r.get("reg_same_end_ts"),
            "reg_same_bid": r.get("reg_same_bid"),
            "reg_same_ask": r.get("reg_same_ask"),
            "reg_same_bid_c": r.get("reg_same_bid_c"),
            "reg_same_ask_c": r.get("reg_same_ask_c"),
            "reg_same_vol_fp": r.get("reg_same_vol_fp"),
            "reg_latest_end_ts": r.get("reg_latest_end_ts"),
            "reg_latest_age_s": r.get("reg_latest_age_s"),
            "reg_latest_bid": r.get("reg_latest_bid"),
            "reg_latest_ask": r.get("reg_latest_ask"),
            "reg_latest_bid_c": r.get("reg_latest_bid_c"),
            "reg_latest_ask_c": r.get("reg_latest_ask_c"),
            "prot_settle_kind": pk,
            "prot_settle": pv if pk == "ok" else "",
            "prot_status": pi.get("status", ""),
            "prot_result": pi.get("result", ""),
            "prot_expiration_value": pi.get("expiration_value", ""),
            "reg_settle_kind": rk,
            "reg_settle": rv if rk == "ok" else "",
            "reg_status": ri.get("status", ""),
            "reg_result": ri.get("result", ""),
            "reg_expiration_value": ri.get("expiration_value", ""),
            "fee_prot_formula": round(fee_formula(r["prot_ask"]), 6) if r.get("prot_ask") is not None else "",
            "fee_reg_same_formula": round(fee_formula(r["reg_same_ask"]), 6) if r.get("reg_same_ask") is not None else "",
            "is_held_v1": r["sdate"] in HELD_DATES_V1,
            "is_held_v2": r["sdate"] in HELD_DATES_V2,
            "is_held_dec_only": r["sdate"] in HELD_DATES_DEC_ONLY,
            "in_pair_main_ok": in_pair_main_ok,
            "price_band": price_band(r["prot_ask_c"]),
        }
        exported_all.append(row_out)
        if in_pair_main_ok:
            exported_pairs.append(row_out)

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
                    pair_doc05_rows.append(r3)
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

    with open(all_csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=csv_cols)
        w.writeheader()
        w.writerows(exported_all)
    with open(pairs_csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=csv_cols)
        w.writeheader()
        w.writerows(exported_pairs)

    def split_dates(rows, held_set):
        return (
            [r for r in rows if r["sdate"] not in held_set],
            [r for r in rows if r["sdate"] in held_set],
        )

    main_nonheld_v1, main_held_v1 = split_dates(main_rows, HELD_DATES_V1)
    main_nonheld_v2, main_held_v2 = split_dates(main_rows, HELD_DATES_V2)
    main_nonheld_dec, main_held_dec = split_dates(main_rows, HELD_DATES_DEC_ONLY)
    doc05_nonheld_v2, doc05_held_v2 = split_dates(doc05_rows, HELD_DATES_V2)
    pair_main_nonheld_v1, pair_main_held_v1 = split_dates(pair_main_rows, HELD_DATES_V1)
    pair_main_nonheld_v2, pair_main_held_v2 = split_dates(pair_main_rows, HELD_DATES_V2)
    pair_main_b0_nonheld_v2, pair_main_b0_held_v2 = split_dates(pair_main_bidgt0_rows, HELD_DATES_V2)

    # Also compute exact counts/stats for the two moved dates (2026-11-10 and 2026-12-20)
    moved_dates = ["2026-11-10", "2026-12-20"]
    moved_summary = {}
    for md in moved_dates:
        m_sub = [r for r in main_rows if r["sdate"] == md]
        p_sub = [r for r in pair_main_rows if r["sdate"] == md]
        d_sub = [r for r in doc05_rows if r["sdate"] == md]
        moved_summary[md] = {
            "main_filter_markets": len(m_sub),
            "main_filter_psg": len({r["psg"] for r in m_sub}),
            "main_filter_games": len({r["game_code"] for r in m_sub}),
            "main_filter_avg_ask_cents": round(100.0 * sum(r["prot_ask"] for r in m_sub) / len(m_sub), 3) if m_sub else None,
            "main_filter_avg_settle_cents": round(100.0 * sum(r["prot_settle"] for r in m_sub) / len(m_sub), 3) if m_sub else None,
            "main_filter_after_fee_psg_mean_cents": cluster_stats(m_sub, lambda r: r["prot_settle"] - r["prot_ask"] - fee_formula(r["prot_ask"]), "psg").get("mean_cents") if m_sub else None,
            "doc05_markets": len(d_sub),
            "paired_main_markets": len(p_sub),
            "paired_main_n_differ": sum(1 for r in p_sub if abs(r["prot_settle"] - r["reg_settle"]) > 1e-6),
        }

    # Check V1 reproduction matches saved V1 JSON exactly
    v1_json = json.load(open(V1_RESULTS_PATH)) if os.path.exists(V1_RESULTS_PATH) else {}
    v1_repro_main_nh = full_price_block(main_nonheld_v1)
    v1_repro_pair_nh = full_pair_cost_value_block(pair_main_nonheld_v1)

    v2_main_nh = full_price_block(main_nonheld_v2)
    v2_main_h = full_price_block(main_held_v2)
    v2_doc05_nh = full_price_block(doc05_nonheld_v2)
    v2_pair_nh = full_pair_cost_value_block(pair_main_nonheld_v2)
    v2_pair_h = full_pair_cost_value_block(pair_main_held_v2)

    bands = ["0.80-0.84", "0.85-0.89", "0.90-0.94", "0.95-0.97"]
    by_series_main_nh_v2 = {s: full_price_block([r for r in main_nonheld_v2 if r["series"] == s]) for s in SERIES_5}
    by_band_main_nh_v2 = {b: full_price_block([r for r in main_nonheld_v2 if price_band(r["prot_ask_c"]) == b]) for b in bands}
    pair_by_series_nh_v2 = {s: full_pair_cost_value_block([r for r in pair_main_nonheld_v2 if r["series"] == s]) for s in SERIES_5}
    pair_by_band_nh_v2 = {b: full_pair_cost_value_block([r for r in pair_main_nonheld_v2 if price_band(r["prot_ask_c"]) == b]) for b in bands}

    # Check paired vs unpaired main non-held (Claude wondered why they differed)
    pair_tickers = {r["ticker"] for r in pair_main_nonheld_v2}
    unpaired_main_nh_v2 = [r for r in main_nonheld_v2 if r["ticker"] not in pair_tickers]

    m_nh_af = v2_main_nh["after_fee_psg_weighted"]
    d_nh_af = v2_doc05_nh["after_fee_psg_weighted"]
    m_sign = "neg" if m_nh_af["mean"] < 0 else "pos"
    d_sign = "neg" if d_nh_af["mean"] < 0 else "pos"
    m_sig = "below_minus_2se" if m_nh_af["t_stat"] < -2 else ("above_plus_2se" if m_nh_af["t_stat"] > 2 else "includes_zero")
    d_sig = "below_minus_2se" if d_nh_af["t_stat"] < -2 else ("above_plus_2se" if d_nh_af["t_stat"] > 2 else "includes_zero")
    rules_agree = (m_sign == d_sign) and (m_sig == d_sig)
    blaine_warning = (m_nh_af["t_stat"] is not None and m_nh_af["t_stat"] < -2.0)

    out = {
        "meta": {
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "test_id": "BT05-HIST-NOV04-DEC26-MAIN-V1-CORR1",
            "corrects_test_id": "BT05-HIST-NOV04-DEC26-MAIN-V1",
            "correction_reason": "Moved 2026-11-10 (16 NBA Prot legs / 3 tickets) and 2026-12-20 (77 NBA Prot legs / 3 tickets) from non-held to held group; 2026-11-27 stays held (KXNBA2DPROT only). No other rule or filter changed.",
            "date_range": [DATE_MIN, DATE_MAX],
            "dec27_plus_results_opened": False,
            "odds_hist_db_opened": False,
            "protected_live_dbs_touched": False,
            "held_dates_v1_old": sorted(HELD_DATES_V1),
            "held_dates_v2_corrected": sorted(HELD_DATES_V2),
            "held_dates_dec_only": sorted(HELD_DATES_DEC_ONLY),
            "fee_formula": "0.07 * P * (1 - P)",
            "clustering": "max(SE_game, SE_date) with G/(G-1) finite-sample factor",
            "primary_weight": "player-stat-game (series, game_code, player) = 1 split evenly across lines",
            "row_level_csv_all": all_csv_path,
            "row_level_csv_all_rows": len(exported_all),
            "row_level_csv_pairs_main": pairs_csv_path,
            "row_level_csv_pairs_main_rows": len(exported_pairs),
        },
        "moved_dates_breakdown": moved_summary,
        "v1_reproduction_check": {
            "saved_v1_main_nonheld_after_fee_psg": v1_json.get("price_test_main_filter", {}).get("NON_HELD_MAIN_HISTORY_FIGURE", {}).get("after_fee_psg_weighted"),
            "repro_v1_main_nonheld_after_fee_psg": v1_repro_main_nh["after_fee_psg_weighted"],
            "saved_v1_paired_net_after_fee_psg": v1_json.get("paired_cost_and_value_main_same_min_both_le10m", {}).get("NON_HELD_DATES", {}).get("net_prot_minus_reg_ask_after_fee_psg"),
            "repro_v1_paired_net_after_fee_psg": v1_repro_pair_nh["net_prot_minus_reg_ask_after_fee_psg"],
            "exact_match_main_n": v1_repro_main_nh["n_markets"] == v1_json.get("price_test_main_filter", {}).get("NON_HELD_MAIN_HISTORY_FIGURE", {}).get("n_markets"),
            "exact_match_pair_n": v1_repro_pair_nh["n_markets"] == v1_json.get("paired_cost_and_value_main_same_min_both_le10m", {}).get("NON_HELD_DATES", {}).get("n_markets"),
        },
        "v1_vs_v2_side_by_side": {
            "main_nonheld_before_fee_psg": {
                "v1_old": v1_repro_main_nh["before_fee_psg_weighted"],
                "v2_new": v2_main_nh["before_fee_psg_weighted"],
            },
            "main_nonheld_after_fee_psg": {
                "v1_old": v1_repro_main_nh["after_fee_psg_weighted"],
                "v2_new": v2_main_nh["after_fee_psg_weighted"],
            },
            "main_nonheld_after_fee_unw": {
                "v1_old": v1_repro_main_nh["after_fee_unweighted"],
                "v2_new": v2_main_nh["after_fee_unweighted"],
            },
            "main_held_after_fee_psg": {
                "v1_old": full_price_block(main_held_v1)["after_fee_psg_weighted"],
                "v2_new": v2_main_h["after_fee_psg_weighted"],
            },
            "doc05_nonheld_after_fee_psg": {
                "v1_old": full_price_block(split_dates(doc05_rows, HELD_DATES_V1)[0])["after_fee_psg_weighted"],
                "v2_new": v2_doc05_nh["after_fee_psg_weighted"],
            },
            "paired_nonheld_ask_gap_psg": {
                "v1_old": v1_repro_pair_nh["cost_ask_gap_prot_minus_reg_psg"],
                "v2_new": v2_pair_nh["cost_ask_gap_prot_minus_reg_psg"],
            },
            "paired_nonheld_mid_gap_psg": {
                "v1_old": v1_repro_pair_nh["cost_mid_gap_prot_minus_reg_psg"],
                "v2_new": v2_pair_nh["cost_mid_gap_prot_minus_reg_psg"],
            },
            "paired_nonheld_val_diff_psg": {
                "v1_old": v1_repro_pair_nh["value_settle_diff_prot_minus_reg_psg"],
                "v2_new": v2_pair_nh["value_settle_diff_prot_minus_reg_psg"],
            },
            "paired_nonheld_net_after_fee_psg": {
                "v1_old": v1_repro_pair_nh["net_prot_minus_reg_ask_after_fee_psg"],
                "v2_new": v2_pair_nh["net_prot_minus_reg_ask_after_fee_psg"],
            },
            "paired_nonheld_settlement_diffs": {
                "v1_old": v1_repro_pair_nh["settlement_diffs"],
                "v2_new": v2_pair_nh["settlement_diffs"],
            },
        },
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
        "price_test_main_filter": {
            "NON_HELD_MAIN_HISTORY_FIGURE": v2_main_nh,
            "HELD_DATES_EXCL_STRICT": v2_main_h,
            "ALL_DATES_NOV04_DEC26": full_price_block(main_rows),
            "NON_HELD_EXCL_DEC21_26_ONLY_CHECK": full_price_block(main_nonheld_dec),
            "UNPAIRED_MAIN_NON_HELD_DIAGNOSTIC": full_price_block(unpaired_main_nh_v2),
        },
        "price_test_doc05_original_rule": {
            "NON_HELD_DATES": v2_doc05_nh,
            "HELD_DATES": full_price_block(doc05_held_v2),
            "ALL_DATES_NOV04_DEC26": full_price_block(doc05_rows),
        },
        "rule_comparison_main_vs_doc05": {
            "main_nonheld_after_fee_psg": {"mean_cents": m_nh_af["mean_cents"], "se_max_cents": m_nh_af["se_max_cents"], "t_stat": m_nh_af["t_stat"], "regime": m_sig},
            "doc05_nonheld_after_fee_psg": {"mean_cents": d_nh_af["mean_cents"], "se_max_cents": d_nh_af["se_max_cents"], "t_stat": d_nh_af["t_stat"], "regime": d_sig},
            "agree_sign_and_significance": rules_agree,
        },
        "paired_cost_and_value_main_same_min_both_le10m": {
            "NON_HELD_DATES": v2_pair_nh,
            "HELD_DATES": v2_pair_h,
            "ALL_DATES_NOV04_DEC26": full_pair_cost_value_block(pair_main_rows),
            "TWO_SIDED_REG_BID_GT0_NON_HELD": full_pair_cost_value_block(pair_main_b0_nonheld_v2),
            "TWO_SIDED_REG_BID_GT0_ALL_DATES": full_pair_cost_value_block(pair_main_bidgt0_rows),
        },
        "descriptive_by_series_main_nonheld": by_series_main_nh_v2,
        "descriptive_by_band_main_nonheld": by_band_main_nh_v2,
        "descriptive_paired_by_series_nonheld": pair_by_series_nh_v2,
        "descriptive_paired_by_band_nonheld": pair_by_band_nh_v2,
        "interpretation_flags": {
            "main_history_below_minus_2se_alert_blaine": blaine_warning,
            "main_history_regime": m_sig,
            "promotion_eligible": False,
            "note": "Correction to V1 (held dates fixed to 8 dates). History cannot promote anything. Forward Dec 27+ remains closed.",
        },
    }

    res_path = os.path.join(OUT_DIR, "bt05_history_test_nov04_dec26_results_v2.json")
    with open(res_path, "w") as f:
        json.dump(out, f, indent=2)

    ledger_path = os.path.join(OUT_DIR, "bt05_multiple_testing_ledger.jsonl")
    entry = {
        "entry_id": "BT05-HIST-NOV04-DEC26-MAIN-V1-CORR1",
        "corrects_entry_id": "BT05-HIST-NOV04-DEC26-MAIN-V1",
        "correction_type": "held_dates_split_fix",
        "added_held_dates": ["2026-11-10", "2026-12-20"],
        "recorded_utc": out["meta"]["generated_utc"],
        "spec_source": "Jetpost q241kjdhy1 (Round 3 - correction to V1, only held_dates list changed)",
        "date_range": [DATE_MIN, DATE_MAX],
        "dec27_plus_untouched": True,
        "n_main_nonheld_markets": m_nh_af["n_markets"],
        "n_main_nonheld_psg": m_nh_af["n_psg"],
        "n_main_nonheld_games": m_nh_af["n_games"],
        "n_main_nonheld_dates": m_nh_af["n_dates"],
        "main_nonheld_after_fee_psg_mean_cents": m_nh_af["mean_cents"],
        "main_nonheld_after_fee_psg_se_max_cents": m_nh_af["se_max_cents"],
        "main_nonheld_after_fee_psg_t": m_nh_af["t_stat"],
        "main_nonheld_before_fee_psg_mean_cents": v2_main_nh["before_fee_psg_weighted"]["mean_cents"],
        "main_nonheld_before_fee_psg_t": v2_main_nh["before_fee_psg_weighted"]["t_stat"],
        "paired_nonheld_n_markets": v2_pair_nh["n_markets"],
        "paired_nonheld_net_after_fee_psg_mean_cents": v2_pair_nh["net_prot_minus_reg_ask_after_fee_psg"]["mean_cents"],
        "paired_nonheld_net_after_fee_psg_t": v2_pair_nh["net_prot_minus_reg_ask_after_fee_psg"]["t_stat"],
        "main_history_regime": m_sig,
        "alert_blaine": blaine_warning,
        "results_file": res_path,
        "row_level_csv_all": all_csv_path,
        "row_level_csv_pairs_main": pairs_csv_path,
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

    print("\n=== BT05 PHASE B V2 (CORRECTED HELD DATES) COMPLETE ===", flush=True)
    print("V1 repro check:", json.dumps(out["v1_reproduction_check"]), flush=True)
    print("Moved dates:", json.dumps(moved_summary), flush=True)
    print("MAIN NH V2 after fee PSG:", m_nh_af, flush=True)
    print("MAIN NH V2 before fee PSG:", v2_main_nh["before_fee_psg_weighted"], flush=True)
    print("DOC05 NH V2 after fee PSG:", d_nh_af, flush=True)
    print("DOC05 settlement_mix:", v2_doc05_nh["settlement_mix"], flush=True)
    print("MAIN settlement_mix:", v2_main_nh["settlement_mix"], flush=True)
    print("PAIRED NH V2 n=", v2_pair_nh["n_markets"], "ask_gap=", v2_pair_nh["cost_ask_gap_prot_minus_reg_psg"]["mean_cents"], "mid_gap=", v2_pair_nh["cost_mid_gap_prot_minus_reg_psg"]["mean_cents"], "val_diff=", v2_pair_nh["value_settle_diff_prot_minus_reg_psg"]["mean_cents"], "net_af=", v2_pair_nh["net_prot_minus_reg_ask_after_fee_psg"]["mean_cents"], "t=", v2_pair_nh["net_prot_minus_reg_ask_after_fee_psg"]["t_stat"], flush=True)
    print("CSV all:", all_csv_path, len(exported_all), flush=True)
    print("CSV pairs:", pairs_csv_path, len(exported_pairs), flush=True)
    print("Results JSON:", res_path, flush=True)

if __name__ == "__main__":
    main()
