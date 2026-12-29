#!/usr/bin/env python3
"""CLA-780 shadow prototype: noise-share gate for per-cell calibrators.

Research only. Never executed by CLA-780 (the runner refuses `python3 script.py`).
Reads a JSONL leg table, writes shadow rows. Places no bets, opens no database,
sends no RFQs. Uses only the standard library.

Rule under test (see the report, section 7):
  leg_p = mid on a tight quote, unchanged, unless a per-cell calibrator passes the
  noise gate AND the forward gate. On the Dec 3-26 data no cell passes, so every
  row gets leg_p = mid and verdict KEEP_MID.

Input row fields: d (YYYY-MM-DD), sp, fam, sd, m (mid), a (ask), c (model cal_p,
optional), y (0/1 result, optional; used only for training dates < the scoring date).

Usage:
  python3 cla780_noise_gate_shadow.py --legs legs.jsonl --date 2026-12-29 --out shadow.jsonl
  python3 cla780_noise_gate_shadow.py --selftest
"""
import argparse
import json
import math
import sys
from collections import defaultdict

CAPS = (0.94, 0.95, 0.96, 0.97, 0.98, 1.0)
NOISE_SHARE_MAX = 0.5       # a cell family is "signal" only if noise < 50% of spread
SPLIT_HALF_R_MIN = 0.5      # and odd/even-date estimates agree
MIN_CELL_LEGS = 300         # per half
MIN_DATES = 10


def cell_key(r):
    return f"{r['sp']}|{r['fam']}|{r['sd']}"


def noise_share(rows, x="m", lo=0.90):
    """Le-style check: share of cross-cell gap variance explained by binomial noise."""
    dates = sorted({r["d"] for r in rows})
    half = {d: i % 2 for i, d in enumerate(dates)}
    cells = defaultdict(lambda: {"s": 0.0, "v": 0.0, "n": 0, "h": [[0.0, 0], [0.0, 0]]})
    for r in rows:
        p = r.get(x)
        if p is None or r.get("y") is None or not (lo <= p < 1):
            continue
        c = cells[cell_key(r)]
        g = r["y"] - p
        c["s"] += g
        c["v"] += p * (1 - p)
        c["n"] += 1
        h = c["h"][half[r["d"]]]
        h[0] += g
        h[1] += 1
    use = [c for c in cells.values() if min(c["h"][0][1], c["h"][1][1]) >= 40]
    k = len(use)
    if k < 3:
        return {"cells": k, "noise_share": None, "split_half_r": None}
    gaps = [c["s"] / c["n"] for c in use]
    gb = sum(gaps) / k
    vobs = sum((g - gb) ** 2 for g in gaps) / (k - 1)
    vnoise = sum(c["v"] / c["n"] ** 2 for c in use) / k
    g0 = [c["h"][0][0] / c["h"][0][1] for c in use]
    g1 = [c["h"][1][0] / c["h"][1][1] for c in use]
    m0, m1 = sum(g0) / k, sum(g1) / k
    cov = sum((a - m0) * (b - m1) for a, b in zip(g0, g1))
    den = math.sqrt(sum((a - m0) ** 2 for a in g0) * sum((b - m1) ** 2 for b in g1))
    return {
        "cells": k,
        "noise_share": vnoise / vobs if vobs > 0 else float("inf"),
        "tau2": max(vobs - vnoise, 0.0),
        "split_half_r": cov / den if den > 0 else 0.0,
    }


def eb_offsets(train, x="m", lo=0.90, min_n=30):
    """Method-of-moments James-Stein shrinkage of per-cell (y - x) gaps."""
    cells = defaultdict(lambda: [0.0, 0.0, 0])
    for r in train:
        p = r.get(x)
        if p is None or r.get("y") is None or not (lo <= p < 1):
            continue
        c = cells[cell_key(r)]
        c[0] += r["y"] - p
        c[1] += p * (1 - p)
        c[2] += 1
    stats = {k: (s / n, v / n / n) for k, (s, v, n) in cells.items() if n >= min_n}
    if len(stats) < 3:
        return {}, 0.0
    gs = [g for g, _ in stats.values()]
    gb = sum(gs) / len(gs)
    vobs = sum((g - gb) ** 2 for g in gs) / (len(gs) - 1)
    tau2 = max(vobs - sum(v for _, v in stats.values()) / len(stats), 0.0)
    return {k: g * tau2 / (tau2 + v) for k, (g, v) in stats.items()}, tau2


def pick_cap(train, x="c", lo=0.90):
    """Kaggle-style clip, chosen on trailing dates only. Useful for the model input only."""
    best, best_b = 1.0, None
    rows = [r for r in train if r.get(x) is not None and r.get("y") is not None and lo <= r[x] < 1]
    for cap in CAPS:
        b = sum((min(r[x], cap) - r["y"]) ** 2 for r in rows)
        if best_b is None or b < best_b:
            best, best_b = cap, b
    return best


def shadow(legs, date):
    train = [r for r in legs if r["d"] < date and r.get("y") is not None]
    gate = noise_share(train, "m")
    gate_ok = (
        gate["noise_share"] is not None
        and gate["noise_share"] < NOISE_SHARE_MAX
        and gate["split_half_r"] >= SPLIT_HALF_R_MIN
        and len({r["d"] for r in train}) >= MIN_DATES
    )
    off, tau2 = eb_offsets(train, "m")
    cap_c = pick_cap(train, "c")
    out = []
    for r in legs:
        if r["d"] != date or r.get("m") is None:
            continue
        k = cell_key(r)
        eb = min(max(r["m"] + off.get(k, 0.0), 0.005), 0.995)
        c = r.get("c")
        out.append({
            "schema": "cla780.noise_gate.v1",
            "d": r["d"], "cell": k, "mid": r["m"], "ask": r.get("a"),
            "leg_p": r["m"],                      # production answer: always the mid
            "eb_mid_shadow": round(eb, 5),
            "eb_tau2": round(tau2, 8),
            "model_clip_shadow": (min(c, cap_c) if c is not None else None),
            "model_cap": cap_c,
            "noise_share": gate["noise_share"],
            "split_half_r": gate["split_half_r"],
            "gate": "PASS" if gate_ok else "NOISE",
            "verdict": "KEEP_MID",                 # no calibrator promoted by CLA-780
        })
    return out


def selftest():
    import random
    rnd = random.Random(7)
    legs = []
    for di in range(12):
        d = f"2026-12-{di + 1:02d}"
        for cell in ("nba|player_points|no", "nba|player_threes|no", "nhl|player_points|no", "ncaab|total|yes"):
            sp, fam, sd = cell.split("|")
            for _ in range(120):
                m = rnd.uniform(0.90, 0.99)
                legs.append({"d": d, "sp": sp, "fam": fam, "sd": sd, "m": m, "a": m + 0.005,
                             "c": min(m + 0.02, 0.995), "y": 1 if rnd.random() < m else 0})
    g = noise_share(legs)
    assert g["cells"] == 4, g
    assert g["noise_share"] > 0.5, g      # pure-noise cells: gate must say NOISE
    rows = shadow(legs, "2026-12-12")
    assert rows and all(r["leg_p"] == r["mid"] and r["gate"] == "NOISE" for r in rows)
    assert pick_cap(legs, "c") < 1.0      # the inflated model input gets clipped
    print("selftest ok", len(rows), "rows; noise_share", round(g["noise_share"], 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs")
    ap.add_argument("--date")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not (a.legs and a.date and a.out):
        ap.error("--legs, --date and --out are required")
    with open(a.legs) as f:
        legs = [json.loads(line) for line in f if line.strip()]
    rows = shadow(legs, a.date)
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {len(rows)} shadow rows", file=sys.stderr)


if __name__ == "__main__":
    main()
