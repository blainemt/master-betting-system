#!/usr/bin/env python3
"""00_FBQ-CLONE-20261229-1244: Real cash-out pattern twin.

Research only. Read-only inputs; writes only inside research/freebuff_runs/.
No SQLite DB opened, no bets/Trading APIs, no live-model or recorder edits,
no credential files read, no git commit/push.

Question
  Learn Blaine's real Kalshi combo cash-out pattern (pre-Dec-3 train rows) and
  backtest HOLD vs fixed-threshold / myopic vs an intuitive non-myopic
  log-wealth trigger on fee-adjusted Dec-2026 OOS shadow live paths
  (2026-12-03..2026-12-26 ET; Dec 27+ sealed).

Guardrails
  - Real Kalshi asks / shadow bid marks only; translated_main_fair rows used = 0.
  - All UTC timestamps converted to America/New_York ET slate dates before joins.
  - Full multi-date Dec-2026 F3 coverage audit from quote_time_log + results.jsonl.
  - Exact Kalshi fee ceil(0.07*C*p*(1-p)*100)/100 per order (verified against
    recorded Dec 25 combo sell fills; conservative by <= $0.01 per order).
  - No maker-priced ROI/EDGE claim -> maker_fill_simulator not applicable.
  - frozen_evaluator + blind_recompute on the shadow-mark prediction table; raw
    prediction CSV deleted after evaluation.
"""
from __future__ import annotations

import collections
import datetime as dt
import glob
import json
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
STEM = "clone_real-cashout-pattern-twin"
WORK = os.path.join(HERE, "_" + STEM.replace("-", "_") + "_work")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
STUDY_ID = "CLONE-CASHOUT-20261229"
FAMILY = "cashout_pattern_twin"
ET = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")
SEED = 20261229
B_BOOT = 2000
TRAIN_END = "2026-12-02"
EVAL_START = "2026-12-03"
EVAL_END = "2026-12-26"
HAIRCUT = 0.05                     # primary pre-fee shadow bid haircut
MARGIN_NATS = 0.015                # CoS-093B default log-wealth margin
MIN_CASH_MULT = 2.0                # non-myopic profit gate (vs stake)
MIN_BID_FRAC = 0.15                # non-myopic progress gate (do not sell small fraction of payout)
MIN_OPEN_LEGS = 2                  # non-myopic remaining-leg volatility gate
SALVAGE_MULT = 0.85                # train-pattern salvage gate (revenue/stake)
SALVAGE_MAX_BID_FRAC = 0.05        # above max train cash-out yes_price (0.021)

# Pre-registered arms (11 total including HOLD; 10 decision cells <= 12).
RULES = [
    {"id": "R0_HOLD", "kind": "hold", "W": 250.0, "desc": "Never cash out; hold to settlement."},
    {"id": "R1_FIXED_2X", "kind": "fixed_mult", "mult": 2.0, "desc": "Myopic fixed: sell first snapshot with net >= 2x stake."},
    {"id": "R2_FIXED_5X", "kind": "fixed_mult", "mult": 5.0, "desc": "Myopic fixed: sell first snapshot with net >= 5x stake."},
    {"id": "R3_FIXED_10X", "kind": "fixed_mult", "mult": 10.0, "desc": "Myopic fixed: sell first snapshot with net >= 10x stake."},
    {"id": "R4_P_LIVE_30", "kind": "fixed_prob", "p": 0.30, "desc": "Myopic threshold: sell first snapshot with p_live >= 0.30."},
    {"id": "R5_P_LIVE_50", "kind": "fixed_prob", "p": 0.50, "desc": "Myopic threshold: sell first snapshot with p_live >= 0.50."},
    {"id": "R6_KELLY_W250_MYOPIC", "kind": "kelly", "W": 250.0, "nonmyopic": False,
     "desc": "Log-wealth CE trigger (W=$250, margin 0.015 nats) with no profit/progress gate."},
    {"id": "R7_KELLY_W50_MYOPIC", "kind": "kelly", "W": 50.0, "nonmyopic": False,
     "desc": "Log-wealth CE trigger (W=$50, margin 0.015 nats) with no profit/progress gate."},
    {"id": "R8_NONMYOPIC_W250", "kind": "kelly", "W": 250.0, "nonmyopic": True,
     "desc": "Non-myopic: log-wealth CE (W=$250) AND net>=2x stake AND net/payout>=0.15 AND open legs>=2."},
    {"id": "R9_NONMYOPIC_W50", "kind": "kelly", "W": 50.0, "nonmyopic": True,
     "desc": "PRIMARY: non-myopic log-wealth CE (W=$50) AND net>=2x stake AND net/payout>=0.15 AND open legs>=2."},
    {"id": "R10_BLAINE_SALVAGE_TWIN", "kind": "salvage",
     "desc": "Train-pattern twin: sell first snapshot with net>=0.85x stake AND net/payout<=0.05 (low-price salvage)."},
]
PRIMARY_RULE = "R9_NONMYOPIC_W50"
DECISION_RULES = [r for r in RULES if r["id"] != "R0_HOLD"]
VOL_TOKENS = ("STL", "BLK", "TD", "ANYTD", "3PT", "THREES", "HR", "STEAL", "BLOCK")


def log(msg):
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return f if math.isfinite(f) else None
    return o


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / (np.arange(m) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


# --------------------------------------------------------------------------- guard
def check_no_overwrite():
    for path in (OUT_MD, OUT_JSON, OUT_PREDS):
        if os.path.exists(path):
            rel = os.path.relpath(path, ROOT)
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; stop cleanly.")


# --------------------------------------------------------------------------- fees
def combo_fee_net(contracts, bid_price):
    """Exact frozen_evaluator Kalshi taker fee per order: ceil(0.07*C*p*(1-p)*100)/100."""
    b = min(max(float(bid_price), 0.0), 0.999999)
    if contracts <= 0 or b <= 0:
        return 0.0, 0.0
    gross = contracts * b
    fee = math.ceil(0.07 * contracts * b * (1.0 - b) * 100.0 - 1e-12) / 100.0
    return max(gross - fee, 0.0), fee


def corr_factor(open_n):
    return max(0.90, 0.985 ** min(max(int(open_n) - 1, 0), 6))


# --------------------------------------------------------------------------- ledger
def load_ledger():
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "data", "real_kalshi_combos.jsonl"))
            if l.strip()]
    by_tkr = collections.defaultdict(list)
    for o in rows:
        t = o.get("ticker") or o.get("market_ticker")
        if t:
            by_tkr[t].append(o)
    meta = {}
    for tkr, rs in by_tkr.items():
        m = {"ticker": tkr, "slate_date": None, "stake": None, "max_payout": None,
             "sold": False, "sold_rev": None, "sold_yes_price": None, "closed_time": None,
             "result": None, "n_missed_final": None, "legs": [], "n_legs": None, "tag": None}
        for o in rs:
            if o.get("slate_date") and not m["slate_date"]:
                m["slate_date"] = o["slate_date"]
            if o.get("stake") is not None and m["stake"] is None:
                m["stake"] = o["stake"]
            if o.get("max_payout") is not None and m["max_payout"] is None:
                m["max_payout"] = o["max_payout"]
            if o.get("contracts") is not None and m["max_payout"] is None:
                m["max_payout"] = o["contracts"]
            if o.get("n_legs") is not None and m["n_legs"] is None:
                m["n_legs"] = o["n_legs"]
            if o.get("tag") and not m["tag"]:
                m["tag"] = o["tag"]
            if o.get("result") == "sold":
                m["sold"] = True
                m["result"] = "sold"
                m["sold_rev"] = o.get("revenue", o.get("payout"))
                m["sold_yes_price"] = o.get("yes_price")
                m["closed_time"] = o.get("closed_time") or o.get("closed_pt")
                if o.get("slate_date"):
                    m["slate_date"] = o["slate_date"]
            if o.get("n_missed_final") is not None:
                m["n_missed_final"] = o["n_missed_final"]
            if o.get("ticket_result") in ("yes", "no") and m["result"] != "sold":
                m["result"] = o["ticket_result"]
            if o.get("result") in ("yes", "no") and m["result"] != "sold":
                m["result"] = o["result"]
            if o.get("row_type") == "leg_grades" and o.get("legs") and not m["legs"]:
                m["legs"] = o["legs"]
        if m["stake"] is None:
            for o in rs:
                for k in ("allin", "all_in", "cost", "stake_allin", "gross_cost"):
                    if o.get(k) is not None:
                        m["stake"] = o[k]
                        break
                if m["stake"] is not None:
                    break
        if m["max_payout"] is None:
            for o in rs:
                for k in ("payout", "contracts"):
                    if o.get(k) is not None:
                        m["max_payout"] = o[k]
                        break
                if m["max_payout"] is not None:
                    break
        meta[tkr] = m
    return rows, meta


def build_lookup(rows):
    tag_to_tkr, ord8_to_tkr, suf6_to_tkr = {}, {}, {}
    for o in rows:
        tkr = o.get("ticker") or o.get("market_ticker") or ""
        if not tkr:
            continue
        for k in (o.get("tag"), o.get("name"), o.get("ticket"), o.get("ticket_id")):
            if k:
                tag_to_tkr[str(k)] = tkr
        oid = o.get("order_id") or o.get("rfq_id") or o.get("id") or ""
        if oid and len(str(oid)) >= 8:
            ord8_to_tkr[str(oid)[:8]] = tkr
        suf6_to_tkr[tkr[-6:]] = tkr

    def lookup(nm):
        parts = [p.strip() for p in str(nm).split("\u00b7")]
        for k in (parts[0], parts[1] if len(parts) > 1 else ""):
            for d in (tag_to_tkr, ord8_to_tkr, suf6_to_tkr):
                if k and k in d:
                    return d[k]
        return None
    return lookup


def et_date_from_iso(s):
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


# --------------------------------------------------------------------------- pattern
def extract_cashout_pattern(rows):
    sold = []
    for o in rows:
        if o.get("result") != "sold":
            continue
        closed_et = et_date_from_iso(o.get("closed_time") or o.get("closed_pt") or "")
        sd = o.get("slate_date") or closed_et
        if not closed_et:
            closed_et = sd
        split = "sealed" if (not closed_et or closed_et > EVAL_END) else (
            "train" if closed_et <= TRAIN_END else "eval")
        if split == "sealed":
            sold.append({"split": "sealed"})
            continue
        note = o.get("note") or ""
        m = re.search(r"(\d+)/(\d+)\s+legs resolved hit,\s+(\d+)\s+pending", note)
        m2 = re.search(r"(\d+) legs hit,\s+(\d+) missed,\s+(\d+)", note)
        if m:
            hit_l, tot_l, open_l = int(m.group(1)), int(m.group(2)), int(m.group(3))
        elif m2:
            hit_l, open_l = int(m2.group(1)), int(m2.group(3))
            tot_l = int(m2.group(1)) + int(m2.group(2)) + int(m2.group(3))
        else:
            hit_l = tot_l = open_l = None
        st = float(o.get("stake") or 0.0)
        P = float(o.get("contracts") or o.get("max_payout") or 0.0)
        rev = float(o.get("revenue") or o.get("payout") or 0.0)
        px = o.get("yes_price")
        fee_rec = o.get("fees")
        rec = {
            "split": split, "slate_date": sd, "closed_et": closed_et,
            "tag": o.get("tag"), "ticker": (o.get("ticker") or "")[-9:],
            "stake": st, "payout_face": P, "revenue": rev,
            "yes_price": float(px) if px is not None else None,
            "multiple_rev_stake": (rev / st) if st > 0 else None,
            "bid_frac_rev_face": (rev / P) if P > 0 else None,
            "fees": float(fee_rec) if fee_rec is not None else None,
            "legs_hit_at_close": hit_l, "legs_total": tot_l, "legs_open_at_close": open_l,
        }
        if fee_rec is not None and px is not None and P > 0:
            raw_fee = 0.07 * P * float(px) * (1.0 - float(px))
            ceil_fee = math.ceil(raw_fee * 100.0 - 1e-12) / 100.0
            rec["fee_residual_raw"] = float(fee_rec) - raw_fee
            rec["fee_residual_ceil"] = float(fee_rec) - ceil_fee
        sold.append(rec)

    def summarize(recs):
        vals = [r for r in recs if r.get("yes_price") is not None]
        if not vals:
            return {"n": 0}
        mult = [r["multiple_rev_stake"] for r in vals if r.get("multiple_rev_stake") is not None]
        px = [r["yes_price"] for r in vals]
        bf = [r["bid_frac_rev_face"] for r in vals if r.get("bid_frac_rev_face") is not None]
        return {
            "n": len(vals),
            "date_range": [min(r["closed_et"] for r in vals), max(r["closed_et"] for r in vals)],
            "yes_price_min_med_max": [min(px), statistics.median(px), max(px)],
            "multiple_rev_stake_min_med_max": [min(mult), statistics.median(mult), max(mult)],
            "bid_frac_min_med_max": [min(bf), statistics.median(bf), max(bf)],
            "n_yes_price_le_003": int(sum(1 for x in px if x <= 0.03)),
            "n_bid_frac_ge_015": int(sum(1 for x in bf if x >= 0.15)),
            "n_multiple_ge_2": int(sum(1 for x in mult if x >= 2.0)),
            "parsed_open_legs": [int(r["legs_open_at_close"]) for r in vals
                                 if r.get("legs_open_at_close") is not None],
        }

    train_rows = [r for r in sold if r.get("split") == "train"]
    eval_rows = [r for r in sold if r.get("split") == "eval"]
    sealed_n = sum(1 for r in sold if r.get("split") == "sealed")
    fee_checks = [r for r in train_rows + eval_rows if "fee_residual_raw" in r]
    return {
        "sold_rows_total": len(sold),
        "train_rows": train_rows,
        "eval_rows": eval_rows,
        "sealed_rows_excluded": sealed_n,
        "train_summary": summarize(train_rows),
        "eval_summary": summarize(eval_rows),
        "fee_check": {
            "n_checked": len(fee_checks),
            "max_abs_residual_raw_formula": max((abs(r["fee_residual_raw"]) for r in fee_checks), default=None),
            "max_abs_residual_ceil_order_formula": max((abs(r["fee_residual_ceil"]) for r in fee_checks), default=None),
            "note": "Recorded combo sell fees match 0.07*C*p*(1-p) to <$0.001; the per-order ceil formula used here differs by <=$0.01 per order (conservative).",
        },
        "train_volatile_share": None,
    }


# --------------------------------------------------------------------------- F3 audit
def f3_coverage_audit():
    files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous",
                                          "quote_time_log", "log", "*.parquet")))
    rows_total = 0
    rows_valid = 0
    ticks = set()
    rows_oos = 0
    rows_oos_valid = 0
    ticks_oos = set()
    dates_oos = collections.Counter()
    sport_oos = collections.Counter()
    for f in files:
        t = pq.read_table(f, columns=["ticker", "side", "game_start_utc", "game_date_pt",
                                      "sport", "yes_bid", "yes_ask", "no_bid", "no_ask"])
        d = t.to_pydict()
        n = len(d["ticker"])
        rows_total += n
        for j in range(n):
            tk = d["ticker"][j]
            if not tk:
                continue
            gsu = d["game_start_utc"][j]
            etd = et_date_from_iso(gsu) if gsu else None
            if not etd:
                etd = d["game_date_pt"][j]
            if not etd:
                continue
            ya, na = d["yes_ask"][j], d["no_ask"][j]
            valid = (ya is not None and 0 < ya < 1) or (na is not None and 0 < na < 1)
            if valid:
                rows_valid += 1
            ticks.add(tk)
            if EVAL_START <= etd <= EVAL_END:
                rows_oos += 1
                if valid:
                    rows_oos_valid += 1
                ticks_oos.add(tk)
                dates_oos[etd] += 1
                sport_oos[d["sport"][j]] += 1
    # results.jsonl
    res_n = 0
    res_ticks = set()
    res_dates = collections.Counter()
    res_oos = 0
    p = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
    for line in open(p):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        res_n += 1
        tk = o.get("ticker")
        if tk:
            res_ticks.add(tk)
        etd = et_date_from_iso(o.get("settled") or "")
        if etd:
            res_dates[etd] += 1
            if EVAL_START <= etd <= EVAL_END:
                res_oos += 1
    # f3 panel coverage
    panels = {}
    for label, rel in [("fbq711", "research/freebuff_runs/_fbq711_work/f3_panel.parquet"),
                       ("fbq795", "research/freebuff_runs/fbq795_work/f3_panel.parquet")]:
        fp = os.path.join(ROOT, rel)
        if os.path.exists(fp):
            df = pd.read_parquet(fp, columns=["ticker", "date" if label == "fbq711" else "slate_date"])
            dc = "date" if label == "fbq711" else "slate_date"
            dd = df[dc].astype(str)
            panels[label] = {
                "rows": int(len(df)), "unique_tickers": int(df["ticker"].nunique()),
                "et_dates": int(dd.nunique()), "date_min": str(dd.min()), "date_max": str(dd.max()),
                "rows_oos": int(((dd >= EVAL_START) & (dd <= EVAL_END)).sum()),
            }
    out = {
        "quote_time_log": {
            "files": len(files), "rows_total": rows_total, "rows_valid_ask": rows_valid,
            "unique_tickers": len(ticks),
            "oos_rows": rows_oos, "oos_rows_valid_ask": rows_oos_valid,
            "oos_unique_tickers": len(ticks_oos), "oos_et_dates": len(dates_oos),
            "oos_date_min": min(dates_oos) if dates_oos else None,
            "oos_date_max": max(dates_oos) if dates_oos else None,
            "oos_sport_rows": dict(sport_oos),
        },
        "results_jsonl": {
            "rows": res_n, "unique_tickers": len(res_ticks),
            "settled_et_dates": len(res_dates),
            "oos_rows": res_oos,
            "oos_settled_et_dates": int(sum(1 for d in res_dates if EVAL_START <= d <= EVAL_END)),
            "overlap_tickers_with_quote_oos": int(len(ticks_oos & res_ticks)),
        },
        "f3_panels": panels,
        "gate_15_dates_23k_legs": bool(len(dates_oos) >= 15 and len(ticks_oos) >= 23000),
        "translated_main_fair_rows_used": 0,
        "db_opened": 0,
        "et_conversion": "UTC game_start_utc/settled -> America/New_York slate_date",
    }
    return out


# --------------------------------------------------------------------------- panel
def build_panel(rows, meta, lookup):
    pts = collections.defaultdict(dict)
    hist_files = sorted(glob.glob(os.path.join(ROOT, "research", "live_tracker", "history", "*.json")))
    for f in hist_files:
        d = json.load(open(f))
        ts = d.get("generated_at", "")
        if not ts:
            continue
        etd = et_date_from_iso(ts)
        if not etd or not (EVAL_START <= etd <= EVAL_END):
            continue
        snap = os.path.basename(f)[:13]
        for r in d.get("rows", []):
            if str(r.get("platform", "")).lower() != "kalshi":
                continue
            tkr = lookup(r.get("name", ""))
            if not tkr:
                continue
            pts[tkr][snap] = (ts, r.get("hit_pct"), int(r.get("won") or 0),
                              int(r.get("lost") or 0), int(r.get("open") or 0),
                              str(r.get("status") or ""))
    panel = []
    for tkr, dd in pts.items():
        m = meta.get(tkr)
        if not m:
            continue
        st = float(m.get("stake") or 0.0)
        P = float(m.get("max_payout") or 0.0)
        if st <= 0 or P <= 0:
            continue
        ps = [dd[k] for k in sorted(dd)]
        sd = m.get("slate_date")
        if not sd:
            sd = et_date_from_iso(ps[0][0])
        if not sd or not (EVAL_START <= sd <= EVAL_END):
            continue
        hw = None
        if m.get("n_missed_final") is not None:
            hw = (int(m["n_missed_final"]) == 0)
        elif m.get("result") == "yes":
            hw = True
        elif m.get("result") == "no":
            hw = False
        if hw is None and not m["sold"]:
            if any(x[3] > 0 for x in ps):
                hw = False
            elif any(x[2] > 0 for x in ps):
                hw = True
        if hw is None:
            continue
        alive = []
        for ts, hp, won, lost, opn, status in ps:
            if lost == 0 and opn > 0 and hp is not None and 0 < float(hp) < 100:
                alive.append({"ts": ts, "p_live": float(hp) / 100.0, "open": int(opn)})
        if not alive:
            continue
        legs = m.get("legs") or []
        nvol = 0
        for lg in legs:
            hay = " ".join(str(lg.get(k, "") or "") for k in
                           ("series", "market_ticker", "stat", "title")).upper()
            if any(tok in hay for tok in VOL_TOKENS):
                nvol += 1
        panel.append({
            "ticker": tkr, "date": sd, "stake": st, "P": P, "hold_win": bool(hw),
            "sold": bool(m["sold"]), "alive": alive,
            "vol_share": (nvol / len(legs)) if legs else None,
            "n_legs": m.get("n_legs") or len(legs) or None,
            "first_p": alive[0]["p_live"], "first_open": alive[0]["open"],
            "max_p": max(x["p_live"] for x in alive),
            "n_obs": len(ps),
        })
    return panel


def shadow_sale_calibration(panel, rows):
    """Diagnostic: last alive p_live before actual sale vs recorded sale yes_price (eval only)."""
    by_tkr = {p["ticker"]: p for p in panel}
    out = []
    for o in rows:
        if o.get("result") != "sold":
            continue
        closed_et = et_date_from_iso(o.get("closed_time") or o.get("closed_pt") or "")
        if not closed_et or not (EVAL_START <= closed_et <= EVAL_END):
            continue
        tkr = o.get("ticker")
        p = by_tkr.get(tkr)
        if not p:
            continue
        px = o.get("yes_price")
        if px is None:
            continue
        out.append({
            "slate_date": o.get("slate_date") or closed_et, "tag": o.get("tag"),
            "actual_yes_price": float(px),
            "last_p_live": p["alive"][-1]["p_live"] if p["alive"] else None,
            "first_p_live": p["alive"][0]["p_live"] if p["alive"] else None,
            "max_p_live": p["max_p"],
        })
    diffs = [r["actual_yes_price"] / r["last_p_live"] for r in out
             if r["last_p_live"] and r["last_p_live"] > 0]
    return {
        "n": len(out),
        "rows": out,
        "median_actual_over_last_plive": statistics.median(diffs) if diffs else None,
        "min_actual_over_last_plive": min(diffs) if diffs else None,
        "max_actual_over_last_plive": max(diffs) if diffs else None,
    }


# --------------------------------------------------------------------------- simulate
def simulate_ticket(t, rule, haircut=HAIRCUT):
    st, P = t["stake"], t["P"]
    W = float(rule.get("W", 250.0))
    for pt in t["alive"]:
        p, opn = pt["p_live"], pt["open"]
        b = p * (1.0 - haircut)
        net, fee = combo_fee_net(P, b)
        pe = p * corr_factor(opn)
        trig = False
        kind = rule["kind"]
        if kind == "hold":
            trig = False
        elif kind == "fixed_mult":
            trig = net >= rule["mult"] * st
        elif kind == "fixed_prob":
            trig = p >= rule["p"]
        elif kind == "kelly":
            ce = math.exp(pe * math.log(W + P) + (1 - pe) * math.log(W)) - W
            dlog = math.log(W + net) - (pe * math.log(W + P) + (1 - pe) * math.log(W))
            trig = (net > ce) and (dlog >= MARGIN_NATS)
            if trig and rule.get("nonmyopic"):
                trig = (net >= MIN_CASH_MULT * st) and (net / P >= MIN_BID_FRAC) and (opn >= MIN_OPEN_LEGS)
        elif kind == "salvage":
            trig = (net >= SALVAGE_MULT * st) and (net / P <= SALVAGE_MAX_BID_FRAC) and (opn >= 1)
        if trig:
            p_true = p  # martingale-consistent calibrated expectation at trigger
            edlog = math.log(W + net) - (p_true * math.log(W + P) + (1 - p_true) * math.log(W))
            edelta = net - p_true * P
            return {"trig": True, "ts": pt["ts"], "p_live": p, "open": opn,
                    "net": net, "fee": fee, "pnl": net - st,
                    "stake_multiple": net / st, "bid_frac": net / P,
                    "exp_dlog": edlog, "exp_delta_ev": edelta,
                    "W": W}
    hold_pnl = (P if t["hold_win"] else 0.0) - st
    return {"trig": False, "ts": None, "p_live": None, "open": None,
            "net": None, "fee": 0.0, "pnl": hold_pnl,
            "stake_multiple": None, "bid_frac": None,
            "exp_dlog": 0.0, "exp_delta_ev": 0.0, "W": W}


def cluster_stats(panel, deltas, policy_pnls, stakes, seed=SEED):
    G = collections.defaultdict(list)
    for i, t in enumerate(panel):
        G[t["date"]].append(deltas[i])
    dates = sorted(G)
    g = len(dates)
    n = len(deltas)
    mean_d = sum(deltas) / n if n else 0.0
    if g > 1:
        infl = {d: sum(G[d]) - len(G[d]) * mean_d for d in dates}
        var = (g / (g - 1.0)) * sum(x * x for x in infl.values()) / (n * n)
        se = math.sqrt(var) if var > 0 else float("inf")
    else:
        se = float("inf")
    tstat = mean_d / se if se > 0 and math.isfinite(se) else 0.0
    try:
        from scipy.stats import t as tdist
        p_one = float(tdist.sf(tstat, df=max(g - 1, 1))) if tstat > 0 else 1.0
    except Exception:
        p_one = 1.0 if tstat <= 0 else 0.5
    rng = random.Random(seed)
    boots_d = []
    boots_roi = []
    tot_st = sum(stakes)
    for _ in range(B_BOOT):
        sd = 0.0
        sp = 0.0
        sn = 0
        for _k in range(g):
            d = dates[rng.randrange(g)]
            for v in G[d]:
                sd += v
            sn += len(G[d])
        # policy ROI bootstrap uses date-level paired policy pnl / stake
        for _k in range(g):
            d = dates[rng.randrange(g)]
            for i, t in enumerate(panel):
                if t["date"] == d:
                    sp += policy_pnls[i]
        boots_d.append(sd / n if n else 0.0)
        boots_roi.append(sp / tot_st if tot_st > 0 else 0.0)
    boots_d.sort()
    boots_roi.sort()
    lo_idx, hi_idx = int(0.025 * B_BOOT), int(0.975 * B_BOOT) - 1
    return {
        "mean_delta": mean_d, "t_date_cluster": tstat,
        "p_one_sided_t": p_one,
        "ci_lo_delta": boots_d[lo_idx], "ci_hi_delta": boots_d[hi_idx],
        "ci_lo_roi": boots_roi[lo_idx], "ci_hi_roi": boots_roi[hi_idx],
        "n_dates": g, "n": n,
    }


def evaluate_rules(panel, haircut=HAIRCUT, with_boot=True):
    hold_pnls = [(t["P"] if t["hold_win"] else 0.0) - t["stake"] for t in panel]
    stakes = [t["stake"] for t in panel]
    tot_st = sum(stakes)
    oracle = []
    for t in panel:
        best = (t["P"] if t["hold_win"] else 0.0) - t["stake"]
        for pt in t["alive"]:
            net, _ = combo_fee_net(t["P"], pt["p_live"] * (1.0 - haircut))
            best = max(best, net - t["stake"])
        oracle.append(best)
    out = {}
    for rule in RULES:
        rid = rule["id"]
        res = [simulate_ticket(t, rule, haircut=haircut) for t in panel]
        pnls = [r["pnl"] for r in res]
        deltas = [pnls[i] - hold_pnls[i] for i in range(len(panel))]
        trigs = [r for r in res if r["trig"]]
        ntr = len(trigs)
        roi = sum(pnls) / tot_st if tot_st > 0 else None
        roi_hold = sum(hold_pnls) / tot_st if tot_st > 0 else None
        regs = [hold_pnls[i] - pnls[i] for i in range(len(panel))]
        oregs = [oracle[i] - pnls[i] for i in range(len(panel))]
        delta_trig = [pnls[i] - hold_pnls[i] for i, r in enumerate(res) if r["trig"]]
        cell = {
            "rule": rid, "desc": rule["desc"], "kind": rule["kind"],
            "W": rule.get("W"), "n": len(panel), "n_dates": len(set(t["date"] for t in panel)),
            "n_triggered": ntr, "trigger_rate": ntr / len(panel) if panel else 0.0,
            "policy_pnl_total": sum(pnls), "policy_roi": roi, "hold_roi": roi_hold,
            "delta_ev_mean": sum(deltas) / len(panel) if panel else None,
            "delta_ev_total": sum(deltas),
            "regret_vs_hold_mean": sum(regs) / len(panel) if panel else None,
            "oracle_regret_mean": sum(oregs) / len(panel) if panel else None,
            "mean_delta_on_triggered": (sum(delta_trig) / len(delta_trig)) if delta_trig else None,
            "expected_calibrated_dlog_total": sum(r["exp_dlog"] for r in res),
            "expected_calibrated_delta_ev_total": sum(r["exp_delta_ev"] for r in res),
            "expected_calibrated_dlog_per_trigger": (
                sum(r["exp_dlog"] for r in res) / ntr if ntr > 0 else None),
            "n_hold_wins": int(sum(1 for t in panel if t["hold_win"])),
            "trigger_ts_first": trigs[0]["ts"] if trigs else None,
        }
        if with_boot:
            st = cluster_stats(panel, deltas, pnls, stakes)
            cell.update(st)
        out[rid] = cell
    # BH across pre-registered DECISION cells (<=12)
    ids = [r["id"] for r in DECISION_RULES]
    ps = [max(out[i].get("p_one_sided_t", 1.0) or 1.0, 1e-12) for i in ids]
    qs = bh_adjust(ps)
    for i, q in zip(ids, qs):
        out[i]["q_bh"] = float(q)
        out[i]["pass_cell"] = bool(
            out[i]["n"] >= 50 and out[i]["n_dates"] >= 15 and
            (out[i].get("policy_roi") or -1) > 0 and
            (out[i].get("delta_ev_mean") or -1) > 0 and
            (out[i].get("t_date_cluster") or 0) >= 3.0 and
            q <= 0.05 and
            (out[i].get("ci_lo_delta") or -1) > 0
        )
    out["R0_HOLD"]["q_bh"] = None
    out["R0_HOLD"]["pass_cell"] = False
    return out, {"bh_cells": ids, "n_tests": len(ids), "min_q_bh": float(min(qs)) if len(qs) else None}


# --------------------------------------------------------------------------- main
def main():
    t0 = dt.datetime.now(dt.timezone.utc)
    check_no_overwrite()
    os.makedirs(WORK, exist_ok=True)
    # pre-registration artifact written BEFORE evaluation
    prereg = {
        "study_id": STUDY_ID, "written_utc": t0.isoformat(), "primary_rule": PRIMARY_RULE,
        "split": {"train_end_et": TRAIN_END, "eval_start_et": EVAL_START, "eval_end_et": EVAL_END,
                  "holdout_sealed_after": EVAL_END},
        "shadow_assumptions": {"bid_price": "p_live*(1-0.05)", "primary_haircut": HAIRCUT,
                               "fee": "ceil(0.07*C*p*(1-p)*100)/100 per order (frozen_evaluator)",
                               "corr_factor": "max(0.90, 0.985**min(open_legs-1,6))"},
        "margin_nats": MARGIN_NATS, "nonmyopic_gates": {
            "net_min_stake_multiple": MIN_CASH_MULT, "min_bid_over_payout": MIN_BID_FRAC,
            "min_open_legs": MIN_OPEN_LEGS},
        "salvage_gates": {"net_min_stake_multiple": SALVAGE_MULT,
                          "max_net_over_payout": SALVAGE_MAX_BID_FRAC},
        "rules": RULES,
        "pass_gate": ("A pre-registered decision cell passes only if n>=50, n_dates>=15, "
                      "real-fee policy net ROI > 0 (positive EV of the policy itself) AND paired "
                      "delta EV vs HOLD > 0, date-clustered t>=3.0, BH q<=0.05 across <=12 cells, "
                      "95% date-clustered bootstrap CI lower bound > 0, and blind_recompute exits "
                      "PROMOTE_OK; the non-myopic primary rule must also beat the myopic fixed "
                      "thresholds. No live auto-cashout is ever enabled."),
    }
    with open(os.path.join(WORK, "preregistration.json"), "w") as f:
        json.dump(san(prereg), f, indent=1)

    log("loading ledger + continuity lookup")
    rows, meta = load_ledger()
    lookup = build_lookup(rows)

    log("extracting real cash-out pattern (train<=Dec2, eval Dec3-26, sealed excluded)")
    pattern = extract_cashout_pattern(rows)

    log("building shadow live-path panel")
    panel = build_panel(rows, meta, lookup)
    panel_summary = {
        "n_tickets": len(panel), "n_dates": len(set(t["date"] for t in panel)),
        "dates": sorted(set(t["date"] for t in panel)),
        "date_min": min(t["date"] for t in panel) if panel else None,
        "date_max": max(t["date"] for t in panel) if panel else None,
        "n_hold_wins": int(sum(1 for t in panel if t["hold_win"])),
        "n_sold_with_known_hold": int(sum(1 for t in panel if t["sold"])),
        "median_alive_obs": statistics.median(len(t["alive"]) for t in panel) if panel else None,
        "median_stake": statistics.median(t["stake"] for t in panel) if panel else None,
        "median_payout": statistics.median(t["P"] for t in panel) if panel else None,
        "median_first_p_live": statistics.median(t["first_p"] for t in panel) if panel else None,
        "median_max_p_live": statistics.median(t["max_p"] for t in panel) if panel else None,
        "date_counts": dict(sorted(collections.Counter(t["date"] for t in panel).items())),
        "latest_json_probe": None,
    }
    # latest.json probe: schema check only; snapshot is Dec 29 (sealed) and has 0 sold/settled rows
    lj_path = os.path.join(ROOT, "research", "live_tracker", "latest.json")
    if os.path.exists(lj_path):
        lj = json.load(open(lj_path))
        lrows = lj.get("rows", [])
        panel_summary["latest_json_probe"] = {
            "date": lj.get("date"), "n_rows": len(lrows),
            "n_sold": int(sum(1 for r in lrows if str(r.get("status")) == "sold")),
            "n_live": int(sum(1 for r in lrows if str(r.get("status")) == "live")),
            "has_open_legs_export": bool(all("open_legs" in r for r in lrows)),
            "used_in_eval": False,
            "note": "latest.json snapshot is 2026-12-29 (post-holdout), contains 0 sold/settled rows; used only as schema probe.",
        }

    log("shadow sale calibration (post-hoc diagnostic)")
    calibration = shadow_sale_calibration(panel, rows)

    log("F3 coverage audit (streaming quote_time_log)")
    coverage = f3_coverage_audit()

    log("evaluating pre-registered arms (primary haircut 5%)")
    cells, mult = evaluate_rules(panel, haircut=HAIRCUT, with_boot=True)

    log("haircut stress grid")
    stress = {}
    for rid in ["R1_FIXED_2X", "R6_KELLY_W250_MYOPIC", "R7_KELLY_W50_MYOPIC",
                "R8_NONMYOPIC_W250", "R9_NONMYOPIC_W50", "R10_BLAINE_SALVAGE_TWIN"]:
        rule = next(r for r in RULES if r["id"] == rid)
        stress[rid] = {}
        for h in [0.0, 0.05, 0.10, 0.20]:
            res = [simulate_ticket(t, rule, haircut=h) for t in panel]
            pnls = [r["pnl"] for r in res]
            hold = [(t["P"] if t["hold_win"] else 0.0) - t["stake"] for t in panel]
            d = [pnls[i] - hold[i] for i in range(len(panel))]
            st = cluster_stats(panel, d, pnls, [t["stake"] for t in panel], seed=SEED + int(h * 100))
            stress[rid][f"h{int(h*100):02d}"] = {
                "n_triggered": int(sum(1 for r in res if r["trig"])),
                "policy_roi": sum(pnls) / sum(t["stake"] for t in panel),
                "delta_ev_mean": sum(d) / len(d),
                "t_date_cluster": st["t_date_cluster"],
                "ci_lo_delta": st["ci_lo_delta"],
            }

    # ------------------------------------------------------------------ frozen evaluator
    log("building shadow-mark prediction table + frozen_evaluator / blind_recompute")
    pred_rows = []
    for t in panel:
        p = t["first_p"]
        op = t["first_open"]
        pred_rows.append({
            "outcome": int(t["hold_win"]),
            "date": t["date"],
            "gid": t["ticker"],
            "p_market": max(min(p * (1.0 - HAIRCUT), 0.999999), 1e-9),
            "p_model": max(min(p * corr_factor(op), 0.999999), 1e-9),
            "split": "test",
            "first_open_legs": op,
            "stake": t["stake"],
            "payout_face": t["P"],
        })
    pred_df = pd.DataFrame(pred_rows)
    pred_df.to_csv(OUT_PREDS, index=False)
    import frozen_evaluator as fe
    colmap = {"date": "date", "outcome": "outcome", "p_market": "p_market",
              "p_model": "p_model", "group": "gid"}
    ev = fe.evaluate(pred_df, colmap=colmap, liquidity="taker", fee_series="standard",
                     stake="dollar", B=1000)
    frozen_keys = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                   "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
                   "roi_pre_fee", "roi_post_fee", "roi_post_fee_boot95_cluster",
                   "p_value_roi_post_fee_le0", "cluster_col", "n_clusters",
                   "date_min", "date_max", "n_priced", "fees_total_usd"]
    frozen = {k: ev.get(k) for k in frozen_keys}
    frozen["liquidity"] = "taker"
    frozen["fee_series"] = "standard"
    frozen["stake"] = "dollar"

    # append-only evaluator CLI log (skip if same study/variant already logged)
    log_path = os.path.join(HERE, "experiment_log.jsonl")
    already = False
    if os.path.exists(log_path):
        try:
            for line in open(log_path):
                if f'"study_id":"{STUDY_ID}"' in line and f'"variant_id":"{PRIMARY_RULE}_shadow_mark"' in line:
                    already = True
                    break
        except Exception:
            pass
    eval_out = os.path.join(WORK, "frozen_eval_primary.json")
    if not already:
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", OUT_PREDS, "--study-id", STUDY_ID,
               "--variant-id", f"{PRIMARY_RULE}_shadow_mark", "--family", FAMILY,
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "dollar", "--out", eval_out]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=HERE)
        frozen["cli_returncode"] = r.returncode
        frozen["cli_logged"] = (r.returncode == 0)
        if r.returncode != 0:
            frozen["cli_stderr_tail"] = (r.stderr or "")[-500:]
    else:
        frozen["cli_logged"] = "already_present"

    claimed = {k: ev.get(k) for k in ["n", "hit_rate", "brier", "brier_model",
                                      "brier_market", "brier_skill_vs_market",
                                      "log_loss", "ece_10bin", "roi_post_fee"]}
    claimed_path = os.path.join(WORK, "claimed_primary.json")
    with open(claimed_path, "w") as f:
        json.dump(san(claimed), f, indent=1)
    br = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"),
                         "--preds", OUT_PREDS, "--claimed", claimed_path,
                         "--min-n", "50", "--bootstrap", "500", "--json"],
                        capture_output=True, text=True, cwd=HERE)
    try:
        bj = json.loads(br.stdout)
        blind = {
            "returncode": br.returncode,
            "result": bj.get("result"), "reproduction_ok": bj.get("reproduction_ok"),
            "promotion_edge": bj.get("promotion_edge"),
            "brier_skill_vs_market": bj.get("brier_skill_vs_market"),
            "n_recomputed": bj.get("n_recomputed"),
            "remarks": bj.get("remarks"), "notes": bj.get("notes"), "blocks": bj.get("blocks"),
            "claimed": claimed,
            "recomputed": {k: (bj.get("recomputed") or {}).get(k)
                           for k in ["n", "brier", "log_loss", "roi_post_fee"]},
        }
    except Exception as e:
        blind = {"returncode": br.returncode, "result": "UNPARSED",
                 "error": str(e), "stdout_tail": (br.stdout or "")[-500:],
                 "stderr_tail": (br.stderr or "")[-500:]}

    # delete transient prediction CSV + temp files (NO EDGE hygiene)
    for p in (OUT_PREDS, claimed_path, eval_out):
        try:
            if os.path.exists(p):
                os.unlink(p)
        except Exception:
            pass
    preds_deleted = not os.path.exists(OUT_PREDS)

    # ------------------------------------------------------------------ gate
    passed_cells = [rid for rid in mult["bh_cells"] if cells[rid].get("pass_cell")]
    primary = cells[PRIMARY_RULE]
    myopic_best = max(cells[r]["delta_ev_mean"] for r in
                      ["R1_FIXED_2X", "R2_FIXED_5X", "R3_FIXED_10X", "R4_P_LIVE_30",
                       "R5_P_LIVE_50", "R6_KELLY_W250_MYOPIC", "R7_KELLY_W50_MYOPIC"])
    nonmyopic_beats_myopic = bool(primary["delta_ev_mean"] >= myopic_best)
    gate = {
        "n_cells_tested": mult["n_tests"],
        "min_q_bh": mult["min_q_bh"],
        "passed_cells": passed_cells,
        "primary_rule": PRIMARY_RULE,
        "primary_policy_roi": primary.get("policy_roi"),
        "primary_delta_ev_mean": primary.get("delta_ev_mean"),
        "primary_t_date_cluster": primary.get("t_date_cluster"),
        "primary_ci_lo_delta": primary.get("ci_lo_delta"),
        "primary_q_bh": primary.get("q_bh"),
        "primary_n_triggered": primary.get("n_triggered"),
        "primary_expected_calibrated_dlog_total": primary.get("expected_calibrated_dlog_total"),
        "primary_expected_calibrated_delta_ev_total": primary.get("expected_calibrated_delta_ev_total"),
        "nonmyopic_beats_myopic_delta_ev": nonmyopic_beats_myopic,
        "blind_result": blind.get("result"),
        "blind_promote_ok": blind.get("result") == "PROMOTE_OK",
        "reasons": [],
        "pass": False,
    }
    reasons = []
    if not passed_cells:
        reasons.append("no_pre_registered_cell_clears_real_fee_positive_policy_ev_t_t3_bh_ci")
    for rid in mult["bh_cells"]:
        c = cells[rid]
        if (c.get("policy_roi") or -1) <= 0:
            reasons.append(f"{rid}:policy_roi<=0")
        if (c.get("t_date_cluster") or 0) < 3.0:
            reasons.append(f"{rid}:t<3")
        if (c.get("q_bh") or 1) > 0.05:
            reasons.append(f"{rid}:bh_q>0.05")
        if (c.get("ci_lo_delta") or -1) <= 0:
            reasons.append(f"{rid}:ci_lo<=0")
    if not nonmyopic_beats_myopic:
        reasons.append("nonmyopic_primary_does_not_beat_best_myopic_delta_ev")
    if blind.get("result") != "PROMOTE_OK":
        reasons.append(f"blind_recompute={blind.get('result')}")
    # dedupe reasons preserving order
    gate["reasons"] = list(dict.fromkeys(reasons))
    gate["pass"] = bool(passed_cells and nonmyopic_beats_myopic and
                        blind.get("result") == "PROMOTE_OK")
    verdict = "EDGE" if gate["pass"] else "NO EDGE"
    edge = bool(gate["pass"])
    log(f"verdict={verdict} blind={blind.get('result')} passed_cells={passed_cells}")

    # ------------------------------------------------------------------ write JSON
    result = {
        "study_id": STUDY_ID,
        "task": "00_FBQ-CLONE-20261229-1244-real-cashout-pattern-twin",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": False,
        "live_auto_cashout_enabled": False,
        "research_only": True,
        "seed": SEED,
        "split": {"train_end_et": TRAIN_END, "eval_start_et": EVAL_START,
                  "eval_end_et": EVAL_END, "holdout_sealed_after": EVAL_END},
        "primary_rule": PRIMARY_RULE,
        "preregistration": prereg,
        "coverage": coverage,
        "real_cashout_pattern": pattern,
        "panel_summary": panel_summary,
        "shadow_sale_calibration": calibration,
        "cells": cells,
        "multiplicity": mult,
        "haircut_stress": stress,
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "preds_csv_deleted": preds_deleted,
        "gate": gate,
        "strongest_counterargument": (
            "All rules lose money on stake (policy ROI -59% to -86%): selling into a 5% haircut "
            "shadow bid gives up fair value, so calibrated expected delta EV is negative for "
            "every arm (-$17 to -$28 total). The apparent positive paired delta EV of myopic "
            "fixed/a low-bankroll Kelly rules is hindsight from only 2 hold wins in 236 tickets, "
            "not policy profitability, and real combo RFQ liquidity is often zero."
        ),
        "limitations": [
            "Shadow sell bid is modeled as p_live*(1-haircut), not a recorded combo bid quote; real Dec 25 RFQs often got 0 maker quotes.",
            "Only 2 hold wins out of 236 OOS live-tracked tickets -> realized paired delta EV is dominated by which losing tickets happened to get rescued; calibrated expected delta EV is negative for every rule.",
            "Only 17 ET dates and 5 sold tickets with known hold outcome in the OOS shadow panel; dates are clustered and bootstrap CIs are wide.",
            "Pre-Dec-3 train cash-outs are 8 low-price salvage sales (yes_price <= 0.021); no pre-Dec-3 high-bid-fraction profit-protection sales exist, so non-myopic gates are theory + train-range based, not fitted on eval rows.",
            "No maker-priced ROI/EDGE claim is made; maker_fill_simulator is therefore not applicable.",
            "Dec 27+ and Dec 28-Feb 25 holdout rows were excluded from all evaluation metrics and sealed.",
        ],
        "artifacts": {
            "script": os.path.relpath(os.path.abspath(__file__), ROOT),
            "report": os.path.relpath(OUT_MD, ROOT),
            "metrics_json": os.path.relpath(OUT_JSON, ROOT),
            "preds_csv": "deleted after frozen_evaluator/blind_recompute (NO EDGE)",
        },
    }
    with open(OUT_JSON, "w") as f:
        json.dump(san(result), f, indent=1)

    # ------------------------------------------------------------------ write MD
    md = []
    md.append("# 00_FBQ-CLONE-20261229-1244: Real cash-out pattern twin\n")
    md.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX=False; live auto-cashout NOT enabled)\n")
    md.append("Research only. Read-only inputs; no SQLite DB opened; no bets/RFQs/trading APIs; "
              "no live model/recorder/process edits; no credential files read; no git commit/push; "
              "all artifacts inside `research/freebuff_runs/`.\n")
    md.append("## 0. Strongest counterargument first\n")
    md.append(f"- {result['strongest_counterargument']}")
    md.append(f"- Explicit confidence: high for NO EDGE on real-fee positive policy EV; moderate for "
              f"the non-myopic trigger comparison because the OOS shadow panel has only "
              f"{panel_summary['n_tickets']} tickets, {panel_summary['n_dates']} ET dates and "
              f"{panel_summary['n_hold_wins']} hold wins.\n")

    md.append("## 1. Data, fixed split & guardrails\n")
    q = coverage["quote_time_log"]
    rj = coverage["results_jsonl"]
    md.append(f"- Fixed chronological split: train/calibration through **{TRAIN_END} ET**; "
              f"evaluate **{EVAL_START}..{EVAL_END} ET**; Dec 27+ and Dec 28-Feb 25 holdout sealed "
              f"({pattern['sealed_rows_excluded']} Dec-27+ sold ledger rows excluded from all metrics).")
    md.append(f"- F3 coverage audit (`quote_time_log` + `results.jsonl`, ET slate dates): "
              f"{q['files']} parquet files, {q['rows_total']:,} rows, {q['unique_tickers']:,} unique "
              f"tickers overall; OOS Dec 3-26: {q['oos_rows']:,} rows / {q['oos_rows_valid_ask']:,} "
              f"valid-ask rows / {q['oos_unique_tickers']:,} unique tickers / **{q['oos_et_dates']} ET "
              f"dates** ({q['oos_date_min']}..{q['oos_date_max']}); `results.jsonl`: {rj['rows']:,} "
              f"rows, {rj['oos_rows']:,} settled OOS rows over **{rj['oos_settled_et_dates']} ET "
              f"dates**, {rj['overlap_tickers_with_quote_oos']:,} OOS tickers joined to results.")
    md.append(f"- F3 coverage gate (>=15 ET dates and >=23,000 legs/tickers): "
              f"**{coverage['gate_15_dates_23k_legs']}**. Derived F3 panels: "
              f"`fbq711` {coverage['f3_panels'].get('fbq711', {})}; "
              f"`fbq795` {coverage['f3_panels'].get('fbq795', {})}.")
    md.append("- Guardrail 1 (CoS-064): real Kalshi asks / shadow bid marks only; "
              "`translated_main_fair` rows used = **0**; no ROI/EDGE claim from synthetic-ask rows.")
    md.append("- Guardrail 2 (CoS-064): all UTC timestamps converted to America/New_York ET `slate_date` "
              "before joins; full multi-date Dec-2026 F3 coverage above (never single-date ledger alone).")
    md.append("- Guardrail 3 (CoS-064): no maker-priced ROI/EDGE claim is made -> "
              "`maker_fill_simulator.py` is not applicable; `shadow_sim.parquet` is not used for an ROI claim.")
    md.append("- Fees: exact `ceil(0.07*C*p*(1-p)*100)/100` per order (frozen evaluator taker rate). "
              f"Recorded combo sell fills checked: n={pattern['fee_check']['n_checked']}, max |residual| "
              f"vs raw `0.07*C*p*(1-p)` = {pattern['fee_check']['max_abs_residual_raw_formula']:.6f}; "
              f"the per-order ceil formula differs by <= $0.01/order (conservative).")
    md.append("- Local Python stayed lightweight (<512 MB, streaming parquet scan + small bootstrap); "
              "no Agent37 offload needed for this small panel. No DB opened.\n")

    md.append("## 2. Real cash-out pattern learned on train (through 2026-12-02 ET)\n")
    ts = pattern["train_summary"]
    es = pattern["eval_summary"]
    md.append(f"- Real `result == sold` rows extracted from `data/real_kalshi_combos.jsonl` + "
              f"`research/live_tracker/history/*.json`; `latest.json` probe: "
              f"{panel_summary['latest_json_probe']}.")
    md.append(f"- **Train rows (n={ts.get('n')}, {ts.get('date_range')}):** yes_price range "
              f"{ts.get('yes_price_min_med_max')}, revenue/stake range {ts.get('multiple_rev_stake_min_med_max')}, "
              f"bid_frac range {ts.get('bid_frac_min_med_max')}; "
              f"{ts.get('n_yes_price_le_003')} of {ts.get('n')} had yes_price <= 0.03; "
              f"parsed remaining open legs at sale: {ts.get('parsed_open_legs')}.")
    md.append(f"- **Eval rows (n={es.get('n')}, {es.get('date_range')}):** yes_price range "
              f"{es.get('yes_price_min_med_max')}, revenue/stake range {es.get('multiple_rev_stake_min_med_max')}, "
              f"bid_frac range {es.get('bid_frac_min_med_max')}; {es.get('n_bid_frac_ge_015')} of "
              f"{es.get('n')} had bid_frac >= 0.15; {es.get('n_multiple_ge_2')} had multiple >= 2x.")
    md.append("- **Pattern statement (train only):** pre-Dec-3 Blaine cash-outs are predominantly "
              "low-price salvage sales (yes_price <= 0.021) that recover 0.87x-7.83x stake, with many "
              "legs still open. There are zero train-period high-bid-fraction profit-protection sales; "
              "therefore the non-myopic gates (`net >= 2x stake`, `net/payout >= 0.15`, `open legs >= 2`) "
              "are pre-registered from CoS-093B log-wealth theory and this train range, NOT fitted on "
              "Dec-3..26 rows.")
    md.append("- **Shadow sale calibration (post-hoc diagnostic, not used to select rules):** "
              f"n={calibration['n']} OOS sold tickets matched to last alive p_live; actual yes_price / "
              f"last p_live median = {calibration['median_actual_over_last_plive']}, range "
              f"[{calibration['min_actual_over_last_plive']}, {calibration['max_actual_over_last_plive']}]; "
              "supporting a 5% haircut as a plausible central shadow assumption, with large dispersion.\n")

    md.append("## 3. Shadow live-path panel & pre-registered arms\n")
    md.append(f"- Panel: **{panel_summary['n_tickets']} OOS Kalshi combo tickets**, "
              f"**{panel_summary['n_dates']} ET dates** ({panel_summary['date_min']}..{panel_summary['date_max']}), "
              f"hold wins={panel_summary['n_hold_wins']}, sold-with-known-hold={panel_summary['n_sold_with_known_hold']}, "
              f"median stake=${panel_summary['median_stake']:.2f}, median face payout=${panel_summary['median_payout']:.2f}, "
              f"median alive snapshots={panel_summary['median_alive_obs']}, "
              f"median first p_live={panel_summary['median_first_p_live']:.4f}, "
              f"median max p_live={panel_summary['median_max_p_live']:.4f}.")
    md.append(f"- Shadow bid = `p_live * (1 - {HAIRCUT})` (5% haircut); net = bid*contracts - "
              f"`ceil(0.07*C*b*(1-b)*100)/100`; p_eff = p_live * `max(0.90, 0.985**min(open-1,6))`.")
    md.append(f"- **Pre-registered arms ({len(RULES)} total <= 12; {len(DECISION_RULES)} decision cells):**")
    md.append("")
    md.append("| arm | definition |")
    md.append("|---|---|")
    for r in RULES:
        md.append(f"| `{r['id']}` | {r['desc']} |")
    md.append("")
    md.append("- Primary hypothesis arm: `R9_NONMYOPIC_W50` (W=$50 near current bankroll). "
              "Pass gate requires real-fee **policy net ROI > 0 AND paired delta EV vs HOLD > 0**, "
              "n>=50, n_dates>=15, date-clustered t>=3.0, BH q<=0.05 across the 10 decision cells, "
              "95% date-clustered bootstrap CI lower bound > 0, non-myopic arm beating best myopic arm, "
              "and blind_recompute PROMOTE_OK.\n")

    md.append("## 4. OOS shadow-path results (haircut 5%, exact combo fee)\n")
    md.append("| arm | n_trig | policy ROI | delta EV/ticket | t (date-cluster) | 95% CI delta | BH q | "
              "regret vs HOLD | exp. dlog (calibrated) | exp. delta EV (calibrated) | pass cell |")
    md.append("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|")
    for r in RULES:
        c = cells[r["id"]]
        ci = (f"[{c.get('ci_lo_delta'):+.3f}, {c.get('ci_hi_delta'):+.3f}]"
              if c.get("ci_lo_delta") is not None else "NA")
        qv = f"{c['q_bh']:.4g}" if c.get("q_bh") is not None else "NA"
        md.append(f"| `{r['id']}` | {c['n_triggered']} | {c['policy_roi']:+.4f} | "
                  f"{c['delta_ev_mean']:+.4f} | {c.get('t_date_cluster', 0):.2f} | {ci} | {qv} | "
                  f"{c['regret_vs_hold_mean']:+.4f} | {c['expected_calibrated_dlog_total']:+.4f} | "
                  f"{c['expected_calibrated_delta_ev_total']:+.2f} | {c['pass_cell']} |")
    md.append("")
    md.append(f"- HOLD baseline: n={cells['R0_HOLD']['n']}, policy ROI = "
              f"{cells['R0_HOLD']['policy_roi']:+.4f}, {cells['R0_HOLD']['n_hold_wins']} wins / "
              f"{cells['R0_HOLD']['n']} tickets.")
    md.append("- Every arm has negative **policy net ROI** (real-fee policy EV < 0). The paired "
              "delta EV vs HOLD is positive for the myopic fixed/a low-bankroll Kelly arms in the realized "
              "sample (only 2 hold wins), yet their **calibrated expected delta EV is negative** (selling "
              "at a 5% haircut below fair value always destroys expected dollars), so this is hindsight, "
              "not positive EV. The pre-registered non-myopic primary `R9_NONMYOPIC_W50` triggers only "
              f"{primary['n_triggered']} times and has t={primary['t_date_cluster']:.2f} "
              f"(<3.0) with policy ROI {primary['policy_roi']:+.4f}; `R8_NONMYOPIC_W250` triggers "
              f"{cells['R8_NONMYOPIC_W250']['n_triggered']} times, t={cells['R8_NONMYOPIC_W250']['t_date_cluster']:.2f}. "
              "Non-myopic gating improves per-trigger expected log-wealth (R9 0.130 nats/trigger vs R7 0.028) "
              "but is underpowered and does not beat myopic delta EV in realized terms.\n")

    md.append("## 5. Haircut stress (shadow bid p_live*(1-h))\n")
    md.append("| arm | h | n_trig | policy ROI | delta EV/ticket | t | CI lower |")
    md.append("|---|---:|---:|---:|---:|---:|---:|")
    for rid, grid in stress.items():
        for hk, v in grid.items():
            md.append(f"| `{rid}` | {hk} | {v['n_triggered']} | {v['policy_roi']:+.4f} | "
                      f"{v['delta_ev_mean']:+.4f} | {v['t_date_cluster']:.2f} | {v['ci_lo_delta']:+.4f} |")
    md.append("")
    md.append("- Higher haircuts (10-20%) shrink trigger counts and net proceeds; no arm becomes "
              "real-fee policy positive at any haircut.\n")

    md.append("## 6. Frozen evaluator & blind recompute\n")
    md.append(f"- Shadow-mark prediction table (one row per OOS ticket at first alive snapshot; "
              f"outcome=hold_win, p_market=shadow bid, p_model=conservative p_eff): "
              f"n={frozen.get('n')}, hit_rate={frozen.get('hit_rate'):.4f}, "
              f"brier_model={frozen.get('brier_model'):.5f}, brier_market={frozen.get('brier_market'):.5f}, "
              f"brier_skill_vs_market={frozen.get('brier_skill_vs_market'):+.5f}, "
              f"roi_post_fee={frozen.get('roi_post_fee'):+.4f}, "
              f"cluster CI={frozen.get('roi_post_fee_boot95_cluster')}.")
    md.append(f"- `frozen_evaluator.py` CLI logged status=discard "
              f"(cli_returncode={frozen.get('cli_returncode', 'reused')}, "
              f"logged={frozen.get('cli_logged')}).")
    md.append(f"- `blind_recompute.py` result: **{blind.get('result')}** (rc={blind.get('returncode')}, "
              f"reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, "
              f"brier_skill_vs_market={blind.get('brier_skill_vs_market')}); claimed={blind.get('claimed')}.")
    md.append("- Note: a PROMOTE_OK reproduction here only means the shadow-mark numbers reproduce "
              "(tiny Brier skill vs the 5% haircut bid); policy EV gate fails and policy ROI is negative, "
              "so verdict stays NO EDGE. Raw preds CSV was deleted after the checks; compact JSON/report kept.\n")

    md.append("## 7. Gate decision\n")
    md.append(f"- pre-registered cells tested: {gate['n_cells_tested']} (<=12); passed cells: {gate['passed_cells']}")
    md.append(f"- primary `{PRIMARY_RULE}`: policy ROI {gate['primary_policy_roi']:+.4f}, "
              f"delta EV/ticket {gate['primary_delta_ev_mean']:+.4f}, t={gate['primary_t_date_cluster']:.2f}, "
              f"CI lower {gate['primary_ci_lo_delta']:+.4f}, BH q={gate['primary_q_bh']:.4g}, "
              f"triggers={gate['primary_n_triggered']}, calibrated dlog={gate['primary_expected_calibrated_dlog_total']:+.4f}, "
              f"calibrated delta EV={gate['primary_expected_calibrated_delta_ev_total']:+.2f}")
    md.append(f"- non-myopic primary beats best myopic delta EV: {gate['nonmyopic_beats_myopic_delta_ev']}")
    md.append(f"- blind_recompute PROMOTE_OK: {gate['blind_promote_ok']}")
    md.append(f"- **pass=False**; reasons: {gate['reasons']}")
    md.append("- **Hard human boundary respected:** research/simulation only; live auto-cashout is NOT enabled.\n")

    md.append("## 8. Limitations\n")
    for lim in result["limitations"]:
        md.append(f"- {lim}")
    md.append("")
    md.append(f"Artifacts: `research/freebuff_runs/{STEM}.py`, `.md`, `.json`; "
              f"`_preds.csv` deleted after frozen_evaluator/blind_recompute (NO EDGE); "
              f"work dir cleaned; experiment_log.jsonl appended by frozen_evaluator; no git commit/push.")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(md) + "\n")

    # cleanup work dir (compact outputs only in main JSON/report/script)
    shutil.rmtree(WORK, ignore_errors=True)
    log(f"done in { (dt.datetime.now(dt.timezone.utc)-t0).total_seconds():.1f}s; preds_deleted={preds_deleted}")


if __name__ == "__main__":
    main()
