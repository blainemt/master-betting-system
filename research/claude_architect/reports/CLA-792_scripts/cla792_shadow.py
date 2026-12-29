#!/usr/bin/env python3
"""CLA-792 shadow prototype (UNEXECUTED: python3 needs approval in this runner).

Research only. Writes shadow rows; never places orders, sends RFQs, or touches
production code or any database.

Two shadow items survive the CLA-792 walk-forward:
  S792-A  mid-side verdict for every candidate Kalshi leg (existing rule, measured on placed legs)
  S792-B  season-forward shrunk class shift for MLB TY / NHL TA booster rungs (research model only)
Retired by CLA-792: S747-2 band-LTT veto (vetoed legs hit above target), S747-1 on the Kalshi mid (null).

Every jq stage this ports is in README.md. The jq ran; this file did not.
"""
import argparse
import json
import math
import sys

N0 = 2000            # shrinkage constant fixed by CLA-747 before scoring
FLOOR = 0.90         # Blaine's per-leg probability floor (pass the requested value)
PROT_YES_MIN_ASK = 0.96
SEALED_FROM = "2026-12-27"   # holdout: outcomes on or after this date stay null


def lg(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def sg(x):
    return 1 / (1 + math.exp(-x))


def fit_shift(train, steps=8):
    """Intercept-only offset on lg(pm) for training legs with pm >= 0.85 (Newton)."""
    rows = [(lg(r["pm"]), r["y"]) for r in train if r["pm"] >= 0.85]
    if len(rows) < 500:
        return 0.0, len(rows)
    d = 0.0
    for _ in range(steps):
        ps = [sg(x + d) for x, _ in rows]
        g = sum(p - y for p, (_, y) in zip(ps, rows))
        h = sum(p * (1 - p) for p in ps)
        d -= g / h
    return d, len(rows)


def shrunk(pm, delta, n):
    return sg(lg(pm) + delta * n / (n + N0))


def is_prot(ticker):
    # Series suffix test; a substring test matches player names such as Protas.
    return ticker.split("-")[0].endswith("PROT")


def is_player_prop(series):
    return not any(t in series for t in ("TOTAL", "SPREAD", "GAME", "ML"))


def mid_verdict(leg, floor=FLOOR):
    """S792-A. leg: {ticker, side, ask, mid, sport}. Returns (verdict, reasons)."""
    reasons = []
    series = leg["ticker"].split("-")[0]
    if leg["sport"] in ("ncaab", "cbb"):
        reasons.append("NCAAB_EXCLUDED")
    if leg["side"] == "yes" and is_player_prop(series.replace("PROT", "")) and not is_prot(leg["ticker"]):
        reasons.append("YES_PROP_NOT_PROT")
    if leg["side"] == "yes" and is_prot(leg["ticker"]) and (leg.get("ask") or 0) < PROT_YES_MIN_ASK:
        reasons.append("PROT_YES_UNDER_96C")
    mid = leg.get("mid")
    if mid is None:
        reasons.append("NO_MID")
    elif mid < floor:
        reasons.append("MID_BELOW_FLOOR")
    if leg.get("ask") is not None and mid is not None and leg["ask"] >= floor > mid:
        reasons.append("ASK_PASSES_MID_FAILS")
    return ("BLOCK" if reasons else "PASS"), reasons


def booster_rows(train, test):
    """S792-B. train/test: lists of {sp, s, c, k, g, d, pm, y}. Train must be earlier seasons."""
    out = []
    by_cls = {}
    for r in train:
        by_cls.setdefault((r["sp"], r["c"]), []).append(r)
    for r in test:
        delta, n = fit_shift(by_cls.get((r["sp"], r["c"]), []))
        out.append({
            "sport": r["sp"], "rung_id": f'{r["sp"]}:{r["g"]}:{r["c"]}:{r["k"]}',
            "cls": r["c"], "x_raw": r["pm"], "delta": round(delta, 4), "n_train": n,
            "x_shrunk": round(shrunk(r["pm"], delta, n), 5),
            "y": None if r["d"] >= SEALED_FROM else r.get("y"),
        })
    return out


def selftest():
    assert is_prot("KXNBAREBPROT-26DEC01NYKCHI-CHIMBUZELIS14-2")
    assert not is_prot("KXNBAREB-26DEC01NYKCHI-PROTASX-2")
    v, why = mid_verdict({"ticker": "KXNBAREBPROT-26DEC01A-B-2", "side": "yes", "ask": 0.97, "mid": 0.93, "sport": "nba"})
    assert v == "PASS", why
    v, why = mid_verdict({"ticker": "KXNBAREBPROT-26DEC01A-B-2", "side": "yes", "ask": 0.92, "mid": 0.88, "sport": "nba"})
    assert v == "BLOCK" and "ASK_PASSES_MID_FAILS" in why and "PROT_YES_UNDER_96C" in why
    v, why = mid_verdict({"ticker": "KXNBAREB-26DEC01A-B-2", "side": "yes", "ask": 0.97, "mid": 0.95, "sport": "nba"})
    assert "YES_PROP_NOT_PROT" in why
    v, why = mid_verdict({"ticker": "KXNHLTOTAL-26DEC01A-9", "side": "no", "ask": 0.93, "mid": 0.92, "sport": "nhl"})
    assert v == "PASS", why
    # shift: training legs all hit at pm 0.90 -> positive delta, shrunk below unshrunk
    train = [{"sp": "MLB", "s": 2024, "c": "TY", "k": 3, "g": str(i), "d": "2024-06-01", "pm": 0.90, "y": 1 if i % 20 else 0} for i in range(1000)]
    d, n = fit_shift(train)
    assert d > 0 and n == 1000
    assert 0.90 < shrunk(0.90, d, n) < sg(lg(0.90) + d)
    rows = booster_rows(train, [{"sp": "MLB", "s": 2027, "c": "TY", "k": 3, "g": "x", "d": "2027-04-01", "pm": 0.9, "y": 1}])
    assert rows[0]["y"] is None  # sealed-date rule
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of candidate Kalshi legs {ticker, side, ask, mid, sport}")
    ap.add_argument("--floor", type=float, default=FLOOR)
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.legs:
        ap.error("--legs or --selftest")
    with open(a.legs) as f:
        for line in f:
            leg = json.loads(line)
            v, why = mid_verdict(leg, a.floor)
            sys.stdout.write(json.dumps({**leg, "s792_verdict": v, "s792_reasons": why}) + "\n")


if __name__ == "__main__":
    main()
