#!/usr/bin/env python3
"""Analyze a kalshi_live_scan_*.json snapshot: Pillar 1 (maker vs taker economics, spreads, depth by series/category)
and Pillar 3 (prop-ladder monotonicity / Breeden-Litzenberger bin checks). Read-only on the snapshot file."""
import json, sys, math, statistics as st, os
from collections import defaultdict, Counter
fn = sys.argv[1]
S = json.load(open(fn))
TAKER, MAKER = 0.07, 0.0175
def raw_fee(rate, p): return rate * p * (1 - p)
def cent_fee(rate, p): return math.ceil(rate * p * (1 - p) * 100 - 1e-9) / 100.0
meta = dict(S.get("series_meta", {}))
for s, v in S["series"].items(): meta[s] = v["meta"]
def two_sided(m): return m["yes_bid"] is not None and m["yes_ask"] is not None and m["yes_bid"] > 0 and m["yes_ask"] < 1 and m["yes_ask"] > m["yes_bid"] - 1e-9
def econ(ms, fee_type):
    mrate = MAKER if fee_type == "quadratic_with_maker_fees" else 0.0
    sp, save_raw, save_cent, pct, bsz, asz, vol = [], [], [], [], [], [], []
    for m in ms:
        if not two_sided(m): continue
        b, a = m["yes_bid"], m["yes_ask"]
        spread = a - b
        sp.append(spread)
        # cost to get long YES: taker pays ask + taker fee(ask); maker rests at bid (if filled) pays bid + maker fee(bid)
        save_raw.append((a + raw_fee(TAKER, a)) - (b + raw_fee(mrate, b)))
        save_cent.append((a + cent_fee(TAKER, a)) - (b + (cent_fee(mrate, b) if mrate else 0)))
        pct.append(save_raw[-1] / (a + raw_fee(TAKER, a)))
        if m["yes_bid_size"] is not None: bsz.append(m["yes_bid_size"])
        if m["yes_ask_size"] is not None: asz.append(m["yes_ask_size"])
        vol.append(m["volume_24h"] or 0)
    q = lambda xs, p: (sorted(xs)[int(p * (len(xs) - 1))] if xs else None)
    return {"n_open": len(ms), "n_two_sided": len(sp), "frac_two_sided": round(len(sp) / len(ms), 3) if ms else None,
            "spread_med_c": round(100 * st.median(sp), 2) if sp else None, "spread_mean_c": round(100 * st.mean(sp), 2) if sp else None,
            "frac_spread_le1c": round(sum(x <= 0.0101 for x in sp) / len(sp), 3) if sp else None,
            "frac_spread_ge5c": round(sum(x >= 0.0499 for x in sp) / len(sp), 3) if sp else None,
            "maker_saving_med_c_rawfee": round(100 * st.median(save_raw), 2) if sp else None,
            "maker_saving_mean_c_rawfee": round(100 * st.mean(save_raw), 2) if sp else None,
            "maker_saving_med_c_1contract": round(100 * st.median(save_cent), 2) if sp else None,
            "maker_saving_med_pct_of_taker_cost": round(100 * st.median(pct), 2) if sp else None,
            "bid_size_med": q(bsz, .5), "ask_size_med": q(asz, .5), "vol24h_med": q(vol, .5), "vol24h_total": round(sum(vol)),
            "fee_type": fee_type, "maker_rate": mrate}
out = {"snapshot": os.path.basename(fn), "pulled_pt": S["pulled_pt"], "pillar1_series": {}, "pillar1_category": {}, "pillar3": {}}
for s, v in S["series"].items():
    out["pillar1_series"][s] = econ(v["markets"], v["meta"].get("fee_type"))
# category view from event sample (dedupe against series pulls by ticker)
bycat = defaultdict(list); feetypes = defaultdict(Counter)
seen = set()
for e in S["events_sample"]:
    ft = (meta.get(e["series_ticker"]) or {}).get("fee_type")
    cat = e.get("category") or (meta.get(e["series_ticker"]) or {}).get("category") or "?"
    for m in e["markets"]:
        if m["ticker"] in seen: continue
        seen.add(m["ticker"]); m = dict(m); m["_ft"] = ft
        bycat[cat].append(m); feetypes[cat][ft] += 1
for cat, ms in bycat.items():
    # econ by fee type within category
    r = {}
    for ft in feetypes[cat]:
        r[str(ft)] = econ([m for m in ms if m["_ft"] == ft], ft)
    out["pillar1_category"][cat] = {"n_markets": len(ms), "fee_type_counts": dict(feetypes[cat]), "by_fee_type": r}
# Pillar 3: prop ladders
PROP = [s for s in S["series"] if any(s.startswith(p) for p in ["KXNBAPTS","KXNBAREB","KXNBAAST","KXNBA3PT","KXNBAPRA","KXNHLPTS","KXNHLGOAL","KXNHLAST","KXNFLRECYDS","KXNFLRSHYDS","KXNFLPASSYDS","KXNFLREC","KXNFLTD"])]
viol_examples = []
for s in PROP:
    lad = defaultdict(list)
    for m in S["series"][s]["markets"]:
        if m["floor_strike"] is None: continue
        lad[(m["event_ticker"], m["participant"])].append(m)
    c = Counter(); bins_mid = []; tail = []
    for key, ms in lad.items():
        ms = sorted(ms, key=lambda m: m["floor_strike"])
        if len(ms) < 2: c["ladders_1strike"] += 1; continue
        c["ladders"] += 1; c["rungs"] += len(ms)
        for lo, hi in zip(ms, ms[1:]):
            c["pairs"] += 1
            if not (two_sided(lo) and two_sided(hi)): c["pairs_not_both_two_sided"] += 1
            la, lb, ha, hb = lo["yes_ask"], lo["yes_bid"], hi["yes_ask"], hi["yes_bid"]
            if la is None or ha is None or lb is None or hb is None: continue
            c["pairs_quoted"] += 1
            if ha > la + 1e-9 and ha < 1: c["ask_inversion_hi_gt_lo"] += 1
            if hb > lb + 1e-9 and hb > 0: c["bid_inversion_hi_gt_lo"] += 1
            # hard no-arb: lower-strike YES ask + higher-strike NO ask < 1  => buy both, payoff >= 1
            noa = hi["no_ask"]
            if noa is not None and la > 0 and la < 1 and noa > 0 and noa < 1:
                c["pairs_arb_checkable"] += 1
                cost_gross = la + noa
                cost_taker = la + raw_fee(TAKER, la) + noa + raw_fee(TAKER, noa)
                cost_taker_1c = la + cent_fee(TAKER, la) + noa + cent_fee(TAKER, noa)
                if cost_gross < 1 - 1e-9: c["arb_gross"] += 1
                if cost_taker < 1 - 1e-9: c["arb_after_taker_rawfee"] += 1
                if cost_taker_1c < 1 - 1e-9: c["arb_after_taker_1contract"] += 1
                if cost_gross < 1 - 1e-9 and len(viol_examples) < 15:
                    viol_examples.append({"series": s, "lo": lo["ticker"], "hi": hi["ticker"], "lo_yes_ask": la, "hi_no_ask": noa,
                                          "gross_cost": round(cost_gross, 4), "taker_cost": round(cost_taker, 4), "lo_ask_size": lo["yes_ask_size"],
                                          "hi_no_side_size_proxy_yes_bid_size": hi["yes_bid_size"]})
            # BL bin from mids, bounds from executable quotes
            if two_sided(lo) and two_sided(hi):
                mid_lo, mid_hi = (la + lb) / 2, (ha + hb) / 2
                bmid = mid_lo - mid_hi; bins_mid.append(bmid)
                if bmid < -1e-9: c["bin_mid_negative"] += 1
                if (la - hb) < -1e-9: c["bin_upper_bound_negative"] += 1  # max bin price < 0 => hard break
                # cost to buy the bin as a spread at executable quotes: buy YES lo at ask, sell YES hi at bid
                c["bins_two_sided"] += 1
                tail.append(la - hb)
    out["pillar3"][s] = dict(c) | {"bin_mid_median": round(st.median(bins_mid), 4) if bins_mid else None,
                                   "bin_exec_cost_median": round(st.median(tail), 4) if tail else None}
out["pillar3_examples"] = viol_examples
tot = Counter()
for s, c in out["pillar3"].items():
    for k, v in c.items():
        if isinstance(v, int): tot[k] += v
out["pillar3_total"] = dict(tot)
ofn = fn.replace(".json", "_analysis.json")
json.dump(out, open(ofn, "w"), indent=1)
print("WROTE", ofn)
