#!/usr/bin/env python3
"""CLA-952 shadow layer `cla952.cert_audit.v1`. Research only.

UNEXECUTED: python3 needs approval in the Claude Architect runner, so this file
and its self-test have never been run. The numbers in the CLA-952 report came
from inline jq (see README.md). Run `--selftest` before trusting anything here.

It writes audit rows only. It never changes selection, stake, RFQ or any gate,
opens no database and makes no network call.

Usage:
  python3 cla952_cert_audit_shadow.py --selftest
  python3 cla952_cert_audit_shadow.py --history u_all.jsonl --source trk \
      --asof 2026-12-27 --slate slate.jsonl > shadow.jsonl

History and slate rows are JSON lines with `src`, `d` (YYYY-MM-DD), `m` (own-side
mid, or the ask for placed legs) and, for history, `y` (1 hit, 0 miss). History
must already be limited to quotes 5c wide or less (u_all.jsonl is). Needs
Python 3.8+ (math.prod).

Check after a first run, with u_all.jsonl as history and an asof date after its
last date: floors at 0.90 / 0.95 should be trk 89 / 95, per 91 / 97,
mlb 91 / 97, plc 93 / 97.
"""
import argparse
import json
import math
import sys
from collections import defaultdict

Z90 = 1.2816          # one-sided 90%
LO, HI = 80, 97       # walk from HI down to LO, 2c windows [c, c + 2)
KEEP_RUNGS = ((25.0, 0.89), (300.0, 0.65), (2000.0, 0.42))  # CLA-941
KEEP_TOP = 0.11
REF_LEG_C = 93.0
DABBLE_NHL_CAP = 0.65


def cents(mid):
    return int(math.floor(mid * 100 + 1e-6))


def window_counts(rows):
    """{date: {c: [n, k]}} for 2c windows; a leg at cent ct is in windows ct and ct - 1."""
    out = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in rows:
        ct = cents(r["m"])
        for c in (ct - 1, ct):
            if LO <= c <= HI + 1:
                cell = out[r["d"]][c]
                cell[0] += 1
                cell[1] += int(r["y"])
    return out


def window_cells(wc, dates, c):
    return [tuple(wc[d][c]) for d in dates if d in wc and c in wc[d] and wc[d][c][0] > 0]


def lower_bound(cells):
    """Date-clustered one-sided 90% lower bound of a hit rate; cells = [(n, k), ...]."""
    n_all = sum(n for n, _ in cells)
    d_all = len(cells)
    if n_all == 0 or d_all < 2:
        return None
    p = sum(k for _, k in cells) / n_all
    ss = sum((k - p * n) ** 2 for n, k in cells)
    return p - Z90 * math.sqrt(d_all / (d_all - 1) * ss) / n_all


def cert_floor(wc, dates, tau=0.90, min_n=50, min_dates=3):
    """Top-down walk. Returns (floor_cents or None, evidenced windows, reason)."""
    floor, ev = None, 0
    for c in range(HI, LO - 1, -1):
        cells = window_cells(wc, dates, c)
        if sum(n for n, _ in cells) < min_n or len(cells) < min_dates:
            continue
        ev += 1
        if lower_bound(cells) >= tau:
            floor = c
        else:
            return floor, ev, ("ok" if floor is not None else "first_window_failed")
    return floor, ev, ("ok" if floor is not None else "no_evidence")


def rung_keep(posted_multiple):
    for top, keep in KEEP_RUNGS:
        if posted_multiple < top:
            return keep
    return KEEP_TOP


def breakeven_leg_edge_c(asks, mids, keep=None, ref_c=REF_LEG_C):
    """Cents above its mid that every leg must truly hit, at a ref_c-cent leg."""
    pa, pm = math.prod(asks), math.prod(mids)
    if keep is None:
        keep = rung_keep(1.0 / pa)
    return ref_c * ((pa / (pm * keep)) ** (1.0 / len(asks)) - 1.0)


def kelly_fraction(asks, mids, keep=None):
    pa, pm = math.prod(asks), math.prod(mids)
    if keep is None:
        keep = rung_keep(1.0 / pa)
    mult = keep / pa
    if mult <= 1.0:
        return 0.0
    return max(0.0, (pm * mult - 1.0) / (mult - 1.0))


def slip_expected_hits(model_ps, cap=DABBLE_NHL_CAP):
    if len(model_ps) != 16:
        raise ValueError("Dabble slips are always exactly 16 legs")
    return sum(model_ps), sum(min(p, cap) for p in model_ps)


def leg_rows(history, slate, source, asof):
    hist = [r for r in history if r.get("src") == source and r["d"] < asof and r["m"] >= 0.80]
    wc = window_counts(hist)
    dates = sorted(wc)
    f90, _, why90 = cert_floor(wc, dates, 0.90)
    f95, _, _ = cert_floor(wc, dates, 0.95)
    for leg in slate:
        ct = cents(leg["m"])
        cells = window_cells(wc, dates, ct)
        n = sum(c[0] for c in cells)
        lb = lower_bound(cells) if (n >= 50 and len(cells) >= 3) else None
        yield {
            "schema": "cla952.cert_audit.v1", "row_type": "leg", "asof_date": asof,
            "source": source, "leg_id": leg.get("leg_id"), "category": leg.get("cat"),
            "mid": leg["m"], "ask": leg.get("a"), "width_c": leg.get("w"), "mid_c": ct,
            "win_n": n, "win_hit": (sum(c[1] for c in cells) / n if n else None),
            "win_lb90": lb, "cert90_floor_c": f90, "cert95_floor_c": f95,
            "cert_reason": why90,
            "below_cert90": bool(leg["m"] >= 0.90 and f90 is not None and ct < f90),
            "shadow_only": True, "y": None, "settled_ts": None,
        }


def ticket_row(ticket_id, asks, mids):
    pa = math.prod(asks)
    keep = rung_keep(1.0 / pa)
    return {
        "schema": "cla952.cert_audit.v1", "row_type": "ticket", "ticket_id": ticket_id,
        "n_legs": len(asks), "posted_multiple": 1.0 / pa, "keep": keep,
        "prod_ask": pa, "prod_mid": math.prod(mids),
        "breakeven_leg_edge_c": breakeven_leg_edge_c(asks, mids, keep),
        "kelly_fraction": kelly_fraction(asks, mids, keep), "shadow_only": True,
    }


def selftest():
    # Six dates, 40 legs per cent 80..98. Hits per 40: 35 below 92c, 39 at 92-94c, 40 at 95c+.
    hist = []
    for j in range(6):
        for c in range(80, 99):
            k = 35 if c < 92 else (39 if c < 95 else 40)
            for i in range(40):
                hist.append({"src": "t", "d": "2026-12-%02d" % (j + 1), "m": c / 100 + 0.005,
                             "y": 1 if i < k else 0})
    wc = window_counts(hist)
    dates = sorted(wc)
    # Window 91 holds cents 91 and 92: (35 + 39) / 80 = 0.925, identical on every date.
    assert cert_floor(wc, dates, 0.90) == (91, 8, "ok"), cert_floor(wc, dates, 0.90)
    assert cert_floor(wc, dates, 0.95) == (92, 7, "ok"), cert_floor(wc, dates, 0.95)
    assert cert_floor(wc, dates[:2], 0.90)[2] == "no_evidence"
    assert abs(lower_bound([(80, 74)] * 6) - 0.925) < 1e-12
    asks, mids = [0.96] * 4, [0.95] * 4
    assert abs(breakeven_leg_edge_c(asks, mids, keep=1.0) - 93 * (0.96 / 0.95 - 1)) < 1e-9
    assert kelly_fraction(asks, mids, keep=1.0) == 0.0
    assert kelly_fraction(asks, mids) == 0.0
    assert rung_keep(1.2) == 0.89 and rung_keep(100) == 0.65 and rung_keep(5000) == 0.11
    raw, capped = slip_expected_hits([0.8] * 8 + [0.6] * 8)
    assert abs(raw - 11.2) < 1e-9 and abs(capped - 10.0) < 1e-9
    rows = list(leg_rows(hist, [{"m": 0.905, "leg_id": "x"}], "t", "2026-12-31"))
    assert rows[0]["below_cert90"] is True and rows[0]["cert90_floor_c"] == 91
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--history")
    ap.add_argument("--slate")
    ap.add_argument("--source")
    ap.add_argument("--asof")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not (a.history and a.slate and a.source and a.asof):
        ap.error("--history, --slate, --source and --asof are required")
    with open(a.history) as f:
        history = [json.loads(x) for x in f if x.strip()]
    with open(a.slate) as f:
        slate = [json.loads(x) for x in f if x.strip()]
    for row in leg_rows(history, slate, a.source, a.asof):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
