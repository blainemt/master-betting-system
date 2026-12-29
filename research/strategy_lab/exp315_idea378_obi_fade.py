#!/usr/bin/env python3
"""
Exp 315 — IDEA-378 + V-378a + V-378b: Fade the NBA/NHL YES High-OBI Retail Bid Wall.
PAPER ONLY. Read-only offline backtest on shadow_quotes.db?mode=ro + forward_tracker/results.jsonl.
"""
import hashlib
import json
import math
import os
import random
import sqlite3
from collections import defaultdict

ROOT = "/workspace/master-betting"
SQ_DB = os.path.join(ROOT, "research/line_movement/shadow_logger/shadow_quotes.db")
RESULTS_PATH = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SPEC_PATH = os.path.join(ROOT, "research/strategy_lab/exp315_spec.md")
OUT_JSON = os.path.join(ROOT, "research/strategy_lab/exp315_idea378_obi_fade.json")
OUT_MD = os.path.join(ROOT, "research/strategy_lab/exp315_idea378_obi_fade.md")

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
    ge0 = le0 = 0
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
    ca_map = defaultdict(list)
    cb_map = defaultdict(list)
    for r in rows_a:
        ca_map[r[cluster_key]].append(val_fn(r))
    for r in rows_b:
        cb_map[r[cluster_key]].append(val_fn(r))
    keys = sorted(set(ca_map.keys()) | set(cb_map.keys()))
    as_l = [sum(ca_map[k]) for k in keys]
    ac_l = [len(ca_map[k]) for k in keys]
    bs_l = [sum(cb_map[k]) for k in keys]
    bc_l = [len(cb_map[k]) for k in keys]
    obs_a = sum(as_l) / sum(ac_l)
    obs_b = sum(bs_l) / sum(bc_l)
    obs = obs_a - obs_b
    nc = len(keys)
    if nc < 2:
        return {"n_a": len(rows_a), "n_b": len(rows_b), "n_clusters": nc, "mean_a": round(obs_a, 6), "mean_b": round(obs_b, 6), "diff": round(obs, 6), "ci95": [None, None], "p_two": None}
    rng = random.Random(seed)
    boots = []
    ge0 = le0 = 0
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


def bh_adjust(pvals):
    valid = [(i, p) for i, p in enumerate(pvals) if p is not None]
    out = [None] * len(pvals)
    if not valid:
        return out
    m = len(valid)
    valid.sort(key=lambda x: x[1])
    running = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx, p = valid[rank_rev]
        rank = rank_rev + 1
        running = min(running, p * m / rank)
        out[idx] = round(min(1.0, running), 5)
    return out


def holm_adjust(pvals):
    valid = [(i, p) for i, p in enumerate(pvals) if p is not None]
    out = [None] * len(pvals)
    if not valid:
        return out
    m = len(valid)
    valid.sort(key=lambda x: x[1])
    running = 0.0
    for rank0, (idx, p) in enumerate(valid):
        running = max(running, min(1.0, p * (m - rank0)))
        out[idx] = round(running, 5)
    return out


def load_records(settled):
    con = sqlite3.connect(f"file:{SQ_DB}?mode=ro", uri=True)
    meta = con.execute(
        "SELECT tid, ticker, series, sport, kind, event_ticker, tip_ts, night FROM meta_ticker WHERE tip_ts IS NOT NULL"
    ).fetchall()
    q_sql = (
        "SELECT ts, yes_bid, yes_ask, yes_bid_size, yes_ask_size, last_price, volume "
        "FROM kalshi_quotes WHERE tid = ? AND ts <= ? AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL "
        "AND yes_bid > 0 AND yes_ask < 1 AND yes_ask >= yes_bid ORDER BY ts ASC"
    )
    records = []
    for tid, ticker, series, sport, kind, event_ticker, tip_ts, night in meta:
        if ticker not in settled:
            continue
        if night in ("2026-11-28", "2026-11-29"):
            continue
        y_yes = settled[ticker]
        qs = con.execute(q_sql, (tid, tip_ts - 60)).fetchall()
        if not qs:
            continue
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
        if entry is None:
            continue
        ts_e, yb, ya, ybs, yas, lp, vol = entry
        ybs = float(ybs or 0.0)
        yas = float(yas or 0.0)
        if (ybs + yas) <= 0:
            continue
        obi_yes = (ybs - yas) / (ybs + yas)
        spread = round(ya - yb, 4)
        nb = round(1.0 - ya, 4)
        na = round(1.0 - yb, 4)

        # Simulate passive NO maker at n_bid1 = no_bid + 0.01
        n_bid1 = round(nb + 0.01, 2)
        maker_eligible = ((tip_ts - ts_e) >= 1800) and (spread >= 0.0199) and (0.01 <= n_bid1 <= 0.98)
        no_filled_opt = False
        no_filled_strict = False
        if maker_eligible:
            vol0 = float(vol or 0.0)
            for sq in qs[entry_idx + 1:]:
                s_yb, s_ya, s_lp, s_vol = sq[1], sq[2], sq[5], float(sq[6] or 0.0)
                s_na = round(1.0 - s_yb, 4)
                if s_na <= n_bid1 + 1e-9:
                    no_filled_opt = True
                    no_filled_strict = True
                    break
                if s_lp is not None and (1.0 - s_lp) <= n_bid1 + 1e-9 and s_vol > vol0:
                    no_filled_opt = True
                    if (1.0 - s_lp) < n_bid1 - 1e-9:
                        no_filled_strict = True

        y_no = 1 - y_yes
        records.append({
            "tid": tid,
            "ticker": ticker,
            "sport": sport,
            "series": series,
            "kind": kind,
            "event_ticker": event_ticker,
            "night": night,
            "split": "IS" if night <= IS_MAX_NIGHT else "OOS",
            "y_yes": y_yes,
            "y_no": y_no,
            "yes_bid": yb,
            "yes_ask": ya,
            "no_bid": nb,
            "no_ask": na,
            "spread": spread,
            "obi_yes": obi_yes,
            "n_bid1": n_bid1,
            "maker_eligible": maker_eligible,
            "no_filled_opt": no_filled_opt,
            "no_filled_strict": no_filled_strict,
            "roi_no_taker_ceil": roi_val(y_no, na, fee_taker_ceil(na)),
            "roi_no_taker_exact": roi_val(y_no, na, fee_taker_exact(na)),
            "roi_no_maker_ceil": roi_val(y_no, n_bid1, fee_maker_ceil(n_bid1)) if maker_eligible else None,
            "roi_no_maker_exact": roi_val(y_no, n_bid1, fee_maker_exact(n_bid1)) if maker_eligible else None,
            "roi_yes_taker_ceil": roi_val(y_yes, ya, fee_taker_ceil(ya)),
            "roi_yes_taker_exact": roi_val(y_yes, ya, fee_taker_exact(ya)),
        })
    con.close()
    return records


def summarize_mean_cell(cell_id, label, rows, key_ceil, key_exact, ask_key, y_key, eligible_rows=None):
    nights = sorted({r["night"] for r in rows})
    dmin = nights[0] if nights else None
    dmax = nights[-1] if nights else None
    nd = len(nights)
    gc = cluster_boot_mean(rows, lambda r: r[key_ceil], "event_ticker")
    dc = cluster_boot_mean(rows, lambda r: r[key_ceil], "night")
    ge = cluster_boot_mean(rows, lambda r: r[key_exact], "event_ticker")
    hit = round(sum(r[y_key] for r in rows) / len(rows), 5) if rows else None
    ask_m = round(sum(r[ask_key] for r in rows) / len(rows), 5) if rows else None
    spr_m = round(sum(r["spread"] for r in rows) / len(rows), 5) if rows else None
    fill_rate = round(len(rows) / len(eligible_rows), 4) if eligible_rows else None
    return {
        "cell_id": cell_id,
        "label": label,
        "n": len(rows),
        "n_eligible": len(eligible_rows) if eligible_rows is not None else None,
        "fill_rate": fill_rate,
        "n_games": gc["n_clusters"],
        "n_days": nd,
        "too_short": nd < 14,
        "date_min": dmin,
        "date_max": dmax,
        "hit_rate": hit,
        "mean_price": ask_m,
        "hit_minus_price": round(hit - ask_m, 5) if (hit is not None and ask_m is not None) else None,
        "mean_spread": spr_m,
        "roi_ceil": gc["mean"],
        "roi_ceil_game_ci95": gc["ci95"],
        "roi_ceil_game_p": gc["p_two"],
        "roi_ceil_date_ci95": dc["ci95"],
        "roi_ceil_date_p": dc["p_two"],
        "roi_exact": ge["mean"],
        "roi_exact_game_ci95": ge["ci95"],
    }


def summarize_diff_cell(cell_id, label, rows_a, rows_b, key_ceil, key_exact):
    all_r = rows_a + rows_b
    nights = sorted({r["night"] for r in all_r})
    nd = len(nights)
    gc = cluster_boot_diff(rows_a, rows_b, lambda r: r[key_ceil], "event_ticker")
    dc = cluster_boot_diff(rows_a, rows_b, lambda r: r[key_ceil], "night")
    ge = cluster_boot_diff(rows_a, rows_b, lambda r: r[key_exact], "event_ticker")
    return {
        "cell_id": cell_id,
        "label": label,
        "n_a": len(rows_a),
        "n_b": len(rows_b),
        "n_games": gc["n_clusters"],
        "n_days": nd,
        "too_short": nd < 14,
        "date_min": nights[0] if nights else None,
        "date_max": nights[-1] if nights else None,
        "mean_a_ceil": gc.get("mean_a"),
        "mean_b_ceil": gc.get("mean_b"),
        "diff_ceil": gc["diff"],
        "roi_ceil_game_ci95": gc["ci95"],
        "roi_ceil_game_p": gc["p_two"],
        "roi_ceil_date_ci95": dc["ci95"],
        "roi_ceil_date_p": dc["p_two"],
        "diff_exact": ge["diff"],
    }


def run_split(recs, split_name):
    sub = [r for r in recs if r["split"] == split_name]
    nba_prop = [r for r in sub if r["sport"] == "nba" and r["kind"] == "prop"]
    nba_prop_hi = [r for r in nba_prop if r["obi_yes"] >= 0.50]
    nba_prop_lo = [r for r in nba_prop if r["obi_yes"] < 0.50]
    nba_gl = [r for r in sub if r["sport"] == "nba" and r["kind"] in ("game", "line") and r["obi_yes"] >= 0.50]
    ncaab_gl = [r for r in sub if r["sport"] == "ncaab" and r["kind"] in ("game", "line") and r["obi_yes"] >= 0.50]
    nhl_prop = [r for r in sub if r["sport"] == "nhl" and r["kind"] == "prop" and r["series"] in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST")]
    nhl_prop_hi = [r for r in nhl_prop if r["obi_yes"] >= 0.50]

    def mk_filt(arr, lo=0.0):
        elig = [r for r in arr if r["maker_eligible"] and r["n_bid1"] >= lo]
        filled = [r for r in elig if r["no_filled_opt"]]
        return filled, elig

    f04, e04 = mk_filt(nba_prop_hi, 0.0)
    f05, e05 = mk_filt(nba_prop_hi, 0.70)
    f06, e06 = mk_filt(nba_prop_hi, 0.80)
    f08, e08 = mk_filt(nba_gl, 0.0)
    f10, e10 = mk_filt(ncaab_gl, 0.0)
    f12, e12 = mk_filt(nhl_prop_hi, 0.0)

    cells = [
        summarize_mean_cell("F01", "IDEA-378 NBA prop YES_OBI>=0.50 NO Taker (all)", nba_prop_hi, "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean_cell("F02", "IDEA-378 NBA prop YES_OBI>=0.50 NO Taker (no_ask>=0.70)", [r for r in nba_prop_hi if r["no_ask"] >= 0.70], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean_cell("F03", "IDEA-378 NBA prop YES_OBI>=0.50 NO Taker (no_ask>=0.80)", [r for r in nba_prop_hi if r["no_ask"] >= 0.80], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean_cell("F04", "IDEA-378 NBA prop YES_OBI>=0.50 NO Maker bid+1c (all)", f04, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", e04),
        summarize_mean_cell("F05", "IDEA-378 NBA prop YES_OBI>=0.50 NO Maker bid+1c (>=0.70)", f05, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", e05),
        summarize_mean_cell("F06", "IDEA-378 NBA prop YES_OBI>=0.50 NO Maker bid+1c (>=0.80)", f06, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", e06),
        summarize_mean_cell("F07", "Cross-mkt NBA game/line YES_OBI>=0.50 NO Taker", nba_gl, "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean_cell("F08", "Cross-mkt NBA game/line YES_OBI>=0.50 NO Maker bid+1c", f08, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", e08),
        summarize_mean_cell("F09", "Cross-mkt NCAAB game/line YES_OBI>=0.50 NO Taker", ncaab_gl, "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean_cell("F10", "Cross-mkt NCAAB game/line YES_OBI>=0.50 NO Maker bid+1c", f10, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", e10),
        summarize_mean_cell("F11", "V-378a NHL prop YES_OBI>=0.50 NO Taker (all)", nhl_prop_hi, "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean_cell("F12", "V-378a NHL prop YES_OBI>=0.50 NO Maker bid+1c (all)", f12, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", e12),
        summarize_diff_cell("F13", "V-378b NBA prop YES Taker diff (OBI>=0.50 vs <0.50, all)", nba_prop_hi, nba_prop_lo, "roi_yes_taker_ceil", "roi_yes_taker_exact"),
        summarize_diff_cell("F14", "V-378b NBA prop YES Taker diff (OBI>=0.50 vs <0.50, yes_ask>=0.80)", [r for r in nba_prop_hi if r["yes_ask"] >= 0.80], [r for r in nba_prop_lo if r["yes_ask"] >= 0.80], "roi_yes_taker_ceil", "roi_yes_taker_exact"),
        summarize_mean_cell("F15", "V-378b NBA prop YES Taker vetoed pool (OBI>=0.50, all)", nba_prop_hi, "roi_yes_taker_ceil", "roi_yes_taker_exact", "yes_ask", "y_yes"),
        summarize_mean_cell("F16", "V-378b NBA prop YES Taker vetoed pool (OBI>=0.50, yes_ask>=0.80)", [r for r in nba_prop_hi if r["yes_ask"] >= 0.80], "roi_yes_taker_ceil", "roi_yes_taker_exact", "yes_ask", "y_yes"),
    ]
    pvals = [c["roi_ceil_game_p"] for c in cells]
    bhs = bh_adjust(pvals)
    holms = holm_adjust(pvals)
    for c, bq, hq in zip(cells, bhs, holms):
        c["bh_q_game"] = bq
        c["holm_p_game"] = hq

    # Diagnostics: strict maker fill, YES veto portfolio lift (all & >=0.80), NHL per-series
    diag = {}
    f04_st = [r for r in e04 if r["no_filled_strict"]]
    diag["nba_prop_no_maker_strict_all"] = summarize_mean_cell("D01", "NBA prop NO Maker strict fill (all)", f04_st, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", e04)
    # Veto lift: portfolio (all nba_prop) vs kept (obi_yes < 0.50)
    if nba_prop and nba_prop_lo:
        all_roi = sum(r["roi_yes_taker_ceil"] for r in nba_prop) / len(nba_prop)
        kept_roi = sum(r["roi_yes_taker_ceil"] for r in nba_prop_lo) / len(nba_prop_lo)
        diag["veto_lift_all"] = {
            "n_all": len(nba_prop), "n_vetoed": len(nba_prop_hi), "n_kept": len(nba_prop_lo),
            "veto_share": round(len(nba_prop_hi) / len(nba_prop), 4),
            "roi_all_ceil": round(all_roi, 5), "roi_kept_ceil": round(kept_roi, 5),
            "lift_ceil": round(kept_roi - all_roi, 5),
        }
    p80 = [r for r in nba_prop if r["yes_ask"] >= 0.80]
    p80_lo = [r for r in p80 if r["obi_yes"] < 0.50]
    p80_hi = [r for r in p80 if r["obi_yes"] >= 0.50]
    if p80 and p80_lo:
        all80 = sum(r["roi_yes_taker_ceil"] for r in p80) / len(p80)
        kept80 = sum(r["roi_yes_taker_ceil"] for r in p80_lo) / len(p80_lo)
        diag["veto_lift_ask80"] = {
            "n_all": len(p80), "n_vetoed": len(p80_hi), "n_kept": len(p80_lo),
            "veto_share": round(len(p80_hi) / len(p80), 4),
            "roi_all_ceil": round(all80, 5), "roi_kept_ceil": round(kept80, 5),
            "lift_ceil": round(kept80 - all80, 5),
        }
    # Spread decomposition on NBA prop OBI>=0.50
    if nba_prop_hi:
        sp = sorted(r["spread"] for r in nba_prop_hi)
        diag["nba_prop_hi_spread_quantiles"] = {
            "p25": sp[len(sp)//4], "p50": sp[len(sp)//2], "p75": sp[(3*len(sp))//4],
            "mean": round(sum(sp)/len(sp), 4),
        }
    return cells, diag


def main():
    spec_sha = sha256_file(SPEC_PATH)
    settled, n_scalar = load_settlements()
    recs = load_records(settled)
    is_nights = sorted({r["night"] for r in recs if r["split"] == "IS"})
    oos_nights = sorted({r["night"] for r in recs if r["split"] == "OOS"})
    is_cells, is_diag = run_split(recs, "IS")
    oos_cells, oos_diag = run_split(recs, "OOS")

    out = {
        "exp": 315,
        "title": "IDEA-378 + V-378a + V-378b: Fade the NBA/NHL YES High-OBI Retail Bid Wall",
        "spec_sha256": spec_sha,
        "n_settled_binary": len(settled),
        "n_scalar_excluded": n_scalar,
        "n_records_total": len(recs),
        "is_window": {"date_min": is_nights[0] if is_nights else None, "date_max": is_nights[-1] if is_nights else None, "n_days": len(is_nights)},
        "oos_window": {"date_min": oos_nights[0] if oos_nights else None, "date_max": oos_nights[-1] if oos_nights else None, "n_days": len(oos_nights), "too_short": len(oos_nights) < 14},
        "n_formal_oos_cells": len(oos_cells),
        "oos_cells": oos_cells,
        "is_cells": is_cells,
        "oos_diagnostics": oos_diag,
        "is_diagnostics": is_diag,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    lines = [
        "# Exp 315 — IDEA-378 + V-378a + V-378b: Fade the NBA/NHL YES High-OBI Retail Bid Wall",
        f"- **Spec SHA-256:** `{spec_sha}`",
        f"- **IS:** {out['is_window']['date_min']}..{out['is_window']['date_max']} ({out['is_window']['n_days']} nights) | **OOS:** {out['oos_window']['date_min']}..{out['oos_window']['date_max']} ({out['oos_window']['n_days']} nights — **TOO SHORT (<14 OOS nights)**)",
        f"- **Settled binary tickers:** {len(settled)} (excluded {n_scalar} scalar/void_scalar); matched records with non-zero L1 depth: {len(recs)}",
        "",
        "## OOS Formal Family (16 cells, game-clustered 95% CI primary, BH + Holm)",
        "| Cell | Label | n | Games | Days | Hit vs Ask | Spread | Ceil ROI / Diff | Game 95% CI | Date 95% CI | Exact | p_game | BH q | Holm p |",
        "|---|---|---:|---:|---:|---|---:|---:|---|---|---:|---:|---:|---:|",
    ]
    for c in oos_cells:
        if "diff_ceil" in c:
            hv = f"{c['mean_a_ceil']:+.3f} vs {c['mean_b_ceil']:+.3f}" if c["mean_a_ceil"] is not None else "n/a"
            val = f"{c['diff_ceil']*100:+.2f}%" if c["diff_ceil"] is not None else "n/a"
            ex = f"{c['diff_exact']*100:+.2f}%" if c["diff_exact"] is not None else "n/a"
            n_s = f"{c['n_a']}/{c['n_b']}"
            sp = "-"
        else:
            hv = f"{c['hit_rate']*100:.1f}% vs {c['mean_price']*100:.1f}%" if c["hit_rate"] is not None else "n/a"
            val = f"{c['roi_ceil']*100:+.2f}%" if c["roi_ceil"] is not None else "n/a"
            ex = f"{c['roi_exact']*100:+.2f}%" if c["roi_exact"] is not None else "n/a"
            n_s = f"{c['n']}" + (f" ({c['fill_rate']*100:.0f}%)" if c["fill_rate"] is not None else "")
            sp = f"{c['mean_spread']*100:.1f}c" if c["mean_spread"] is not None else "-"
        gci = f"[{c['roi_ceil_game_ci95'][0]*100:+.2f}%, {c['roi_ceil_game_ci95'][1]*100:+.2f}%]" if c["roi_ceil_game_ci95"][0] is not None else "n/a"
        dci = f"[{c['roi_ceil_date_ci95'][0]*100:+.2f}%, {c['roi_ceil_date_ci95'][1]*100:+.2f}%]" if c["roi_ceil_date_ci95"][0] is not None else "n/a"
        lines.append(f"| {c['cell_id']} | {c['label']} | {n_s} | {c['n_games']} | {c['n_days']} | {hv} | {sp} | {val} | {gci} | {dci} | {ex} | {c['roi_ceil_game_p']} | {c['bh_q_game']} | {c['holm_p_game']} |")

    lines.append("")
    lines.append("## OOS Diagnostics")
    lines.append(f"```json\n{json.dumps(oos_diag, indent=2)}\n```")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("WROTE", OUT_JSON, OUT_MD)
    for c in oos_cells:
        if "diff_ceil" in c:
            print(f"{c['cell_id']} {c['label']}: n={c['n_a']}/{c['n_b']} diff={c['diff_ceil']} gCI={c['roi_ceil_game_ci95']} p={c['roi_ceil_game_p']} bh={c['bh_q_game']} holm={c['holm_p_game']}")
        else:
            print(f"{c['cell_id']} {c['label']}: n={c['n']} fill={c['fill_rate']} hit={c['hit_rate']} px={c['mean_price']} spr={c['mean_spread']} roi={c['roi_ceil']} gCI={c['roi_ceil_game_ci95']} p={c['roi_ceil_game_p']} bh={c['bh_q_game']} holm={c['holm_p_game']}")
    print("IS summary F01/F04/F11/F13/F15/F16:")
    for c in is_cells:
        if c["cell_id"] in ("F01", "F04", "F11", "F13", "F15", "F16"):
            print("  IS", c["cell_id"], c.get("roi_ceil", c.get("diff_ceil")), "n=", c.get("n", f"{c.get('n_a')}/{c.get('n_b')}"))
    print("OOS diag:", json.dumps(oos_diag))


if __name__ == "__main__":
    main()
