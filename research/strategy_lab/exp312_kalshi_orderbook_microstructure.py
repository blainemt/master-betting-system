#!/usr/bin/env python3
"""
Exp 312 — Kalshi L1 Orderbook Microstructure: Depth Imbalance (OBI),
Passive Maker-vs-Taker Execution Asymmetry (Adverse-Selection Audit),
and Pre-Tip Spread Compression.

PAPER ONLY. Read-only offline backtest on shadow_quotes.db + forward_tracker/results.jsonl.
"""
import hashlib
import json
import math
import os
import random
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime

ROOT = "/workspace/master-betting"
SQ_DB = os.path.join(ROOT, "research/line_movement/shadow_logger/shadow_quotes.db")
RESULTS_PATH = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SPEC_PATH = os.path.join(ROOT, "research/strategy_lab/exp312_spec.md")
OUT_JSON = os.path.join(ROOT, "research/strategy_lab/exp312_kalshi_orderbook_microstructure.json")
OUT_MD = os.path.join(ROOT, "research/strategy_lab/exp312_kalshi_orderbook_microstructure.md")

IS_MAX_NIGHT = "2026-12-13"
OOS_MIN_NIGHT = "2026-12-14"
N_BOOT = 2000
SEED = 20261223


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fee_taker_exact(p):
    return 0.07 * p * (1.0 - p)


def fee_taker_ceil(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_exact(p):
    return 0.0175 * p * (1.0 - p)


def fee_maker_ceil(p):
    return math.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def roi_val(y, p, fee):
    cost = p + fee
    if cost <= 0:
        return 0.0
    return (y - cost) / cost


def load_settlements():
    settled = {}
    n_scalar = 0
    with open(RESULTS_PATH) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker")
            if not t:
                continue
            res = r.get("kalshi_result") or r.get("result")
            if res == "scalar" or r.get("status") == "void_scalar":
                n_scalar += 1
                continue
            if res in ("yes", "no"):
                settled[t] = 1 if res == "yes" else 0
    return settled, n_scalar


def cluster_boot_mean(rows, val_fn, cluster_key, n_boot=N_BOOT, seed=SEED):
    if not rows:
        return {"n": 0, "n_clusters": 0, "mean": None, "ci95": [None, None], "p_two": None}
    by_c = defaultdict(list)
    for r in rows:
        by_c[r[cluster_key]].append(val_fn(r))
    keys = sorted(by_c.keys())
    c_sums = [sum(by_c[k]) for k in keys]
    c_cnts = [len(by_c[k]) for k in keys]
    tot_n = sum(c_cnts)
    obs = sum(c_sums) / tot_n
    nc = len(keys)
    if nc < 2:
        return {"n": tot_n, "n_clusters": nc, "mean": round(obs, 6), "ci95": [None, None], "p_two": None}
    rng = random.Random(seed)
    boots = []
    ge0 = 0
    le0 = 0
    for _ in range(n_boot):
        s = 0.0
        c = 0
        for _ in range(nc):
            idx = rng.randrange(nc)
            s += c_sums[idx]
            c += c_cnts[idx]
        m = s / c
        boots.append(m)
        if m >= 0.0:
            ge0 += 1
        if m <= 0.0:
            le0 += 1
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    p_two = min(1.0, 2.0 * min(ge0, le0) / n_boot)
    return {
        "n": tot_n,
        "n_clusters": nc,
        "mean": round(obs, 6),
        "ci95": [round(lo, 6), round(hi, 6)],
        "p_two": round(p_two, 5),
    }


def cluster_boot_diff(rows_a, rows_b, val_fn, cluster_key, n_boot=N_BOOT, seed=SEED):
    if not rows_a or not rows_b:
        return {"n_a": len(rows_a), "n_b": len(rows_b), "n_clusters": 0, "diff": None, "ci95": [None, None], "p_two": None}
    all_keys = sorted({r[cluster_key] for r in rows_a} | {r[cluster_key] for r in rows_b})
    a_sum = defaultdict(float)
    a_cnt = defaultdict(int)
    b_sum = defaultdict(float)
    b_cnt = defaultdict(int)
    for r in rows_a:
        k = r[cluster_key]
        a_sum[k] += val_fn(r)
        a_cnt[k] += 1
    for r in rows_b:
        k = r[cluster_key]
        b_sum[k] += val_fn(r)
        b_cnt[k] += 1
    obs_a = sum(a_sum.values()) / sum(a_cnt.values())
    obs_b = sum(b_sum.values()) / sum(b_cnt.values())
    obs = obs_a - obs_b
    nc = len(all_keys)
    if nc < 2:
        return {"n_a": len(rows_a), "n_b": len(rows_b), "n_clusters": nc, "diff": round(obs, 6), "ci95": [None, None], "p_two": None}
    as_l = [a_sum[k] for k in all_keys]
    ac_l = [a_cnt[k] for k in all_keys]
    bs_l = [b_sum[k] for k in all_keys]
    bc_l = [b_cnt[k] for k in all_keys]
    rng = random.Random(seed)
    boots = []
    ge0 = 0
    le0 = 0
    for _ in range(n_boot):
        sa = ca = sb = cb = 0.0
        for _ in range(nc):
            idx = rng.randrange(nc)
            sa += as_l[idx]
            ca += ac_l[idx]
            sb += bs_l[idx]
            cb += bc_l[idx]
        if ca == 0 or cb == 0:
            continue
        d = (sa / ca) - (sb / cb)
        boots.append(d)
        if d >= 0.0:
            ge0 += 1
        if d <= 0.0:
            le0 += 1
    if not boots:
        return {"n_a": len(rows_a), "n_b": len(rows_b), "n_clusters": nc, "diff": round(obs, 6), "ci95": [None, None], "p_two": None}
    boots.sort()
    nb = len(boots)
    lo = boots[int(0.025 * nb)]
    hi = boots[int(0.975 * nb)]
    p_two = min(1.0, 2.0 * min(ge0, le0) / nb)
    return {
        "n_a": len(rows_a),
        "n_b": len(rows_b),
        "n_clusters": nc,
        "mean_a": round(obs_a, 6),
        "mean_b": round(obs_b, 6),
        "diff": round(obs, 6),
        "ci95": [round(lo, 6), round(hi, 6)],
        "p_two": round(p_two, 5),
    }


def matched_bin_diff(rows_a, rows_b, val_fn, bin_fn, cluster_key, n_boot=N_BOOT, seed=SEED):
    """Stratum-weighted diff (precision-weighted n_a*n_b/(n_a+n_b) across common strata), clustered bootstrap."""
    bins_a = defaultdict(list)
    bins_b = defaultdict(list)
    for r in rows_a:
        bins_a[bin_fn(r)].append(r)
    for r in rows_b:
        bins_b[bin_fn(r)].append(r)
    common = sorted(set(bins_a.keys()) & set(bins_b.keys()))
    if not common:
        return {"n_a": 0, "n_b": 0, "n_strata": 0, "diff": None, "ci95": [None, None], "p_two": None}
    # Assign stratum weights
    def calc(ra, rb):
        ba = defaultdict(list)
        bb = defaultdict(list)
        for r in ra:
            ba[bin_fn(r)].append(val_fn(r))
        for r in rb:
            bb[bin_fn(r)].append(val_fn(r))
        wsum = 0.0
        dsum = 0.0
        for b in set(ba.keys()) & set(bb.keys()):
            na, nb = len(ba[b]), len(bb[b])
            w = (na * nb) / (na + nb)
            d = (sum(ba[b]) / na) - (sum(bb[b]) / nb)
            wsum += w
            dsum += w * d
        return dsum / wsum if wsum > 0 else None

    ra_c = [r for b in common for r in bins_a[b]]
    rb_c = [r for b in common for r in bins_b[b]]
    obs = calc(ra_c, rb_c)
    all_keys = sorted({r[cluster_key] for r in ra_c} | {r[cluster_key] for r in rb_c})
    nc = len(all_keys)
    by_ca = defaultdict(list)
    by_cb = defaultdict(list)
    for r in ra_c:
        by_ca[r[cluster_key]].append(r)
    for r in rb_c:
        by_cb[r[cluster_key]].append(r)
    rng = random.Random(seed)
    boots = []
    ge0 = le0 = 0
    for _ in range(n_boot):
        sa = []
        sb = []
        for _ in range(nc):
            k = all_keys[rng.randrange(nc)]
            sa.extend(by_ca[k])
            sb.extend(by_cb[k])
        d = calc(sa, sb)
        if d is None:
            continue
        boots.append(d)
        if d >= 0.0:
            ge0 += 1
        if d <= 0.0:
            le0 += 1
    if not boots:
        return {"n_a": len(ra_c), "n_b": len(rb_c), "n_strata": len(common), "diff": round(obs, 6), "ci95": [None, None], "p_two": None}
    boots.sort()
    nb = len(boots)
    return {
        "n_a": len(ra_c),
        "n_b": len(rb_c),
        "n_strata": len(common),
        "n_clusters": nc,
        "diff": round(obs, 6),
        "ci95": [round(boots[int(0.025 * nb)], 6), round(boots[int(0.975 * nb)], 6)],
        "p_two": round(min(1.0, 2.0 * min(ge0, le0) / nb), 5),
    }


def bh_holm(cells):
    """Apply BH and Holm corrections to list of dicts with 'p_two'."""
    valid = [(i, c["p_two"]) for i, c in enumerate(cells) if c.get("p_two") is not None]
    m = len(valid)
    valid_sorted = sorted(valid, key=lambda x: x[1])
    # BH
    bh_q = {}
    prev = 1.0
    for rank_rev, (idx, p) in enumerate(reversed(valid_sorted)):
        rank = m - rank_rev
        q = min(prev, p * m / rank)
        bh_q[idx] = round(q, 5)
        prev = q
    # Holm
    holm_q = {}
    prev = 0.0
    for rank0, (idx, p) in enumerate(valid_sorted):
        q = min(1.0, max(prev, p * (m - rank0)))
        holm_q[idx] = round(q, 5)
        prev = q
    for i, c in enumerate(cells):
        c["bh_q"] = bh_q.get(i)
        c["holm_q"] = holm_q.get(i)
    return m


def build_dataset():
    settled, n_scalar = load_settlements()
    con = sqlite3.connect(f"file:{SQ_DB}?mode=ro", uri=True)
    meta = con.execute(
        "SELECT tid, ticker, sport, series, kind, event_ticker, tip_ts, night FROM meta_ticker"
    ).fetchall()
    matched = [r for r in meta if r[1] in settled and r[6] is not None]
    print(f"Loaded {len(settled)} binary settlements ({n_scalar} scalar skipped); {len(matched)} matched shadow_quotes tickers.")

    records = []
    # Query per tid using ix_kq(tid, ts)
    q_sql = """
        SELECT ts, yes_bid, yes_ask, yes_bid_size, yes_ask_size, last_price, volume
        FROM kalshi_quotes
        WHERE tid = ? AND ts < ? AND yes_bid > 0 AND yes_ask > 0 AND yes_ask > yes_bid
        ORDER BY ts ASC
    """
    for tid, ticker, sport, series, kind, event_ticker, tip_ts, night in matched:
        y_yes = settled[ticker]
        qs = con.execute(q_sql, (tid, tip_ts - 60)).fetchall()
        if not qs:
            continue
        # Find entry snapshot closest to tip_ts - 3600 within [900, 10800] pre-tip
        target_ts = tip_ts - 3600
        entry = None
        best_dist = 1e18
        entry_idx = -1
        for i, q in enumerate(qs):
            lead = tip_ts - q[0]
            if 900 <= lead <= 10800:
                d = abs(q[0] - target_ts)
                if d < best_dist:
                    best_dist = d
                    entry = q
                    entry_idx = i

        # Early (>= 5400s) and late (60..900s) for H3
        early_q = None
        for q in qs:
            if tip_ts - q[0] >= 5400:
                early_q = q  # take closest to 90m or earliest? Let's take earliest >=90m? Wait: let's take closest to 120m (>=90m)
                break
        late_q = None
        for q in reversed(qs):
            lead = tip_ts - q[0]
            if 60 <= lead <= 900:
                late_q = q
                break

        rec = {
            "tid": tid,
            "ticker": ticker,
            "sport": sport,
            "series": series,
            "kind": kind,
            "event_ticker": event_ticker,
            "night": night,
            "split": "IS" if night <= IS_MAX_NIGHT else "OOS",
            "y_yes": y_yes,
            "y_no": 1 - y_yes,
            "n_quotes": len(qs),
        }

        if entry is not None:
            ts_e, yb, ya, ybs, yas, lp, vol = entry
            ybs = ybs or 0.0
            yas = yas or 0.0
            spread = round(ya - yb, 4)
            nb = round(1.0 - ya, 4)
            na = round(1.0 - yb, 4)
            obi_yes = (ybs - yas) / (ybs + yas) if (ybs + yas) > 0 else None
            obi_no = -obi_yes if obi_yes is not None else None
            rec["entry"] = {
                "ts": ts_e,
                "lead_s": tip_ts - ts_e,
                "yes_bid": yb,
                "yes_ask": ya,
                "no_bid": nb,
                "no_ask": na,
                "spread": spread,
                "ybs": ybs,
                "yas": yas,
                "obi_yes": obi_yes,
                "obi_no": obi_no,
                "vol": vol or 0.0,
            }
            # Simulate maker fills on subsequent snapshots qs[entry_idx+1:]
            if (tip_ts - ts_e) >= 1800 and spread >= 0.0199:
                sub = qs[entry_idx + 1:]
                vol0 = vol or 0.0
                # YES M_BID1 & M_MID
                y_bid1 = round(yb + 0.01, 2)
                y_mid = math.floor(((yb + ya) / 2.0) * 100.0 + 1e-9) / 100.0
                y_mid = max(yb, min(round(ya - 0.01, 2), y_mid))
                # NO M_BID1 & M_MID
                n_bid1 = round(nb + 0.01, 2)
                n_mid = math.floor(((nb + na) / 2.0) * 100.0 + 1e-9) / 100.0
                n_mid = max(nb, min(round(na - 0.01, 2), n_mid))

                def sim_yes(lim):
                    filled = False
                    strict_filled = False
                    for sq in sub:
                        s_yb, s_ya, s_lp, s_vol = sq[1], sq[2], sq[5], sq[6] or 0.0
                        if s_ya <= lim + 1e-9:
                            filled = True
                            if s_ya < lim - 1e-9:
                                strict_filled = True
                        elif s_lp is not None and s_lp < lim - 1e-9 and s_vol > vol0 + 1e-9:
                            filled = True
                    return filled, strict_filled

                def sim_no(lim):
                    # NO limit buy at lim == YES sell at (1 - lim).
                    # Filled if no_ask (= 1 - yes_bid) <= lim, i.e., yes_bid >= 1 - lim
                    # OR last_price > 1 - lim with volume increase.
                    y_thresh = round(1.0 - lim, 4)
                    filled = False
                    strict_filled = False
                    for sq in sub:
                        s_yb, s_ya, s_lp, s_vol = sq[1], sq[2], sq[5], sq[6] or 0.0
                        if s_yb >= y_thresh - 1e-9:
                            filled = True
                            if s_yb > y_thresh + 1e-9:
                                strict_filled = True
                        elif s_lp is not None and s_lp > y_thresh + 1e-9 and s_vol > vol0 + 1e-9:
                            filled = True
                    return filled, strict_filled

                yf1, yfs1 = sim_yes(y_bid1)
                yfm, yfsm = sim_yes(y_mid)
                nf1, nfs1 = sim_no(n_bid1)
                nfm, nfsm = sim_no(n_mid)
                rec["maker"] = {
                    "y_bid1_p": y_bid1, "y_bid1_fill": yf1, "y_bid1_strict": yfs1,
                    "y_mid_p": y_mid,   "y_mid_fill": yfm,   "y_mid_strict": yfsm,
                    "n_bid1_p": n_bid1, "n_bid1_fill": nf1, "n_bid1_strict": nfs1,
                    "n_mid_p": n_mid,   "n_mid_fill": nfm,   "n_mid_strict": nfsm,
                }

        if early_q is not None and late_q is not None:
            rec["h3"] = {
                "early_yb": early_q[1], "early_ya": early_q[2], "early_spread": round(early_q[2] - early_q[1], 4),
                "early_na": round(1.0 - early_q[1], 4),
                "late_yb": late_q[1], "late_ya": late_q[2], "late_spread": round(late_q[2] - late_q[1], 4),
                "late_na": round(1.0 - late_q[1], 4),
            }
        records.append(rec)

    con.close()
    return records


def eval_split(records, split_name):
    sub = [r for r in records if (split_name == "ALL" or r["split"] == split_name)]
    nights = sorted({r["night"] for r in sub})
    res = {"split": split_name, "n_tickers": len(sub), "n_nights": len(nights), "nights": nights, "cells": []}

    # Helper rows for YES and NO valid entry in [0.15, 0.90]
    yes_e = [r for r in sub if "entry" in r and 0.15 <= r["entry"]["yes_ask"] <= 0.90 and r["entry"]["obi_yes"] is not None]
    no_e = [r for r in sub if "entry" in r and 0.15 <= r["entry"]["no_ask"] <= 0.90 and r["entry"]["obi_no"] is not None]

    def roi_yes_taker(r):
        p = r["entry"]["yes_ask"]
        return roi_val(r["y_yes"], p, fee_taker_ceil(p))

    def roi_yes_taker_ex(r):
        p = r["entry"]["yes_ask"]
        return roi_val(r["y_yes"], p, fee_taker_exact(p))

    def roi_no_taker(r):
        p = r["entry"]["no_ask"]
        return roi_val(r["y_no"], p, fee_taker_ceil(p))

    def roi_no_taker_ex(r):
        p = r["entry"]["no_ask"]
        return roi_val(r["y_no"], p, fee_taker_exact(p))

    def add_mean_cell(cid, family, rows, val_fn, extra_fn=None):
        g = cluster_boot_mean(rows, val_fn, "event_ticker")
        d = cluster_boot_mean(rows, val_fn, "night")
        cell = {
            "id": cid, "family": family, "type": "mean",
            "n": g["n"], "n_games": g["n_clusters"], "n_nights": d["n_clusters"],
            "mean": g["mean"], "gCI95": g["ci95"], "dCI95": d["ci95"],
            "p_two": g["p_two"], "p_two_date": d["p_two"],
        }
        if extra_fn and rows:
            cell.update(extra_fn(rows))
        res["cells"].append(cell)
        return cell

    def add_diff_cell(cid, family, rows_a, rows_b, val_fn, matched=False, bin_fn=None):
        if matched:
            g = matched_bin_diff(rows_a, rows_b, val_fn, bin_fn, "event_ticker")
            d = matched_bin_diff(rows_a, rows_b, val_fn, bin_fn, "night")
        else:
            g = cluster_boot_diff(rows_a, rows_b, val_fn, "event_ticker")
            d = cluster_boot_diff(rows_a, rows_b, val_fn, "night")
        cell = {
            "id": cid, "family": family, "type": "matched_diff" if matched else "diff",
            "n_a": g["n_a"], "n_b": g["n_b"], "n_games": g.get("n_clusters", 0), "n_nights": d.get("n_clusters", 0),
            "mean": g["diff"], "gCI95": g["ci95"], "dCI95": d["ci95"],
            "p_two": g["p_two"], "p_two_date": d["p_two"],
        }
        if "mean_a" in g:
            cell["mean_a"] = g["mean_a"]
            cell["mean_b"] = g["mean_b"]
        res["cells"].append(cell)
        return cell

    # ---- FAMILY 1: OBI (8 cells) ----
    y_hi = [r for r in yes_e if r["entry"]["obi_yes"] >= 0.50]
    y_lo = [r for r in yes_e if r["entry"]["obi_yes"] <= -0.50]
    n_hi = [r for r in no_e if r["entry"]["obi_no"] >= 0.50]
    n_lo = [r for r in no_e if r["entry"]["obi_no"] <= -0.50]

    add_mean_cell("H1_YES_OBI_HIGH", "H1_OBI", y_hi, roi_yes_taker,
                  lambda rs: {"hit": round(sum(r["y_yes"] for r in rs)/len(rs), 4),
                              "ask": round(sum(r["entry"]["yes_ask"] for r in rs)/len(rs), 4),
                              "roi_exact": round(sum(roi_yes_taker_ex(r) for r in rs)/len(rs), 5)})
    add_diff_cell("H1_YES_OBI_DIFF", "H1_OBI", y_hi, y_lo,
                  lambda r: r["y_yes"] - r["entry"]["yes_ask"],
                  matched=True, bin_fn=lambda r: (r["series"], int(r["entry"]["yes_ask"] * 20)))
    add_mean_cell("H1_NO_OBI_HIGH", "H1_OBI", n_hi, roi_no_taker,
                  lambda rs: {"hit": round(sum(r["y_no"] for r in rs)/len(rs), 4),
                              "ask": round(sum(r["entry"]["no_ask"] for r in rs)/len(rs), 4),
                              "roi_exact": round(sum(roi_no_taker_ex(r) for r in rs)/len(rs), 5)})
    add_diff_cell("H1_NO_OBI_DIFF", "H1_OBI", n_hi, n_lo,
                  lambda r: r["y_no"] - r["entry"]["no_ask"],
                  matched=True, bin_fn=lambda r: (r["series"], int(r["entry"]["no_ask"] * 20)))
    add_mean_cell("H1_YES_OBI_HIGH_NCAAB", "H1_OBI", [r for r in y_hi if r["sport"] == "ncaab"], roi_yes_taker)
    add_mean_cell("H1_YES_OBI_HIGH_NBA", "H1_OBI", [r for r in y_hi if r["sport"] == "nba"], roi_yes_taker)
    add_mean_cell("H1_NO_OBI_HIGH_NCAAB", "H1_OBI", [r for r in n_hi if r["sport"] == "ncaab"], roi_no_taker)
    add_mean_cell("H1_NO_OBI_HIGH_NBA", "H1_OBI", [r for r in n_hi if r["sport"] == "nba"], roi_no_taker)

    # ---- FAMILY 2: PASSIVE MAKER VS TAKER & ADVERSE SELECTION (12 cells) ----
    ym_all = [r for r in yes_e if "maker" in r]
    nm_all = [r for r in no_e if "maker" in r]

    ym_b1_f = [r for r in ym_all if r["maker"]["y_bid1_fill"]]
    ym_b1_u = [r for r in ym_all if not r["maker"]["y_bid1_fill"]]
    ym_mid_f = [r for r in ym_all if r["maker"]["y_mid_fill"]]

    nm_b1_f = [r for r in nm_all if r["maker"]["n_bid1_fill"]]
    nm_b1_u = [r for r in nm_all if not r["maker"]["n_bid1_fill"]]
    nm_mid_f = [r for r in nm_all if r["maker"]["n_mid_fill"]]

    def roi_ym_b1(r):
        p = r["maker"]["y_bid1_p"]
        return roi_val(r["y_yes"], p, fee_maker_ceil(p))

    def roi_ym_b1_ex(r):
        p = r["maker"]["y_bid1_p"]
        return roi_val(r["y_yes"], p, fee_maker_exact(p))

    def roi_ym_mid(r):
        p = r["maker"]["y_mid_p"]
        return roi_val(r["y_yes"], p, fee_maker_ceil(p))

    def roi_nm_b1(r):
        p = r["maker"]["n_bid1_p"]
        return roi_val(r["y_no"], p, fee_maker_ceil(p))

    def roi_nm_b1_ex(r):
        p = r["maker"]["n_bid1_p"]
        return roi_val(r["y_no"], p, fee_maker_exact(p))

    def roi_nm_mid(r):
        p = r["maker"]["n_mid_p"]
        return roi_val(r["y_no"], p, fee_maker_ceil(p))

    add_mean_cell("H2_YES_MBID1_ROI", "H2_MAKER", ym_b1_f, roi_ym_b1,
                  lambda rs: {"fill_rate": round(len(rs)/len(ym_all), 4) if ym_all else None,
                              "hit": round(sum(r["y_yes"] for r in rs)/len(rs), 4),
                              "lim_p": round(sum(r["maker"]["y_bid1_p"] for r in rs)/len(rs), 4),
                              "ask_e": round(sum(r["entry"]["yes_ask"] for r in rs)/len(rs), 4),
                              "roi_exact": round(sum(roi_ym_b1_ex(r) for r in rs)/len(rs), 5),
                              "strict_fill_n": sum(1 for r in rs if r["maker"]["y_bid1_strict"])})
    # Maker filled ROI vs All-entry Taker ROI (separate cluster diff)
    # Build pseudo-val: we compare maker_roi on filled vs taker_roi on all ym_all
    ym_b1_f_tagged = [{**r, "_v": roi_ym_b1(r)} for r in ym_b1_f]
    ym_all_tagged = [{**r, "_v": roi_yes_taker(r)} for r in ym_all]
    add_diff_cell("H2_YES_MBID1_VS_TAKER", "H2_MAKER", ym_b1_f_tagged, ym_all_tagged, lambda r: r["_v"])
    add_diff_cell("H2_YES_MBID1_ADVSEL", "H2_MAKER", ym_b1_f, ym_b1_u, lambda r: r["y_yes"] - r["entry"]["yes_ask"])
    add_mean_cell("H2_YES_MMID_ROI", "H2_MAKER", ym_mid_f, roi_ym_mid,
                  lambda rs: {"fill_rate": round(len(rs)/len(ym_all), 4) if ym_all else None,
                              "hit": round(sum(r["y_yes"] for r in rs)/len(rs), 4),
                              "lim_p": round(sum(r["maker"]["y_mid_p"] for r in rs)/len(rs), 4)})

    add_mean_cell("H2_NO_MBID1_ROI", "H2_MAKER", nm_b1_f, roi_nm_b1,
                  lambda rs: {"fill_rate": round(len(rs)/len(nm_all), 4) if nm_all else None,
                              "hit": round(sum(r["y_no"] for r in rs)/len(rs), 4),
                              "lim_p": round(sum(r["maker"]["n_bid1_p"] for r in rs)/len(rs), 4),
                              "ask_e": round(sum(r["entry"]["no_ask"] for r in rs)/len(rs), 4),
                              "roi_exact": round(sum(roi_nm_b1_ex(r) for r in rs)/len(rs), 5),
                              "strict_fill_n": sum(1 for r in rs if r["maker"]["n_bid1_strict"])})
    nm_b1_f_tagged = [{**r, "_v": roi_nm_b1(r)} for r in nm_b1_f]
    nm_all_tagged = [{**r, "_v": roi_no_taker(r)} for r in nm_all]
    add_diff_cell("H2_NO_MBID1_VS_TAKER", "H2_MAKER", nm_b1_f_tagged, nm_all_tagged, lambda r: r["_v"])
    add_diff_cell("H2_NO_MBID1_ADVSEL", "H2_MAKER", nm_b1_f, nm_b1_u, lambda r: r["y_no"] - r["entry"]["no_ask"])
    add_mean_cell("H2_NO_MMID_ROI", "H2_MAKER", nm_mid_f, roi_nm_mid,
                  lambda rs: {"fill_rate": round(len(rs)/len(nm_all), 4) if nm_all else None,
                              "hit": round(sum(r["y_no"] for r in rs)/len(rs), 4),
                              "lim_p": round(sum(r["maker"]["n_mid_p"] for r in rs)/len(rs), 4)})

    add_mean_cell("H2_YES_MBID1_WIDE3C", "H2_MAKER", [r for r in ym_b1_f if r["entry"]["spread"] >= 0.0299], roi_ym_b1)
    add_mean_cell("H2_NO_MBID1_WIDE3C", "H2_MAKER", [r for r in nm_b1_f if r["entry"]["spread"] >= 0.0299], roi_nm_b1)
    add_mean_cell("H2_YES_MBID1_NCAAB", "H2_MAKER", [r for r in ym_b1_f if r["sport"] == "ncaab"], roi_ym_b1)
    add_mean_cell("H2_YES_MBID1_NBA", "H2_MAKER", [r for r in ym_b1_f if r["sport"] == "nba"], roi_ym_b1)

    # ---- FAMILY 3: PRE-TIP SPREAD COMPRESSION / LATE VS EARLY (4 cells) ----
    h3_y = [r for r in sub if "h3" in r and 0.15 <= r["h3"]["early_ya"] <= 0.90 and 0.15 <= r["h3"]["late_ya"] <= 0.90]
    h3_n = [r for r in sub if "h3" in r and 0.15 <= r["h3"]["early_na"] <= 0.90 and 0.15 <= r["h3"]["late_na"] <= 0.90]

    add_mean_cell("H3_YES_LATE_MINUS_EARLY", "H3_TIMING", h3_y,
                  lambda r: roi_val(r["y_yes"], r["h3"]["late_ya"], fee_taker_ceil(r["h3"]["late_ya"])) -
                            roi_val(r["y_yes"], r["h3"]["early_ya"], fee_taker_ceil(r["h3"]["early_ya"])),
                  lambda rs: {"early_spread": round(sum(r["h3"]["early_spread"] for r in rs)/len(rs), 4),
                              "late_spread": round(sum(r["h3"]["late_spread"] for r in rs)/len(rs), 4)})
    add_mean_cell("H3_NO_LATE_MINUS_EARLY", "H3_TIMING", h3_n,
                  lambda r: roi_val(r["y_no"], r["h3"]["late_na"], fee_taker_ceil(r["h3"]["late_na"])) -
                            roi_val(r["y_no"], r["h3"]["early_na"], fee_taker_ceil(r["h3"]["early_na"])),
                  lambda rs: {"early_spread": round(sum(r["h3"]["early_spread"] for r in rs)/len(rs), 4),
                              "late_spread": round(sum(r["h3"]["late_spread"] for r in rs)/len(rs), 4)})
    add_mean_cell("H3_YES_LATE_ROI", "H3_TIMING", h3_y,
                  lambda r: roi_val(r["y_yes"], r["h3"]["late_ya"], fee_taker_ceil(r["h3"]["late_ya"])))
    add_mean_cell("H3_NO_LATE_ROI", "H3_TIMING", h3_n,
                  lambda r: roi_val(r["y_no"], r["h3"]["late_na"], fee_taker_ceil(r["h3"]["late_na"])))

    m_valid = bh_holm(res["cells"])
    res["m_cells"] = len(res["cells"])
    res["m_valid_p"] = m_valid

    # Descriptive: strict trade-through sensitivity for H2
    ym_strict = [r for r in ym_b1_f if r["maker"]["y_bid1_strict"]]
    nm_strict = [r for r in nm_b1_f if r["maker"]["n_bid1_strict"]]
    res["strict_sensitivity"] = {
        "YES_MBID1_strict": cluster_boot_mean(ym_strict, roi_ym_b1, "event_ticker"),
        "NO_MBID1_strict": cluster_boot_mean(nm_strict, roi_nm_b1, "event_ticker"),
    }
    return res


def main():
    spec_sha = sha256_file(SPEC_PATH)
    records = build_dataset()
    is_res = eval_split(records, "IS")
    oos_res = eval_split(records, "OOS")
    all_res = eval_split(records, "ALL")

    # Check if any OOS cell is a WINNER (positive ROI/diff, gCI95[0] > 0, BH q < 0.05, n >= 100, nights >= 6)
    winners = []
    for c in oos_res["cells"]:
        n_eff = c.get("n") if "n" in c else min(c.get("n_a", 0), c.get("n_b", 0))
        if (c["mean"] is not None and c["mean"] > 0 and
            c["gCI95"][0] is not None and c["gCI95"][0] > 0 and
            c["bh_q"] is not None and c["bh_q"] < 0.05 and
            n_eff >= 100 and c["n_nights"] >= 6):
            winners.append(c["id"])

    out = {
        "exp": 312,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "spec_path": "research/strategy_lab/exp312_spec.md",
        "spec_sha256": spec_sha,
        "n_total_matched_with_quotes": len(records),
        "m_formal_oos_cells": oos_res["m_cells"],
        "oos_winners": winners,
        "IS": is_res,
        "OOS": oos_res,
        "ALL_DESCRIPTIVE": all_res,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    # Write concise MD summary
    lines = [
        f"# Exp 312 — Kalshi L1 Orderbook Microstructure & Maker-vs-Taker Execution Asymmetry",
        f"- **Generated:** {out['generated_at']}",
        f"- **Spec SHA-256:** `{spec_sha}`",
        f"- **Matched settled tickers with pre-tip quotes:** {len(records)} (IS 2026-12-08..12-13: {is_res['n_tickers']}; OOS 2026-12-14..12-21: {oos_res['n_tickers']})",
        f"- **Formal OOS cells:** {oos_res['m_cells']} | **OOS Winners (BH q<0.05, gCI>0, n>=100):** {len(winners)} ({winners})",
        "",
        "## OOS Formal Results (2026-12-14 .. 2026-12-21, 6 nights)",
        "| Cell | Family | n | Games | Mean | Game 95% CI | Date 95% CI | p_game | BH q | Holm q |",
        "|---|---|---:|---:|---:|---|---|---:|---:|---:|",
    ]
    for c in oos_res["cells"]:
        n_str = str(c["n"]) if "n" in c else f"{c['n_a']}/{c['n_b']}"
        m_str = f"{c['mean']*100:+.2f}%" if c["mean"] is not None else "NA"
        gci = f"[{c['gCI95'][0]*100:+.2f}%, {c['gCI95'][1]*100:+.2f}%]" if c["gCI95"][0] is not None else "NA"
        dci = f"[{c['dCI95'][0]*100:+.2f}%, {c['dCI95'][1]*100:+.2f}%]" if c["dCI95"][0] is not None else "NA"
        lines.append(f"| {c['id']} | {c['family']} | {n_str} | {c['n_games']} | {m_str} | {gci} | {dci} | {c['p_two']} | {c['bh_q']} | {c['holm_q']} |")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")

    print(f"DONE Exp 312 | spec_sha={spec_sha[:16]} | records={len(records)} | OOS cells={oos_res['m_cells']} | winners={winners}")
    print("--- OOS SUMMARY ---")
    for c in oos_res["cells"]:
        n_str = str(c["n"]) if "n" in c else f"{c['n_a']}/{c['n_b']}"
        m_str = f"{c['mean']*100:+.2f}%" if c["mean"] is not None else "NA"
        gci = f"[{c['gCI95'][0]*100:+.2f}%, {c['gCI95'][1]*100:+.2f}%]" if c["gCI95"][0] is not None else "NA"
        print(f"  {c['id']:26s} n={n_str:9s} mean={m_str:8s} gCI={gci:22s} p={c['p_two']} BH={c['bh_q']} Holm={c['holm_q']}")
    print("--- IS SUMMARY (key cells) ---")
    for c in is_res["cells"]:
        if c["id"] in ("H1_YES_OBI_HIGH", "H1_NO_OBI_HIGH", "H2_YES_MBID1_ROI", "H2_YES_MBID1_VS_TAKER", "H2_YES_MBID1_ADVSEL", "H2_NO_MBID1_ROI", "H2_NO_MBID1_VS_TAKER", "H2_NO_MBID1_ADVSEL", "H3_YES_LATE_MINUS_EARLY", "H3_NO_LATE_MINUS_EARLY"):
            n_str = str(c["n"]) if "n" in c else f"{c['n_a']}/{c['n_b']}"
            m_str = f"{c['mean']*100:+.2f}%" if c["mean"] is not None else "NA"
            gci = f"[{c['gCI95'][0]*100:+.2f}%, {c['gCI95'][1]*100:+.2f}%]" if c["gCI95"][0] is not None else "NA"
            print(f"  {c['id']:26s} n={n_str:9s} mean={m_str:8s} gCI={gci:22s} p={c['p_two']}")
    print("--- STRICT FILL SENSITIVITY (OOS) ---")
    print(" ", oos_res["strict_sensitivity"])


if __name__ == "__main__":
    main()
