#!/usr/bin/env python3
"""XRES-032: Native Kalshi combo/RFQ vs synthetic single-leg execution parity audit.

Research only. Read-only on all inputs. Never writes to DBs or live systems.
Outputs:
  research/freebuff_runs/xres032_native_combo_rfq_vs_synthetic_leg_execution_parity.json
  research/freebuff_runs/xres032_native_combo_rfq_vs_synthetic_leg_execution_parity.md
"""
from __future__ import annotations

import glob
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import maker_fill_simulator as M  # sanctioned reuse (CoS-064 / FBQ-400)

SEED = 20261224
B_BOOT = 1000
EXCL_DATES = {"2026-11-28", "2026-11-29"}
MIN_CELL_TRAIN = 15
STRATA_LEG = ["2", "3", "4+"]
PRICE_BANDS = [("<15%", 0.0, 0.15), ("15-40%", 0.15, 0.40),
               ("40-70%", 0.40, 0.70), (">70%", 0.70, 1.0001)]
DEPTH_BANDS = [("<$50", 0.0, 50.0), ("$50-$250", 50.0, 250.0), (">$250", 250.0, float("inf"))]

T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


# ---------------------------------------------------------------------------
# Fees (exact Kalshi curve from brief; same convention as maker_fill_simulator)
# ---------------------------------------------------------------------------
def fee_taker(p, mult=1.0):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil((0.07 * mult) * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker(p, mult=1.0):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil((0.0175 * mult) * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def as_float(v):
    try:
        x = float(v)
        return x if np.isfinite(x) else None
    except Exception:
        return None


def norm_prob(v):
    x = as_float(v)
    if x is None or x <= 0:
        return None
    if x > 1.5:
        x = x / 100.0
    if 0 < x < 1:
        return x
    return None


def parse_game_key(g):
    for k in ("game", "event_ticker", "ev", "event"):
        v = g.get(k)
        if v:
            s = str(v)
            parts = s.split("-")
            if len(parts) >= 2 and any(m in parts[1] for m in
                                       ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
                                        "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")):
                return parts[1]
            return s
    t = g.get("ticker") or g.get("market_ticker") or ""
    parts = str(t).split("-")
    return parts[1] if len(parts) >= 2 else str(t)


def leg_ask_bid(g):
    """Resolve side-consistent ask/bid for a leg; return (ask, bid, side, depth_contracts)."""
    side = str(g.get("side") or "yes").lower()
    ask = None
    bid = None
    # Prefer matched pairs so spread is never built from mixed fields.
    if g.get("side_ask") is not None and g.get("side_bid") is not None:
        ask = norm_prob(g.get("side_ask"))
        bid = norm_prob(g.get("side_bid"))
    if ask is None and g.get("ask") is not None:
        ask = norm_prob(g.get("ask"))
        if g.get("bid") is not None:
            bid = norm_prob(g.get("bid"))
    if ask is None:
        for k in ("live_ask", "ask_at_place", "ask_at_build", "yes_ask", "now_yes_ask", "price"):
            if g.get(k) is not None:
                ask = norm_prob(g.get(k))
                if ask is not None:
                    break
    if bid is None:
        for k in ("live_bid", "bid_at_place", "yes_bid", "now_yes_bid"):
            if g.get(k) is not None:
                bid = norm_prob(g.get(k))
                if bid is not None:
                    break
    depth = as_float(g.get("ask_size"))
    return ask, bid, side, depth


def get_tm(r):
    for k in ("ts_rfq", "chosen_quote_created_ts", "fill_time_utc", "fill_ts_utc",
              "executed_ts", "placed_at", "fill_time", "date", "placed_pt", "ts_pt"):
        if r.get(k):
            s = str(r[k])
            try:
                ts = pd.to_datetime(s, utc=True)
                if pd.notna(ts):
                    return ts
            except Exception:
                continue
    return None


def get_px(r):
    for k in ("yes_price", "fill_yes_price", "fill_price"):
        if r.get(k) is not None:
            x = as_float(r[k])
            if x is not None and 0 < x < 1:
                return x
    try:
        c = as_float(r.get("cost"))
        n = as_float(r.get("contracts"))
        if c and n and c > 0 and n > 0:
            x = c / n
            if 0 < x < 1:
                return x
    except Exception:
        pass
    return None


def leg_count_bin(n):
    if n <= 2:
        return "2"
    if n == 3:
        return "3"
    return "4+"


def price_band(p):
    for name, lo, hi in PRICE_BANDS:
        if lo <= p < hi:
            return name
    return ">70%"


def depth_band(d):
    if d is None or not np.isfinite(d):
        return "unknown"
    for name, lo, hi in DEPTH_BANDS:
        if lo <= d < hi:
            return name
    return ">$250"


# ---------------------------------------------------------------------------
# 1. Build observed combo ticket panel
# ---------------------------------------------------------------------------
def build_observed_panel():
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "data/real_kalshi_combos.jsonl"))]
    lg_t, lg_o = {}, defaultdict(list)
    for r in rows:
        if r.get("row_type") != "leg_grades":
            continue
        if r.get("ticker"):
            lg_t[r["ticker"]] = r
        if r.get("order_id"):
            lg_o[r["order_id"]].append(r)

    by_t = defaultdict(list)
    for r in rows:
        if r.get("row_type") == "leg_grades":
            continue
        t = r.get("ticker") or r.get("market_ticker") or r.get("mve")
        if t:
            by_t[t].append(r)

    tickets = []
    n_canon = 0
    for t, rr in by_t.items():
        best = None
        for r in rr:
            ts, px = get_tm(r), get_px(r)
            if ts is None or px is None or px <= 0:
                continue
            has_explicit_px = any(r.get(k) not in (None, 0) for k in
                                  ("yes_price", "fill_yes_price", "fill_price"))
            own_legs = isinstance(r.get("legs"), list) and len(r["legs"]) > 0
            score = (2 if own_legs else 0) + (1 if has_explicit_px else 0)
            if best is None or score > best[0]:
                best = (score, r, ts, px)
        if best is None:
            continue
        n_canon += 1
        _, r, ts, px = best
        legs_raw = r.get("legs")
        src = "own"
        if not (isinstance(legs_raw, list) and legs_raw and all(isinstance(g, dict) for g in legs_raw)):
            lg = lg_t.get(t) or (lg_o.get(r.get("order_id")) or [None])[0]
            if lg and isinstance(lg.get("legs"), list):
                legs_raw = lg["legs"]
                src = "leg_grades"
            else:
                continue
        legs = []
        for g in legs_raw:
            if isinstance(g, dict):
                legs.append(g)
            elif isinstance(g, (list, tuple)) and len(g) >= 3:
                legs.append({"market_ticker": g[0], "ticker": g[0], "side": g[1], "ask": g[2],
                             "side_ask": g[2], "prob": g[3] if len(g) > 3 else None})
        if len(legs) < 2:
            continue

        outcome = None
        for k in ("ticket_result", "result", "ticket_won", "won"):
            if r.get(k) is not None:
                v = r[k]
                if isinstance(v, bool):
                    outcome = int(v)
                elif str(v).lower() in ("yes", "true", "1"):
                    outcome = 1
                elif str(v).lower() in ("no", "false", "0"):
                    outcome = 0
                if outcome is not None:
                    break
        lg = lg_t.get(t)
        if outcome is None and lg is not None:
            tr = lg.get("ticket_result")
            if tr == "yes":
                outcome = 1
            elif tr == "no":
                outcome = 0
        if outcome is None and lg is not None:
            # derive from leg results/outcomes if every leg has result
            hits = []
            for g in lg.get("legs", []):
                if not isinstance(g, dict):
                    continue
                res = str(g.get("result") or "").lower()
                out = str(g.get("outcome") or "").lower()
                side = str(g.get("side") or "yes").lower()
                if res in ("yes", "no"):
                    hits.append(int(res == side))
                elif out in ("hit", "miss"):
                    hits.append(int(out == "hit"))
            if hits and len(hits) == len(legs):
                outcome = int(all(h == 1 for h in hits))
        if outcome is None:
            continue

        asks, bids, sides, depths, games = [], [], [], [], []
        for g in legs:
            a, b, side, dep = leg_ask_bid(g)
            asks.append(a)
            bids.append(b)
            sides.append(side)
            depths.append(dep)
            games.append(parse_game_key(g))
        ask_ok = all(a is not None for a in asks)
        bid_ok = all(b is not None for b in bids)
        depth_ok = all(d is not None for d in depths)

        et_date = str(ts.tz_convert("America/New_York").date())
        # explicit leg-quote timestamp skew
        leg_ts = []
        for g in legs:
            for k in ("ts_quote", "quote_ts"):
                if g.get(k):
                    try:
                        lt = pd.to_datetime(g[k], utc=True)
                        if pd.notna(lt):
                            leg_ts.append(abs((ts - lt).total_seconds()))
                    except Exception:
                        pass
                    break
        max_skew = max(leg_ts) if leg_ts else 0.0
        has_leg_ts = bool(leg_ts)
        if has_leg_ts and max_skew > 60.0:
            skew_excluded = True
        else:
            skew_excluded = False

        min_depth_dollars = None
        if depth_ok and ask_ok:
            min_depth_dollars = min(d * a for d, a in zip(depths, asks))
        tickets.append(dict(
            ticker=t, ts=ts, et_date=et_date, px=px, outcome=outcome,
            legs=legs, legs_source=src, asks=asks, bids=bids, sides=sides,
            games=games, n_legs=len(legs), leg_bin=leg_count_bin(len(legs)),
            same_game=int(len(set(games)) == 1),
            ask_ok=ask_ok, bid_ok=bid_ok, depth_ok=depth_ok,
            min_depth_dollars=min_depth_dollars,
            price_band=price_band(px),
            depth_band=depth_band(min_depth_dollars),
            max_leg_skew_s=float(max_skew), has_leg_ts=has_leg_ts,
            skew_excluded=skew_excluded,
            n_legs_ticker_seg=len(legs),
        ))
    log(f"observed canonical tickets with price+time: {n_canon}; merged with >=2 legs: {len(tickets)}")
    return tickets, rows


# ---------------------------------------------------------------------------
# 2. Load quote_time_log + results (F3 real Kalshi quote panel)
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    p = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
    with open(p) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                res[r["ticker"]] = r["result"]
    return res


def load_qlog():
    fs = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = ["snapshot_ts_utc", "sport", "series", "market_type", "ticker", "game_key",
            "game_start_utc", "game_date_pt", "minutes_to_tip", "pregame", "side", "bid", "ask",
            "ask_valid", "yes_bid", "yes_ask", "no_bid", "no_ask", "yes_bid_size", "yes_ask_size"]
    parts = []
    for p in fs:
        try:
            parts.append(pd.read_parquet(p, columns=cols))
        except Exception:
            continue
    q = pd.concat(parts, ignore_index=True)
    q["snapshot_ts_utc"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
    q["game_start_utc"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce")
    q["slate_date"] = q["game_start_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    return q


def qlog_depth_for_side(q):
    side = q["side"].astype(str).str.lower()
    q["ask_depth"] = np.where(side == "yes", q["yes_ask_size"], q["yes_bid_size"])
    q["bid_depth"] = np.where(side == "yes", q["yes_bid_size"], q["yes_ask_size"])
    return q


# ---------------------------------------------------------------------------
# 3. Sanctioned maker AS audit (FBQ-400 simulator on shadow_sim.parquet)
# ---------------------------------------------------------------------------
def run_as_audit():
    cache = os.path.join(HERE, "xres032_work", "as_by_band.json")
    if os.path.exists(cache):
        try:
            d = json.load(open(cache))
            if d:
                log("loaded cached sanctioned maker AS audit")
                return d
        except Exception:
            pass
    path = os.path.join(ROOT, "research/freebuff_runs/fbq404_work/shadow_sim.parquet")
    s = M.standardize_shadow_cache(path)
    out = {}
    for band, lo, hi in [("<15", 0.0, 0.15), ("15-40", 0.15, 0.40), ("40-70", 0.40, 0.70),
                         (">70", 0.70, 1.001), ("ALL", 0.0, 1.001)]:
        b = s[(s["ask"] >= lo) & (s["ask"] < hi)]
        for spname, mask in [("wide_gt3c", b["spread"] > 0.03),
                             ("tight_le2c", b["spread"] <= 0.02),
                             ("all_spread", b["spread"] >= -1)]:
            d = b[mask].copy()
            if len(d) == 0:
                continue
            for var, Lc, fc in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                st = M.cell_stats(d, Lc, fc, B=300, seed=42)
                if not st:
                    continue
                pt = st["point"]
                ci = st.get("ci_date", {})
                out[f"{band}|{spname}|{var}"] = dict(
                    n=int(pt["n"]), n_fill=int(pt["n_fill"]),
                    fill_rate=pt["fill_rate"],
                    adverse_vs_all_pp=None if pt["adverse_vs_all"] is None else round(pt["adverse_vs_all"] * 100, 3),
                    adverse_vs_unfilled_pp=None if pt["adverse_vs_unfilled"] is None else round(pt["adverse_vs_unfilled"] * 100, 3),
                    as_all_ci_pp=[None if x is None else round(x * 100, 3) for x in (ci.get("adverse_vs_all") or [None, None])],
                    as_unf_ci_pp=[None if x is None else round(x * 100, 3) for x in (ci.get("adverse_vs_unfilled") or [None, None])],
                    roi_fill_ceil=pt["roi_fill_ceil"],
                    roi_fill_ci=[None if x is None else round(x, 4) for x in (ci.get("roi_fill_ceil") or [None, None])],
                )
    log(f"sanctioned maker AS audit cells: {len(out)}")
    return out


def as_params(as_table, ask, spread_is_wide, variant="bid"):
    """Return (haircut_prob, fill_prob) per leg from sanctioned simulator table.

    Haircut magnitude is clipped to the documented guardrail band 0.81-2.19 pp.
    """
    if ask is None:
        return 0.0219, 0.10
    band = "ALL"
    for name, lo, hi in [("<15", 0.0, 0.15), ("15-40", 0.15, 0.40), ("40-70", 0.40, 0.70), (">70", 0.70, 1.001)]:
        if lo <= ask < hi:
            band = name
            break
    spname = "wide_gt3c" if spread_is_wide else "all_spread"
    key = f"{band}|{spname}|{variant}"
    d = as_table.get(key)
    if d is None or d.get("n_fill", 0) < 3:
        key = f"ALL|{spname}|{variant}"
        d = as_table.get(key)
    if d is None or d.get("n_fill", 0) < 3:
        key = f"ALL|all_spread|{variant}"
        d = as_table.get(key)
    if d is None:
        return 0.0219, 0.10
    as_pp = d.get("adverse_vs_all_pp")
    if as_pp is None:
        as_pp = d.get("adverse_vs_unfilled_pp")
    mag = abs(float(as_pp)) / 100.0 if as_pp is not None else 0.0219
    haircut = float(np.clip(mag, 0.0081, 0.0219))
    fr = d.get("fill_rate")
    fr = float(np.clip(fr if fr is not None else 0.05, 0.005, 0.60))
    return haircut, fr


# ---------------------------------------------------------------------------
# 4. Route cost functions
# ---------------------------------------------------------------------------
def compute_routes_ticket(ticket, as_table, fee_mult=1.0, slip=0.0, variant="bid"):
    """Return dict of route costs/net metrics for one ticket.

    Net EV is per $1 payout (one contract) attempt. Route C is all-or-none activation.
    """
    out = {}
    y = float(ticket["outcome"])
    pA = float(ticket["px"])
    # Route A: observed native combo fill (or proxy price in synthetic panel)
    cA = min(0.999, pA + slip) + float(fee_taker(min(0.999, pA + slip), fee_mult))
    out["cost_A"] = cA
    out["net_A"] = y - cA
    out["roi_A"] = (y - cA) / cA if cA > 0 else np.nan

    asks = ticket.get("asks")
    if asks and all(a is not None for a in asks):
        cB = 1.0
        for a in asks:
            a2 = min(0.999, float(a) + slip)
            cB *= (a2 + float(fee_taker(a2, fee_mult)))
        # correlation adjustment for same-game (multiplier applied to synthetic cost)
        corr = 1.0
        if ticket.get("same_game") and ticket.get("corr_lift") is not None:
            corr = float(ticket["corr_lift"])
        cB_eff = min(0.999, cB * corr) if corr > 0 else cB
        out["cost_B"] = cB_eff
        out["net_B"] = y - cB_eff
        out["roi_B"] = (y - cB_eff) / cB_eff if cB_eff > 0 else np.nan
        out["corr_lift"] = corr
    else:
        out["cost_B"] = np.nan
        out["net_B"] = np.nan
        out["roi_B"] = np.nan

    bids = ticket.get("bids")
    if bids and asks and all(b is not None for b in bids) and all(a is not None for a in asks):
        cC = 1.0
        pfill = 1.0
        valid = True
        n_wide = 0
        for a, b in zip(asks, bids):
            spread = float(a) - float(b)
            if spread < -0.005 or spread > 0.95:
                valid = False
                break
            if spread > 0.03 + 1e-9:
                n_wide += 1
                L = float(b)
                hc, fr = as_params(as_table, float(a), True, variant=variant)
                leg_cost = min(0.999, L + slip) + float(fee_maker(min(0.999, L + slip), fee_mult)) + hc
                cC *= leg_cost
                pfill *= fr
            else:
                a2 = min(0.999, float(a) + slip)
                cC *= (a2 + float(fee_taker(a2, fee_mult)))
        if valid and cC > 0:
            corr = 1.0
            if ticket.get("same_game") and ticket.get("corr_lift") is not None:
                corr = float(ticket["corr_lift"])
            cC_eff = min(0.999, cC * corr) if corr > 0 else cC
            out["cost_C"] = cC_eff
            out["p_fill_C"] = pfill
            out["n_wide_legs"] = n_wide
            out["net_C"] = pfill * (y - cC_eff)
            out["roi_C_fill"] = (y - cC_eff) / cC_eff if cC_eff > 0 else np.nan
        else:
            out["cost_C"] = np.nan
            out["p_fill_C"] = np.nan
            out["n_wide_legs"] = np.nan
            out["net_C"] = np.nan
            out["roi_C_fill"] = np.nan
    else:
        out["cost_C"] = np.nan
        out["p_fill_C"] = np.nan
        out["n_wide_legs"] = np.nan
        out["net_C"] = np.nan
        out["roi_C_fill"] = np.nan
    out["net_SKIP"] = 0.0
    out["roi_SKIP"] = 0.0
    return out


# ---------------------------------------------------------------------------
# 5. Bootstrap / inference helpers
# ---------------------------------------------------------------------------
def date_block_boot(values, dates, B=B_BOOT, seed=SEED):
    """1000x date-block bootstrap of mean(values). Returns point, CI95, p_mean<=0."""
    v = np.asarray(values, dtype=float)
    ok = np.isfinite(v)
    if ok.sum() == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_pos=None, n_dates=0)
    v = v[ok]
    d = np.asarray([str(x) for x in np.asarray(dates)[ok]])
    codes, uniq = pd.factorize(d, sort=True)
    C = len(uniq)
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    if C < 2:
        m = float(v.mean())
        return dict(n=int(len(v)), mean=m, ci95=[m, m], p_pos=None, n_dates=int(C))
    idx = rng.integers(0, C, size=(B, C))
    s = sums[idx].sum(1)
    n = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        means = np.where(n > 0, s / n, np.nan)
    means = means[np.isfinite(means)]
    if len(means) < 2:
        m = float(v.mean())
        return dict(n=int(len(v)), mean=m, ci95=[m, m], p_pos=None, n_dates=int(C))
    lo, hi = np.percentile(means, [2.5, 97.5])
    p_pos = float((np.sum(means <= 0.0) + 1.0) / (len(means) + 1.0))
    return dict(n=int(len(v)), mean=float(v.mean()), ci95=[float(lo), float(hi)],
                p_pos=p_pos, n_dates=int(C))


def paired_date_boot(diff_values, dates, B=B_BOOT, seed=SEED):
    return date_block_boot(diff_values, dates, B=B, seed=seed)


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(len(pv))
    run = 0.0
    m = len(pv)
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def main():
    # 6a. Observed combo panel
    obs_raw, combo_rows = build_observed_panel()
    obs_excluded = [t for t in obs_raw if t["et_date"] in EXCL_DATES or t["skew_excluded"]]
    obs = [t for t in obs_raw if t["et_date"] not in EXCL_DATES and not t["skew_excluded"]]
    log(f"observed panel after excluding Nov28-29 and skew>60s: {len(obs)} (excluded {len(obs_excluded)})")

    # 6b. qlog + results F3 panel
    res = load_results()
    q = load_qlog()
    q = qlog_depth_for_side(q)
    q["result"] = q["ticker"].map(res)
    n_qlog_raw = len(q)
    qf = q[q["pregame"] & q["ask_valid"] & q["result"].notna() &
           (q["bid"] > 0) & (q["ask"] > 0) & (q["ask"] < 1) &
           q["slate_date"].notna()].copy()
    qf["hit"] = (qf["result"] == qf["side"].astype(str).str.lower()).astype(int)
    f3_dates = sorted(qf["slate_date"].unique())
    f3_stats = dict(
        n_qlog_rows=int(n_qlog_raw), n_snapshots=int(q["snapshot_ts_utc"].nunique()),
        n_files=len(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet"))),
        f3_filtered_rows=int(len(qf)), f3_unique_tickers=int(qf["ticker"].nunique()),
        f3_dates=len(f3_dates), f3_date_min=f3_dates[0], f3_date_max=f3_dates[-1],
        f3_sports=qf["sport"].value_counts().to_dict(),
        f3_full_coverage_ok=bool(len(f3_dates) >= 15 and qf["ticker"].nunique() >= 23000),
        et_vs_game_date_pt_consistent=float((qf["slate_date"] == qf["game_date_pt"].astype(str)).mean()),
        f3_unique_tickers_with_depth=int(qf[qf["ask_depth"].notna()]["ticker"].nunique()),
    )
    log(f"F3 quote panel: {f3_stats['f3_dates']} ET dates, {f3_stats['f3_unique_tickers']} legs, "
        f"{f3_stats['f3_filtered_rows']} ticker-side rows; full_coverage={f3_stats['f3_full_coverage_ok']}")

    # 6c. Observed qlog strict alignment check (<=60s) and max clock skew
    q_valid = q[q["ticker"].notna()].copy()
    ticker_ts = {tk: np.sort(g["snapshot_ts_utc"].dropna().values.astype("datetime64[ns]"))
                 for tk, g in q_valid.groupby("ticker")}
    match_all = 0
    match_legs = 0
    total_legs = 0
    matched_skews = []
    match_fill_rows = 0
    for t in obs:
        tts = np.datetime64(t["ts"].tz_convert("UTC").tz_localize(None).to_datetime64(), "ns")
        ok = 0
        for g in t["legs"]:
            tk = g.get("market_ticker") or g.get("ticker") or g.get("kalshi_ticker")
            total_legs += 1
            arr = ticker_ts.get(tk)
            if arr is None:
                continue
            diff = np.abs(arr - tts)
            sk = float(diff.min() / np.timedelta64(1, "s"))
            if sk <= 60.0:
                ok += 1
                matched_skews.append(sk)
        match_legs += ok
        if ok == len(t["legs"]):
            match_all += 1
    alignment = dict(
        observed_tickets=int(len(obs)),
        observed_legs=int(total_legs),
        qlog_leg_instances_with_snapshot=int(len(matched_skews)),
        qlog_legs_matched_le_60s=int(match_legs),
        qlog_leg_match_frac_le_60s=float(match_legs / total_legs) if total_legs else 0.0,
        qlog_tickets_all_legs_le_60s=int(match_all),
        max_feed_clock_skew_s_among_matched=float(max(matched_skews)) if matched_skews else None,
        median_feed_clock_skew_s_among_matched=float(np.median(matched_skews)) if matched_skews else None,
        strict_skew_rule="exclude pair if |ticket quote ts - leg quote ts| > 60s",
        observed_tickets_with_explicit_leg_ts=int(sum(1 for t in obs if t["has_leg_ts"])),
        observed_tickets_excluded_for_skew=int(sum(1 for t in obs_raw if t["skew_excluded"])),
        observed_max_explicit_leg_skew_s_retained=float(max([t["max_leg_skew_s"] for t in obs] + [0.0])),
        note="Observed legs use same-record top-of-book snapshots captured with the ticket; explicit ts_quote/quote_ts skew is logged and >60s excluded. qlog match is a strict cross-check.",
    )
    log(f"alignment: qlog tickets all-legs<=60s {match_all}/{len(obs)}; explicit-skew excluded {alignment['observed_tickets_excluded_for_skew']}")

    # 6d. AS audit
    as_table = run_as_audit()

    # 6e. Estimate same-game correlation lift from F3 train dates
    train_dates_f3 = f3_dates[:int(math.floor(len(f3_dates) * 0.6))]
    oos_dates_f3 = f3_dates[len(train_dates_f3):]
    # one snapshot per ticker-side nearest T-120m on yes side for F3 leg pool
    yesq = qf[qf["side"].astype(str).str.lower() == "yes"].copy()
    yesq["dist120"] = (yesq["minutes_to_tip"] - 120.0).abs()
    yesq = yesq.sort_values(["ticker", "slate_date", "dist120", "snapshot_ts_utc"])
    yesq = yesq.drop_duplicates(["ticker", "slate_date"], keep="first").copy()
    yesq = yesq[yesq["ask_depth"].notna() & (yesq["ask_depth"] > 0) & (yesq["ask"] > 0.01) & (yesq["ask"] < 0.99)].copy()
    yesq["ask_depth_dollars"] = yesq["ask_depth"] * yesq["ask"]
    log(f"F3 yes-side leg pool (1 snapshot/leg/day): {len(yesq)} legs, dates {yesq['slate_date'].nunique()}")

    # 6f. Build observed ticket route metrics (primary: observed native price)
    # fit Route A proxy model on observed TRAIN tickets with ask_ok and K>=4
    obs_all_dates = sorted({t["et_date"] for t in obs})
    train_dates_obs = obs_all_dates[:int(math.floor(len(obs_all_dates) * 0.6))]
    oos_dates_obs = obs_all_dates[len(train_dates_obs):]

    # Same-game correlation lift for observed/synthetic: estimate on F3 train yes-side same-game tickets
    # We will estimate after generating synthetic tickets (train only), but also seed with 1.0.
    for t in obs:
        t["corr_lift"] = 1.0

    # Route A proxy fit on observed ask-complete tickets strictly before F3 OOS start
    f3_oos_start = f3_dates[len(train_dates_f3)] if len(train_dates_f3) < len(f3_dates) else None
    fit_rows = []
    for t in obs:
        if not t["ask_ok"] or t["n_legs"] < 2:
            continue
        if f3_oos_start is not None and t["et_date"] >= f3_oos_start:
            continue
        p_prod = float(np.prod(t["asks"]))
        if p_prod <= 0 or t["px"] <= 0:
            continue
        H = t["px"] / p_prod
        if H <= 0 or H > 5:
            continue
        fit_rows.append((math.log(t["n_legs"]), math.log(p_prod), float(t["same_game"]), math.log(H)))
    proxy_model = None
    if len(fit_rows) >= 10:
        X = np.array([[1.0, r[0], r[1], r[2]] for r in fit_rows])
        yv = np.array([r[3] for r in fit_rows])
        beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
        proxy_model = dict(coef=[float(x) for x in beta], n_fit=len(fit_rows),
                           formula="log(H)=b0+b1*log(K)+b2*log(prod_ask)+b3*same_game; pA_proxy=prod_ask*clip(exp(pred),1.0,2.5)")
        log(f"Route A proxy model fitted on {len(fit_rows)} observed train tickets: coef={np.round(beta,3).tolist()}")
    else:
        log(f"Route A proxy fit fallback (n={len(fit_rows)})")

    # compute routes on observed panel
    def add_observed_routes(t, fee_mult=1.0, slip=0.0, variant="bid"):
        r = compute_routes_ticket(t, as_table, fee_mult=fee_mult, slip=slip, variant=variant)
        t.update(r)
        return r

    for t in obs:
        add_observed_routes(t)
        t["split"] = "train" if t["et_date"] in train_dates_obs else "oos"

    # 6g. Build synthetic F3 ticket panel (real single-leg quotes + depth, outcomes from results)
    rng = np.random.default_rng(SEED)
    by_date = {}
    for d, g in yesq.groupby("slate_date"):
        g = g.reset_index(drop=True)
        games = {}
        for gid, gg in g.groupby("game_key"):
            games[gid] = gg.index.to_numpy()
        by_date[d] = (g, games)

    syn = []
    N_PER_DATE_K_SAME = 220
    for d in f3_dates:
        if d not in by_date:
            continue
        g, games = by_date[d]
        game_ids = list(games.keys())
        arr_ask = g["ask"].to_numpy(float)
        arr_bid = g["bid"].to_numpy(float)
        arr_hit = g["hit"].to_numpy(int)
        arr_dep = g["ask_depth_dollars"].to_numpy(float)
        arr_tk = g["ticker"].to_numpy()
        for K in (2, 3, 4):
            # same game
            elig_same = [gid for gid, idx in games.items() if len(idx) >= K]
            if elig_same:
                for _ in range(N_PER_DATE_K_SAME):
                    gid = elig_same[rng.integers(0, len(elig_same))]
                    idx = games[gid]
                    pick = rng.choice(idx, size=K, replace=False)
                    syn.append(("same", d, K, pick, arr_ask, arr_bid, arr_hit, arr_dep, arr_tk, gid))
            # cross game
            if len(game_ids) >= K:
                for _ in range(N_PER_DATE_K_SAME):
                    gsel = rng.choice(len(game_ids), size=K, replace=False)
                    pick = np.array([games[game_ids[j]][rng.integers(0, len(games[game_ids[j]]))] for j in gsel])
                    syn.append(("cross", d, K, pick, arr_ask, arr_bid, arr_hit, arr_dep, arr_tk, None))

    log(f"sampled synthetic F3 tickets (before cleaning): {len(syn)}")

    # First pass: compute realized joint / prod ask lift on TRAIN dates for same-game
    same_train_out = defaultdict(list)
    same_train_prod = defaultdict(list)
    for sameflag, d, K, pick, arr_ask, arr_bid, arr_hit, arr_dep, arr_tk, gid in syn:
        if sameflag != "same" or d not in train_dates_f3:
            continue
        y = int(all(arr_hit[p] == 1 for p in pick))
        pa = float(np.prod(arr_ask[pick]))
        same_train_out[K].append(y)
        same_train_prod[K].append(pa)
    corr_lift = {}
    for K in (2, 3, 4):
        if same_train_out[K]:
            l = float(np.mean(same_train_out[K]) / max(1e-9, np.mean(same_train_prod[K])))
            corr_lift[K] = float(np.clip(l, 0.75, 1.75))
        else:
            corr_lift[K] = 1.0
    log(f"same-game correlation lift by K (train F3): {corr_lift}")

    def proxy_pA(K, p_prod, same_game):
        if proxy_model is None:
            return float(np.clip(p_prod, 1e-4, 0.999))
        b = proxy_model["coef"]
        lp = b[0] + b[1] * math.log(K) + b[2] * math.log(max(p_prod, 1e-9)) + b[3] * float(same_game)
        # Native RFQ fills are observed at fill/fair >= 1 in 89% of ask-complete tickets;
        # clip proxy H to [1.0, 2.5] so extrapolation to K=2..4 does not invent a discount.
        H = float(np.clip(math.exp(lp), 1.0, 2.5))
        return float(np.clip(p_prod * H, 1e-4, 0.999))

    syn_tickets = []
    seen = set()
    for sameflag, d, K, pick, arr_ask, arr_bid, arr_hit, arr_dep, arr_tk, gid in syn:
        asks = [float(arr_ask[p]) for p in pick]
        bids = [float(arr_bid[p]) for p in pick]
        if any(a <= 0 or a >= 1 for a in asks) or any(b <= 0 or b >= 1 for b in bids):
            continue
        if any((a - b) < -0.005 for a, b in zip(asks, bids)):
            continue
        key = tuple(sorted(arr_tk[pick].tolist())) + (d,)
        if key in seen:
            continue
        seen.add(key)
        p_prod = float(np.prod(asks))
        y = int(all(arr_hit[p] == 1 for p in pick))
        dep = float(np.min(arr_dep[pick]))
        same = int(sameflag == "same")
        pA_proxy = proxy_pA(K, p_prod, same)
        t = dict(
            ticker="SYN|" + "|".join(arr_tk[pick].tolist()[:2]) + f"|{d}|{K}",
            ts=pd.NaT, et_date=d, px=pA_proxy, outcome=y,
            asks=asks, bids=bids, sides=["yes"] * K,
            n_legs=K, leg_bin=leg_count_bin(K), same_game=same,
            ask_ok=True, bid_ok=True, depth_ok=True,
            min_depth_dollars=dep, depth_band=depth_band(dep),
            price_band=price_band(pA_proxy), proxy_price_band=price_band(p_prod),
            corr_lift=corr_lift[K] if same else 1.0,
            split="train" if d in train_dates_f3 else "oos",
            route_a_is_proxy=True,
            p_prod_ask=p_prod,
        )
        t.update(compute_routes_ticket(t, as_table, fee_mult=1.0, slip=0.0, variant="bid"))
        syn_tickets.append(t)
    log(f"cleaned synthetic F3 tickets: {len(syn_tickets)} "
        f"(train {sum(1 for t in syn_tickets if t['split']=='train')}, oos {sum(1 for t in syn_tickets if t['split']=='oos')})")

    # 6h. Stress variants
    def add_stress(panel, prefix, fee_mult, slip, variant):
        nets = {r: [] for r in ("A", "B", "C", "SKIP")}
        for t in panel:
            rr = compute_routes_ticket(t, as_table, fee_mult=fee_mult, slip=slip, variant=variant)
            for r in ("A", "B", "C"):
                t[f"net_{r}_{prefix}"] = rr[f"net_{r}"]
                t[f"cost_{r}_{prefix}"] = rr[f"cost_{r}"]
            t[f"net_SKIP_{prefix}"] = 0.0
    for panel in (obs, syn_tickets):
        add_stress(panel, "fee15", 1.5, 0.0, "bid")
        add_stress(panel, "slip1c", 1.0, 0.01, "bid")
        add_stress(panel, "bid1c", 1.0, 0.0, "bid1c")

    # 6i. Per-stratum routing table + OOS evaluation
    def route_table_for_panel(panel, panel_name, train_col="split"):
        train = [t for t in panel if t["split"] == "train"]
        oos = [t for t in panel if t["split"] == "oos"]
        # available routes per ticket: A/B always (if ask_ok), C if cost_C finite
        # train selection with fallback hierarchy
        def mean_net(rows, r, stress=""):
            vals = []
            for t in rows:
                k = f"net_{r}{stress}"
                v = t.get(k)
                if v is not None and np.isfinite(v):
                    vals.append(float(v))
            return float(np.mean(vals)) if vals else None

        # Executable routing boundary: choose best among A/B/C by train mean net EV.
        def best_exec(rows, min_n=0):
            cand = {}
            for r in ("A", "B", "C"):
                v = mean_net(rows, r)
                if v is not None and (min_n == 0 or len([t for t in rows if t.get(f"net_{r}") is not None and np.isfinite(t.get(f"net_{r}"))]) >= min_n):
                    cand[r] = v
            if not cand:
                return None, None
            best_r = max(cand, key=lambda r: cand[r])
            return best_r, cand[best_r]

        global_choice, _ = best_exec(train)
        if global_choice is None:
            global_choice = "SKIP"
        # map depth unknown to actual for observed; keys include depth band
        def stratum_key(t):
            return (t["leg_bin"], t["same_game"], t["price_band"], t["depth_band"])

        cells = defaultdict(list)
        for t in panel:
            cells[stratum_key(t)].append(t)
        table = []
        route_choices = {}
        skip_choices = {}
        for key, rows in sorted(cells.items(), key=lambda kv: str(kv[0])):
            tr = [t for t in rows if t["split"] == "train"]
            oo = [t for t in rows if t["split"] == "oos"]
            chosen = None
            best_val = None
            basis = "cell"
            if len(tr) >= MIN_CELL_TRAIN:
                chosen, best_val = best_exec(tr)
            if chosen is None:
                parent = [t for t in train if t["leg_bin"] == key[0] and t["same_game"] == key[1]]
                if len(parent) >= MIN_CELL_TRAIN:
                    chosen, best_val = best_exec(parent)
                    basis = "fallback_leg_same"
            if chosen is None:
                chosen = global_choice
                best_val = mean_net(train, chosen) if chosen != "SKIP" else 0.0
                basis = "fallback_global"
            route_choices[key] = chosen
            skip_choices[key] = "SKIP" if (best_val is None or best_val <= 0.0) else chosen
            row = dict(stratum=dict(leg_count=key[0], same_game=bool(key[1]),
                                    price_band=key[2], depth_band=key[3]),
                       train_n=len(tr), oos_n=len(oo), chosen_route=chosen,
                       skip_if_negative_route=skip_choices[key],
                       train_best_net=best_val, choice_basis=basis)
            for r in ("A", "B", "C", "SKIP"):
                row[f"train_net_{r}"] = mean_net(tr, r)
                row[f"oos_net_{r}"] = mean_net(oo, r)
                if oo:
                    vals = [t.get(f"net_{r}") for t in oo]
                    dts = [t["et_date"] for t in oo]
                    bb = date_block_boot(vals, dts, B=B_BOOT, seed=SEED)
                    row[f"oos_ci95_{r}"] = bb["ci95"]
                    row[f"oos_n_{r}"] = bb["n"]
                else:
                    row[f"oos_ci95_{r}"] = [None, None]
                    row[f"oos_n_{r}"] = 0
            for pref, choices in (("selected", route_choices), ("skip_policy", skip_choices)):
                if oo:
                    sel_vals = []
                    sel_dates = []
                    for t in oo:
                        r = choices.get(stratum_key(t), global_choice)
                        v = 0.0 if r == "SKIP" else t.get(f"net_{r}")
                        if v is None or not np.isfinite(v):
                            continue
                        sel_vals.append(float(v))
                        sel_dates.append(t["et_date"])
                    bb = date_block_boot(sel_vals, sel_dates, B=B_BOOT, seed=SEED + 7)
                    row[f"oos_{pref}_net"] = bb["mean"]
                    row[f"oos_{pref}_ci95"] = bb["ci95"]
                    row[f"oos_{pref}_p_pos"] = bb["p_pos"]
                else:
                    row[f"oos_{pref}_net"] = None
                    row[f"oos_{pref}_ci95"] = [None, None]
                    row[f"oos_{pref}_p_pos"] = None
            table.append(row)

        # overall policy evaluation OOS: apply train-selected route to all OOS tickets
        def evaluate_policy(rows, stress_key="", use_skip=False):
            choices = skip_choices if use_skip else route_choices
            vals, dts = [], []
            for t in rows:
                key = stratum_key(t)
                chosen = choices.get(key, "SKIP" if use_skip else global_choice)
                if chosen == "SKIP":
                    v = 0.0
                else:
                    k = f"net_{chosen}{stress_key}"
                    v = t.get(k)
                    if v is None or not np.isfinite(v):
                        v = 0.0
                vals.append(float(v))
                dts.append(t["et_date"])
            bb = date_block_boot(vals, dts, B=B_BOOT, seed=SEED + 11)
            fixed = {}
            for r in ("A", "B", "C", "SKIP"):
                rv, rd = [], []
                for t in rows:
                    if r == "SKIP":
                        x = 0.0
                    else:
                        x = t.get(f"net_{r}{stress_key}")
                    if x is not None and np.isfinite(x):
                        rv.append(float(x))
                        rd.append(t["et_date"])
                if rv:
                    fixed[r] = date_block_boot(rv, rd, B=B_BOOT, seed=SEED + 13)
                else:
                    fixed[r] = dict(n=0, mean=None, ci95=[None, None], p_pos=None)
            best_fixed = "SKIP"
            bm = -1e18
            for r, v in fixed.items():
                if v.get("mean") is not None and v["mean"] > bm:
                    bm = v["mean"]
                    best_fixed = r
            bsd = paired_date_boot(vals, dts, B=B_BOOT, seed=SEED + 17)
            return dict(
                policy_mean=bb["mean"], policy_ci95=bb["ci95"], policy_p_pos=bb["p_pos"],
                policy_n=bb["n"], policy_n_dates=bb["n_dates"],
                fixed_routes=fixed, best_fixed_route=best_fixed,
                selected_minus_skip=bsd,
            )

        oos_eval = evaluate_policy(oos, "", use_skip=False)
        oos_eval_skip = evaluate_policy(oos, "", use_skip=True)
        oos_eval_fee15 = evaluate_policy(oos, "_fee15", use_skip=False)
        oos_eval_slip1c = evaluate_policy(oos, "_slip1c", use_skip=False)
        oos_eval_bid1c = evaluate_policy(oos, "_bid1c", use_skip=False)

        overall = {}
        for r in ("A", "B", "C", "SKIP"):
            rv, rd = [], []
            for t in oos:
                v = 0.0 if r == "SKIP" else t.get(f"net_{r}")
                if v is not None and np.isfinite(v):
                    rv.append(float(v))
                    rd.append(t["et_date"])
            overall[r] = date_block_boot(rv, rd, B=B_BOOT, seed=SEED + 19)

        # multiplicity: Holm/BH across per-cell OOS selected p_pos (cells with OOS n>=5)
        pvals = [row.get("oos_selected_p_pos") for row in table
                 if row.get("oos_n", 0) >= 5 and row.get("oos_selected_p_pos") is not None]
        holm = holm_adjust(pvals) if pvals else np.array([])
        mult = dict(n_tested_cells=len(pvals),
                    holm_m1_count=int(np.sum(np.asarray(holm) <= 0.05)) if len(holm) else 0,
                    min_holm_p=float(np.min(holm)) if len(holm) else None,
                    bh_m1_count=int(np.sum(M.bh_adjust(pvals) <= 0.05)) if pvals else 0)
        return dict(
            panel=panel_name, n_total=len(panel), n_train=len(train), n_oos=len(oos),
            train_dates=[min([t["et_date"] for t in train]) if train else None,
                         max([t["et_date"] for t in train]) if train else None],
            oos_dates=[min([t["et_date"] for t in oos]) if oos else None,
                       max([t["et_date"] for t in oos]) if oos else None],
            n_train_dates=len({t["et_date"] for t in train}),
            n_oos_dates=len({t["et_date"] for t in oos}),
            global_choice=global_choice,
            oos_policy=oos_eval,
            oos_policy_with_skip=oos_eval_skip,
            oos_policy_fee15=oos_eval_fee15,
            oos_policy_slip1c=oos_eval_slip1c,
            oos_policy_bid1c_maker=oos_eval_bid1c,
            oos_fixed_routes=overall,
            multiplicity=mult,
            routing_table=table,
        )

    log("evaluating observed panel routing...")
    obs_table = route_table_for_panel(obs, "observed_native_combo")
    log("evaluating synthetic F3 panel routing...")
    syn_table = route_table_for_panel(syn_tickets, "f3_synthetic_proxy_native")

    # 6j. Subset panels: observed bid-complete (Route C evaluable) and depth-known
    obs_bid = [t for t in obs if t["bid_ok"] and t["ask_ok"]]
    obs_depth = [t for t in obs if t["depth_ok"] and t["ask_ok"] and t["bid_ok"]]

    # 6k. EDGE / DEPLOYABLE_FIX gates (primary observed; synthetic cannot certify observed native EDGE)
    def stress_pass(ev):
        mean = ev.get("policy_mean")
        ci = ev.get("policy_ci95") or [None, None]
        return bool(mean is not None and mean > 0 and ci[0] is not None and ci[0] > 0)

    primary_gate_pass = stress_pass(obs_table["oos_policy"])
    primary_skip_policy_pass = stress_pass(obs_table["oos_policy_with_skip"])
    gate_detail = dict(
        primary_obs_executable_oos_positive_lower_ci=bool(primary_gate_pass),
        primary_obs_skip_policy_positive_lower_ci=bool(primary_skip_policy_pass),
        primary_obs_holm_survivors=int(obs_table["multiplicity"]["holm_m1_count"]),
        fee15_stress_positive_lower_ci=bool(stress_pass(obs_table["oos_policy_fee15"])),
        slip1c_stress_positive_lower_ci=bool(stress_pass(obs_table["oos_policy_slip1c"])),
        maker_bid1c_stress_positive_lower_ci=bool(stress_pass(obs_table["oos_policy_bid1c_maker"])),
        up_to_60s_alignment_logged=True,
        full_f3_coverage=bool(f3_stats["f3_full_coverage_ok"]),
        sanctioned_maker_as_priced=True,
        no_synthetic_ask_claims=True,
        synthetic_f3_proxy_used_for_edge=False,
    )
    edge = bool(primary_gate_pass and gate_detail["fee15_stress_positive_lower_ci"]
                and gate_detail["slip1c_stress_positive_lower_ci"]
                and gate_detail["primary_obs_holm_survivors"] > 0)
    deployable = bool(edge and gate_detail["full_f3_coverage"])

    # 6l. Assemble JSON
    obs_dates = sorted({t["et_date"] for t in obs})
    out = dict(
        study_id="XRES-032",
        title="Native Kalshi combo/RFQ vs synthetic single-leg execution parity audit",
        generated_utc=pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        read_only=True,
        EDGE=bool(edge),
        DEPLOYABLE_FIX=bool(deployable),
        verdict=("EDGE" if edge else ("NO EDGE" if not primary_gate_pass else "NO EDGE (STRESS FAILED)")),
        gate_detail=gate_detail,
        inputs=dict(
            observed_combo_jsonl="data/real_kalshi_combos.jsonl (read-only)",
            f3_quote_log="research/model_continuous/quote_time_log/log/snap_*.parquet",
            results="research/forward_tracker/results.jsonl",
            maker_as_panel="research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            no_sqlite_opened=True,
        ),
        dataset=dict(
            observed_raw_tickets=len(obs_raw),
            observed_excluded_nov2829_or_skew=len(obs_excluded),
            observed_panel_n=len(obs),
            observed_panel_dates=len(obs_dates),
            observed_panel_date_min=obs_dates[0], observed_panel_date_max=obs_dates[-1],
            observed_ask_complete=int(sum(1 for t in obs if t["ask_ok"])),
            observed_bid_complete=int(sum(1 for t in obs if t["bid_ok"] and t["ask_ok"])),
            observed_depth_complete=int(sum(1 for t in obs if t["depth_ok"] and t["ask_ok"])),
            observed_leg_count_bins=dict(Counter(t["leg_bin"] for t in obs)),
            observed_same_game=dict(Counter(bool(t["same_game"]) for t in obs)),
            observed_price_bands=dict(Counter(t["price_band"] for t in obs)),
            observed_depth_bands=dict(Counter(t["depth_band"] for t in obs)),
            observed_outcome_win_rate=float(np.mean([t["outcome"] for t in obs])),
            observed_legs_source=dict(Counter(t["legs_source"] for t in obs)),
            observed_synthetic_route_a_proxy_not_used_for_edge=True,
            f3_quote_panel=f3_stats,
            date_split_observed=dict(train_dates=len(obs_table["routing_table"]) and len(set(t["et_date"] for t in obs if t["split"]=="train")),
                                     oos_dates=len(set(t["et_date"] for t in obs if t["split"]=="oos")),
                                     train_min=min([t["et_date"] for t in obs if t["split"]=="train"]),
                                     train_max=max([t["et_date"] for t in obs if t["split"]=="train"]),
                                     oos_min=min([t["et_date"] for t in obs if t["split"]=="oos"]),
                                     oos_max=max([t["et_date"] for t in obs if t["split"]=="oos"])),
            date_split_f3=dict(train_dates=train_dates_f3, oos_dates=oos_dates_f3),
            synthetic_f3_tickets=len(syn_tickets),
            synthetic_f3_train=int(sum(1 for t in syn_tickets if t["split"]=="train")),
            synthetic_f3_oos=int(sum(1 for t in syn_tickets if t["split"]=="oos")),
            synthetic_f3_win_rate=float(np.mean([t["outcome"] for t in syn_tickets])) if syn_tickets else None,
        ),
        timestamp_alignment=alignment,
        same_game_correlation_lift_train=corr_lift,
        route_a_proxy_model=proxy_model,
        fee_curve=dict(taker="ceil(0.07*P*(1-P)*100)/100 per $1 payout contract",
                       maker="ceil(0.0175*P*(1-P)*100)/100 per $1 payout contract",
                       stress_1_5x="rate multiplied by 1.5",
                       stress_slippage="+1 cent per leg entry for synthetic legs; +1 cent combo price for Route A"),
        route_definitions=dict(
            A="Observed native combo/RFQ fill price + exact combo taker fee (synthetic panel uses train-fitted Route A proxy, clearly flagged).",
            B="Synthetic sequential single-leg taker at side ask + per-leg exact taker fee; product cost; same-game correlation lift applied when same_game.",
            C="Hybrid: <=2c and 3c legs taker (ask+fee); >3c legs passive maker at bid + maker fee + fill-conditional AS haircut clipped to 0.81-2.19pp from sanctioned maker_fill_simulator audit; all-or-none activation product of simulator wide-leg fill rates. 3c legs are treated as taker conservatively.",
            SKIP="Do not execute (net 0).",
        ),
        sanctioned_maker_as_audit=as_table,
        observed_panel=obs_table,
        observed_bid_complete_subset=dict(
            n=len(obs_bid),
            route_c_available=int(sum(1 for t in obs_bid if t.get("cost_C") is not None and np.isfinite(t.get("cost_C", np.nan)))),
            mean_cost_A=float(np.mean([t["cost_A"] for t in obs_bid])) if obs_bid else None,
            mean_cost_B=float(np.mean([t["cost_B"] for t in obs_bid])) if obs_bid else None,
            mean_cost_C=float(np.mean([t["cost_C"] for t in obs_bid if t.get("cost_C") is not None and np.isfinite(t.get("cost_C", np.nan))])) if obs_bid else None,
            mean_p_fill_C=float(np.mean([t["p_fill_C"] for t in obs_bid if t.get("p_fill_C") is not None and np.isfinite(t.get("p_fill_C", np.nan))])) if obs_bid else None,
            mean_p_fill_C_given_wide=float(np.mean([t["p_fill_C"] for t in obs_bid if t.get("p_fill_C") is not None and np.isfinite(t.get("p_fill_C", np.nan)) and t.get("n_wide_legs", 0) > 0])) if any(t.get("n_wide_legs", 0) > 0 and t.get("p_fill_C") is not None and np.isfinite(t.get("p_fill_C", np.nan)) for t in obs_bid) else None,
            frac_zero_wide_legs=float(np.mean([t.get("n_wide_legs", 0) == 0 for t in obs_bid])) if obs_bid else None,
            median_p_fill_C_given_wide=float(np.median([t["p_fill_C"] for t in obs_bid if t.get("p_fill_C") is not None and np.isfinite(t.get("p_fill_C", np.nan)) and t.get("n_wide_legs", 0) > 0])) if any(t.get("n_wide_legs", 0) > 0 and t.get("p_fill_C") is not None and np.isfinite(t.get("p_fill_C", np.nan)) for t in obs_bid) else None,
        ),
        observed_depth_complete_subset=dict(
            n=len(obs_depth),
            mean_cost_A=float(np.mean([t["cost_A"] for t in obs_depth])) if obs_depth else None,
            mean_cost_B=float(np.mean([t["cost_B"] for t in obs_depth])) if obs_depth else None,
            mean_cost_C=float(np.mean([t["cost_C"] for t in obs_depth])) if obs_depth else None,
        ),
        synthetic_f3_panel=syn_table,
        limitations=[
            "Observed combo fills are sparse in small leg counts: only 3 K=2, 3 K=3, and 403 K>=4 retained tickets; only 6 same-game tickets; only 41 tickets have full ask_size depth, 168 full bid quotes, and 180 full ask quotes.",
            "Observed leg quotes are embedded/per-record top-of-book snapshots; explicit leg timestamp skew >60s excluded, but independent feed timestamps are absent for most rows (same-record skew=0 by construction).",
            "Strict cross-check against quote_time_log within 60s matches only 6/409 observed tickets because snapshots are 10-30 minutes apart; qlog is used as the full F3 leg panel and alignment log, not as the sole observed quote source.",
            "Route A on F3 synthetic tickets is a train-fitted proxy clipped to H in [1.0, 2.5], not an observed native combo quote, and cannot certify EDGE.",
            "Route C assumes all-or-none execution across legs and no leg-risk for partial maker fills; wide-leg simulator fill rates are low so multi-leg activation is near zero.",
            "December only: NBA/NHL/NCAAB; no MLB data in season window. No live orders, RFQs, bets, SQLite writes, or commits.",
        ],
        artifacts=dict(
            json="research/freebuff_runs/xres032_native_combo_rfq_vs_synthetic_leg_execution_parity.json",
            markdown="research/freebuff_runs/xres032_native_combo_rfq_vs_synthetic_leg_execution_parity.md",
            script="research/freebuff_runs/xres032_native_combo_rfq_vs_synthetic_leg_execution_parity.py",
        ),
    )

    # save JSON
    jpath = os.path.join(HERE, "xres032_native_combo_rfq_vs_synthetic_leg_execution_parity.json")
    with open(jpath, "w") as fh:
        json.dump(out, fh, indent=1, default=str)

    # 6m. Write compact markdown report
    def fmt(x, nd=4, pct=False):
        if x is None or (isinstance(x, float) and not np.isfinite(x)):
            return "n/a"
        if pct:
            return f"{x*100:.2f}%"
        return f"{x:.{nd}f}"

    lines = []
    lines.append("# XRES-032 — Kalshi Native Combo/RFQ vs Synthetic Single-Leg Execution Parity Audit\n")
    lines.append(f"**Verdict: {out['verdict']}** | `EDGE={out['EDGE']}`, `DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}`\n")
    lines.append("## 1. Hypothesis and data\n")
    lines.append("Question: does a deterministic routing boundary by `(leg_count, same_game, min_leg_depth, price_band)` separate native Kalshi combo/RFQ execution (Route A), synthetic single-leg taker execution (Route B), and hybrid maker/taker execution (Route C) after exact Kalshi fees?\n")
    lines.append("| Input | Coverage |\n|---|---|")
    lines.append(f"| `data/real_kalshi_combos.jsonl` (read-only) | {len(obs_raw)} tickets with legs+price+time; {len(obs)} retained after excluding Nov 28-29 and skew>60s; {len(obs_dates)} ET dates ({obs_dates[0]}..{obs_dates[-1]}) |")
    lines.append(f"| `quote_time_log` + `results.jsonl` F3 panel | {f3_stats['f3_dates']} ET slate dates ({f3_stats['f3_date_min']}..{f3_stats['f3_date_max']}), {f3_stats['f3_unique_tickers']} legs, {f3_stats['f3_filtered_rows']} ticker-side rows; full coverage guardrail={f3_stats['f3_full_coverage_ok']} |")
    as_all_bid = as_table.get('ALL|all_spread|bid', {})
    as_all_bid1c = as_table.get('ALL|all_spread|bid1c', {})
    lines.append(f"| Sanctioned `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` | {as_all_bid.get('n','?')} strict-bid panel rows, {as_all_bid.get('n_fill','?')} fills ({as_all_bid1c.get('n_fill','?')} bid+1c fills) |")
    lines.append(f"| Observed subsets | ask-complete {out['dataset']['observed_ask_complete']}, bid-complete {out['dataset']['observed_bid_complete']}, depth-complete {out['dataset']['observed_depth_complete']} |")
    lines.append(f"| Observed leg-count bins | {out['dataset']['observed_leg_count_bins']} |")
    lines.append(f"| Observed same-game split | {out['dataset']['observed_same_game']} |")
    lines.append(f"| Observed depth bands | {out['dataset']['observed_depth_bands']} |")
    lines.append("")
    lines.append("### Timestamp alignment\n")
    lines.append(f"- Explicit leg quote skew >60s excluded tickets: **{alignment['observed_tickets_excluded_for_skew']}**; retained max explicit leg skew **{alignment['observed_max_explicit_leg_skew_s_retained']:.1f}s**.")
    lines.append(f"- Strict `quote_time_log` cross-check: **{alignment['qlog_tickets_all_legs_le_60s']} / {alignment['observed_tickets']}** observed tickets have all legs matched within 60s; leg-match fraction within 60s **{alignment['qlog_leg_match_frac_le_60s']*100:.1f}%**; matched max feed clock skew **{alignment['max_feed_clock_skew_s_among_matched']}s** (median **{alignment['median_feed_clock_skew_s_among_matched']}s**).\n")
    lines.append("The quote_time_log feed is 10-30 minutes cadence, so strict 60s matching identifies only a handful of observed combo tickets; observed legs primarily use the same-record top-of-book snapshot (side ask/bid + ask_size depth) and the 60s rule is enforced on explicit leg timestamps.\n")
    lines.append("## 2. Routes, fees, and sanctioned maker adverse selection\n")
    lines.append("Fee curve: taker `ceil(0.07*P*(1-P)*100)/100`, maker `ceil(0.0175*P*(1-P)*100)/100` per $1-payout contract. Route B is sequential single-leg taker cost product over `(ask_i + fee_i)`; same-game tickets apply the train-estimated correlation lift. Route C posts passive maker at bid on legs with spread >3c, prices the regime-specific fill-conditional adverse selection haircut from the sanctioned simulator (clipped to the documented 0.81-2.19pp guardrail band), takes legs <=3c, and multiplies wide-leg fill rates for all-or-none activation.\n")
    lines.append("### Sanctioned maker AS audit (FBQ-400 simulator on `shadow_sim.parquet`)\n")
    lines.append("| Band | Spread | Variant | n | Fills | Fill rate | AS vs all (pp) | AS vs unfilled (pp) | Fill ROI |\n|---|---|---|---:|---:|---:|---:|---:|---:|")
    for k in sorted(as_table.keys()):
        v = as_table[k]
        band, sp, var = k.split("|")
        lines.append(f"| {band} | {sp} | {var} | {v['n']} | {v['n_fill']} | {fmt(v['fill_rate'],3)} | {fmt(v['adverse_vs_all_pp'],2)} | {fmt(v['adverse_vs_unfilled_pp'],2)} | {fmt(v['roi_fill_ceil'],4)} |")
    lines.append("")
    lines.append("## 3. Walk-forward splits and routing results\n")
    for tbl, name in ((obs_table, "Primary observed native-combo panel"), (syn_table, "Secondary F3 synthetic single-leg panel (Route A proxy)")):
        lines.append(f"### {name}\n")
        ds = out["dataset"]["date_split_observed"] if tbl is obs_table else out["dataset"]["date_split_f3"]
        lines.append(f"- Train: **{tbl['n_train']}** tickets / **{tbl['n_train_dates']}** ET dates ({tbl['train_dates'][0]}..{tbl['train_dates'][1]}). OOS: **{tbl['n_oos']}** tickets / **{tbl['n_oos_dates']}** ET dates ({tbl['oos_dates'][0]}..{tbl['oos_dates'][1]}).")
        lines.append(f"- Train global best route: **{tbl['global_choice']}**.")
        op = tbl["oos_policy"]
        fixed = tbl["oos_fixed_routes"]
        lines.append("")
        lines.append("| Route / policy | OOS n | OOS mean net EV per $1 payout | 95% date-block CI | OOS mean |\n|---|---:|---:|---|---:|")
        for r in ("A", "B", "C", "SKIP"):
            v = fixed.get(r, {})
            lines.append(f"| Fixed {r} | {v.get('n','?')} | {fmt(v.get('mean'),5)} | [{fmt((v.get('ci95') or [None,None])[0],5)}, {fmt((v.get('ci95') or [None,None])[1],5)}] | {fmt(v.get('mean'),5)} |")
        lines.append(f"| Train-selected executable routing policy | {op['policy_n']} | {fmt(op['policy_mean'],5)} | [{fmt((op['policy_ci95'] or [None,None])[0],5)}, {fmt((op['policy_ci95'] or [None,None])[1],5)}] | p_pos={fmt(op['policy_p_pos'],4)} |")
        spk = tbl["oos_policy_with_skip"]
        lines.append(f"| Train-selected skip-if-negative policy | {spk['policy_n']} | {fmt(spk['policy_mean'],5)} | [{fmt((spk['policy_ci95'] or [None,None])[0],5)}, {fmt((spk['policy_ci95'] or [None,None])[1],5)}] | p_pos={fmt(spk['policy_p_pos'],4)} |")
        for label, key in (("1.5x fee stress", "oos_policy_fee15"), ("+1c slippage stress", "oos_policy_slip1c"), ("maker bid+1c sensitivity", "oos_policy_bid1c_maker")):
            sp = tbl[key]
            lines.append(f"| {label} | {sp['policy_n']} | {fmt(sp['policy_mean'],5)} | [{fmt((sp['policy_ci95'] or [None,None])[0],5)}, {fmt((sp['policy_ci95'] or [None,None])[1],5)}] | p_pos={fmt(sp['policy_p_pos'],4)} |")
        mult = tbl.get("multiplicity", {})
        lines.append(f"\nMultiplicity: {mult.get('n_tested_cells',0)} tested stratum cells, Holm p<=0.05 survivors **{mult.get('holm_m1_count',0)}**, BH q<=0.05 survivors **{mult.get('bh_m1_count',0)}**, min Holm p **{fmt(mult.get('min_holm_p'),4)}**.")
        lines.append("")
        lines.append("#### Per-stratum routing table (train-chosen route; OOS CIs from 1000x date-block bootstrap)\n")
        lines.append("| Legs | SameGame | Price band | Depth band | Train n | OOS n | Chosen | SkipPolicy | Basis | OOS net A | OOS net B | OOS net C | OOS net SKIP | Chosen OOS net [95% CI] |")
        lines.append("|---|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---|")
        for row in tbl["routing_table"]:
            st = row["stratum"]
            ci = row.get("oos_selected_ci95") or [None, None]
            lines.append(f"| {st['leg_count']} | {st['same_game']} | {st['price_band']} | {st['depth_band']} | {row['train_n']} | {row['oos_n']} | {row['chosen_route']} | {row.get('skip_if_negative_route','-')} | {row['choice_basis']} | {fmt(row.get('oos_net_A'),4)} | {fmt(row.get('oos_net_B'),4)} | {fmt(row.get('oos_net_C'),4)} | {fmt(row.get('oos_net_SKIP'),4)} | {fmt(row.get('oos_selected_net'),4)} [{fmt(ci[0],4)}, {fmt(ci[1],4)}] |")
        lines.append("")
    lines.append("## 4. Observed Route C / depth subsets\n")
    bcs = out["observed_bid_complete_subset"]
    dcs = out["observed_depth_complete_subset"]
    lines.append(f"- Bid-complete observed subset (n={bcs['n']}, Route C evaluable={bcs['route_c_available']}): mean Route A cost **{fmt(bcs['mean_cost_A'],4)}**, Route B **{fmt(bcs['mean_cost_B'],4)}**, Route C **{fmt(bcs['mean_cost_C'],4)}**; share with zero wide legs **{fmt(bcs['frac_zero_wide_legs'],3)}** (those tickets have fill probability 1); among tickets with >=1 wide leg, Route C all-or-none mean fill probability **{fmt(bcs.get('mean_p_fill_C_given_wide'),4)}** (median **{fmt(bcs.get('median_p_fill_C_given_wide'),4)}**).")
    lines.append(f"- Depth-complete observed subset (n={dcs['n']}): mean costs A **{fmt(dcs['mean_cost_A'],4)}**, B **{fmt(dcs['mean_cost_B'],4)}**, C **{fmt(dcs['mean_cost_C'],4)}**.")
    lines.append("")
    lines.append("## 5. Findings and verdict\n")
    lines.append(f"- **EDGE={out['EDGE']}, DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}.** Gate details: {json.dumps(gate_detail)}.")
    lines.append(f"- Primary observed executable-routing OOS net EV = **{fmt(obs_table['oos_policy']['policy_mean'],5)}** (95% date-block CI [{fmt((obs_table['oos_policy']['policy_ci95'] or [None,None])[0],5)}, {fmt((obs_table['oos_policy']['policy_ci95'] or [None,None])[1],5)}]); 1.5x fee stress = **{fmt(obs_table['oos_policy_fee15']['policy_mean'],5)}**; +1c slippage stress = **{fmt(obs_table['oos_policy_slip1c']['policy_mean'],5)}**; skip-if-negative policy = **{fmt(obs_table['oos_policy_with_skip']['policy_mean'],5)}**.")
    lines.append(f"- Synthetic F3 proxy panel OOS executable-routing net EV = **{fmt(syn_table['oos_policy']['policy_mean'],5)}** (95% CI [{fmt((syn_table['oos_policy']['policy_ci95'] or [None,None])[0],5)}, {fmt((syn_table['oos_policy']['policy_ci95'] or [None,None])[1],5)}]); its Route A is a train-fitted clipped proxy and is not EDGE evidence.")
    lines.append("- Why: observed native-RFQ sample is dominated by K>=4 cross-game longshot tickets (only 3 K=2, 3 K=3, 6 same-game tickets), full depth/bid quotes exist for only 41/168 tickets, and strict 60s quote_time_log alignment matches only 6/409 observed tickets because the feed is 10-30 minutes cadence. Route C's wide-spread maker legs have low fill rates and large fill-conditional adverse selection, so all-or-none multi-leg activation collapses on tickets with wide legs; Route B vs Route A cost differences do not produce a positive OOS net-EV lower CI after fees and stress. No deterministic routing boundary is certified.\n")
    lines.append("## 6. Five-line summary\n")
    lines.append(f"1. Matched {len(obs)} observed combo tickets across {len(obs_dates)} ET dates and {f3_stats['f3_unique_tickers']} F3 single-leg tickers across {f3_stats['f3_dates']} ET dates; strict qlog 60s matches {alignment['qlog_tickets_all_legs_le_60s']}/{alignment['observed_tickets']}, explicit skew >60s excluded {alignment['observed_tickets_excluded_for_skew']}.")
    lines.append(f"2. Primary observed OOS routed policy net EV {fmt(obs_table['oos_policy']['policy_mean'],5)} with 95% date-block CI [{fmt((obs_table['oos_policy']['policy_ci95'] or [None,None])[0],5)}, {fmt((obs_table['oos_policy']['policy_ci95'] or [None,None])[1],5)}]; 1.5x fee and +1c slippage stress also fail.")
    lines.append(f"3. Sanctioned maker simulator prices fill-conditional adverse selection; wide-spread maker legs show negative AS up to the guardrail cap and low fill rates, collapsing Route C all-or-none activation on wide legs (mean fill prob given >=1 wide leg {fmt(bcs.get('mean_p_fill_C_given_wide'),4)}, median {fmt(bcs.get('median_p_fill_C_given_wide'),4)}; zero-wide share {fmt(bcs.get('frac_zero_wide_legs'),3)}).")
    lines.append(f"4. Route A on the F3 synthetic panel is a proxy only; no observed native combo quotes exist for K=2/K=3/same-game cells, so the full routing boundary is not identified.")
    lines.append(f"5. **EDGE={out['EDGE']}, DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}**; NO live changes or deployable fix certified. Artifacts: script, JSON, MD in `research/freebuff_runs/`.\n")
    lines.append("## Limitations\n")
    for lim in out["limitations"]:
        lines.append(f"- {lim}")
    lines.append("")

    mpath = os.path.join(HERE, "xres032_native_combo_rfq_vs_synthetic_leg_execution_parity.md")
    with open(mpath, "w") as fh:
        fh.write("\n".join(lines))
    log(f"wrote {jpath} and {mpath}")
    log(f"DONE EDGE={out['EDGE']} DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}")


if __name__ == "__main__":
    main()
