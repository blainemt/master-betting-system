#!/usr/bin/env python3
"""Summarize maker vs taker realized per-contract return from maker_taker_trades_partial.jsonl (public trade tape).
Market-clustered bootstrap CI. Secondary/recent-window evidence only (settled markets closing ~Dec 15-17 2026)."""
import json, sys, math, numpy as np
from collections import defaultdict
fn = sys.argv[1]
rows = [json.loads(l) for l in open(fn)]
def mrate(ft): return 0.0175 if ft == "quadratic_with_maker_fees" else 0.0
by = defaultdict(list)
for r in rows:
    if r["yes_price"] is None or r["taker_side"] not in ("yes", "no") or not r["count"]: continue
    yp = r["yes_price"]; c = r["count"]; yes_won = r["result"] == "yes"
    if r["taker_side"] == "yes": tp, tw, mp, mw = yp, yes_won, 1 - yp, not yes_won
    else: tp, tw, mp, mw = 1 - yp, not yes_won, yp, yes_won
    t_net = (float(tw) - tp - 0.07 * tp * (1 - tp)); m_net = (float(mw) - mp - mrate(r["fee_type"]) * mp * (1 - mp))
    t_gross = float(tw) - tp
    band = "taker_px<0.5" if tp < 0.5 else ("taker_px0.5-0.8" if tp < 0.8 else "taker_px>=0.8")
    for key in (r["series"], r["series"] + "|" + band, "ALL", "ALL|" + band):
        by[key].append((r["ticker"], c, t_gross, t_net, m_net, tp, mp))
out = {}
rng = np.random.default_rng(20261216)
for k, L in sorted(by.items()):
    tick = defaultdict(lambda: np.zeros(5))
    for t, c, tg, tn, mn, tp, mp in L:
        tick[t] += np.array([c, c * tg, c * tn, c * mn, c * (mp)])
    A = np.array(list(tick.values()))
    C = A[:, 0].sum()
    est = {"trades": len(L), "markets": len(A), "contracts": round(float(C), 1),
           "taker_gross_c_per_contract": round(100 * A[:, 1].sum() / C, 2), "taker_net_c_per_contract": round(100 * A[:, 2].sum() / C, 2),
           "maker_net_c_per_contract": round(100 * A[:, 3].sum() / C, 2), "maker_net_roi_pct": round(100 * A[:, 3].sum() / A[:, 4].sum(), 2)}
    if len(A) >= 10:
        bs = []
        for _ in range(1000):
            i = rng.integers(0, len(A), len(A)); bs.append(100 * A[i, 3].sum() / A[i, 0].sum())
        est["maker_net_c_ci95"] = [round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)]
    out[k] = est
json.dump(out, open(fn.replace(".jsonl", "_summary.json"), "w"), indent=1)
for k, v in out.items(): print(k, v)
