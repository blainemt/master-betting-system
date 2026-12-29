#!/usr/bin/env python3
"""
CoS-085C: Downside-Tail Calibration & Empirical OOS 85%+/90%+ Gate Audit
Strictly follows PREREG.md (commit 77d294fee).
Paper-only, read-only, memory-lean.
"""
import gc
import json
import math
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
OUT_DIR = f"{ROOT}/research/model_researcher/cos085c_downside_cal_gate_2026-12-25"
ET = ZoneInfo("America/New_York")

BANDS = [
    ("0.70-0.75", 0.70, 0.75, False),
    ("0.75-0.80", 0.75, 0.80, False),
    ("0.80-0.85", 0.80, 0.85, False),
    ("0.85-0.90", 0.85, 0.90, False),
    ("0.90-0.95", 0.90, 0.95, False),
    ("0.95-0.99", 0.95, 0.9901, True),
]
UPPER_BANDS = BANDS[2:]  # [0.80, 0.99]

DATE_RE = re.compile(r"-([0-9]{2}[A-Z]{3}[0-9]{2})")
MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}


def parse_ticker_date(mt: str):
    m = DATE_RE.search(mt)
    if not m:
        return None
    s = m.group(1)
    mm = MONTHS.get(s[2:5])
    if mm is None:
        return None
    return f"20{s[:2]}-{mm:02d}-{s[5:7]}"


def parse_et_date(ts_str, fallback_ticker=None):
    if ts_str:
        try:
            dt = datetime.fromisoformat(str(ts_str).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(ET).date().isoformat()
        except Exception:
            pass
    if fallback_ticker:
        return parse_ticker_date(fallback_ticker)
    return None


def parse_game_key(mt: str):
    parts = mt.split("-")
    return "-".join(parts[:2]) if len(parts) >= 2 else mt


def fee_ceil(ask: float) -> float:
    return math.ceil(7.0 * ask * (1.0 - ask)) / 100.0


def fee_cont(ask: float) -> float:
    return 0.07 * ask * (1.0 - ask)


def band_of(v):
    if v is None or not math.isfinite(v):
        return None
    for name, lo, hi, inc_hi in BANDS:
        if inc_hi:
            if lo <= v <= hi:
                return name
        else:
            if lo <= v < hi:
                return name
    return None


def wilson_lo(k: int, n: int, z: float = 1.959963984540054) -> float:
    if n <= 0:
        return 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = p + z * z / (2.0 * n)
    rad = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)
    return max(0.0, (center - rad) / denom)


def cluster_boot_mean_ci(rows, val_fn, B=2000, seed=42):
    """Date-clustered bootstrap 95% CI for mean of val_fn(row)."""
    by_date = defaultdict(list)
    for r in rows:
        v = val_fn(r)
        if v is not None and math.isfinite(v):
            by_date[r["slate_date_et"]].append(v)
    dates = sorted(by_date.keys())
    D = len(dates)
    if D == 0:
        return (None, None, None)
    sums = np.array([sum(by_date[d]) for d in dates], dtype=np.float64)
    cnts = np.array([len(by_date[d]) for d in dates], dtype=np.float64)
    pt = float(sums.sum() / cnts.sum())
    if D == 1:
        return (pt, pt, pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    b_sums = sums[idx].sum(axis=1)
    b_cnts = cnts[idx].sum(axis=1)
    boots = b_sums / b_cnts
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return (pt, float(lo), float(hi))


def cluster_boot_roi_ci(rows, fee_fn, B=2000, seed=42):
    """Date-clustered bootstrap 95% CI for taker ROI = sum(y - ask - fee) / sum(ask + fee)."""
    by_date = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        ask = r.get("ask")
        if ask is None or not (0.0 < ask < 1.0):
            continue
        c = ask + fee_fn(ask)
        pnl = (1.0 if r["y"] == 1 else 0.0) - c
        by_date[r["slate_date_et"]][0] += pnl
        by_date[r["slate_date_et"]][1] += c
    dates = sorted(by_date.keys())
    D = len(dates)
    if D == 0:
        return (None, None, None)
    pnls = np.array([by_date[d][0] for d in dates], dtype=np.float64)
    costs = np.array([by_date[d][1] for d in dates], dtype=np.float64)
    pt = float(pnls.sum() / costs.sum()) if costs.sum() > 0 else None
    if D == 1:
        return (pt, pt, pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    b_p = pnls[idx].sum(axis=1)
    b_c = costs[idx].sum(axis=1)
    boots = np.where(b_c > 0, b_p / b_c, 0.0)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return (pt, float(lo), float(hi))


def eval_cell(rows, n_instances=None):
    n_u = len(rows)
    if n_u == 0:
        return None
    k = sum(r["y"] for r in rows)
    hit = k / n_u
    dates = {r["slate_date_et"] for r in rows if r.get("slate_date_et")}
    games = {r["game_key"] for r in rows if r.get("game_key")}
    asks = [r["ask"] for r in rows if r.get("ask") is not None]
    pcals = [r["p_cal"] for r in rows if r.get("p_cal") is not None]
    mean_ask = float(np.mean(asks)) if asks else None
    mean_pcal = float(np.mean(pcals)) if pcals else None
    cal_err_pcal = (hit - mean_pcal) if mean_pcal is not None else None
    cal_err_ask = (hit - mean_ask) if mean_ask is not None else None
    w_lo = wilson_lo(k, n_u)
    _, cb_lo, cb_hi = cluster_boot_mean_ci(rows, lambda r: float(r["y"]), B=2000, seed=42)
    roi_ceil, roi_ceil_lo, roi_ceil_hi = cluster_boot_roi_ci(rows, fee_ceil, B=2000, seed=42)
    roi_cont, roi_cont_lo, roi_cont_hi = cluster_boot_roi_ci(rows, fee_cont, B=2000, seed=42)

    # Locked fail-closed gate rules from PREREG.md
    pcal_ok = True if cal_err_pcal is None else (cal_err_pcal >= -0.025)
    gate_85 = bool(
        n_u >= 30
        and len(dates) >= 7
        and hit >= 0.85
        and (cb_lo is not None and cb_lo >= 0.80)
        and w_lo >= 0.80
        and (mean_ask is not None and mean_ask >= 0.80)
        and pcal_ok
    )
    gate_90 = bool(
        n_u >= 30
        and len(dates) >= 7
        and hit >= 0.90
        and (cb_lo is not None and cb_lo >= 0.85)
        and w_lo >= 0.85
        and (mean_ask is not None and mean_ask >= 0.85)
        and pcal_ok
    )

    return {
        "n_instances": int(n_instances if n_instances is not None else n_u),
        "n_unique_contracts": int(n_u),
        "n_dates": int(len(dates)),
        "n_games": int(len(games)),
        "mean_ask": round(mean_ask, 4) if mean_ask is not None else None,
        "mean_p_cal": round(mean_pcal, 4) if mean_pcal is not None else None,
        "empirical_hit_rate": round(hit, 4),
        "cal_error_vs_pcal": round(cal_err_pcal, 4) if cal_err_pcal is not None else None,
        "cal_error_vs_ask": round(cal_err_ask, 4) if cal_err_ask is not None else None,
        "wilson_95_lo": round(w_lo, 4),
        "cluster_boot_95_lo": round(cb_lo, 4) if cb_lo is not None else None,
        "cluster_boot_95_hi": round(cb_hi, 4) if cb_hi is not None else None,
        "net_taker_roi_ceil": round(roi_ceil, 4) if roi_ceil is not None else None,
        "net_taker_roi_ceil_ci95": [round(roi_ceil_lo, 4), round(roi_ceil_hi, 4)] if roi_ceil_lo is not None else None,
        "net_taker_roi_cont": round(roi_cont, 4) if roi_cont is not None else None,
        "gate_85_pass": gate_85,
        "gate_90_pass": gate_90,
    }


def load_dataset_a():
    """Real settled Kalshi combo legs from data/real_kalshi_combos.jsonl."""
    latest_lg = {}
    with open(f"{ROOT}/data/real_kalshi_combos.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if r.get("row_type") == "leg_grades":
                tk = r.get("ticker") or r.get("ref_id")
                latest_lg[tk] = r

    # Group by (market_ticker, side) for deduplication, also track instance counts and floor_tier
    by_contract = defaultdict(list)
    floor_rows = defaultdict(list)
    inst_count = 0

    for tk, rec in latest_lg.items():
        ftier = rec.get("floor_tier")
        if ftier is None:
            ftier = rec.get("builder_model_floor")
        for l in rec.get("legs", []):
            out = l.get("outcome")
            if out not in ("hit", "miss"):
                continue
            inst_count += 1
            mt = l.get("market_ticker", "")
            side = (l.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            sp = (l.get("sport_from_series") or l.get("sport") or "unknown").lower()
            if sp == "cbb":
                sp = "ncaab"
            elif sp == "cfb":
                sp = "ncaaf"
            ser = l.get("series") or (mt.split("-")[0] if "-" in mt else "unknown")
            dt = parse_ticker_date(mt)
            if not dt:
                continue
            ask = l.get("side_ask")
            if ask is not None:
                try:
                    ask = float(ask)
                    if not (0.0 < ask < 1.0):
                        ask = None
                except Exception:
                    ask = None
            pcal = l.get("p_cal") if l.get("p_cal") is not None else l.get("cal_use")
            if pcal is not None:
                try:
                    pcal = float(pcal)
                    if not (0.0 < pcal < 1.0):
                        pcal = None
                except Exception:
                    pcal = None
            mp = l.get("model_p")
            if mp is not None:
                try:
                    mp = float(mp)
                    if not (0.0 < mp < 1.0):
                        mp = None
                except Exception:
                    mp = None
            y = 1 if out == "hit" else 0
            item = {
                "ticker": mt,
                "side": side,
                "sport": sp,
                "series": ser,
                "is_prot": ser.endswith("PROT"),
                "slate_date_et": dt,
                "game_key": parse_game_key(mt),
                "ask": ask,
                "p_cal": pcal,
                "model_p": mp,
                "y": y,
                "floor_tier": str(ftier) if ftier is not None else "unknown",
            }
            by_contract[(mt, side)].append(item)
            if ftier is not None:
                floor_rows[(str(ftier), mt, side)].append(item)

    dedup = []
    for (mt, side), items in by_contract.items():
        asks = [x["ask"] for x in items if x["ask"] is not None]
        pcals = [x["p_cal"] for x in items if x["p_cal"] is not None]
        mps = [x["model_p"] for x in items if x["model_p"] is not None]
        base = dict(items[0])
        base["ask"] = float(np.median(asks)) if asks else None
        base["p_cal"] = float(np.median(pcals)) if pcals else None
        base["model_p"] = float(np.median(mps)) if mps else None
        base["n_inst"] = len(items)
        dedup.append(base)

    # Deduplicated per (floor_tier, market_ticker, side)
    floor_dedup = defaultdict(list)
    for (ft, mt, side), items in floor_rows.items():
        asks = [x["ask"] for x in items if x["ask"] is not None]
        pcals = [x["p_cal"] for x in items if x["p_cal"] is not None]
        base = dict(items[0])
        base["ask"] = float(np.median(asks)) if asks else None
        base["p_cal"] = float(np.median(pcals)) if pcals else None
        base["n_inst"] = len(items)
        floor_dedup[(ft, side)].append(base)

    return dedup, inst_count, floor_dedup


def load_dataset_b():
    """Prospective forward-tracker panel (latest pre-tip snapshot per (ticker, side))."""
    res_map = {}
    with open(f"{ROOT}/research/forward_tracker/results.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if r.get("result") in ("yes", "no"):
                res_map[r["ticker"]] = r["result"]

    # Keep latest pre-tip snapshot per (ticker, side)
    best = {}
    n_raw = 0
    with open(f"{ROOT}/research/forward_tracker/log.jsonl") as f:
        for line in f:
            r = json.loads(line)
            tk = r.get("ticker", "")
            res = res_map.get(tk)
            if res is None:
                continue
            side = (r.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            ask = r.get("ask")
            bid = r.get("bid")
            cal_p = r.get("cal_p")
            mp = r.get("model_p")
            if ask is None or bid is None or cal_p is None or mp is None:
                continue
            try:
                ask = float(ask)
                bid = float(bid)
                cal_p = float(cal_p)
                mp = float(mp)
            except Exception:
                continue
            if not (0.0 < bid <= ask < 1.0 and 0.0 < cal_p < 1.0 and 0.0 < mp < 1.0):
                continue

            # Pre-tip filter: keep computed_at/captured_at <= tip if both parseable
            tip = r.get("tip") or ""
            comp = r.get("computed_at") or r.get("captured_at") or r.get("model_generated") or ""
            if tip and comp:
                try:
                    t_dt = datetime.fromisoformat(tip.replace("Z", "+00:00"))
                    c_dt = datetime.fromisoformat(comp.replace("Z", "+00:00"))
                    if t_dt.tzinfo is None:
                        t_dt = t_dt.replace(tzinfo=timezone.utc)
                    if c_dt.tzinfo is None:
                        c_dt = c_dt.replace(tzinfo=timezone.utc)
                    if c_dt > t_dt:
                        continue
                except Exception:
                    pass

            n_raw += 1
            key = (tk, side)
            prev = best.get(key)
            if prev is None or comp >= prev[0]:
                sp = (r.get("sport") or "unknown").lower()
                if sp == "cbb":
                    sp = "ncaab"
                ser = tk.split("-")[0] if "-" in tk else "unknown"
                dt_et = parse_et_date(tip, tk)
                if not dt_et:
                    continue
                y = 1 if res == side else 0
                best[key] = (
                    comp,
                    {
                        "ticker": tk,
                        "side": side,
                        "sport": sp,
                        "series": ser,
                        "is_prot": ser.endswith("PROT"),
                        "slate_date_et": dt_et,
                        "game_key": parse_game_key(tk),
                        "bid": bid,
                        "ask": ask,
                        "mid": 0.5 * (bid + ask),
                        "p_cal": cal_p,
                        "model_p": mp,
                        "cal_method": r.get("cal_method") or "",
                        "y": y,
                        "n_inst": 1,
                    },
                )

    rows = [v[1] for v in best.values()]
    del best, res_map
    gc.collect()
    return rows, n_raw


def build_gate_tables(rows, label):
    tables = {"dataset": label, "by_sport_side_ask": {}, "by_sport_side_pcal": {},
              "by_series_side_ask": {}, "by_series_side_pcal": {},
              "by_sport_prot_side_ask": {}}

    groups = {
        "by_sport_side_ask": defaultdict(list),
        "by_sport_side_pcal": defaultdict(list),
        "by_series_side_ask": defaultdict(list),
        "by_series_side_pcal": defaultdict(list),
        "by_sport_prot_side_ask": defaultdict(list),
    }
    inst_sums = {k: Counter() for k in groups}

    for r in rows:
        ab = band_of(r.get("ask"))
        pb = band_of(r.get("p_cal"))
        ni = r.get("n_inst", 1)
        if ab:
            k1 = f"{r['sport']}|{r['side']}|{ab}"
            groups["by_sport_side_ask"][k1].append(r)
            inst_sums["by_sport_side_ask"][k1] += ni

            k3 = f"{r['sport']}|{r['series']}|{r['side']}|{ab}"
            groups["by_series_side_ask"][k3].append(r)
            inst_sums["by_series_side_ask"][k3] += ni

            k5 = f"{r['sport']}|{'PROT' if r['is_prot'] else 'STD'}|{r['side']}|{ab}"
            groups["by_sport_prot_side_ask"][k5].append(r)
            inst_sums["by_sport_prot_side_ask"][k5] += ni
        if pb:
            k2 = f"{r['sport']}|{r['side']}|{pb}"
            groups["by_sport_side_pcal"][k2].append(r)
            inst_sums["by_sport_side_pcal"][k2] += ni

            k4 = f"{r['sport']}|{r['series']}|{r['side']}|{pb}"
            groups["by_series_side_pcal"][k4].append(r)
            inst_sums["by_series_side_pcal"][k4] += ni

    for gname, gdict in groups.items():
        for k in sorted(gdict.keys()):
            rs = gdict[k]
            if len(rs) < 5:  # skip tiny noise cells in JSON bloat; fail-closed default is DENY
                continue
            tables[gname][k] = eval_cell(rs, n_instances=inst_sums[gname][k])
    return tables


def logit(p):
    p = np.clip(p, 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def logloss_arr(y, p):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def brier_arr(y, p):
    return (y - p) ** 2


def walk_forward_calibrate(rows, has_mid=True):
    """
    Strictly expanding walk-forward OOS by slate_date_et per (sport, side).
    Min 5 prior dates & >=100 prior contracts per (sport, side) to fit;
    returns ONLY out-of-sample rows where all models had valid training windows.
    """
    by_ss = defaultdict(list)
    for r in rows:
        if r.get("p_cal") is None or r.get("ask") is None:
            continue
        if has_mid and r.get("mid") is None:
            continue
        by_ss[(r["sport"], r["side"])].append(r)

    oos_rows = []
    fit_params_last = {}

    for (sp, side), srows in sorted(by_ss.items()):
        dates = sorted({r["slate_date_et"] for r in srows})
        by_d = defaultdict(list)
        for r in srows:
            by_d[r["slate_date_et"]].append(r)

        train_rows = []
        train_dates = 0

        for d in dates:
            test_rows = by_d[d]
            if train_dates >= 5 and len(train_rows) >= 100:
                y_tr = np.array([x["y"] for x in train_rows], dtype=np.float64)
                pcal_tr = np.array([x["p_cal"] for x in train_rows], dtype=np.float64)
                ask_tr = np.array([x["ask"] for x in train_rows], dtype=np.float64)
                mp_tr = np.array([x["model_p"] if x.get("model_p") is not None else x["p_cal"] for x in train_rows], dtype=np.float64)
                mid_tr = np.array([x["mid"] for x in train_rows], dtype=np.float64) if has_mid else ask_tr

                # Skip if training labels are constant
                if 0 < y_tr.sum() < len(y_tr):
                    # C1: downside truncation mixture on upper tail (p_cal >= 0.70)
                    mask_up = pcal_tr >= 0.70
                    if mask_up.sum() >= 30:
                        def obj_c1(pi):
                            p = np.clip((1.0 - pi) * pcal_tr[mask_up], 1e-6, 1.0 - 1e-6)
                            return float(np.mean(logloss_arr(y_tr[mask_up], p)))
                        pi_c1 = float(minimize_scalar(obj_c1, bounds=(0.0, 0.25), method="bounded").x)
                    else:
                        pi_c1 = 0.0

                    # C1m: downside truncation mixture on mid (mid >= 0.70)
                    if has_mid:
                        mask_up_m = mid_tr >= 0.70
                        if mask_up_m.sum() >= 30:
                            def obj_c1m(pi):
                                p = np.clip((1.0 - pi) * mid_tr[mask_up_m], 1e-6, 1.0 - 1e-6)
                                return float(np.mean(logloss_arr(y_tr[mask_up_m], p)))
                            pi_c1m = float(minimize_scalar(obj_c1m, bounds=(0.0, 0.25), method="bounded").x)
                        else:
                            pi_c1m = 0.0
                    else:
                        pi_c1m = 0.0

                    # C2: market-anchored logit blend (model_p + mid) with YES cap when model_p > ask
                    if has_mid:
                        X_c2 = np.column_stack([logit(mp_tr), logit(mid_tr)])
                        clf_c2 = LogisticRegression(C=1.0, max_iter=500)
                        clf_c2.fit(X_c2, y_tr.astype(int))
                    else:
                        clf_c2 = None

                    # C3: side-stratified expanding Platt on p_cal
                    clf_c3 = LogisticRegression(C=1.0, max_iter=500)
                    clf_c3.fit(logit(pcal_tr).reshape(-1, 1), y_tr.astype(int))

                    # C4: side-stratified expanding Isotonic on p_cal
                    iso = IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds="clip")
                    iso.fit(pcal_tr, y_tr)

                    # Predict on test date d
                    pcal_te = np.array([x["p_cal"] for x in test_rows], dtype=np.float64)
                    ask_te = np.array([x["ask"] for x in test_rows], dtype=np.float64)
                    mp_te = np.array([x["model_p"] if x.get("model_p") is not None else x["p_cal"] for x in test_rows], dtype=np.float64)
                    mid_te = np.array([x["mid"] for x in test_rows], dtype=np.float64) if has_mid else ask_te

                    pred_c1 = np.where(pcal_te >= 0.70, (1.0 - pi_c1) * pcal_te, pcal_te)
                    pred_c1m = np.where(mid_te >= 0.70, (1.0 - pi_c1m) * mid_te, mid_te) if has_mid else None

                    if clf_c2 is not None:
                        X_c2_te = np.column_stack([logit(mp_te), logit(mid_te)])
                        pred_c2 = clf_c2.predict_proba(X_c2_te)[:, 1]
                        if side == "yes":
                            pred_c2 = np.where(mp_te > ask_te, np.minimum(pred_c2, mid_te), pred_c2)
                    else:
                        pred_c2 = None

                    pred_c3 = clf_c3.predict_proba(logit(pcal_te).reshape(-1, 1))[:, 1]
                    pred_c4 = iso.predict(pcal_te)

                    fit_params_last[f"{sp}|{side}"] = {
                        "last_test_date": d,
                        "n_train": len(train_rows),
                        "train_dates": train_dates,
                        "pi_c1": round(pi_c1, 5),
                        "pi_c1m": round(pi_c1m, 5) if has_mid else None,
                        "c3_intercept": round(float(clf_c3.intercept_[0]), 4),
                        "c3_slope": round(float(clf_c3.coef_[0][0]), 4),
                        "c2_coef": [round(float(clf_c2.intercept_[0]), 4), round(float(clf_c2.coef_[0][0]), 4), round(float(clf_c2.coef_[0][1]), 4)] if clf_c2 is not None else None,
                    }

                    for i, r in enumerate(test_rows):
                        rec = dict(r)
                        rec["preds"] = {
                            "B0_current_pcal": float(pcal_te[i]),
                            "B2_kalshi_ask": float(ask_te[i]),
                            "C1_downside_mix": float(pred_c1[i]),
                            "C3_oos_platt_side": float(pred_c3[i]),
                            "C4_oos_isotonic_side": float(pred_c4[i]),
                        }
                        if has_mid:
                            rec["preds"]["B1_kalshi_mid"] = float(mid_te[i])
                            rec["preds"]["C1m_downside_mix_mid"] = float(pred_c1m[i])
                            rec["preds"]["C2_mid_anchor_cap"] = float(pred_c2[i])
                        oos_rows.append(rec)

            train_rows.extend(test_rows)
            train_dates += 1

    return oos_rows, fit_params_last


def summarize_oos_models(oos_rows, model_names, baseline_p0="B0_current_pcal", baseline_mid="B1_kalshi_mid"):
    if not oos_rows:
        return {}
    out = {"n": len(oos_rows), "n_dates": len({r["slate_date_et"] for r in oos_rows}), "models": {}}

    for m in model_names:
        # Overall Brier & LogLoss with date-clustered bootstrap
        brier_pt, brier_lo, brier_hi = cluster_boot_mean_ci(oos_rows, lambda r: (r["y"] - r["preds"][m]) ** 2)
        ll_pt, ll_lo, ll_hi = cluster_boot_mean_ci(oos_rows, lambda r: float(logloss_arr(r["y"], r["preds"][m])))

        # Deltas vs B0_current_pcal
        db_pt, db_lo, db_hi = cluster_boot_mean_ci(
            oos_rows, lambda r: (r["y"] - r["preds"][m]) ** 2 - (r["y"] - r["preds"][baseline_p0]) ** 2
        )
        dll_pt, dll_lo, dll_hi = cluster_boot_mean_ci(
            oos_rows, lambda r: float(logloss_arr(r["y"], r["preds"][m]) - logloss_arr(r["y"], r["preds"][baseline_p0]))
        )

        # Deltas vs B1_kalshi_mid if available
        if baseline_mid in oos_rows[0]["preds"]:
            dllm_pt, dllm_lo, dllm_hi = cluster_boot_mean_ci(
                oos_rows, lambda r: float(logloss_arr(r["y"], r["preds"][m]) - logloss_arr(r["y"], r["preds"][baseline_mid]))
            )
            dbm_pt, dbm_lo, dbm_hi = cluster_boot_mean_ci(
                oos_rows, lambda r: (r["y"] - r["preds"][m]) ** 2 - (r["y"] - r["preds"][baseline_mid]) ** 2
            )
        else:
            dllm_pt = dllm_lo = dllm_hi = dbm_pt = dbm_lo = dbm_hi = None

        # Upper-tail ECE and per-band calibration error across [0.80, 0.99]
        bands_info = {}
        ece_num = 0.0
        ece_den = 0
        for bname, lo, hi, inc_hi in UPPER_BANDS:
            sub = [r for r in oos_rows if (lo <= r["preds"][m] <= hi if inc_hi else lo <= r["preds"][m] < hi)]
            if sub:
                hit = float(np.mean([r["y"] for r in sub]))
                mp = float(np.mean([r["preds"][m] for r in sub]))
                err = hit - mp
                ece_num += len(sub) * abs(err)
                ece_den += len(sub)
                bands_info[bname] = {"n": len(sub), "mean_p": round(mp, 4), "hit": round(hit, 4), "err": round(err, 4)}
            else:
                bands_info[bname] = {"n": 0}
        upper_ece = (ece_num / ece_den) if ece_den > 0 else None

        # Taker ROI on legs qualifying: p_cand > ask + fee_ceil(ask) + 0.01
        qual = [r for r in oos_rows if r["preds"][m] > r["ask"] + fee_ceil(r["ask"]) + 0.01]
        if qual:
            roi_c, roi_c_lo, roi_c_hi = cluster_boot_roi_ci(qual, fee_ceil)
            roi_k, roi_k_lo, roi_k_hi = cluster_boot_roi_ci(qual, fee_cont)
            q_hit = float(np.mean([r["y"] for r in qual]))
            q_ask = float(np.mean([r["ask"] for r in qual]))
        else:
            roi_c = roi_c_lo = roi_c_hi = roi_k = roi_k_lo = roi_k_hi = q_hit = q_ask = None

        out["models"][m] = {
            "brier": round(brier_pt, 5),
            "logloss": round(ll_pt, 5),
            "delta_brier_vs_B0": [round(db_pt, 5), round(db_lo, 5), round(db_hi, 5)],
            "delta_ll_vs_B0": [round(dll_pt, 5), round(dll_lo, 5), round(dll_hi, 5)],
            "delta_brier_vs_mid": [round(dbm_pt, 5), round(dbm_lo, 5), round(dbm_hi, 5)] if dbm_pt is not None else None,
            "delta_ll_vs_mid": [round(dllm_pt, 5), round(dllm_lo, 5), round(dllm_hi, 5)] if dllm_pt is not None else None,
            "upper_tail_ece_80_99": round(upper_ece, 5) if upper_ece is not None else None,
            "upper_tail_n": ece_den,
            "upper_bands": bands_info,
            "taker_qual_n": len(qual),
            "taker_qual_hit": round(q_hit, 4) if q_hit is not None else None,
            "taker_qual_mean_ask": round(q_ask, 4) if q_ask is not None else None,
            "taker_roi_ceil": [round(roi_c, 4), round(roi_c_lo, 4), round(roi_c_hi, 4)] if roi_c is not None else None,
            "taker_roi_cont": [round(roi_k, 4), round(roi_k_lo, 4), round(roi_k_hi, 4)] if roi_k is not None else None,
        }
    return out


def main():
    print("Loading Dataset A (real_kalshi_combos.jsonl)...")
    ds_a, inst_a, floor_dedup = load_dataset_a()
    dates_a = sorted({r["slate_date_et"] for r in ds_a})
    print(f"  Dataset A: {len(ds_a)} unique contracts ({inst_a} instances), {len(dates_a)} dates ({dates_a[0]}..{dates_a[-1]})")

    print("Loading Dataset B (forward_tracker/log.jsonl + results.jsonl)...")
    ds_b, raw_b = load_dataset_b()
    dates_b = sorted({r["slate_date_et"] for r in ds_b})
    print(f"  Dataset B: {len(ds_b)} unique pre-tip contracts ({raw_b} matched snapshots), {len(dates_b)} dates ({dates_b[0]}..{dates_b[-1]})")

    print("Building Empirical OOS 85%+/90%+ Gate Tables...")
    gate_a = build_gate_tables(ds_a, "real_kalshi_combos_leg_grades")
    gate_b = build_gate_tables(ds_b, "forward_tracker_pretip_settled")

    # Floor tier audit on Dataset A
    floor_audit = {}
    for (ft, side) in sorted(floor_dedup.keys()):
        rs = floor_dedup[(ft, side)]
        if len(rs) >= 10:
            floor_audit[f"floor={ft}|{side}"] = eval_cell(rs, n_instances=sum(x["n_inst"] for x in rs))

    gate_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "prereg_sha256_file": "PREREG.sha256",
        "gate_rules": {
            "default_missing_or_sparse": "DENY",
            "min_unique_contracts": 30,
            "min_dates": 7,
            "gate_85": {"min_hit": 0.85, "min_wilson_95_lo": 0.80, "min_cluster_boot_95_lo": 0.80, "min_mean_ask": 0.80, "min_cal_err_vs_pcal": -0.025},
            "gate_90": {"min_hit": 0.90, "min_wilson_95_lo": 0.85, "min_cluster_boot_95_lo": 0.85, "min_mean_ask": 0.85, "min_cal_err_vs_pcal": -0.025},
        },
        "dataset_a_live_combos": gate_a,
        "dataset_b_forward_tracker": gate_b,
        "dataset_a_floor_tier_audit": floor_audit,
    }
    with open(f"{OUT_DIR}/empirical_oos_gate_table.json", "w") as f:
        json.dump(gate_payload, f, indent=2)
    print(f"Wrote {OUT_DIR}/empirical_oos_gate_table.json")

    # Run Walk-Forward OOS Calibration Evaluation on Dataset B (full bid/mid/ask/model_p/cal_p)
    print("Running expanding walk-forward OOS calibration on Dataset B...")
    oos_b, params_b = walk_forward_calibrate(ds_b, has_mid=True)
    models_b = ["B0_current_pcal", "B1_kalshi_mid", "B2_kalshi_ask", "C1_downside_mix", "C1m_downside_mix_mid", "C2_mid_anchor_cap", "C3_oos_platt_side", "C4_oos_isotonic_side"]

    cal_results_b = {
        "all": summarize_oos_models(oos_b, models_b),
        "nba_all": summarize_oos_models([r for r in oos_b if r["sport"] == "nba"], models_b),
        "nba_yes": summarize_oos_models([r for r in oos_b if r["sport"] == "nba" and r["side"] == "yes"], models_b),
        "nba_no": summarize_oos_models([r for r in oos_b if r["sport"] == "nba" and r["side"] == "no"], models_b),
        "nhl_all": summarize_oos_models([r for r in oos_b if r["sport"] == "nhl"], models_b),
        "ncaab_all": summarize_oos_models([r for r in oos_b if r["sport"] == "ncaab"], models_b),
        "ncaab_yes": summarize_oos_models([r for r in oos_b if r["sport"] == "ncaab" and r["side"] == "yes"], models_b),
        "ncaab_no": summarize_oos_models([r for r in oos_b if r["sport"] == "ncaab" and r["side"] == "no"], models_b),
        "fit_params_last_fold": params_b,
    }

    # Run Walk-Forward OOS Calibration Replication on Dataset A (with_pcal subset)
    print("Running expanding walk-forward OOS calibration replication on Dataset A (with_pcal)...")
    ds_a_pcal = [r for r in ds_a if r.get("p_cal") is not None and r.get("ask") is not None]
    oos_a, params_a = walk_forward_calibrate(ds_a_pcal, has_mid=False)
    models_a = ["B0_current_pcal", "B2_kalshi_ask", "C1_downside_mix", "C3_oos_platt_side", "C4_oos_isotonic_side"]
    cal_results_a = {
        "all": summarize_oos_models(oos_a, models_a, baseline_mid="NONE"),
        "nba_yes": summarize_oos_models([r for r in oos_a if r["sport"] == "nba" and r["side"] == "yes"], models_a, baseline_mid="NONE"),
        "nba_no": summarize_oos_models([r for r in oos_a if r["sport"] == "nba" and r["side"] == "no"], models_a, baseline_mid="NONE"),
        "fit_params_last_fold": params_a,
    }

    # Summary of PASS vs FAIL cells for 85%+ and 90%+
    def summarize_passes(gtable):
        passes_85 = []
        passes_90 = []
        fails_upper = []
        for section in ("by_sport_side_ask", "by_series_side_ask", "by_sport_prot_side_ask"):
            for k, v in gtable[section].items():
                if v["gate_90_pass"]:
                    passes_90.append((section, k, v["n_unique_contracts"], v["n_dates"], v["empirical_hit_rate"], v["cluster_boot_95_lo"], v["mean_ask"]))
                if v["gate_85_pass"]:
                    passes_85.append((section, k, v["n_unique_contracts"], v["n_dates"], v["empirical_hit_rate"], v["cluster_boot_95_lo"], v["mean_ask"]))
                elif any(b in k for b in ("0.85-0.90", "0.90-0.95", "0.95-0.99")) and v["n_unique_contracts"] >= 20:
                    fails_upper.append((section, k, v["n_unique_contracts"], v["n_dates"], v["empirical_hit_rate"], v["cluster_boot_95_lo"], v["mean_ask"], v["cal_error_vs_ask"]))
        return {"passes_85": passes_85, "passes_90": passes_90, "notable_fails_upper": fails_upper}

    results = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_a_meta": {"n_unique": len(ds_a), "n_instances": inst_a, "n_dates": len(dates_a), "date_range": [dates_a[0], dates_a[-1]]},
        "dataset_b_meta": {"n_unique": len(ds_b), "n_raw_matched": raw_b, "n_dates": len(dates_b), "date_range": [dates_b[0], dates_b[-1]]},
        "gate_summary_a": summarize_passes(gate_a),
        "gate_summary_b": summarize_passes(gate_b),
        "oos_calibration_b": cal_results_b,
        "oos_calibration_a": cal_results_a,
    }
    with open(f"{OUT_DIR}/results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"Wrote {OUT_DIR}/results.json")

    # Compact console summary
    print("\n=== GATE SUMMARY: DATASET A (LIVE COMBOS) ===")
    print(f"  PASS 90%+: {len(results['gate_summary_a']['passes_90'])} cells")
    for x in results["gate_summary_a"]["passes_90"]:
        print("   90+ PASS:", x)
    print(f"  PASS 85%+: {len(results['gate_summary_a']['passes_85'])} cells")
    for x in results["gate_summary_a"]["passes_85"]:
        print("   85+ PASS:", x)

    print("\n=== GATE SUMMARY: DATASET B (FORWARD TRACKER) ===")
    print(f"  PASS 90%+: {len(results['gate_summary_b']['passes_90'])} cells")
    for x in results["gate_summary_b"]["passes_90"]:
        print("   90+ PASS:", x)
    print(f"  PASS 85%+: {len(results['gate_summary_b']['passes_85'])} cells")
    for x in results["gate_summary_b"]["passes_85"]:
        print("   85+ PASS:", x)

    print("\n=== OOS CALIBRATION: DATASET B (NBA YES vs NBA NO) ===")
    for seg in ("all", "nba_yes", "nba_no"):
        d = cal_results_b.get(seg, {})
        if not d: continue
        print(f"\n[{seg}] n={d['n']}, dates={d['n_dates']}")
        for m, mv in d["models"].items():
            print(f"  {m:22s} | LL={mv['logloss']:.5f} (dB0={mv['delta_ll_vs_B0']}, dMid={mv['delta_ll_vs_mid']}) | Brier={mv['brier']:.5f} | ECE80={mv['upper_tail_ece_80_99']} | qual={mv['taker_qual_n']} roi_ceil={mv['taker_roi_ceil']}")

if __name__ == "__main__":
    main()
