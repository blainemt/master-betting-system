#!/usr/bin/env python3
"""Independent Sweep 3 H5 devig correction.

Prereg addendum: research/market_scout/prereg_2026-12-01_sweep3_H5_devig_addendum.md
(commit 21d8e8f79, frozen 6:24 AM PT before this script was run).

Reads only the extracted scratch sides / overrounds. Does not open live DBs.
Reimplements proportional, power, and Shin; fees; event-clustered ROI bootstrap;
and paired-event value-minus-control Δ. Does not read Blindspots result JSON
as an input.
"""
from __future__ import annotations

import collections
import json
import math
import os
from datetime import datetime

import numpy as np

SEED = 20261201
REPS = 2000
INDIR = "/workspace/scratch/market_scout_2026-12-01/h5_devig_correction"
OUTDIR = INDIR
SIDES = os.path.join(INDIR, "h5_matched_sides.jsonl")
OVPATH = os.path.join(INDIR, "h5_raw_overrounds.json")

BORDER = ["L1", "L2", "mid", "F1", "F2", "F3", "F4"]


def ceil_to(x, q):
    return math.ceil(round(x / q, 6)) * q


def fee_cc(P, C=1.0):
    return ceil_to(C * P + 0.07 * C * P * (1 - P), 1e-4) - C * P


def bucket(P):
    if P is None or P < 0.01 or P > 0.99:
        return None
    for nm, lo, hi in (
        ("L1", 0.01, 0.2),
        ("L2", 0.2, 0.4),
        ("mid", 0.4, 0.6),
        ("F1", 0.6, 0.8),
        ("F2", 0.8, 0.9),
        ("F3", 0.9, 0.95),
    ):
        if lo <= P < hi:
            return nm
    return "F4"


def devig_proportional(dec_a, dec_b):
    if not dec_a or not dec_b or dec_a <= 1 or dec_b <= 1:
        return None
    pa, pb = 1 / dec_a, 1 / dec_b
    return pa / (pa + pb)


def devig_power(dec_a, dec_b):
    if not dec_a or not dec_b or dec_a <= 1 or dec_b <= 1:
        return None
    pa, pb = 1 / dec_a, 1 / dec_b

    def f(k):
        return pa ** k + pb ** k - 1

    lo, hi = 0.05, 30.0
    flo, fhi = f(lo), f(hi)
    if flo < 0 or fhi > 0:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    k = 0.5 * (lo + hi)
    out = pa ** k
    if not (0 < out < 1):
        return None
    return out


def devig_shin(dec_a, dec_b):
    """Shin (1993) inversion as locked in the addendum."""
    if not dec_a or not dec_b or dec_a <= 1 or dec_b <= 1:
        return None
    qa, qb = 1 / dec_a, 1 / dec_b
    S = qa + qb
    if S <= 0:
        return None

    def p_i(q, z):
        return (math.sqrt(z * z + 4 * (1 - z) * q * q / S) - z) / (2 * (1 - z))

    def resid(z):
        return p_i(qa, z) + p_i(qb, z) - 1

    lo, hi = 0.0, 1.0 - 1e-12
    flo, fhi = resid(lo), resid(hi)
    if flo < 0 or fhi > 0:
        # If S == 1, resid(0) == 0; treat as raw implied.
        if abs(flo) < 1e-15:
            return qa if 0 < qa < 1 else None
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if resid(mid) > 0:
            lo = mid
        else:
            hi = mid
    z = 0.5 * (lo + hi)
    pa = p_i(qa, z)
    if not (0 < pa < 1):
        return None
    return pa


DEVIG = {
    "proportional": devig_proportional,
    "power": devig_power,
    "shin": devig_shin,
}


def boot(rows, reps=REPS, seed=SEED):
    """rows: dicts with eid, st, pnl, cost -> ROI dict. Same design as H5 boot()."""
    ev = collections.OrderedDict()
    for r in rows:
        x = ev.setdefault(r["eid"], [r["st"], 0.0, 0.0, 0])
        x[1] += r["pnl"]
        x[2] += r["cost"]
        x[3] += 1
    eids = list(ev)
    P = np.array([ev[e][1] for e in eids], dtype=float)
    Cc = np.array([ev[e][2] for e in eids], dtype=float)
    n = len(rows)
    ne = len(eids)
    roi = float(P.sum() / Cc.sum()) if Cc.sum() else float("nan")
    out = dict(n=n, n_events=ne, roi=roi, cost=float(Cc.sum()), pnl=float(P.sum()))
    if ne >= 15:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, ne, size=(reps, ne))
        denom = Cc[idx].sum(1)
        r = P[idx].sum(1) / np.where(denom == 0, np.nan, denom)
        r = r[np.isfinite(r)]
        if len(r):
            out["lo"], out["hi"] = (float(x) for x in np.percentile(r, [2.5, 97.5]))
            out["n_valid_reps"] = int(len(r))
        else:
            out["lo"] = out["hi"] = None
            out["n_valid_reps"] = 0
    else:
        out["lo"] = out["hi"] = None
        out["n_valid_reps"] = 0
    order = sorted(eids, key=lambda e: ev[e][0])
    h = ne // 2
    if ne >= 2:
        a, b = order[:h], order[h:]
        ca, cb = sum(ev[e][2] for e in a), sum(ev[e][2] for e in b)
        out["roi_h1"] = (sum(ev[e][1] for e in a) / ca) if ca else float("nan")
        out["roi_h2"] = (sum(ev[e][1] for e in b) / cb) if cb else float("nan")
    return out


def boot_mean(rows, reps=REPS, seed=SEED):
    ev = collections.OrderedDict()
    for eid, st, v in rows:
        ev.setdefault(eid, [st, []])[1].append(v)
    eids = list(ev)
    sums = np.array([sum(ev[e][1]) for e in eids], dtype=float)
    cnt = np.array([len(ev[e][1]) for e in eids], dtype=float)
    n = int(cnt.sum())
    ne = len(eids)
    mean = float(sums.sum() / cnt.sum()) if cnt.sum() else float("nan")
    out = dict(n=n, n_events=ne, mean=mean)
    if ne >= 15:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, ne, size=(reps, ne))
        denom = cnt[idx].sum(1)
        r = sums[idx].sum(1) / np.where(denom == 0, np.nan, denom)
        r = r[np.isfinite(r)]
        if len(r):
            out["lo"], out["hi"] = (float(x) for x in np.percentile(r, [2.5, 97.5]))
        else:
            out["lo"] = out["hi"] = None
    else:
        out["lo"] = out["hi"] = None
    order = sorted(eids, key=lambda e: ev[e][0])
    h = ne // 2
    if ne >= 2:
        a, b = order[:h], order[h:]
        out["mean_h1"] = sum(sum(ev[e][1]) for e in a) / sum(len(ev[e][1]) for e in a)
        out["mean_h2"] = sum(sum(ev[e][1]) for e in b) / sum(len(ev[e][1]) for e in b)
    return out


def boot_delta(value_rows, control_rows, reps=REPS, seed=SEED):
    """Paired event bootstrap of ROI_value - ROI_control, union of events."""
    def ev_map(rows):
        ev = collections.OrderedDict()
        for r in rows:
            x = ev.setdefault(r["eid"], [r["st"], 0.0, 0.0, 0])
            x[1] += r["pnl"]
            x[2] += r["cost"]
            x[3] += 1
        return ev

    ev_v, ev_c = ev_map(value_rows), ev_map(control_rows)
    starts = {}
    for e, x in ev_v.items():
        starts[e] = x[0]
    for e, x in ev_c.items():
        starts[e] = x[0]
    eids = list(starts)
    # stable order: by start then eid
    eids.sort(key=lambda e: (starts[e], e))
    ne = len(eids)
    Pv = np.array([ev_v[e][1] if e in ev_v else 0.0 for e in eids], dtype=float)
    Cv = np.array([ev_v[e][2] if e in ev_v else 0.0 for e in eids], dtype=float)
    Pc = np.array([ev_c[e][1] if e in ev_c else 0.0 for e in eids], dtype=float)
    Cc = np.array([ev_c[e][2] if e in ev_c else 0.0 for e in eids], dtype=float)

    def roi(p, c):
        return float(p.sum() / c.sum()) if c.sum() else float("nan")

    dv = roi(Pv, Cv)
    dc = roi(Pc, Cc)
    delta = dv - dc if np.isfinite(dv) and np.isfinite(dc) else float("nan")
    out = dict(
        n_value=len(value_rows),
        n_control=len(control_rows),
        n_events_union=ne,
        n_events_value=len(ev_v),
        n_events_control=len(ev_c),
        roi_value=dv,
        roi_control=dc,
        delta=delta,
        cost_value=float(Cv.sum()),
        cost_control=float(Cc.sum()),
        pnl_value=float(Pv.sum()),
        pnl_control=float(Pc.sum()),
    )
    if ne >= 15:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, ne, size=(reps, ne))
        den_v = Cv[idx].sum(1)
        den_c = Cc[idx].sum(1)
        rv = Pv[idx].sum(1) / np.where(den_v == 0, np.nan, den_v)
        rc = Pc[idx].sum(1) / np.where(den_c == 0, np.nan, den_c)
        d = rv - rc
        d = d[np.isfinite(d)]
        out["n_valid_reps"] = int(len(d))
        if len(d):
            out["lo"], out["hi"] = (float(x) for x in np.percentile(d, [2.5, 97.5]))
        else:
            out["lo"] = out["hi"] = None
    else:
        out["lo"] = out["hi"] = None
        out["n_valid_reps"] = 0
    h = ne // 2
    if ne >= 2:
        a, b = slice(0, h), slice(h, None)
        rva, rca = roi(Pv[a], Cv[a]), roi(Pc[a], Cc[a])
        rvb, rcb = roi(Pv[b], Cv[b]), roi(Pc[b], Cc[b])
        out["delta_h1"] = (rva - rca) if np.isfinite(rva) and np.isfinite(rca) else float("nan")
        out["delta_h2"] = (rvb - rcb) if np.isfinite(rvb) and np.isfinite(rcb) else float("nan")
        out["roi_value_h1"] = rva
        out["roi_control_h1"] = rca
        out["roi_value_h2"] = rvb
        out["roi_control_h2"] = rcb
    return out


def label_roi(o):
    same = (
        "roi_h1" in o
        and np.isfinite(o.get("roi_h1", np.nan))
        and np.isfinite(o.get("roi_h2", np.nan))
        and (np.sign(o["roi_h1"]) == np.sign(o["roi_h2"]) == np.sign(o["roi"]))
    )
    ex = o.get("lo") is not None and (o["lo"] > 0 or o["hi"] < 0)
    if o["n"] >= 200 and o["n_events"] >= 50 and ex and same:
        return "high"
    if o["n"] >= 50 and ex:
        return "medium"
    return "low"


def label_delta(o):
    """Confirmation for ranking feature: Δ > 0 and CI excludes 0.
    Also apply high/medium/low style tags for the difference itself.
    """
    ex = o.get("lo") is not None and (o["lo"] > 0 or o["hi"] < 0)
    confirmed = bool(np.isfinite(o.get("delta", np.nan)) and o["delta"] > 0 and o.get("lo") is not None and o["lo"] > 0)
    nmin = min(o["n_value"], o["n_control"])
    ne = o["n_events_union"]
    same = (
        "delta_h1" in o
        and np.isfinite(o.get("delta_h1", np.nan))
        and np.isfinite(o.get("delta_h2", np.nan))
        and (np.sign(o["delta_h1"]) == np.sign(o["delta_h2"]) == np.sign(o["delta"]))
    )
    if confirmed and nmin >= 200 and ne >= 50 and same:
        strength = "high"
    elif confirmed and nmin >= 50:
        strength = "medium"
    elif confirmed:
        strength = "low"
    else:
        strength = "not_confirmed"
    return dict(confirmed=confirmed, strength=strength, ci_excludes_0=ex)


def ov_summary(xs):
    xs = np.asarray(xs, dtype=float)
    if len(xs) == 0:
        return None
    return dict(
        n=int(len(xs)),
        mean=float(np.mean(xs)),
        median=float(np.median(xs)),
        p05=float(np.percentile(xs, 5)),
        p25=float(np.percentile(xs, 25)),
        p75=float(np.percentile(xs, 75)),
        p95=float(np.percentile(xs, 95)),
        min=float(np.min(xs)),
        max=float(np.max(xs)),
        share_in_1_02_1_06=float(np.mean((xs >= 1.02) & (xs <= 1.06))),
        share_at_or_above_1_07=float(np.mean(xs >= 1.07)),
    )


def score_rule(sides, method, sign, thresh):
    rows = []
    n_devig_fail = 0
    n_unsettled = 0
    for sd in sides:
        fair = sd["fairs"].get(method)
        if fair is None:
            n_devig_fail += 1
            continue
        gap = fair - sd["cost"]
        if sign == "ge" and not (gap >= thresh):
            continue
        if sign == "le" and not (gap <= -thresh):
            continue
        if sd["v"] is None:
            n_unsettled += 1
            continue
        rows.append(
            dict(
                eid=sd["eid"],
                st=sd["st"],
                lg=sd["lg"],
                stat=sd["stat"],
                sel=sd["sel"],
                ask=sd["ask"],
                b=sd["b"],
                v=sd["v"],
                cost=sd["cost"],
                fair=fair,
                gap=gap,
                pnl=sd["v"] - sd["cost"],
                key=(sd["eid"], sd["m"], sd["line"], sd["player"], sd["sel"]),
            )
        )
    o = boot(rows)
    o["label"] = label_roi(o)
    o["n_devig_fail"] = n_devig_fail
    o["n_unsettled_rule"] = n_unsettled
    by_b = {}
    for b in BORDER:
        rr = [r for r in rows if r["b"] == b]
        if not rr:
            continue
        bo = boot(rr)
        bo["label"] = label_roi(bo)
        by_b[b] = bo
    mix = {b: int(sum(1 for r in rows if r["b"] == b)) for b in BORDER}
    return rows, o, by_b, mix


def pct(x):
    if x is None or not np.isfinite(x):
        return None
    return float(x)


print("loading sides...", flush=True)
sides = []
with open(SIDES) as f:
    for line in f:
        sides.append(json.loads(line))
print("n sides", len(sides), flush=True)

# verify fee on extracted cost
fee_mismatch = 0
for sd in sides:
    fee = fee_cc(sd["ask"])
    cost = sd["ask"] + fee
    if abs(fee - sd["fee"]) > 1e-12 or abs(cost - sd["cost"]) > 1e-12:
        fee_mismatch += 1
        sd["fee"] = fee
        sd["cost"] = cost

# attach fairs for all methods
fail = {m: 0 for m in DEVIG}
for sd in sides:
    dec_side = sd["dec_over"] if sd["sel"] == "over" else sd["dec_under"]
    dec_opp = sd["dec_under"] if sd["sel"] == "over" else sd["dec_over"]
    sd["fairs"] = {}
    sd["gaps"] = {}
    for name, fn in DEVIG.items():
        fair = fn(dec_side, dec_opp)
        sd["fairs"][name] = fair
        if fair is None:
            fail[name] += 1
            sd["gaps"][name] = None
        else:
            sd["gaps"][name] = fair - sd["cost"]

raw_ov = json.load(open(OVPATH))["values"]
matched_ov = [s["overround"] for s in sides]
# unique markets for overround
seen_mkt = set()
matched_ov_mkt = []
for s in sides:
    k = (s["eid"], s["m"], s["line"], s["player"])
    if k in seen_mkt:
        continue
    seen_mkt.add(k)
    matched_ov_mkt.append(s["overround"])

RULES = [
    ("gap_ge_0.00", "ge", 0.00, "value_primary"),
    ("gap_ge_0.02", "ge", 0.02, "value_secondary"),
    ("gap_ge_0.04", "ge", 0.04, "value_secondary"),
    ("gap_le_-0.02", "le", 0.02, "control"),
    ("gap_le_0.00", "le", 0.00, "descriptive"),
]

METHODS = ["proportional", "power", "shin"]

R = dict(
    meta=dict(
        prereg="research/market_scout/prereg_2026-12-01_sweep3_H5_devig_addendum.md",
        prereg_commit="21d8e8f792738ccaebddaab92e71ebef5f9a8f5e",
        seed=SEED,
        reps=REPS,
        n_sides=len(sides),
        n_markets=len(seen_mkt),
        n_settled=sum(1 for s in sides if s["v"] is not None),
        fee_mismatch=fee_mismatch,
        devig_fail=fail,
        overround_all_twoway=ov_summary(raw_ov),
        overround_matched_markets=ov_summary(matched_ov_mkt),
        onesided_note="one-sided count taken from extract_meta if present",
    )
)
try:
    R["meta"]["extract_meta"] = json.load(open(os.path.join(INDIR, "extract_meta.json")))
except Exception:
    pass

rule_rows = {}  # (method, key) -> rows
rule_out = {}

for method in METHODS:
    R.setdefault("rules", {})[method] = {}
    for key, sign, thresh, role in RULES:
        rows, o, by_b, mix = score_rule(sides, method, sign, thresh)
        rule_rows[(method, key)] = rows
        o["role"] = role
        o["method"] = method
        o["rule"] = key
        o["bucket_mix"] = mix
        o["bucket_roi"] = {b: dict(n=by_b[b]["n"], n_events=by_b[b]["n_events"], roi=by_b[b]["roi"], lo=by_b[b].get("lo"), hi=by_b[b].get("hi"), label=by_b[b]["label"]) for b in by_b}
        l2 = mix.get("L1", 0) + mix.get("L2", 0)
        fav = mix.get("F1", 0) + mix.get("F2", 0) + mix.get("F3", 0) + mix.get("F4", 0)
        o["n_longshot_L1L2"] = l2
        o["n_favorite_F"] = fav
        o["share_longshot_L1L2"] = (l2 / o["n"]) if o["n"] else None
        R["rules"][method][key] = o
        rule_out[(method, key)] = o
        print(
            f"{method:13} {key:16} n={o['n']:5d} ev={o['n_events']:4d} roi={o['roi']*100:+7.2f}% "
            f"CI=[{(o['lo']*100 if o['lo'] is not None else float('nan')):+.1f}, {(o['hi']*100 if o['hi'] is not None else float('nan')):+.1f}] "
            f"{o['label']} L1L2={l2}",
            flush=True,
        )

# value minus control
R["delta"] = {}
VALUE_KEYS = ["gap_ge_0.00", "gap_ge_0.02", "gap_ge_0.04"]
for method in METHODS:
    R["delta"][method] = {}
    control = rule_rows[(method, "gap_le_-0.02")]
    for vk in VALUE_KEYS:
        d = boot_delta(rule_rows[(method, vk)], control)
        d["method"] = method
        d["value_rule"] = vk
        d["control_rule"] = "gap_le_-0.02"
        d["label"] = label_delta(d)
        d["primary"] = vk == "gap_ge_0.00"
        R["delta"][method][vk] = d
        print(
            f"DELTA {method:13} {vk} - control  Δ={d['delta']*100:+7.2f} pp "
            f"CI=[{(d['lo']*100 if d['lo'] is not None else float('nan')):+.1f}, {(d['hi']*100 if d['hi'] is not None else float('nan')):+.1f}] "
            f"{d['label']}",
            flush=True,
        )

# method disagreement: sides that qualify for gap>=0 under one method but not another
R["exclusive"] = {}
for a, b in (("proportional", "power"), ("proportional", "shin"), ("power", "shin")):
    ka, kb = (a, "gap_ge_0.00"), (b, "gap_ge_0.00")
    sa = {r["key"]: r for r in rule_rows[ka]}
    sb = {r["key"]: r for r in rule_rows[kb]}
    only_a = [sa[k] for k in sa.keys() - sb.keys()]
    only_b = [sb[k] for k in sb.keys() - sa.keys()]
    both = [sa[k] for k in sa.keys() & sb.keys()]
    rec = dict(
        only_a_method=a,
        only_b_method=b,
        n_only_a=len(only_a),
        n_only_b=len(only_b),
        n_both=len(both),
        only_a=boot(only_a) if only_a else None,
        only_b=boot(only_b) if only_b else None,
        both=boot(both) if both else None,
        only_a_bucket_mix={bk: int(sum(1 for r in only_a if r["b"] == bk)) for bk in BORDER},
        only_b_bucket_mix={bk: int(sum(1 for r in only_b if r["b"] == bk)) for bk in BORDER},
    )
    if rec["only_a"]:
        rec["only_a"]["label"] = label_roi(rec["only_a"])
    if rec["only_b"]:
        rec["only_b"]["label"] = label_roi(rec["only_b"])
    R["exclusive"][f"{a}_vs_{b}"] = rec

# calibration per method (OVER side, one row per market)
R["calibration"] = {}
markets = {}
for s in sides:
    if s["sel"] != "over" or s["v"] is None:
        continue
    markets[(s["eid"], s["m"], s["line"], s["player"])] = s
for method in METHODS:
    cal = []
    for s in markets.values():
        fair = s["fairs"].get(method)
        if fair is None:
            continue
        cal.append(dict(eid=s["eid"], st=s["st"], fair=fair, v=s["v"], b=bucket(fair)))
    if not cal:
        continue
    brier = float(np.mean([(r["v"] - r["fair"]) ** 2 for r in cal]))
    rec = dict(
        n=len(cal),
        n_events=len({r["eid"] for r in cal}),
        brier=brier,
        hit=float(np.mean([r["v"] for r in cal])),
        mean_fair=float(np.mean([r["fair"] for r in cal])),
        hit_minus_fair=float(np.mean([r["v"] - r["fair"] for r in cal])),
        hit_minus_fair_ci=boot_mean([(r["eid"], r["st"], r["v"] - r["fair"]) for r in cal]),
        by_fair_bucket={},
    )
    for b in BORDER:
        rr = [r for r in cal if r["b"] == b]
        if not rr:
            continue
        o = boot_mean([(r["eid"], r["st"], r["v"] - r["fair"]) for r in rr])
        o["hit"] = float(np.mean([r["v"] for r in rr]))
        o["mean_fair"] = float(np.mean([r["fair"] for r in rr]))
        o["brier"] = float(np.mean([(r["v"] - r["fair"]) ** 2 for r in rr]))
        rec["by_fair_bucket"][b] = o
    R["calibration"][method] = rec

# confirmation summary
R["conclusions"] = {}
for method in METHODS:
    d0 = R["delta"][method]["gap_ge_0.00"]
    taker = {}
    for vk in VALUE_KEYS:
        o = R["rules"][method][vk]
        taker[vk] = dict(
            roi=o["roi"],
            lo=o.get("lo"),
            hi=o.get("hi"),
            label=o["label"],
            positive_taker_edge=bool(o["roi"] > 0 and o["label"] in ("medium", "high")),
        )
    R["conclusions"][method] = dict(
        primary_delta=d0["delta"],
        primary_delta_lo=d0.get("lo"),
        primary_delta_hi=d0.get("hi"),
        ranking_feature_candidate=d0["label"]["confirmed"],
        ranking_strength=d0["label"]["strength"],
        taker_edges=taker,
        any_taker_edge=any(t["positive_taker_edge"] for t in taker.values()),
    )

out_path = os.path.join(OUTDIR, "h5_devig_correction_results.json")

def _clean(x):
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating,)):
        x = float(x)
    if isinstance(x, float) and not np.isfinite(x):
        return None
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x

with open(out_path, "w") as f:
    json.dump(_clean(R), f, indent=2)
print("wrote", out_path, flush=True)

# also copy a results file into research after reports are written (script stays scratch-first)
print("DONE", flush=True)
