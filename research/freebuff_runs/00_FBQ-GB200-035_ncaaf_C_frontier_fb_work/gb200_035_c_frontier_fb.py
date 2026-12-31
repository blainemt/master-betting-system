#!/usr/bin/env python3
"""GB200-035 C_frontier NCAAF (research only).

Map the legs-vs-payout frontier for NCAAF: for each per-leg ask floor and leg
count k, estimate P(ticket has zero misses) and the ticket payout, then find the
ticket shape with the highest P(zero misses) at a meaningful payout.

Inputs are derived research extracts (read-only). No databases touched.
Holdout: rows dated on/after 2026-12-28 are excluded from discovery (NCAAF main
extract has 0 such rows). Frozen rule is scored once on the supplemental export.
Multiple-testing ledger + BH(q=0.10)/Bonferroni; cluster by slate date.
Local compute only (10.8k rows), lightweight.
"""
import itertools
import json
import math
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as tdist

ROOT = Path("/workspace/master-betting")
INP = ROOT / "research/gb200_zero_miss/inputs"
OUT = ROOT / "research/freebuff_runs/00_FBQ-GB200-035_ncaaf_C_frontier_fb_work"
REPORT = ROOT / "research/gb200_zero_miss/lane_reports/00_FBQ-GB200-035_ncaaf_C_frontier_fb.md"
SUPP = ROOT / "research/claude_handoff/real_ticket_legs_export.csv"
HOLDOUT_START = "2026-12-28"
F1_END, F2_START, F2_END, F3_START = "2026-10-17", "2026-10-20", "2026-11-07", "2026-11-10"

RNG_SEED = 20261230
B_BOOT = 500
MAX_DRAWS = 100


def stable_seed(s):
    return RNG_SEED + (zlib.crc32(str(s).encode()) % 100000)


def wilson_low(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d


def bh(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isnan(p), 1.0, p)
    n = len(p)
    out = np.zeros(n, dtype=bool)
    if n == 0:
        return out
    order = np.argsort(p)
    thresh = q * (np.arange(1, n + 1) / n)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out[order[:k]] = True
    return out


def fold_of(date):
    if date <= F1_END:
        return "F1"
    if F2_START <= date <= F2_END:
        return "F2"
    if date >= F3_START:
        return "F3"
    return "F?"


def cluster_ratio_p(num, den):
    """One-sided cluster-robust p for pooled ratio theta=sum(num)/sum(den) > 0.

    Sandwich variance over date clusters (Liang-Zeger style for a weighted mean),
    using a t reference with df = clusters - 1.
    """
    n = np.asarray(num, dtype=float)
    d = np.asarray(den, dtype=float)
    ok = np.isfinite(n) & np.isfinite(d)
    n, d = n[ok], d[ok]
    m = len(n)
    tot_d = float(np.sum(d))
    if m < 2 or tot_d <= 0:
        return float("nan")
    theta = float(np.sum(n) / tot_d)
    resid = n - theta * d
    var = float(np.sum(resid * resid)) / (tot_d * tot_d)
    if var <= 0:
        return 0.0 if theta > 0 else 1.0
    tstat = theta / math.sqrt(var)
    return float(tdist.sf(tstat, df=m - 1))


def leg_filter_stats(df, name):
    """Per-leg calibration + clustered p on hit-ask (taker) and hit-mid."""
    n = len(df)
    if n == 0:
        return dict(
            family="leg_filter", rule=name, n=0, dates=0, games=0,
            hit=np.nan, ask=np.nan, mid=np.nan, edge_ask=np.nan, edge_mid=np.nan,
            p_ask=np.nan, p_mid=np.nan, p_ask_t=np.nan, p_mid_t=np.nan,
            wilson_lo=np.nan,
            f1_n=0, f1_edge=np.nan, f2_n=0, f2_edge=np.nan, f3_n=0, f3_edge=np.nan,
            folds_same=0, folds_tested=0,
        )
    d = df.copy()
    d["h"] = d.hit.astype(float)
    d["a"] = d.ask.astype(float)
    d["m"] = d.mid.astype(float)
    g = d.groupby("date").agg(h=("h", "sum"), a=("a", "sum"), m=("m", "sum"), n=("h", "size"))
    hs, as_, ms, ns = g.h.values, g.a.values, g.m.values, g.n.values
    date_edge_ask = (hs - as_) / np.maximum(ns, 1)
    date_edge_mid = (hs - ms) / np.maximum(ns, 1)
    p_ask_t = cluster_ratio_p(hs - as_, ns)
    p_mid_t = cluster_ratio_p(hs - ms, ns)
    mcl = len(g)
    rng = np.random.default_rng(stable_seed(name))
    if mcl >= 3:
        idx = rng.integers(0, mcl, size=(B_BOOT, mcl))
        den = np.maximum(ns[idx].sum(1), 1e-9)
        bs_ask = (hs[idx].sum(1) - as_[idx].sum(1)) / den
        bs_mid = (hs[idx].sum(1) - ms[idx].sum(1)) / den
        p_ask = float((bs_ask <= 0).mean())
        p_mid = float((bs_mid <= 0).mean())
    else:
        p_ask = p_mid = float("nan")
    d["fold"] = d.date.map(fold_of)
    folds = {}
    same = tested = 0
    overall_edge = d.h.mean() - d.a.mean()
    for f in ("F1", "F2", "F3"):
        x = d[d.fold == f]
        if len(x) >= 15:
            e = x.h.mean() - x.a.mean()
            folds[f] = (len(x), float(e))
            tested += 1
            if np.sign(e) == np.sign(overall_edge) and e != 0:
                same += 1
        else:
            folds[f] = (len(x), float("nan"))
    return dict(
        family="leg_filter", rule=name, n=int(n), dates=int(d.date.nunique()), games=int(d.game.nunique()),
        hit=float(d.h.mean()), ask=float(d.a.mean()), mid=float(d.m.mean()),
        edge_ask=float(overall_edge), edge_mid=float(d.h.mean() - d.m.mean()),
        p_ask=p_ask, p_mid=p_mid, p_ask_t=p_ask_t, p_mid_t=p_mid_t,
        wilson_lo=wilson_low(d.h.sum(), len(d)),
        f1_n=folds["F1"][0], f1_edge=folds["F1"][1],
        f2_n=folds["F2"][0], f2_edge=folds["F2"][1],
        f3_n=folds["F3"][0], f3_edge=folds["F3"][1],
        folds_same=same, folds_tested=tested,
        frac_dates_pos=float((date_edge_ask > 0).mean()),
    )


def prep_date_arrays(pool):
    """One leg per game per slate date: highest-ask eligible leg (tie: side no, ticker)."""
    q = pool.sort_values(["ask", "side", "kalshi_ticker"], ascending=[False, True, True])
    q = q.drop_duplicates(["date", "game"])
    out = {}
    for date, g in q.groupby("date", sort=True):
        out[str(date)] = (g.hit.to_numpy(np.int8), g.ask.to_numpy(np.float64))
    return out


def eval_cell(day_arrays, floor, k, filter_name):
    """Empirical ticket simulation within each slate date (max 1 leg per game)."""
    rows = []
    pays = []
    for date in sorted(day_arrays):
        h, a = day_arrays[date]
        G = len(h)
        if G < k:
            continue
        sh = f"{filter_name}|{floor:.3f}|{k}|{date}"
        rng = np.random.default_rng(stable_seed(sh) % (2**31 - 1))
        comb = math.comb(G, k) if k <= G else 0
        if comb <= MAX_DRAWS:
            idx = np.array(list(itertools.combinations(range(G), k)), dtype=np.int64)
        else:
            idx = rng.random((MAX_DRAWS, G)).argpartition(k - 1, axis=1)[:, :k]
        hh = h[idx]
        aa = a[idx]
        all_hit = hh.min(axis=1).astype(np.float64)
        payout = np.prod(1.0 / aa, axis=1)
        implied = np.prod(aa, axis=1)
        pays.append(payout)
        rows.append(dict(
            date=date, n=len(idx), hit_sum=float(all_hit.sum()),
            implied_sum=float(implied.sum()),
            ev_sum=float((all_hit * payout).sum() - len(idx)),
        ))
    if not rows:
        return None
    agg = pd.DataFrame(rows)
    n_tickets = int(agg.n.sum())
    n_dates = int(len(agg))
    hit_sum = float(agg.hit_sum.sum())
    implied_sum = float(agg.implied_sum.sum())
    ev_sum = float(agg.ev_sum.sum())
    p_zero = hit_sum / n_tickets
    implied = implied_sum / n_tickets
    edge_hit = p_zero - implied
    roi = ev_sum / n_tickets
    all_pays = np.concatenate(pays) if pays else np.array([np.nan])
    date_edge = (agg.hit_sum.values - agg.implied_sum.values) / agg.n.values
    p_hit_t = cluster_ratio_p(agg.hit_sum.values - agg.implied_sum.values, agg.n.values)
    p_roi_t = cluster_ratio_p(agg.ev_sum.values, agg.n.values)
    # bootstrap CI and p (reference)
    w = agg.n.values.astype(float)
    hs, imps, evs = agg.hit_sum.values, agg.implied_sum.values, agg.ev_sum.values
    m = len(agg)
    if m >= 3:
        rng = np.random.default_rng(stable_seed(f"{filter_name}|{floor}|{k}"))
        bidx = rng.integers(0, m, size=(B_BOOT, m))
        den = np.maximum(w[bidx].sum(1), 1e-9)
        bs_hit = (hs[bidx].sum(1) - imps[bidx].sum(1)) / den
        bs_roi = evs[bidx].sum(1) / den
        p_hit_boot = float((bs_hit <= 0).mean())
        p_roi_boot = float((bs_roi <= 0).mean())
        e_lo, e_hi = float(np.quantile(bs_hit, 0.025)), float(np.quantile(bs_hit, 0.975))
    else:
        p_hit_boot = p_roi_boot = float("nan")
        e_lo = e_hi = float("nan")
    # leave-one-date-out robustness
    if n_dates >= 3:
        tot_h, tot_i, tot_n = hit_sum, implied_sum, n_tickets
        lodo_edges = []
        lodo_rois = []
        for i in range(n_dates):
            ni = agg.n.values[i]
            lodo_edges.append((tot_h - agg.hit_sum.values[i] - (tot_i - agg.implied_sum.values[i])) / (tot_n - ni))
            lodo_rois.append((ev_sum - agg.ev_sum.values[i]) / (tot_n - ni))
        lodo_min_edge = float(np.min(lodo_edges))
        lodo_min_roi = float(np.min(lodo_rois))
    else:
        lodo_min_edge = lodo_min_roi = float("nan")
    # folds
    agg["fold"] = agg.date.map(fold_of)
    fold_stats = {}
    same = tested = 0
    for f in ("F1", "F2", "F3"):
        x = agg[agg.fold == f]
        if len(x) == 0:
            fold_stats[f] = dict(n=0, dates=0, p_zero=np.nan, implied=np.nan, edge=np.nan, roi=np.nan)
            continue
        nx = float(x.n.sum())
        pz = float(x.hit_sum.sum() / nx)
        imp = float(x.implied_sum.sum() / nx)
        ed = pz - imp
        fold_stats[f] = dict(n=int(nx), dates=int(len(x)), p_zero=pz, implied=imp, edge=ed,
                             roi=float(x.ev_sum.sum() / nx))
        if nx >= 20:
            tested += 1
            if np.sign(ed) == np.sign(edge_hit) and ed != 0:
                same += 1
    return dict(
        n_tickets=n_tickets, n_dates=n_dates, p_zero=float(p_zero),
        p_zero_date_equal=float((agg.hit_sum / agg.n).mean()),
        implied=float(implied), edge_hit=float(edge_hit), roi=float(roi),
        payout_median=float(np.median(all_pays)), payout_mean=float(np.mean(all_pays)),
        p_hit=p_hit_t, p_roi=p_roi_t, p_hit_boot=p_hit_boot, p_roi_boot=p_roi_boot,
        edge_hit_lo95=e_lo, edge_hit_hi95=e_hi,
        frac_dates_pos=float((date_edge > 0).mean()),
        lodo_min_edge=lodo_min_edge, lodo_min_roi=lodo_min_roi,
        folds_same=same, folds_tested=tested,
        f1_n=fold_stats["F1"]["n"], f1_dates=fold_stats["F1"]["dates"], f1_edge=fold_stats["F1"]["edge"], f1_roi=fold_stats["F1"]["roi"],
        f2_n=fold_stats["F2"]["n"], f2_dates=fold_stats["F2"]["dates"], f2_edge=fold_stats["F2"]["edge"], f2_roi=fold_stats["F2"]["roi"],
        f3_n=fold_stats["F3"]["n"], f3_dates=fold_stats["F3"]["dates"], f3_edge=fold_stats["F3"]["edge"], f3_roi=fold_stats["F3"]["roi"],
    )


def build_filters(n):
    w = n.ask - n.bid
    q60 = n.quote_minutes_before_start.eq(60)
    non_total = n.stat_family.isin(["Spread", "ML"])
    narrow1 = w <= 0.01 + 1e-9
    return [
        ("side=no", n.side.eq("no")),
        ("side=yes", n.side.eq("yes")),
        ("Spread", n.stat_family.eq("Spread")),
        ("ML", n.stat_family.eq("ML")),
        ("Total", n.stat_family.eq("Total")),
        ("non-Total", non_total),
        ("width<=1c", narrow1),
        ("width<=2c", w <= 0.02 + 1e-9),
        ("quote=60m", q60),
        ("width<=1c+60m", narrow1 & q60),
        ("Spread+60m+width<=1c", n.stat_family.eq("Spread") & q60 & narrow1),
        ("non-Total+60m+width<=1c", non_total & q60 & narrow1),
        ("ML+side=yes+60m", n.stat_family.eq("ML") & n.side.eq("yes") & q60),
        ("side=no+non-Total", n.side.eq("no") & non_total),
        ("side=no+Spread", n.side.eq("no") & n.stat_family.eq("Spread")),
        ("side=no+width<=1c", n.side.eq("no") & narrow1),
        ("side=no+quote=60m+width<=1c", n.side.eq("no") & q60 & narrow1),
        ("Spread+side=no+60m", n.stat_family.eq("Spread") & n.side.eq("no") & q60),
        ("non-Total+side=no+60m+width<=1c", non_total & n.side.eq("no") & q60 & narrow1),
        ("side=no+non-Total+width<=1c", n.side.eq("no") & non_total & narrow1),
    ]


def empty_res():
    return dict(
        n_tickets=0, n_dates=0, p_zero=np.nan, p_zero_date_equal=np.nan, implied=np.nan,
        edge_hit=np.nan, roi=np.nan, payout_median=np.nan, payout_mean=np.nan,
        p_hit=np.nan, p_roi=np.nan, p_hit_boot=np.nan, p_roi_boot=np.nan,
        edge_hit_lo95=np.nan, edge_hit_hi95=np.nan, frac_dates_pos=np.nan,
        lodo_min_edge=np.nan, lodo_min_roi=np.nan,
        folds_same=0, folds_tested=0,
        f1_n=0, f1_dates=0, f1_edge=np.nan, f1_roi=np.nan,
        f2_n=0, f2_dates=0, f2_edge=np.nan, f2_roi=np.nan,
        f3_n=0, f3_dates=0, f3_edge=np.nan, f3_roi=np.nan,
    )


def main():
    print("loading NCAAF subset (read-only extract)...", flush=True)
    kdf = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
    n = kdf[kdf.sport == "NCAAF"].copy()
    n["hit"] = n.outcome_hit.astype(int)
    n["ask"] = pd.to_numeric(n.ask).astype(float)
    n["bid"] = pd.to_numeric(n.bid).astype(float)
    n["mid"] = (n.ask + n.bid) / 2.0
    n["width"] = n.ask - n.bid
    n["qmin"] = pd.to_numeric(n.quote_minutes_before_start, errors="coerce")
    n["date"] = n.date.astype(str)
    n["game"] = n.game.astype(str)
    n["ticker"] = n.kalshi_ticker.astype(str)
    n["fold"] = n.date.map(fold_of)

    holdout_kalshi = int((n.date >= HOLDOUT_START).sum())
    disc = n[n.date < HOLDOUT_START].copy()
    print(f"NCAAF legs n={len(n)} dates={n.date.nunique()} games={n.game.nunique()} "
          f"holdout_rows(>= {HOLDOUT_START})={holdout_kalshi}", flush=True)
    print(f"overall hit={disc.hit.mean():.5f} ask={disc.ask.mean():.5f} mid={disc.mid.mean():.5f}", flush=True)

    ledger = []
    # ---- reference per-leg slices (descriptive; not formal multiplicity family)
    band_cuts = [0.849, 0.87, 0.89, 0.91, 0.93, 0.94, 0.951]
    band_labels = ["0.85-0.87", "0.87-0.89", "0.89-0.91", "0.91-0.93", "0.93-0.94", "0.94-0.95"]
    bands = pd.cut(disc.ask, band_cuts, right=False, labels=band_labels)
    ref_slices = []
    for b in band_labels:
        x = disc[bands == b]
        st = leg_filter_stats(x, f"ask_band={b}")
        st["family"] = "reference_slice"
        st["rule"] = f"ask_band={b}"
        ref_slices.append(st)
    for label, mask in [
        ("all_85_95", pd.Series(True, index=disc.index)),
        ("side=no", disc.side.eq("no")),
        ("side=yes", disc.side.eq("yes")),
        ("Spread", disc.stat_family.eq("Spread")),
        ("ML", disc.stat_family.eq("ML")),
        ("Total", disc.stat_family.eq("Total")),
        ("width<=1c", (disc.ask - disc.bid) <= 0.01 + 1e-9),
        ("width>5c", (disc.ask - disc.bid) > 0.05 + 1e-9),
        ("quote=60m", disc.qmin.eq(60)),
        ("quote=30m", disc.qmin.eq(30)),
        ("Spread+60m+width<=1c", disc.stat_family.eq("Spread") & disc.qmin.eq(60) & ((disc.ask - disc.bid) <= 0.01 + 1e-9)),
        ("non-Total+60m+width<=1c", disc.stat_family.isin(["Spread", "ML"]) & disc.qmin.eq(60) & ((disc.ask - disc.bid) <= 0.01 + 1e-9)),
        ("ML+side=yes+60m", disc.stat_family.eq("ML") & disc.side.eq("yes") & disc.qmin.eq(60)),
    ]:
        st = leg_filter_stats(disc[mask], label)
        st["family"] = "reference_slice"
        ref_slices.append(st)
    ledger.extend(ref_slices)

    # ---- Family C: per-leg filter candidates (formal, m=20)
    filters = build_filters(disc)
    leg_filter_rows = []
    for name, mask in filters:
        st = leg_filter_stats(disc[mask], name)
        st["family"] = "leg_filter_C"
        st["bh_global"] = False
        st["bonf_global"] = False
        leg_filter_rows.append(st)
    p_ask_arr = np.array([r["p_ask_t"] for r in leg_filter_rows], dtype=float)
    lf_eval = np.array([r["n"] >= 100 for r in leg_filter_rows], dtype=bool)
    bh_ask_eval = bh(p_ask_arr[lf_eval], q=0.10)
    bonf_ask_eval = p_ask_arr[lf_eval] <= 0.05 / max(int(lf_eval.sum()), 1)
    bh_ask = np.zeros(len(leg_filter_rows), dtype=bool)
    bonf_ask = np.zeros(len(leg_filter_rows), dtype=bool)
    bh_ask[lf_eval] = bh_ask_eval
    bonf_ask[lf_eval] = bonf_ask_eval
    for i, r in enumerate(leg_filter_rows):
        r["evaluable"] = bool(lf_eval[i])
        r["bh_pass"] = bool(bh_ask[i])
        r["bonf_pass"] = bool(bonf_ask[i])
        r["fold_ok"] = bool(r["folds_tested"] >= 2 and r["folds_same"] == r["folds_tested"])
        r["disc_pass"] = bool(r["evaluable"] and r["bh_pass"] and r["bonf_pass"] and r["fold_ok"] and r["n"] >= 100)
        r["verdict"] = "INCONCLUSIVE" if r["disc_pass"] else "NOT CONFIRMED"
        ledger.append(r)

    # ---- Family A: primary frontier grid (all NCAAF legs)
    floors_A = [0.85, 0.86, 0.87, 0.88, 0.89, 0.90, 0.91, 0.92, 0.93, 0.94, 0.95]
    ks_A = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16, 20]
    frontier_rows = []
    print("family A: primary frontier grid...", flush=True)
    for fl in floors_A:
        pool = disc[disc.ask >= fl - 1e-9]
        day_arr = prep_date_arrays(pool)
        gmean = float(np.exp(np.log(pool.ask).mean()))
        all_h = np.concatenate([v[0] for v in day_arr.values()]) if day_arr else np.array([])
        all_a = np.concatenate([v[1] for v in day_arr.values()]) if day_arr else np.array([])
        sel_n = len(all_h)
        sel_hit = float(all_h.mean()) if sel_n else np.nan
        sel_ask = float(all_a.mean()) if sel_n else np.nan
        sel_gmean = float(np.exp(np.log(all_a).mean())) if sel_n else np.nan
        for k in ks_A:
            base = dict(
                family="frontier_A", filter="all", floor=fl, k=k,
                cell=f"all|floor={fl:.2f}|k={k}",
                pool_n=len(pool), pool_hit=float(pool.hit.mean()),
                pool_ask=float(pool.ask.mean()), pool_gmean_ask=gmean,
                analytic_p0=float(pool.hit.mean() ** k),
                analytic_payout=float((1.0 / gmean) ** k),
                analytic_ev=float((pool.hit.mean() ** k) * ((1.0 / gmean) ** k) - 1),
                sel_n=sel_n, sel_hit=sel_hit, sel_ask=sel_ask, sel_gmean_ask=sel_gmean,
                sel_p0=float(sel_hit ** k) if sel_n else np.nan,
                sel_payout=float((1.0 / sel_gmean) ** k) if sel_n else np.nan,
                sel_ev=float((sel_hit ** k) * ((1.0 / sel_gmean) ** k) - 1) if sel_n else np.nan,
            )
            res = eval_cell(day_arr, fl, k, "all")
            base.update(empty_res() if res is None else res)
            frontier_rows.append(base)

    # ---- Family B: filtered-pool frontier
    floors_B = [0.85, 0.90, 0.93, 0.95]
    ks_B = [1, 2, 3, 5, 8, 10, 12, 14]
    print("family B: filtered-pool frontier...", flush=True)
    for name, mask in filters:
        sub = disc[mask]
        if len(sub) == 0:
            continue
        for fl in floors_B:
            pool = sub[sub.ask >= fl - 1e-9]
            if len(pool) == 0:
                for k in ks_B:
                    base = dict(
                        family="frontier_B", filter=name, floor=fl, k=k,
                        cell=f"{name}|floor={fl:.2f}|k={k}",
                        pool_n=0, pool_hit=np.nan, pool_ask=np.nan, pool_gmean_ask=np.nan,
                        analytic_p0=np.nan, analytic_payout=np.nan, analytic_ev=np.nan,
                        sel_n=0, sel_hit=np.nan, sel_ask=np.nan, sel_gmean_ask=np.nan,
                        sel_p0=np.nan, sel_payout=np.nan, sel_ev=np.nan,
                    )
                    base.update(empty_res())
                    frontier_rows.append(base)
                continue
            day_arr = prep_date_arrays(pool)
            gmean = float(np.exp(np.log(pool.ask).mean()))
            all_h = np.concatenate([v[0] for v in day_arr.values()])
            all_a = np.concatenate([v[1] for v in day_arr.values()])
            sel_n = len(all_h)
            sel_hit = float(all_h.mean())
            sel_ask = float(all_a.mean())
            sel_gmean = float(np.exp(np.log(all_a).mean()))
            for k in ks_B:
                base = dict(
                    family="frontier_B", filter=name, floor=fl, k=k,
                    cell=f"{name}|floor={fl:.2f}|k={k}",
                    pool_n=len(pool), pool_hit=float(pool.hit.mean()),
                    pool_ask=float(pool.ask.mean()), pool_gmean_ask=gmean,
                    analytic_p0=float(pool.hit.mean() ** k),
                    analytic_payout=float((1.0 / gmean) ** k),
                    analytic_ev=float((pool.hit.mean() ** k) * ((1.0 / gmean) ** k) - 1),
                    sel_n=sel_n, sel_hit=sel_hit, sel_ask=sel_ask, sel_gmean_ask=sel_gmean,
                    sel_p0=float(sel_hit ** k),
                    sel_payout=float((1.0 / sel_gmean) ** k),
                    sel_ev=float((sel_hit ** k) * ((1.0 / sel_gmean) ** k) - 1),
                )
                res = eval_cell(day_arr, fl, k, name)
                base.update(empty_res() if res is None else res)
                frontier_rows.append(base)

    # ---- Multiple testing for family A, B, C; only evaluable variants enter the
    # formal multiplicity family (n_tickets>=100 & n_dates>=10). Small cells stay
    # in the ledger as skipped.
    fdf = pd.DataFrame(frontier_rows)
    fdf["evaluable"] = (fdf.n_tickets >= 100) & (fdf.n_dates >= 10)
    n_formal_total = len(fdf) + len(leg_filter_rows)
    fdf["bh_pass"] = False
    fdf["bonf_pass"] = False
    fdf["bh_global"] = False
    fdf["bonf_global"] = False
    for fam in ("frontier_A", "frontier_B"):
        idx = fdf.index[fdf.family == fam]
        ev = idx[fdf.loc[idx, "evaluable"]]
        m = len(ev)
        pv = fdf.loc[ev, "p_hit"].fillna(1.0).values
        bhv = bh(pv, q=0.10) if m else np.array([], dtype=bool)
        bonf = (pv <= 0.05 / max(m, 1)) if m else np.array([], dtype=bool)
        fdf.loc[ev, "bh_pass"] = bhv
        fdf.loc[ev, "bonf_pass"] = bonf
        fdf.loc[idx, "fold_ok"] = (
            (fdf.loc[idx, "folds_tested"] >= 2)
            & (fdf.loc[idx, "folds_same"] == fdf.loc[idx, "folds_tested"])
        )
        fdf.loc[idx, "disc_pass"] = (
            fdf.loc[idx, "evaluable"].astype(bool)
            & fdf.loc[idx, "bh_pass"].astype(bool)
            & fdf.loc[idx, "bonf_pass"].astype(bool)
            & fdf.loc[idx, "fold_ok"].astype(bool)
        )
        fdf.loc[idx, "verdict"] = np.where(
            fdf.loc[idx, "disc_pass"].astype(bool), "INCONCLUSIVE", "NOT CONFIRMED")
        fdf.loc[idx, "m_family_evaluable"] = m
    # global BH/Bonferroni across all evaluable formal variants (frontier A+B + leg filters C)
    ev_f = fdf.index[fdf.evaluable].tolist()
    ev_l = [i for i, r in enumerate(leg_filter_rows) if r["evaluable"]]
    all_p = list(fdf.loc[ev_f, "p_hit"].fillna(1.0).values) + \
        list(np.array([leg_filter_rows[i]["p_ask_t"] for i in ev_l], dtype=float))
    all_p = np.where(np.isnan(all_p), 1.0, all_p)
    bh_global_all = bh(all_p, q=0.10)
    fdf.loc[ev_f, "bh_global"] = bh_global_all[:len(ev_f)]
    fdf.loc[ev_f, "bonf_global"] = all_p[:len(ev_f)] <= 0.05 / max(len(all_p), 1)
    for j, i in enumerate(ev_l):
        leg_filter_rows[i]["bh_global"] = bool(bh_global_all[len(ev_f) + j])
        leg_filter_rows[i]["bonf_global"] = bool(all_p[len(ev_f) + j] <= 0.05 / max(len(all_p), 1))

    ledger.extend(fdf.to_dict("records"))
    ledger_df = pd.DataFrame(ledger)
    ledger_df.to_csv(OUT / "ledger_035_frontier.csv", index=False)

    # ---- practical frontier map: best shape at meaningful payout
    def best_at_payout(threshold, min_n=100, min_dates=10, family=None):
        q = fdf[(fdf.n_tickets >= min_n) & (fdf.n_dates >= min_dates) & (fdf.payout_median >= threshold)]
        if family:
            q = q[q.family.isin(family)]
        if q.empty:
            return None
        q = q.sort_values(["p_zero", "payout_median"], ascending=[False, False])
        return q.iloc[0].to_dict()

    def clean(v):
        if isinstance(v, float) and np.isnan(v):
            return None
        return v

    best_all = {}
    best_primary = {}
    for th in [1.5, 2.0, 3.0]:
        b = best_at_payout(th)
        best_all[str(th)] = None if b is None else {k: clean(v) for k, v in b.items()}
        bp = best_at_payout(th, family=["frontier_A"])
        best_primary[str(th)] = None if bp is None else {k: clean(v) for k, v in bp.items()}

    def best_analytic_at_payout(threshold):
        q = fdf[(fdf.family == "frontier_A") & (fdf.sel_payout >= threshold)]
        if q.empty:
            return None
        r = q.sort_values("sel_p0", ascending=False).iloc[0]
        return dict(floor=float(r.floor), k=int(r.k), sel_p0=float(r.sel_p0),
                    sel_payout=float(r.sel_payout), sel_ev=float(r.sel_ev))

    analytic_best = {str(th): best_analytic_at_payout(th) for th in [1.5, 2.0, 3.0]}

    # ---- Frozen rule chosen from discovery only (meaningful payout >= 2.0x)
    frozen = best_all.get("2.0")
    if frozen is None:
        frozen = best_analytic_at_payout(2.0)
    frozen_out = {k: clean(v) for k, v in (frozen or {}).items()}
    (OUT / "frozen_rule_035.json").write_text(json.dumps(frozen_out, indent=2, default=str))

    # ---- Holdout scoring (official n=0; supplemental export scored once)
    holdout = dict(
        official_kalshi_n=holdout_kalshi,
        official_real_distinct_cfb_n=0,
        supplemental_note="real_ticket_legs_export.csv, UTC->ET slate_date; scoring only",
    )
    try:
        sdf = pd.read_csv(SUPP)
        sc = sdf[sdf.sport.astype(str).str.lower().eq("ncaaf")].copy()
        sc["t"] = pd.to_datetime(sc.time_placed_utc, utc=True, errors="coerce")
        sc["slate_et"] = sc.t.dt.tz_convert("America/New_York").dt.date.astype(str)
        h = sc[sc.slate_et >= HOLDOUT_START].copy()
        settled = h[h.leg_result.isin(["hit", "miss"])].copy()
        holdout["supplemental_rows_et_ge_holdout"] = int(len(h))
        holdout["supplemental_settled_rows"] = int(len(settled))
        holdout["supplemental_settled_dates"] = sorted(settled.slate_et.dropna().unique().tolist())
        holdout["supplemental_settled_hit"] = float((settled.leg_result == "hit").mean()) if len(settled) else None
        holdout["supplemental_settled_mean_fill_price"] = float(pd.to_numeric(settled.fill_price, errors="coerce").mean()) if len(settled) else None
        holdout["supplemental_settled_n_games"] = int(settled.game_or_event.nunique()) if len(settled) else 0
        ks_needed = int(frozen_out.get("k", 1) or 1)
        max_games_one_date = int(settled.groupby("slate_et").game_or_event.nunique().max()) if len(settled) else 0
        holdout["frozen_k"] = ks_needed
        holdout["holdout_max_distinct_games_per_slate"] = max_games_one_date
        holdout["holdout_ticket_n"] = int(len(settled)) if (ks_needed <= 1 and len(settled)) else 0
        if ks_needed <= 1 and len(settled):
            holdout["holdout_ticket_p_zero"] = float((settled.leg_result == "hit").mean())
            holdout["holdout_ticket_mean_price"] = float(pd.to_numeric(settled.fill_price, errors="coerce").mean())
            holdout["verdict"] = "INCONCLUSIVE"
        else:
            holdout["holdout_ticket_p_zero"] = None
            holdout["holdout_ticket_mean_price"] = None
            holdout["verdict"] = "INCONCLUSIVE" if bool(frozen_out.get("disc_pass")) else "NOT CONFIRMED"
    except Exception as e:  # noqa: BLE001
        holdout["supplemental_error"] = str(e)

    ref_df = pd.DataFrame(ref_slices)
    ref_df.to_csv(OUT / "per_leg_slices_035.csv", index=False)
    legf_df = pd.DataFrame(leg_filter_rows)
    legf_df.to_csv(OUT / "per_leg_filters_035.csv", index=False)
    fdf.to_csv(OUT / "frontier_035_all.csv", index=False)
    frontier_A = fdf[fdf.family == "frontier_A"].copy()
    frontier_A.to_csv(OUT / "frontier_primary_NCAAF.csv", index=False)

    summary = {
        "study": "GB200-035 C_frontier NCAAF",
        "research_only": True,
        "created_pt": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "universe": {
            "n": int(len(disc)), "dates": int(disc.date.nunique()), "games": int(disc.game.nunique()),
            "date_min": str(disc.date.min()), "date_max": str(disc.date.max()),
            "ask_min": float(disc.ask.min()), "ask_max": float(disc.ask.max()),
            "hit": float(disc.hit.mean()), "ask": float(disc.ask.mean()), "mid": float(disc.mid.mean()),
            "bid": float(disc.bid.mean()),
            "edge_vs_ask": float(disc.hit.mean() - disc.ask.mean()),
            "edge_vs_mid": float(disc.hit.mean() - disc.mid.mean()),
            "holdout_rows_ge_2026_12_28": holdout_kalshi,
            "games_per_slate": {
                "mean": float(disc.groupby("date").game.nunique().mean()),
                "median": float(disc.groupby("date").game.nunique().median()),
                "max": int(disc.groupby("date").game.nunique().max()),
            },
        },
        "variant_counts": {
            "family_A_primary_frontier": int((fdf.family == "frontier_A").sum()),
            "family_B_filtered_frontier": int((fdf.family == "frontier_B").sum()),
            "family_C_per_leg_filters": int(len(leg_filter_rows)),
            "formal_total": int(n_formal_total),
            "evaluable_frontier_A": int(((fdf.family == "frontier_A") & fdf.evaluable).sum()),
            "evaluable_frontier_B": int(((fdf.family == "frontier_B") & fdf.evaluable).sum()),
            "evaluable_leg_filters_C": int(sum(1 for r in leg_filter_rows if r["evaluable"])),
            "evaluable_global_m": int(len(all_p)),
            "skipped_small_frontier_A": int(((fdf.family == "frontier_A") & ~fdf.evaluable).sum()),
            "skipped_small_frontier_B": int(((fdf.family == "frontier_B") & ~fdf.evaluable).sum()),
            "skipped_small_leg_filters_C": int(sum(1 for r in leg_filter_rows if not r["evaluable"])),
            "reference_slices_descriptive": int(len(ref_slices)),
        },
        "multiplicity": {
            "bh_q": 0.10, "bonferroni_alpha": 0.05,
            "frontier_A_bh_pass": int((fdf[(fdf.family == "frontier_A") & fdf.evaluable].bh_pass == True).sum()),  # noqa: E712
            "frontier_A_bonf_pass": int((fdf[(fdf.family == "frontier_A") & fdf.evaluable].bonf_pass == True).sum()),  # noqa: E712
            "frontier_A_fold_ok": int((fdf[(fdf.family == "frontier_A") & fdf.evaluable].fold_ok == True).sum()),  # noqa: E712
            "frontier_A_disc_pass": int((fdf[fdf.family == "frontier_A"].disc_pass == True).sum()),  # noqa: E712
            "frontier_B_bh_pass": int((fdf[(fdf.family == "frontier_B") & fdf.evaluable].bh_pass == True).sum()),  # noqa: E712
            "frontier_B_bonf_pass": int((fdf[(fdf.family == "frontier_B") & fdf.evaluable].bonf_pass == True).sum()),  # noqa: E712
            "frontier_B_fold_ok": int((fdf[(fdf.family == "frontier_B") & fdf.evaluable].fold_ok == True).sum()),  # noqa: E712
            "frontier_B_disc_pass": int((fdf[fdf.family == "frontier_B"].disc_pass == True).sum()),  # noqa: E712
            "leg_filter_C_bh_pass": int(sum(1 for r in leg_filter_rows if r["bh_pass"])),
            "leg_filter_C_bonf_pass": int(sum(1 for r in leg_filter_rows if r["bonf_pass"])),
            "leg_filter_C_disc_pass": int(sum(1 for r in leg_filter_rows if r["disc_pass"])),
            "global_bh_pass": int(bh_global_all.sum()),
            "global_bonf_pass": int((all_p <= 0.05 / len(all_p)).sum()) if len(all_p) else 0,
        },
        "best_at_payout_any": best_all,
        "best_at_payout_primary": best_primary,
        "best_analytic_at_payout_primary": analytic_best,
        "frozen_rule": frozen_out,
        "holdout": holdout,
        "top_discovery_frontier_cells": [],
        "top_per_leg_filters": [],
    }
    q = fdf[(fdf.n_tickets >= 100) & (fdf.n_dates >= 10) & fdf.edge_hit.notna()].sort_values(["p_hit", "edge_hit"])
    for _, r in q.head(20).iterrows():
        summary["top_discovery_frontier_cells"].append({
            "cell": r.cell, "family": r.family, "filter": r.filter, "floor": float(r.floor), "k": int(r.k),
            "n_tickets": int(r.n_tickets), "n_dates": int(r.n_dates),
            "p_zero": float(r.p_zero), "implied": float(r.implied), "edge_hit": float(r.edge_hit),
            "roi": float(r.roi), "payout_median": float(r.payout_median),
            "p_hit": float(r.p_hit) if pd.notna(r.p_hit) else None,
            "p_hit_boot": float(r.p_hit_boot) if pd.notna(r.p_hit_boot) else None,
            "frac_dates_pos": float(r.frac_dates_pos) if pd.notna(r.frac_dates_pos) else None,
            "lodo_min_edge": float(r.lodo_min_edge) if pd.notna(r.lodo_min_edge) else None,
            "folds": f"{int(r.folds_same)}/{int(r.folds_tested)}",
            "bh_pass": bool(r.bh_pass), "bonf_pass": bool(r.bonf_pass),
            "bh_global": bool(r.bh_global), "bonf_global": bool(r.bonf_global),
            "disc_pass": bool(r.disc_pass), "verdict": r.verdict,
        })
    lfq = legf_df.sort_values("p_ask_t")
    for _, r in lfq.head(20).iterrows():
        summary["top_per_leg_filters"].append({
            "rule": r.rule, "n": int(r.n), "hit": float(r.hit), "ask": float(r.ask), "mid": float(r.mid),
            "edge_ask": float(r.edge_ask), "edge_mid": float(r.edge_mid),
            "p_ask": float(r.p_ask) if pd.notna(r.p_ask) else None,
            "p_ask_t": float(r.p_ask_t) if pd.notna(r.p_ask_t) else None,
            "folds": f"{int(r.folds_same)}/{int(r.folds_tested)}",
            "bh_pass": bool(r.bh_pass), "bonf_pass": bool(r.bonf_pass),
            "bh_global": bool(r.bh_global),
            "disc_pass": bool(r.disc_pass), "verdict": r.verdict,
        })
    (OUT / "summary_035.json").write_text(json.dumps(summary, indent=2, default=str))
    print("done. summary written.", flush=True)
    print("formal variants:", summary["variant_counts"]["formal_total"], flush=True)
    print("multiplicity:", json.dumps(summary["multiplicity"]), flush=True)
    for th in ["1.5", "2.0", "3.0"]:
        b = best_all.get(th)
        p = best_primary.get(th)
        print(f"best_any payout>={th}:", None if b is None else f"{b['cell']} n={b['n_tickets']} dates={b['n_dates']} p0={b['p_zero']:.3f} pay={b['payout_median']:.2f} edge={b['edge_hit']:+.3f} roi={b['roi']:+.3f} p={b['p_hit']} folds={b['folds_same']}/{b['folds_tested']} bh={b['bh_pass']} bonf={b['bonf_pass']} bhg={b['bh_global']}", flush=True)
        print(f"best_primary payout>={th}:", None if p is None else f"{p['cell']} n={p['n_tickets']} dates={p['n_dates']} p0={p['p_zero']:.3f} pay={p['payout_median']:.2f} edge={p['edge_hit']:+.3f} roi={p['roi']:+.3f} p={p['p_hit']} folds={p['folds_same']}/{p['folds_tested']} bh={p['bh_pass']} bonf={p['bonf_pass']} bhg={p['bh_global']}", flush=True)
    print("analytic_best:", json.dumps(analytic_best), flush=True)
    print("holdout:", json.dumps(holdout, default=str), flush=True)


if __name__ == "__main__":
    main()
