"""CLA-947 shadow prototype: gap-context drift checks.

UNEXECUTED. Python was refused in the runner that produced the report, so
this file has never been run or tested. Every number in the report came
from the inline jq programs in README.md. Treat this as a specification.

Research only: reads JSONL files it is given, writes nothing outside the
path it is given, places no orders, opens no database.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Tuple

SCHEMA = "cla947.gap_context_drift.v1"

# S947-1: percentage points to subtract from a history rate q >= 0.90.
# Fit on 2025-26 only (CLA-927 legs927.jsonl); see report section 4.5.
HAIRCUT_PP = {
    "floor": [(12, 16, 8.7), (17, 24, 6.2), (25, 40, 2.3), (41, 10**6, 3.3)],
    "ceiling": [(12, 16, 3.7), (17, 24, 2.2), (25, 40, 2.0), (41, 10**6, 2.4)],
}


def haircut_pp(family: str, n_hist: int, q: float) -> Optional[float]:
    """Return the S947-1 haircut in pp, 0.0 below q 0.90, None if no estimate."""
    if family not in HAIRCUT_PP or n_hist is None or n_hist < 12:
        return None
    if q < 0.90:
        return 0.0
    for lo, hi, pp in HAIRCUT_PP[family]:
        if lo <= n_hist <= hi:
            return pp
    return None


def p_shadow(family: str, n_hist: int, q: float, mid: Optional[float]) -> Optional[float]:
    """History rate after the haircut, capped at the Kalshi mid when one exists."""
    h = haircut_pp(family, n_hist, q)
    if h is None:
        return None
    p = q - h / 100.0
    return min(p, mid) if mid is not None else p


def excess_sd(rows: Iterable[dict], unit: str = "se") -> Dict[str, float]:
    """Between-unit dispersion of the calibration gap (report section 4.2).

    rows: dicts with the unit key (season or date), outcome y in {0, 1}, and
    stated probability p. Use one leg per game so rows are independent.
    Returns chi-square, observed SD of unit gaps, binomial SD and excess SD,
    the last three in percentage points.
    """
    agg: Dict[object, List[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for r in rows:
        a = agg[r[unit]]
        a[0] += 1
        a[1] += r["y"]
        a[2] += r["p"]
        a[3] += r["p"] * (1.0 - r["p"])
    gaps = [(a[1] - a[2]) / a[0] for a in agg.values()]
    m = len(gaps)
    if m < 2:
        raise ValueError("need at least two units")
    mean = sum(gaps) / m
    var_obs = sum((g - mean) ** 2 for g in gaps) / (m - 1)
    var_bin = sum(a[3] / (a[0] ** 2) for a in agg.values()) / m
    chi2 = sum((a[1] - a[2]) ** 2 / a[3] for a in agg.values() if a[3] > 0)
    return {
        "units": m,
        "chi2": chi2,
        "sd_obs_pp": 100 * math.sqrt(var_obs),
        "sd_binom_pp": 100 * math.sqrt(var_bin),
        "sd_excess_pp": 100 * math.sqrt(max(0.0, var_obs - var_bin)),
    }


def clustered_mean(values_by_cluster: Dict[object, List[float]]) -> Tuple[float, float]:
    """Mean of leg-level values with a cluster-robust SE (clusters = dates or seasons)."""
    n = sum(len(v) for v in values_by_cluster.values())
    mu = sum(sum(v) for v in values_by_cluster.values()) / n
    ss = sum((sum(v) - len(v) * mu) ** 2 for v in values_by_cluster.values())
    return mu, math.sqrt(ss) / n


def shadow_row(leg: dict, built_at_pt: str, sealed: bool) -> dict:
    """Build one cla947.gap_context_drift.v1 row from a candidate-leg dict."""
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = (ask + bid) / 2.0 if ask is not None and bid else None
    width_c = round((ask - bid) * 100) if mid is not None else None
    cal_p, q, n_hist = leg.get("cal_p"), leg.get("q"), leg.get("n_hist")
    family = leg.get("family", "other")
    h = haircut_pp(family, n_hist, q) if q is not None else None
    flags = []
    if q is not None and n_hist is not None and n_hist < 25 and q >= 0.90:
        flags.append("SHORT_HISTORY")
    if width_c is not None and width_c >= 6:
        flags.append("WIDE6")
    if cal_p is not None and ask is not None and cal_p > ask:
        flags.append("CAP_BINDS")
    return {
        "schema": SCHEMA,
        "built_at_pt": built_at_pt,
        "leg": leg.get("leg"),
        "sport": leg.get("sport"),
        "market": leg.get("market"),
        "side": leg.get("side"),
        "family": family,
        "ask": ask,
        "bid": bid,
        "mid": mid,
        "width_c": width_c,
        "volume": leg.get("volume"),
        "open_interest": leg.get("open_interest"),
        "top_size": leg.get("top_size"),
        "cal_p": cal_p,
        "model_version": leg.get("model_version"),
        "cal_method": leg.get("cal_method"),
        "cal_n": leg.get("cal_n"),
        "q": q,
        "n_hist": n_hist,
        "haircut_pp": h if h is not None else 0.0,
        "p_shadow": p_shadow(family, n_hist, q, mid) if q is not None else None,
        "p_cap_ask": min(cal_p, ask) if cal_p is not None and ask is not None else None,
        "p_cap_mid": min(cal_p, mid) if cal_p is not None and mid is not None else None,
        "flags": flags,
        "sealed": sealed,
    }


def score_sealed_ncaab_cap(reg_path: str, outcomes: Dict[str, int]) -> dict:
    """Score registered test T947-A. Call ONLY after the owner opens the holdout.

    outcomes maps the leg key (ticker:side) to 1 or 0. Returns the paired Brier
    change of p_cap_ask against cal_p on NCAAB legs with cal_p >= 0.90, with a
    date-clustered z, plus the per-date screen comparison.
    """
    by_date: Dict[str, List[float]] = defaultdict(list)
    screen: Dict[str, Dict[str, List[int]]] = defaultdict(lambda: {"raw": [], "cap": []})
    with open(reg_path, "r", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("s") != "ncaab" or r.get("cp") is None or r["cp"] < 0.90:
                continue
            y = outcomes.get(r["l"])
            if y is None or r.get("p_cap_ask") is None:
                continue
            d = r["dd"]
            by_date[d].append((y - r["p_cap_ask"]) ** 2 - (y - r["cp"]) ** 2)
            screen[d]["raw"].append(y)
            if r["p_cap_ask"] >= 0.90:
                screen[d]["cap"].append(y)
    if len(by_date) < 2:
        raise ValueError("need at least two dates")
    mu, se = clustered_mean(by_date)
    wins = sum(
        1
        for s in screen.values()
        if s["cap"] and sum(s["cap"]) / len(s["cap"]) > sum(s["raw"]) / len(s["raw"])
    )
    n = sum(len(v) for v in by_date.values())
    return {
        "legs": n,
        "dates": len(by_date),
        "brier_change": mu,
        "z": mu / se if se > 0 else None,
        "capped_screen_better_dates": wins,
        "bar_met": bool(len(by_date) >= 6 and n >= 1500 and mu <= -0.0015 and se > 0 and mu / se <= -2 and wins >= 5),
    }
