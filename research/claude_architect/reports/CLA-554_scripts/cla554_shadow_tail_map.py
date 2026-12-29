#!/usr/bin/env python3
"""CLA-554 shadow prototype: empirical (Kaggle-style, non-parametric) line-relative tail map that
runs BESIDE the production fixed-SD Normal in research/live_snipe/prewarm_pool.py:863-904.

Shadow only.  It never edits a pool, never changes best_p / rank_p / tail_vetted, and never reads a
result dated 2026-12-27 or later.  It writes rows with schema "cla554.tailmap.v1".

Usage (fixture run):
  python3 cla554_shadow_tail_map.py --as-of 2026-12-26 --fixture > shadow_fixture_cla554.jsonl
"""
import argparse, bisect, json, math, sys
from datetime import datetime, timezone

R = "/workspace/master-betting/research/claude_architect/reports"
SEAL = "2026-12-27"
# production constants copied (read-only) from prewarm_pool.py:863
TOTAL_SD = {"nba": 18.0, "ncaab": 16.0, "nfl": 13.5, "ncaaf": 16.0, "nhl": 2.2, "mlb": 4.3}
# sports where CLA-554 T1 found the empirical map better than Normal walk-forward (both halves)
EMP_SPORTS = {"mlb", "nhl", "nfl"}
MIN_REF = 1000          # reference games needed before the empirical arm is reported
FLAG_PP = 2.0           # |blend - normal| in percentage points that raises a flag


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _phi_inv(p):
    lo, hi = -8.0, 8.0
    for _ in range(80):
        m = 0.5 * (lo + hi)
        if _phi(m) < p:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def _rows(p):
    with open(p) as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                try:
                    yield json.loads(ln)
                except json.JSONDecodeError:
                    pass


def build_tables(as_of):
    """Sorted total residuals per sport using only games dated strictly before as_of (and < SEAL).
    Totals: residual = final total - closing total.  NHL has no closing total on disk, so its residual is
    final total - expanding league mean (the same proxy CLA-550 and CLA-554 T1 used)."""
    cut = min(as_of, SEAL)
    T = {}
    nhl_run = []
    for g in sorted(_rows(R + "/CLA-550_scripts/a3_games_unified.jsonl"), key=lambda x: x["d"]):
        if g["d"] >= cut or g.get("T") is None:
            continue
        sp = g["sp"]
        if sp == "nhl":
            if len(nhl_run) >= 200:
                T.setdefault(sp, []).append(g["T"] - sum(nhl_run) / len(nhl_run))
            nhl_run.append(g["T"])
        elif g.get("L") is not None:
            T.setdefault(sp, []).append(g["T"] - g["L"])
    for k in T:
        T[k].sort()
    T["_nhl_mean"] = sum(nhl_run) / len(nhl_run) if nhl_run else 6.2
    return T


def p_under_normal(sport, main_line, alt_line, p_under_main):
    sd = TOTAL_SD.get(sport, 14.0)
    mu = main_line - sd * _phi_inv(p_under_main)
    return _phi((alt_line - mu) / sd)


def p_under_emp(tables, sport, main_line, alt_line, p_under_main):
    """P(final total < alt_line).  The residual sample is centred on the closing line; the devigged
    main-line under probability shifts the centre the same way production does (via the Normal SD), so
    the two arms differ only in tail SHAPE, not in location."""
    arr = tables.get(sport)
    if not arr:
        return None, 0
    sd = TOTAL_SD.get(sport, 14.0)
    shift = -sd * _phi_inv(p_under_main)          # 0 when the main line is a coin flip
    # NHL proxy: residuals are around the expanding league mean, so they are re-centred on the leg's
    # line-implied centre exactly like the other sports.  Unverified against real NHL closing totals.
    c = alt_line - (main_line + shift)
    n = len(arr)
    return (bisect.bisect_left(arr, c) + 0.5) / (n + 1.0), n


def shadow_row(tables, leg, now_iso):
    sp = leg["sport"].lower()
    pn = p_under_normal(sp, leg["main_line"], leg["strike"], leg["p_under_main"])
    pe, n = p_under_emp(tables, sp, leg["main_line"], leg["strike"], leg["p_under_main"])
    side = leg["side"]          # "no_over" (NO on Over strike) or "yes_over" (YES Over a low strike)
    if side == "yes_over":
        pn, pe = 1 - pn, (None if pe is None else 1 - pe)
    use_emp = sp in EMP_SPORTS and pe is not None and n >= MIN_REF
    pb = (0.65 * pe + 0.35 * pn) if use_emp else pn
    d = 100 * (pb - pn)
    if not use_emp:
        flag = "normal_kept"
    elif d <= -FLAG_PP:
        flag = "normal_overstates"
    elif d >= FLAG_PP:
        flag = "normal_understates"
    else:
        flag = "agree"
    return {"schema": "cla554.tailmap.v1", "ts": now_iso, "as_of": leg.get("as_of"), "sport": sp,
            "ticker": leg.get("ticker"), "side": side, "strike": leg["strike"], "main_line": leg["main_line"],
            "p_under_main": leg["p_under_main"], "p_normal": round(pn, 4),
            "p_emp": None if pe is None else round(pe, 4), "p_blend": round(pb, 4), "n_ref": n,
            "delta_pp": round(d, 2), "flag": flag, "ask": leg.get("ask"),
            "shadow_only": True, "affects_selection": False}


FIXTURE = [
    {"sport": "nhl", "ticker": "FIX-NHL-A", "side": "no_over", "strike": 8.5, "main_line": 6.5, "p_under_main": 0.52, "ask": 0.86},
    {"sport": "nhl", "ticker": "FIX-NHL-B", "side": "no_over", "strike": 9.5, "main_line": 6.5, "p_under_main": 0.52, "ask": 0.93},
    {"sport": "nhl", "ticker": "FIX-NHL-C", "side": "no_over", "strike": 9.5, "main_line": 5.5, "p_under_main": 0.45, "ask": 0.95},
    {"sport": "mlb", "ticker": "FIX-MLB-A", "side": "no_over", "strike": 13.5, "main_line": 8.5, "p_under_main": 0.50, "ask": 0.90},
    {"sport": "mlb", "ticker": "FIX-MLB-B", "side": "yes_over", "strike": 4.5, "main_line": 8.5, "p_under_main": 0.50, "ask": 0.93},
    {"sport": "nfl", "ticker": "FIX-NFL-A", "side": "no_over", "strike": 64.5, "main_line": 44.5, "p_under_main": 0.50, "ask": 0.92},
    {"sport": "nfl", "ticker": "FIX-NFL-B", "side": "yes_over", "strike": 24.5, "main_line": 44.5, "p_under_main": 0.50, "ask": 0.93},
    {"sport": "nba", "ticker": "FIX-NBA-A", "side": "no_over", "strike": 259.5, "main_line": 229.5, "p_under_main": 0.50, "ask": 0.93},
    {"sport": "ncaaf", "ticker": "FIX-NCAAF-A", "side": "no_over", "strike": 74.5, "main_line": 52.5, "p_under_main": 0.50, "ask": 0.91},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default="2026-12-26")
    ap.add_argument("--fixture", action="store_true")
    a = ap.parse_args()
    if a.as_of > SEAL:
        a.as_of = SEAL
    tables = build_tables(a.as_of)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    legs = FIXTURE if a.fixture else [json.loads(l) for l in sys.stdin if l.strip()]
    for leg in legs:
        leg = dict(leg, as_of=a.as_of)
        print(json.dumps(shadow_row(tables, leg, now)))


if __name__ == "__main__":
    main()
