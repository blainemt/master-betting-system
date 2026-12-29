#!/usr/bin/env python3
"""Lightweight zero-Grok pricing-drift monitor for Kalshi RFQ and sportsbook shortcuts.

Research & monitoring only. Read-only inputs. No bets, no APIs, no DB writes.
Writes PRICING_DRIFT_REPORT.md and appends compact metrics to
drift_metrics_history.json next to this script.

Covers:
  1) Kalshi RFQ effective multiplier / haircut by leg count, correlation type,
     *PROT flag, sport and prop mix (recomputed from real fill receipts).
  2) Alt-rung tail mispricing residuals from the latest Target-1 study JSON.
  3) Originator-to-Kalshi / retail repricing lag metrics from Target-3 JSON.

Alerts when a metric moves beyond the drift thresholds versus the rolling
baseline (median of previous runs, up to 7). Designed to run daily with only
stdlib; expected runtime < 2 seconds on local receipts.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent


def find_root() -> Path:
    for cand in [HERE] + list(HERE.parents):
        if (cand / "data").is_dir() and (cand / "research").is_dir():
            return cand
    return HERE.parents[1]


ROOT = find_root()
REAL_BETS = ROOT / "data" / "real_bets"
FB = ROOT / "research" / "freebuff_runs"
T1_JSON = FB / "fbq_pe_target1_alt_extrapolation.json"
T3_JSON = FB / "fbq_pe_target3_repricing_lag.json"
HISTORY = HERE / "drift_metrics_history.json"
REPORT = HERE / "PRICING_DRIFT_REPORT.md"
EXCL_DATES = {"2026-11-28", "2026-11-29"}
MAX_HISTORY = 60
BASELINE_WINDOW = 7

# Drift thresholds
TH_RFQ_Y_DELTA = 0.15          # log units on median y
TH_RFQ_RET_REL = 0.25          # relative change in median retention
TH_ALT_PP = 2.0                # percentage points
TH_LAG_FULL90_MIN = 30.0       # minutes
TH_LAG_CAP = 0.10              # captured fraction
TH_LAG_RESID_PP = 0.50


def parse_bool(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return None
    s = str(v).strip().lower()
    if s in ("true", "1", "yes", "y"):
        return True
    if s in ("false", "0", "no", "n"):
        return False
    return None


def norm_game(g):
    if g is None:
        return ""
    s = str(g).strip().upper()
    import re
    return re.sub(r"^\d{2}[A-Z]{3}\d{2}", "", s)


def leg_ask(l):
    for k in ("side_ask", "ask", "yes_ask", "live_ask"):
        v = l.get(k)
        if isinstance(v, (int, float)) and 0 < v <= 1:
            return float(v)
    return None


def leg_series(l):
    s = l.get("series") or l.get("market") or ""
    if not s:
        s = str(l.get("ticker") or l.get("market_ticker") or "").split("-")[0]
    return str(s).upper()


def is_prop(l):
    return bool(l.get("player")) or any(
        x in leg_series(l) for x in ("PTS", "REB", "AST", "3PT", "SOG", "REC", "RUSH", "PASS", "TD", "GOAL", "SHOT", "PROP", "RSH", "YDS")
    )


def get_price(d):
    yp = d.get("yes_price")
    if isinstance(yp, (int, float)) and 0 < yp < 1:
        return float(yp)
    fs = d.get("fills")
    if isinstance(fs, list) and fs:
        ps, ws = [], []
        for x in fs:
            if not isinstance(x, dict):
                continue
            p = None
            for k in ("yes_price_dollars", "yes_price"):
                if x.get(k) not in (None, ""):
                    try:
                        p = float(x[k]); break
                    except Exception:
                        pass
            if p is None and x.get("no_price_dollars") not in (None, ""):
                try:
                    p = 1.0 - float(x["no_price_dollars"])
                except Exception:
                    pass
            if p is not None and 0 < p < 1:
                w = float(x.get("count_fp") or x.get("contracts") or 1.0)
                if not math.isfinite(w) or w <= 0:
                    w = 1.0
                ps.append(p); ws.append(w)
        if ps:
            return sum(p * w for p, w in zip(ps, ws)) / sum(ws)
    for k in ("fill_yes_price", "fill_price", "price"):
        v = d.get(k)
        if isinstance(v, (int, float)) and 0 < v < 1:
            return float(v)
    return None


def collect_rfq_fills():
    files = sorted(set(glob.glob(str(REAL_BETS / "*.json")) + glob.glob(str(REAL_BETS / "*/*.json"))))
    rows, seen = [], set()
    n_docs = 0
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if not isinstance(d, dict) or not isinstance(d.get("legs"), list) or len(d["legs"]) < 2:
            continue
        legs = d["legs"]
        if len(legs) < 2:
            continue
        n_docs += 1
        asks = [leg_ask(l) for l in legs]
        if any(a is None for a in asks):
            continue
        p_fill = get_price(d)
        if p_fill is None:
            continue
        if parse_bool(d.get("paper")) is True or parse_bool(d.get("placed")) is False:
            continue
        ts = d.get("ts_pt") or d.get("placed_at") or d.get("logged_at_pt") or ""
        day = str(ts)[:10]
        if not day:
            for x in d.get("fills") or []:
                if isinstance(x, dict) and x.get("created_time"):
                    day = str(x["created_time"])[:10]; break
        if day in EXCL_DATES or day < "2026-10-01":
            continue
        K = len(legs)
        prod = 1.0
        for a in asks:
            prod *= a
        if prod <= 0:
            continue
        ticker = str(d.get("ticker") or d.get("market_ticker") or "")
        sig = (ticker, day, round(prod, 8), round(p_fill, 8), K)
        if ticker and sig in seen:
            continue
        seen.add(sig)
        y = math.log(p_fill / prod)
        games = []
        for l in legs:
            g = l.get("game") or l.get("game_key") or l.get("event_ticker") or ""
            if not g:
                t = str(l.get("ticker") or l.get("market_ticker") or "").split("-")
                g = t[1] if len(t) >= 2 else ""
            games.append(norm_game(g))
        cnt = Counter(g for g in games if g)
        pair_tot = K * (K - 1) / 2.0
        same_pair = sum(c * (c - 1) / 2.0 for c in cnt.values()) / pair_tot if pair_tot else 0.0
        modal = max(cnt.values()) / K if cnt else 0.0
        sports = []
        for l in legs:
            sp = str(l.get("sport") or l.get("league") or "").upper()
            if not sp:
                s = leg_series(l)
                sp = ("NBA" if s.startswith("KXNBA") else "NHL" if s.startswith("KXNHL") else
                      "NFL" if s.startswith("KXNFL") else "NCAAB" if s.startswith("KXNCAAB") else
                      "NCAAF" if s.startswith("KXNCAAF") else "UNK")
            sports.append(sp or "UNK")
        majority_sport = Counter(sports).most_common(1)[0][0] if sports else "UNK"
        series = [leg_series(l) for l in legs]
        props = [is_prop(l) for l in legs]
        prop_share = sum(props) / K
        prot_legs = sum(1 for s, l in zip(series, legs)
                        if bool(l.get("protected_picks")) or "PROT" in s or "PROT" in str(l.get("ticker", "")))
        prot_any = bool(d.get("protected_picks")) or prot_legs > 0
        rows.append({
            "ticker": ticker, "day": day, "K": K, "prod_ask": prod, "p_fill": p_fill,
            "y": y, "retention": p_fill / prod, "per_leg_ratio": math.exp(y / K),
            "mean_ask": sum(asks) / K, "same_game_pair_share": same_pair,
            "modal_game_share": modal, "majority_sport": majority_sport,
            "prop_share": prop_share, "prot_any": prot_any, "prot_leg_share": prot_legs / K,
        })
    return rows, {"receipt_json_files": len(files), "combo_docs": n_docs, "fills_usable": len(rows),
                  "day_min": min((r["day"] for r in rows), default=None),
                  "day_max": max((r["day"] for r in rows), default=None)}


def slice_metrics(rows):
    slices = {"overall": rows}

    def add(name, key, items):
        slices[key] = items

    k_buckets = {"2-10": lambda r: r["K"] <= 10, "11-25": lambda r: 11 <= r["K"] <= 25,
                 "26-50": lambda r: 26 <= r["K"] <= 50, "51-80": lambda r: 51 <= r["K"] <= 80,
                 "81+": lambda r: r["K"] >= 81}
    for b, fn in k_buckets.items():
        add(b, "K:" + b, [r for r in rows if fn(r)])
    add("prot", "PROT:yes", [r for r in rows if r["prot_any"]])
    add("prot", "PROT:no", [r for r in rows if not r["prot_any"]])
    add("corr", "corr:zero_same_game", [r for r in rows if r["same_game_pair_share"] < 0.05])
    add("corr", "corr:low_same_game", [r for r in rows if 0.05 <= r["same_game_pair_share"] < 0.15])
    add("corr", "corr:high_same_game", [r for r in rows if r["same_game_pair_share"] >= 0.15])
    add("corr", "corr:all_same_game", [r for r in rows if r["modal_game_share"] >= 0.999])
    for sp in sorted(set(r["majority_sport"] for r in rows)):
        add("sport", "sport:" + sp, [r for r in rows if r["majority_sport"] == sp])
    add("prop", "prop:all_props", [r for r in rows if r["prop_share"] >= 0.999])
    add("prop", "prop:all_game_lines", [r for r in rows if r["prop_share"] <= 0.001])
    add("prop", "prop:mixed", [r for r in rows if 0.001 < r["prop_share"] < 0.999])

    out = {}
    for key, items in slices.items():
        if not items:
            continue
        ys = sorted(r["y"] for r in items)
        rets = sorted(r["retention"] for r in items)
        plr = sorted(r["per_leg_ratio"] for r in items)
        ks = sorted(r["K"] for r in items)
        out[key] = {
            "n": len(items),
            "median_y": statistics.median(ys),
            "mean_y": sum(ys) / len(ys),
            "median_retention": statistics.median(rets),
            "mean_retention": sum(rets) / len(rets),
            "median_per_leg_ratio": statistics.median(plr),
            "median_K": statistics.median(ks),
        }
    return out


def read_alt_metrics():
    if not T1_JSON.exists():
        return {}, {"status": "missing", "path": str(T1_JSON)}
    try:
        j = json.load(open(T1_JSON))
    except Exception as e:
        return {}, {"status": "error", "error": str(e)}
    out = {}
    for r in j.get("family_tail_summary", []):
        key = f"alt:{r['source']}|{r['family']}"
        out[key] = {"tail_mae_pp": r.get("tail_mae_pp"), "tail_bias_pp": r.get("tail_bias_pp"),
                    "n_tail_rungs": r.get("n_tail_rungs")}
    for r in j.get("kalshi_empirical_tail_calibration", []):
        key = f"emp:kalshi_props|{r['side']}|{r['bucket']}"
        out[key] = {"tail_residual_pp": (r.get("tail_residual_emp_minus_book") or 0) * 100, "n": r.get("n")}
    for r in j.get("sportsbook_empirical_tail_calibration", []):
        key = f"emp:sportsbook_player|{r['side']}|{r['bucket']}"
        out[key] = {"tail_residual_pp": (r.get("tail_residual_emp_minus_book") or 0) * 100, "n": r.get("n")}
    return out, {"status": "ok", "path": str(T1_JSON), "generated_utc": j.get("generated_utc")}


def read_lag_metrics():
    if not T3_JSON.exists():
        return {}, {"status": "missing", "path": str(T3_JSON)}
    try:
        j = json.load(open(T3_JSON))
    except Exception as e:
        return {}, {"status": "error", "error": str(e)}
    out = {}
    for r in j.get("group_lag_table", []):
        g = r.get("group")
        if g in ("originator", "sharp_follower", "us_retail", "intl_retail", "kalshi"):
            out[f"lag:{g}"] = {
                "median_lag90_min": r.get("median_lag90_min"),
                "mean_cap_first": r.get("mean_cap_at_first_post_shock_snapshot"),
                "resid_pp_6h": r.get("mean_abs_resid_vs_post_shock_consensus_pp"),
                "pct_full90": r.get("pct_full90"),
                "median_lag_min": r.get("median_lag_min"),
            }
    ko = j.get("kalshi", {}).get("vs_originator", {})
    if ko:
        out["lag:kalshi_minus_originator"] = {
            "median_kalshi_minus_originator_min": ko.get("median_kalshi_minus_originator_min"),
            "n": ko.get("n_matched_nba_shocks_kalshi_moved"),
        }
    return out, {"status": "ok", "path": str(T3_JSON), "generated_utc": j.get("generated_utc")}


def median_baseline(hist, key, metric, window=BASELINE_WINDOW):
    vals = []
    for snap in hist[-window:]:
        v = snap.get(key, {})
        val = v.get(metric) if isinstance(v, dict) else None
        if isinstance(val, (int, float)) and math.isfinite(val):
            vals.append(float(val))
    return statistics.median(vals) if vals else None


def fmt(v, nd=3):
    if v is None:
        return "—"
    if isinstance(v, (int, float)) and math.isfinite(v):
        return f"{v:.{nd}f}"
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline-window", type=int, default=BASELINE_WINDOW)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    t0 = time.time()
    now = datetime.now(timezone.utc)
    rfq_rows, cov = collect_rfq_fills()
    rfq = slice_metrics(rfq_rows)
    alt, alt_cov = read_alt_metrics()
    lag, lag_cov = read_lag_metrics()

    history = []
    if HISTORY.exists():
        try:
            h = json.load(open(HISTORY))
            history = h.get("snapshots", []) if isinstance(h, dict) else h
        except Exception:
            history = []
    prior = list(history)

    alerts = []
    # RFQ drift comparisons
    rfq_rows_tbl = []
    for key in sorted(rfq.keys()):
        cur = rfq[key]
        base_y = median_baseline(prior, key, "median_y", args.baseline_window) if prior else None
        base_ret = median_baseline(prior, key, "median_retention", args.baseline_window) if prior else None
        dy = None if base_y is None else cur["median_y"] - base_y
        dret_rel = None if (base_ret in (None, 0)) else (cur["median_retention"] - base_ret) / abs(base_ret)
        status = "baseline"
        if prior and cur["n"] >= 5:
            if dy is not None and abs(dy) >= TH_RFQ_Y_DELTA and cur["n"] >= 5:
                status = "ALERT"
                alerts.append(f"RFQ haircut shift {key}: median_y {cur['median_y']:+.3f} vs baseline {base_y:+.3f} (Δ {dy:+.3f}, n={cur['n']})")
            elif dret_rel is not None and abs(dret_rel) >= TH_RFQ_RET_REL and cur["n"] >= 5:
                status = "ALERT"
                alerts.append(f"RFQ retention shift {key}: median retention {cur['median_retention']:.3f} vs {base_ret:.3f} ({dret_rel*100:+.1f}%, n={cur['n']})")
            elif dy is not None and abs(dy) >= TH_RFQ_Y_DELTA / 2:
                status = "watch"
        rfq_rows_tbl.append({
            "slice": key, "n": cur["n"], "median_K": fmt(cur["median_K"], 1),
            "median_y": fmt(cur["median_y"]), "baseline_y": fmt(base_y),
            "delta_y": fmt(dy), "median_retention": fmt(cur["median_retention"]),
            "baseline_retention": fmt(base_ret), "rel_delta_retention": "—" if dret_rel is None else f"{dret_rel*100:+.1f}%",
            "status": status,
        })

    alt_rows_tbl = []
    for key in sorted(alt.keys()):
        cur = alt[key]
        row = {"metric": key, "n": cur.get("n_tail_rungs") or cur.get("n")}
        status = "baseline"
        for metric in ("tail_mae_pp", "tail_bias_pp", "tail_residual_pp"):
            if metric not in cur:
                continue
            base = median_baseline(prior, key, metric, args.baseline_window) if prior else None
            d = None if base is None else cur[metric] - base
            row[metric] = fmt(cur[metric], 2)
            row["base_" + metric] = fmt(base, 2)
            row["delta_" + metric] = fmt(d, 2)
            if prior and d is not None and abs(d) >= TH_ALT_PP:
                status = "ALERT"
                alerts.append(f"Alt tail shift {key} {metric}: {cur[metric]:+.2f} vs {base:+.2f} (Δ {d:+.2f}pp)")
            elif prior and d is not None and abs(d) >= TH_ALT_PP / 2 and status == "baseline":
                status = "watch"
        row["status"] = status
        alt_rows_tbl.append(row)

    lag_rows_tbl = []
    for key in sorted(lag.keys()):
        cur = lag[key]
        row = {"metric": key}
        status = "baseline"
        for metric, th in [("median_lag90_min", TH_LAG_FULL90_MIN), ("mean_cap_first", TH_LAG_CAP),
                           ("resid_pp_6h", TH_LAG_RESID_PP), ("pct_full90", 10.0),
                           ("median_kalshi_minus_originator_min", TH_LAG_FULL90_MIN)]:
            if metric not in cur or cur[metric] is None:
                continue
            base = median_baseline(prior, key, metric, args.baseline_window) if prior else None
            d = None if base is None else cur[metric] - base
            row[metric] = fmt(cur[metric], 2)
            row["base_" + metric] = fmt(base, 2)
            row["delta_" + metric] = fmt(d, 2)
            if prior and d is not None and abs(d) >= th:
                status = "ALERT"
                alerts.append(f"Lag shift {key} {metric}: {cur[metric]:+.2f} vs {base:+.2f} (Δ {d:+.2f})")
            elif prior and d is not None and abs(d) >= th / 2 and status == "baseline":
                status = "watch"
        row["status"] = status
        lag_rows_tbl.append(row)

    # data coverage / freshness alerts
    if cov.get("day_max"):
        try:
            lag_days = (now.date() - datetime.strptime(cov["day_max"], "%Y-%m-%d").date()).days
            if lag_days > 3:
                alerts.append(f"Data freshness: latest real fill receipt day is {cov['day_max']} ({lag_days} days before run)")
        except Exception:
            pass
    if alt_cov.get("status") != "ok":
        alerts.append("Target-1 alt study JSON unavailable; alt-rung drift section not refreshed")
    if lag_cov.get("status") != "ok":
        alerts.append("Target-3 lag study JSON unavailable; lag drift section not refreshed")

    run_utc = now.isoformat()
    snapshot = {"run_utc": run_utc, **{k: v for k, v in rfq.items()}, **alt, **lag}
    history.append(snapshot)
    history = history[-MAX_HISTORY:]
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY, "w") as f:
        json.dump({"updated_utc": run_utc, "baseline_window": args.baseline_window,
                   "thresholds": {"rfq_y_delta": TH_RFQ_Y_DELTA, "rfq_ret_rel": TH_RFQ_RET_REL,
                                  "alt_pp": TH_ALT_PP, "lag_full90_min": TH_LAG_FULL90_MIN,
                                  "lag_cap": TH_LAG_CAP, "lag_resid_pp": TH_LAG_RESID_PP},
                   "snapshots": history}, f, indent=1)

    status = "ALERT" if alerts else ("WATCH" if any(r.get("status") == "watch" for r in rfq_rows_tbl + alt_rows_tbl + lag_rows_tbl) else "OK")
    md = []
    md.append("# Pricing Drift Report — Sportsbook / Kalshi RFQ Pricing Engine Monitor\n")
    md.append(f"Generated: {run_utc}  |  Status: **{status}**  |  Runs in history: {len(history)}  |  "
              f"Baseline: median of previous {min(len(prior), args.baseline_window)} run(s)\n")
    md.append("Research & monitoring only. Zero live bets, zero APIs, zero DB writes. Inputs: real fill receipts, "
              "Target-1 alt-extrapolation JSON, Target-3 repricing-lag JSON (all read-only).\n")
    md.append("## 1. Alerts\n")
    if alerts:
        for a in alerts:
            md.append(f"- **ALERT** — {a}")
    else:
        md.append("- **No material pricing drift vs rolling baseline.**")
        md.append("- First run (or unchanged data): baselines are initialized from current study metrics; subsequent runs compare against the rolling median.")
    md.append("")
    md.append("## 2. RFQ effective multiplier / haircut monitor\n")
    md.append("`y = log(p_fill / product(real leg side asks))`; positive y = fill price above product of real single-leg asks "
              "(correlation drag / payout multiple haircut). `retention = exp(y)`; `per_leg_ratio = exp(y/K)`.\n")
    md.append("| slice | n | median K | median y | baseline y | Δ y | median retention | baseline retention | Δ retention | status |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in rfq_rows_tbl:
        md.append(f"| {r['slice']} | {r['n']} | {r['median_K']} | {r['median_y']} | {r['baseline_y']} | {r['delta_y']} | "
                  f"{r['median_retention']} | {r['baseline_retention']} | {r['rel_delta_retention']} | {r['status']} |")
    md.append("")
    md.append("## 3. Alt-rung tail mispricing residuals\n")
    md.append("Tail residual in probability percentage points: `book tail - model tail` for family rows; "
              "`empirical hit - book prob` for `emp:` rows. Positive = tail priced higher than model/realized.\n")
    md.append("| metric | n | value | baseline | delta | status |")
    md.append("|---|---:|---:|---:|---:|---|")
    for r in alt_rows_tbl:
        val = r.get("tail_mae_pp", r.get("tail_bias_pp", r.get("tail_residual_pp")))
        base = r.get("base_tail_mae_pp", r.get("base_tail_bias_pp", r.get("base_tail_residual_pp")))
        dl = r.get("delta_tail_mae_pp", r.get("delta_tail_bias_pp", r.get("delta_tail_residual_pp")))
        md.append(f"| {r['metric']} | {r['n']} | {val} | {base} | {dl} | {r['status']} |")
    md.append("")
    md.append("## 4. Originator-to-follower / Kalshi lag monitor\n")
    md.append("| metric | measured | baseline | delta | status |")
    md.append("|---|---:|---:|---:|---|")
    for r in lag_rows_tbl:
        parts = []
        for m in ("median_lag90_min", "mean_cap_first", "resid_pp_6h", "pct_full90", "median_kalshi_minus_originator_min"):
            if m in r:
                parts.append(f"{m}={r[m]} (base {r.get('base_'+m)} Δ {r.get('delta_'+m)})")
        md.append(f"| {r['metric']} | " + "; ".join(parts) + f" | {r['status']} |")
    md.append("")
    md.append("## 5. Coverage & data freshness\n")
    md.append(f"- Receipt files scanned: {cov.get('receipt_json_files')}; combo docs: {cov.get('combo_docs')}; usable fills: {cov.get('fills_usable')}; fill day range: {cov.get('day_min')} .. {cov.get('day_max')}")
    md.append(f"- Alt study: {alt_cov.get('status')} (generated {alt_cov.get('generated_utc')})")
    md.append(f"- Lag study: {lag_cov.get('status')} (generated {lag_cov.get('generated_utc')})")
    md.append(f"- History file: `{HISTORY.name}` ({len(history)} snapshots)\n")
    md.append("## 6. Drift thresholds and pod actions\n")
    md.append("| Trigger | Threshold | Likely meaning | Pod action |")
    md.append("|---|---|---|---|")
    md.append(f"| RFQ median log-drag shift | |Δy| ≥ {TH_RFQ_Y_DELTA} log units (or retention Δ ≥ {int(TH_RFQ_RET_REL*100)}%) | Maker tightened/loosened correlation haircut or changed multiplier ladder | Re-check same-game / high-K ticket EV vs real asks; adjust target multiple / skip tight cells |")
    md.append(f"| Alt tail residual shift | |Δ| ≥ {TH_ALT_PP} pp | Book changed alt extrapolation model or moved tail floor/ceiling | Re-price 85–95% alt legs; check newly fatter tail cells for value; stop claiming tightened cells |")
    md.append(f"| Originator/Kalshi lag shift | lag90 Δ ≥ {TH_LAG_FULL90_MIN:.0f} min or shock-capture Δ ≥ {TH_LAG_CAP:.2f} or residual Δ ≥ {TH_LAG_RESID_PP:.2f}pp | Feed/repricing model change or execution delay | Tighten stale-quote sniper windows / reduce resting exposure while repricing is slow |")
    md.append("")
    md.append("## 7. How to run\n")
    md.append("```bash\npython3 research/freebuff_runs/rfq_monitor/pricing_drift_monitor.py\n```")
    md.append("Run daily (or after each new fill batch / odds refresh). The script is stdlib-only and opens only read-only receipts and study JSONs. "
              "History is appended to `drift_metrics_history.json`; copy the directory to `research/rfq_monitor/` if the Morning Brief reads that path.\n")

    REPORT.write_text("\n".join(md))
    if not args.quiet:
        print(json.dumps({"status": status, "alerts": alerts, "n_history": len(history),
                          "n_fills": cov.get("fills_usable"), "report": str(REPORT),
                          "seconds": round(time.time() - t0, 2)}, indent=1))


if __name__ == "__main__":
    main()
