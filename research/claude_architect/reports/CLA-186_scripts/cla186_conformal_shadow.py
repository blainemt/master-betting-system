#!/usr/bin/env python3
"""CLA-186 shadow prototype: class certificate and Venn-Abers interval per candidate leg.

STATUS: NOT EXECUTED. The research runner refused python3, so this file has never run.
Every number in the CLA-186 report came from the jq programs in README.md. Treat this
as a specification written in Python; run --selftest first and compare the golden values
in README.md before trusting any output.

Research and shadow only. It reads JSONL panels and writes a JSONL shadow log. It never
opens a database, never calls a trading API and never changes which legs are placed.

Input rows (one settled or candidate leg per line):
    d      slate date, YYYY-MM-DD
    leg    ticker:side
    sp     sport (nba, nfl, nhl, ncaab, ncaaf, mlb only)
    sd     yes | no
    fam    market family (series with sport prefix and PROT removed)
    prot   true for a *PROT contract
    a      own-side ask at the last pregame quote
    b      own-side bid (optional; mid = (a + b) / 2 when present)
    c      production cal_p (optional)
    y      1 hit, 0 miss, null if not settled

Usage:
    python3 cla186_conformal_shadow.py --selftest
    python3 cla186_conformal_shadow.py --history hist.jsonl --candidates cand.jsonl \
        --asof 2026-12-27 --out shadow_2026-12-27.jsonl
"""
import argparse
import collections
import json
import math
import sys

Z90 = 1.2816          # one-sided 90%
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
MIN_CLASS_DATES = 3   # fewer earlier dates than this: class is "sparse"
GRID_TOP = 97         # the gate walks down from 97c
GRID_BOTTOM = 80
TARGET = 0.90
SUB_FLOOR_CENTS = 95  # uncertified classes are flagged below this price
MAX_WIDTH = 0.05      # quotes wider than 5c are not scored


def wilson_lb(k, n, z=Z90):
    if n == 0:
        return 0.0
    p = k / n
    num = p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return num / (1 + z * z / n)


def cluster_lb(per_date, z=Z90):
    """per_date: list of (n_j, k_j). Ratio-estimator lower bound with a date-clustered SE."""
    big_n = sum(n for n, _ in per_date)
    if big_n == 0 or len(per_date) < 2:
        return 0.0
    p = sum(k for _, k in per_date) / big_n
    d = len(per_date)
    ss = sum((k - p * n) ** 2 for n, k in per_date)
    return p - z * math.sqrt(d / (d - 1) * ss) / big_n


def pav(points):
    """points: list of (x, n, k) sorted by x. Returns blocks [x0, x1, n, k]."""
    blocks = []
    for x, n, k in points:
        blocks.append([x, x, n, k])
        while len(blocks) >= 2 and blocks[-2][3] * blocks[-1][2] > blocks[-1][3] * blocks[-2][2]:
            b = blocks.pop()
            a = blocks.pop()
            blocks.append([a[0], b[1], a[2] + b[2], a[3] + b[3]])
    return blocks


def iso_at(blocks, x):
    for x0, x1, n, k in blocks:
        if x0 <= x <= x1:
            return k / n
    return None


def venn_abers(hist, x):
    """hist: dict score_bin -> [n, k] from strictly earlier dates. Returns (p0, p1)."""
    out = []
    for label in (0, 1):
        h = {b: list(v) for b, v in hist.items()}
        h.setdefault(x, [0, 0])
        h[x][0] += 1
        h[x][1] += label
        blocks = pav([(b, v[0], v[1]) for b, v in sorted(h.items())])
        out.append(iso_at(blocks, x))
    return out[0], out[1]


def cents(p):
    return int(math.floor(p * 100 + 1e-6))


def leg_class(r):
    if r.get("prot"):
        return "PROT_YES"
    fam = (r.get("fam") or "").upper()
    if any(t in fam for t in ("SPREAD", "TOTAL", "GAME", "WIN", "MONEYLINE")):
        return "%s|LINE_%s" % (r["sp"], r["sd"])
    return "%s|%s_PROP" % (r["sp"], r["sd"].upper())


def score(r):
    if r.get("b") is not None:
        return (r["a"] + r["b"]) / 2.0
    return r["a"]


def gate_threshold(per_date_cum, target=TARGET, clustered=True):
    """per_date_cum: dict date -> dict cents -> (n, k) for legs priced at or above cents.
    Walk down from GRID_TOP and stop at the first threshold whose set fails the bound."""
    lam = None
    for level in range(GRID_TOP, GRID_BOTTOM - 1, -1):
        rows = [v.get(level, (0, 0)) for v in per_date_cum.values()]
        if clustered:
            lb = cluster_lb(rows)
        else:
            lb = wilson_lb(sum(k for _, k in rows), sum(n for n, _ in rows))
        if lb >= target:
            lam = level
        else:
            break
    return lam


def build_state(history, asof):
    """Everything is built from legs settled on dates strictly before asof."""
    cum = collections.defaultdict(lambda: collections.defaultdict(dict))
    hist = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in history:
        if r.get("y") is None or r["d"] >= asof or r["sp"] not in CORE:
            continue
        if r.get("b") is not None and (r["a"] - r["b"]) > MAX_WIDTH + 1e-9:
            continue
        s = score(r)
        cls = leg_class(r)
        by[cls][r["d"]].append((cents(s), r["y"]))
        hb = int(round(s * 200))
        hist[cls][hb][0] += 1
        hist[cls][hb][1] += r["y"]
        hist["ALL"][hb][0] += 1
        hist["ALL"][hb][1] += r["y"]
    for cls, dates in by.items():
        for d, legs in dates.items():
            for level in range(GRID_BOTTOM, 100):
                sel = [y for c, y in legs if c >= level]
                cum[cls][d][level] = (len(sel), sum(sel))
    return cum, hist


def certificate(cum_cls):
    n_dates = len(cum_cls)
    if n_dates < MIN_CLASS_DATES:
        return False, "sparse", None, n_dates
    lam = gate_threshold(cum_cls, clustered=True)
    if lam is None or lam > 90:
        return False, "lb_below_target", lam, n_dates
    return True, "ok", lam, n_dates


def run(history, candidates, asof):
    cum, hist = build_state(history, asof)
    out = []
    for r in candidates:
        if r["sp"] not in CORE:
            continue
        s = score(r)
        cls = leg_class(r)
        ok, reason, lam, n_dates = certificate(cum.get(cls, {}))
        rows90 = [v.get(90, (0, 0)) for v in cum.get(cls, {}).values()]
        n90 = sum(n for n, _ in rows90)
        k90 = sum(k for _, k in rows90)
        h = hist.get(cls) if sum(v[0] for v in hist.get(cls, {}).values()) >= 300 else hist.get("ALL", {})
        p0, p1 = venn_abers(h or {}, int(round(s * 200)))
        va_p = p1 / (1 - p0 + p1) if (p0 is not None and p1 is not None) else None
        width_c = round((r["a"] - r["b"]) * 100, 1) if r.get("b") is not None else None
        out.append({
            "asof_date": asof, "leg_id": r["leg"], "sport": r["sp"], "leg_class": cls,
            "ask": r["a"], "bid": r.get("b"), "mid": s if r.get("b") is not None else None,
            "width_c": width_c, "cal_p": r.get("c"),
            "n_class_dates": n_dates, "n_class_legs_ge90": n90,
            "class_hit_ge90": (k90 / n90) if n90 else None,
            "class_lb90_cluster": cluster_lb(rows90) if n90 else None,
            "cert_lambda_cents": lam, "cert_class_ok": ok, "cert_reason": reason,
            "va_p0": p0, "va_p1": p1, "va_p": va_p,
            "va_width": (p1 - p0) if (p0 is not None and p1 is not None) else None,
            "flag_uncertified_sub95": (not ok) and cents(s) >= 90 and cents(s) < SUB_FLOOR_CENTS,
            "shadow_only": True, "y": None, "settled_ts": None,
        })
    return out


def selftest():
    assert abs(wilson_lb(90, 100) - 0.8549) < 1e-3
    assert wilson_lb(0, 0) == 0.0
    blocks = pav([(1, 10, 9), (2, 10, 7), (3, 10, 10)])
    assert len(blocks) == 2 and abs(blocks[0][3] / blocks[0][2] - 0.8) < 1e-9
    p0, p1 = venn_abers({180: [100, 90], 190: [100, 95]}, 185)
    assert p0 is not None and p1 is not None and p0 <= p1
    assert abs(cluster_lb([(100, 95), (100, 95), (100, 95)]) - 0.95) < 1e-6
    assert leg_class({"prot": True, "sp": "nba", "sd": "yes", "fam": "PTS"}) == "PROT_YES"
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--history")
    ap.add_argument("--candidates")
    ap.add_argument("--asof")
    ap.add_argument("--out")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0
    history = [json.loads(line) for line in open(args.history) if line.strip()]
    candidates = [json.loads(line) for line in open(args.candidates) if line.strip()]
    rows = run(history, candidates, args.asof)
    with open(args.out, "w") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    print("wrote %d shadow rows" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
