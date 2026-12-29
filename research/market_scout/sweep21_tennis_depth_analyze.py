#!/usr/bin/env python3
"""Sweep 21 analysis: depth at the ask for tennis heavy favourites from a read-only book snapshot (sweep21_tennis_depth_snapshot.py).
Definitions frozen before computing (Dec 9 2026 ~6:10 PM PT): see module text in the report. One row per event (event = cluster).
Usage: sweep21_tennis_depth_analyze.py SNAP.json OUT.json"""
import json, math, random, statistics as st, sys
from datetime import datetime, timezone
snap = json.load(open(sys.argv[1])); OUT = sys.argv[2]
def fee(P):  # per contract: ceil_to_centicent(P + 0.07 P (1-P)) - P
    return math.ceil(round((P + 0.07 * P * (1 - P)) * 10000, 6)) / 10000 - P
def ts(s): return datetime.fromisoformat(s).timestamp()
SIZES = [25, 100, 500, 1000]  # dollars of notional to buy
def walk(ladder, dollars):
    """ladder [(price, qty)] ascending; buy until `dollars` spent. Returns (contracts, vwap, worst) or None if book too thin."""
    left, c, spent, worst = dollars, 0.0, 0.0, None
    for p, q in ladder:
        take = min(q, left / p)
        c += take; spent += take * p; left -= take * p; worst = p
        if left <= 1e-9: return c, spent / c, worst
    return None
rows = []
run_t = ts(snap["run_started_utc"])
for e in snap["events"]:
    if len(e["books"]) != 2 or not e["t_start_utc"]: continue
    tks = [m["ticker"] for m in e["markets"]]
    top = {}
    for tk in tks:
        b = e["books"][tk]
        yb = max(b["yes_bids"], key=lambda x: x[0]) if b["yes_bids"] else None
        nb = max(b["no_bids"], key=lambda x: x[0]) if b["no_bids"] else None
        top[tk] = dict(bid=yb[0] if yb else 0.0, ask=round(1 - nb[0], 4) if nb else 1.0)
    mids = {tk: (top[tk]["bid"] + top[tk]["ask"]) / 2 for tk in tks}
    fav = max(tks, key=lambda k: mids[k]); dog = [k for k in tks if k != fav][0]
    if mids[fav] < 0.90: continue
    fb = e["books"][fav]; db = e["books"][dog]
    A = sorted([(round(1 - p, 4), q) for p, q in fb["no_bids"]])          # fav YES asks
    Bl = sorted([(round(1 - p, 4), q) for p, q in db["yes_bids"]])         # dog NO asks
    M = sorted(A + Bl)
    bid, ask = top[fav]["bid"], top[fav]["ask"]
    h = (ts(e["t_start_utc"]) - ts(fb["fetched_utc"])) / 3600
    two = 0 < bid < ask < 1
    r = dict(series=e["series"], tier=e["tier"], event=e["event"], fav=fav, t_start_utc=e["t_start_utc"], book_fetched_utc=fb["fetched_utc"],
             hours_to_start=round(h, 2), bid=bid, ask=ask, mid=round(mids[fav], 4), spread=round(ask - bid, 4),
             qualifies_like_prereg=bool(two and round(ask - bid, 4) <= 0.05), pre_start=h > 0,
             fav_volume=float(next(m for m in e["markets"] if m["ticker"] == fav)["volume_fp"] or 0),
             best_ask_qty_A=sum(q for p, q in A if p == ask), best_ask_usd_A=round(sum(q * p for p, q in A if p == ask), 2),
             best_B=Bl[0][0] if Bl else None, best_merged=M[0][0] if M else None,
             best_ask_qty_merged=sum(q for p, q in M if M and p == M[0][0]), fee_at_ask=round(fee(ask), 4), all_in_at_ask=round(ask + fee(ask), 4))
    r["best_ask_usd_merged"] = round(sum(q * p for p, q in M if p == r["best_merged"]), 2) if M else 0
    for k in (1, 2, 3):
        r[f"qty_within_{k}c_merged"] = round(sum(q for p, q in M if p <= ask + k / 100 + 1e-9), 2)
        r[f"usd_within_{k}c_merged"] = round(sum(q * p for p, q in M if p <= ask + k / 100 + 1e-9), 2)
    r["n_levels_A"] = len(A); r["n_levels_merged"] = len(M)
    for s in SIZES:
        w = walk(M, s)
        if w is None: r[f"fill_{s}"] = None; continue
        c, vw, worst = w
        r[f"fill_{s}"] = dict(contracts=round(c, 2), vwap=round(vw, 4), worst=worst, slip_vs_ask=round(vw - ask, 4),
                              all_in=round(vw + fee(min(vw, 0.99)), 4))
    rows.append(r)
def cboot_median(x, reps=4000, seed=21):
    if len(x) < 3: return None
    rnd = random.Random(seed); n = len(x)
    bs = sorted(st.median(x[rnd.randrange(n)] for _ in range(n)) for _ in range(reps))
    return [round(bs[int(0.025 * reps)], 4), round(bs[int(0.975 * reps) - 1], 4)]
def summ(S):
    o = dict(n=len(S))
    if not S: return o
    for k in ("ask", "spread", "best_ask_qty_A", "best_ask_usd_A", "best_ask_qty_merged", "best_ask_usd_merged", "usd_within_1c_merged", "usd_within_2c_merged", "usd_within_3c_merged", "fee_at_ask", "all_in_at_ask"):
        x = [r[k] for r in S]; o[f"median_{k}"] = round(st.median(x), 4); o[f"ci95_{k}"] = cboot_median(x)
    o["share_routeB_better"] = round(sum(1 for r in S if r["best_B"] is not None and r["best_B"] < r["ask"]) / len(S), 3)
    o["share_best_ask_usd_A_ge_100"] = round(sum(1 for r in S if r["best_ask_usd_A"] >= 100) / len(S), 3)
    for s in SIZES:
        F = [r[f"fill_{s}"] for r in S]
        ok = [f for f in F if f]
        o[f"fillable_{s}usd_share"] = round(len(ok) / len(S), 3)
        if ok:
            o[f"median_slip_{s}usd"] = round(st.median(f["slip_vs_ask"] for f in ok), 4)
            o[f"share_zero_slip_{s}usd"] = round(sum(1 for f in ok if f["slip_vs_ask"] <= 1e-9) / len(ok), 3)
            o[f"ci95_slip_{s}usd"] = cboot_median([f["slip_vs_ask"] for f in ok])
    return o
Q = [r for r in rows if r["pre_start"] and r["qualifies_like_prereg"]]
def hb(h): return "<3h" if h < 3 else "3-9h (around T-6h)" if h < 9 else "9-24h" if h < 24 else "24h+"
out = dict(snapshot_run_utc=[snap["run_started_utc"], snap["run_finished_utc"]], prospective=True,
           n_events_scanned=len(snap["events"]), n_heavy_fav_all=len(rows),
           n_heavy_fav_prestart=sum(r["pre_start"] for r in rows), n_qualifying_prestart=len(Q),
           all=summ(Q), by_tier={t: summ([r for r in Q if r["tier"] == t]) for t in sorted({r["tier"] for r in Q})},
           by_hours_to_start={b: summ([r for r in Q if hb(r["hours_to_start"]) == b]) for b in ("<3h", "3-9h (around T-6h)", "9-24h", "24h+")},
           fee_table={f"{p:.2f}": dict(fee=round(fee(p), 4), all_in=round(p + fee(p), 4), logger_fee_unrounded=round(0.07 * p * (1 - p), 6)) for p in [x / 100 for x in range(90, 100)]},
           rows=rows)
json.dump(out, open(OUT, "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ("rows", "fee_table")}, indent=1))
