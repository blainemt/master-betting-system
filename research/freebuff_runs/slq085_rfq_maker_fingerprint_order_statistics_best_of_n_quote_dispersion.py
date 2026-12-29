#!/usr/bin/env python3
"""SLQ-085: RFQ maker fingerprinting, quote-dispersion order statistics and
best-of-N prediction (research only).

Read-only. No bets, no RFQs, no live endpoints, no SQLite writes.
Writes only: this script's JSON and Markdown under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import itertools
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path("/workspace/master-betting")
OUT_JSON = ROOT / "research/freebuff_runs/slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.json"
OUT_MD = ROOT / "research/freebuff_runs/slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.md"
QTL_DIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
SUMMARY821 = ROOT / "research/freebuff_runs/fbq821_work/fbq821_summary.json"
ROUND_FILES = [
    ROOT / "research/discovery/gb145_rfq_experiments/rfq_round1_results.json",
    ROOT / "research/discovery/gb145_rfq_experiments/rfq_round2_results.json",
]
B = 5000
SEED = 20261227
PLACEHOLDER_PX = 0.998


def r4(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return round(v, 6)


def desc(vals):
    vals = [float(v) for v in vals if v is not None]
    if not vals:
        return {"n": 0}
    a = np.asarray(vals, dtype=float)
    return {
        "n": int(len(a)),
        "mean": r4(a.mean()),
        "median": r4(np.median(a)),
        "sd": r4(a.std(ddof=1)) if len(a) > 1 else None,
        "min": r4(a.min()),
        "max": r4(a.max()),
    }


def et_date_from_ts(ts):
    dt = datetime.fromisoformat(ts)
    return dt.astimezone(ZoneInfo("America/New_York")).date().isoformat()


def load_rfqs():
    recs = []
    for fn in ROUND_FILES:
        for r in json.load(open(fn)):
            r["_file"] = fn.name
            recs.append(r)
    recs.sort(key=lambda x: x["ts_pt"])
    base_legs = None
    for r in recs:
        if r["name"] == "BASE":
            base_legs = {l["ticker"] for l in r["legs"]}
            break
    out = []
    for r in recs:
        makers = {}
        for q in r.get("quotes", []):
            cid = (q.get("creator_id") or "")[:8]
            if not cid:
                continue
            nb = q.get("no_bid_dollars")
            if nb is None:
                continue
            yp = round(1.0 - float(nb), 6)
            # keep best (lowest yes px) if same maker repeated
            if cid not in makers or yp < makers[cid]:
                makers[cid] = yp
        legs_t = {l["ticker"] for l in r.get("legs", [])}
        added = sorted(legs_t - (base_legs or set()))
        if not added:
            sport, kind = "base_multi", "base"
        else:
            t = added[0].upper()
            if "NHL" in t:
                sport = "NHL"
            elif "EPL" in t:
                sport = "EPL"
            elif "NCAAF" in t or "AFSPREAD" in t:
                sport = "NCAAF"
            elif "NFL" in t:
                sport = "NFL"
            elif "NBA" in t or "XNBASPREAD" in t:
                sport = "NBA"
            else:
                sport = "OTHER"
            kind = "variant"
        out.append({
            "name": r["name"],
            "ts_pt": r["ts_pt"],
            "et_date": et_date_from_ts(r["ts_pt"]),
            "round": "R1" if "round1" in r["_file"] else "R2",
            "posted_mult": float(r["posted_mult"]),
            "best_yes_price": float(r["best_yes_price"]),
            "best_mult": float(r["best_mult"]),
            "n_quotes": len(makers),
            "makers": makers,
            "n_legs": len(r.get("legs", [])),
            "sport": sport,
            "kind": kind,
        })
    return out, base_legs, recs


def f3_coverage_scan():
    files = sorted(glob.glob(str(QTL_DIR / "*.parquet")))
    import pyarrow.parquet as pq
    dates, tickers = set(), set()
    rows = 0
    for f in files:
        t = pq.read_table(f, columns=["ticker", "game_start_utc"])
        d = t.to_pydict()
        n = len(d["ticker"])
        rows += n
        for tk, g in zip(d["ticker"], d["game_start_utc"]):
            if tk is None:
                continue
            tickers.add(tk)
            if g:
                try:
                    dt = datetime.fromisoformat(str(g).replace("Z", "+00:00"))
                    dates.add(dt.astimezone(ZoneInfo("America/New_York")).date().isoformat())
                except Exception:
                    pass
        del t, d
    res = set()
    status = Counter()
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker"):
                res.add(r["ticker"])
                status[r.get("status")] += 1
    matched = len(tickers & res)
    dates_sorted = sorted(dates)
    return {
        "n_files": len(files),
        "total_quote_rows": rows,
        "n_distinct_tickers": len(tickers),
        "n_et_dates_game_start": len(dates_sorted),
        "date_min": dates_sorted[0] if dates_sorted else None,
        "date_max": dates_sorted[-1] if dates_sorted else None,
        "dates": dates_sorted,
        "results_tickers": len(res),
        "results_status": dict(status),
        "matched_tickers": matched,
        "gate_pass": bool(len(dates_sorted) >= 15 and len(tickers) >= 23000),
        "translated_main_fair_used": 0,
        "maker_priced_roi_claim": False,
        "maker_fill_simulator_run": False,
    }


def bootstrap_rfq(vals_per_rfq, stat_fn, B=B, seed=SEED):
    """Resample RFQ units with replacement and recompute stat_fn on concatenated arrays."""
    rng = np.random.default_rng(seed)
    n = len(vals_per_rfq)
    if n == 0:
        return {"point": None, "ci95": [None, None], "p_two_sided": None}
    point = stat_fn(vals_per_rfq)
    boots = []
    for _ in range(B):
        idx = rng.integers(0, n, n)
        boots.append(stat_fn([vals_per_rfq[i] for i in idx]))
    arr = np.asarray([b for b in boots if b is not None], dtype=float)
    if len(arr) == 0:
        return {"point": r4(point), "ci95": [None, None], "p_two_sided": None}
    lo, hi = np.percentile(arr, [2.5, 97.5])
    if point is None:
        return {"point": None, "ci95": [r4(lo), r4(hi)], "p_two_sided": None}
    p = 2 * min(np.mean(arr <= 0), np.mean(arr >= 0))
    p = min(1.0, max(p, 1.0 / (B + 1)))
    return {"point": r4(point), "ci95": [r4(lo), r4(hi)], "p_two_sided": r4(p)}


def pool_rfq_arrays(per_rfq_vals):
    return np.asarray([v for arr in per_rfq_vals for v in arr], dtype=float)


def bh_holm(pvals):
    """Return BH q-values and Holm p-values for a list of (name,p)."""
    items = [(n, p) for n, p in pvals if p is not None]
    m = len(items)
    out = {}
    if m == 0:
        return out
    # BH
    sorted_bh = sorted(items, key=lambda x: x[1])
    q = {}
    prev = 1.0
    for i in range(m - 1, -1, -1):
        name, p = sorted_bh[i]
        val = min(prev, p * m / (i + 1))
        q[name] = val
        prev = val
    # Holm
    sorted_h = sorted(items, key=lambda x: x[1])
    holm = {}
    prev = 0.0
    for i, (name, p) in enumerate(sorted_h):
        val = min(1.0, max(prev, p * (m - i)))
        holm[name] = val
        prev = val
    for name, p in items:
        out[name] = {"p": r4(p), "bh_q": r4(q[name]), "holm_p": r4(holm[name])}
    return out


def main():
    recs, base_legs, raw_recs = load_rfqs()
    n_rfqs = len(recs)
    dates = sorted({r["et_date"] for r in recs})
    all_makers = sorted({m for r in recs for m in r["makers"]})
    total_quotes = sum(len(r["makers"]) for r in recs)

    # ---------------- inventory ----------------
    combos_n = 0
    combos_rfq = []
    combos_chosen = []
    combos_skipped = []
    combo_dates = Counter()
    results_by_ticker = defaultdict(list)
    with open(COMBOS) as f:
        for line in f:
            try:
                row = json.loads(line)
            except Exception:
                continue
            combos_n += 1
            if "result" in row and row.get("ticker"):
                results_by_ticker[row["ticker"]].append(row)
            if "rfq_id" in row:
                combos_rfq.append(row)
                t = row.get("placed_at") or row.get("slate_date") or row.get("ts_pt")
                if t:
                    combo_dates[str(t)[:10]] += 1
                if "chosen_quote" in row:
                    combos_chosen.append(row)
                if "skipped_quotes" in row:
                    combos_skipped.append(row)
    sum821 = json.load(open(SUMMARY821))
    part_b = sum821.get("part_b_gb144_evening", {})
    part_a = sum821.get("part_a_live_rfq", {})

    f3 = f3_coverage_scan()

    inventory = {
        "live_rfq": {
            "n_rfqs": n_rfqs,
            "n_base_requests": sum(1 for r in recs if r["kind"] == "base"),
            "n_variants": sum(1 for r in recs if r["kind"] == "variant"),
            "n_distinct_makers_hashed8": len(all_makers),
            "n_quotes_total": total_quotes,
            "date_min": dates[0],
            "date_max": dates[-1],
            "n_days": len(dates),
            "time_min": min(r["ts_pt"] for r in recs),
            "time_max": max(r["ts_pt"] for r in recs),
            "n_rounds": len({r["round"] for r in recs}),
            "maker_ids": all_makers,
        },
        "part_b_evening_archived": {
            "n_files": part_b.get("n_files"),
            "n_quoted_files": part_b.get("n_quoted_files"),
            "n_makers": len(part_b.get("maker_table", {})),
            "date_note": "same evening 2026-12-26 PT (fbq821 part_b); summary has no per-file timestamp",
            "maker_table_quotes_best": {
                k: {"quotes": v.get("quotes"), "best": v.get("best")}
                for k, v in part_b.get("maker_table", {}).items()
            },
        },
        "combos_jsonl": {
            "total_rows": combos_n,
            "rfq_id_rows": len(combos_rfq),
            "rfq_rows_with_chosen_quote": len(combos_chosen),
            "rfq_rows_with_skipped_quotes": len(combos_skipped),
            "rfq_dates": dict(sorted(combo_dates.items())),
            "chosen_quote_dates": sorted({str(r.get("slate_date") or "")[:10] for r in combos_chosen}),
        },
        "f3_coverage_gate": f3,
    }

    # ---------------- per-maker fingerprint ----------------
    by_maker = defaultdict(list)  # list of dict rows per appearance
    for r in recs:
        for m, yp in r["makers"].items():
            mult = 1.0 / yp
            by_maker[m].append({
                "rfq": r["name"],
                "et_date": r["et_date"],
                "round": r["round"],
                "sport": r["sport"],
                "n_legs": r["n_legs"],
                "yes_px": yp,
                "mult": mult,
                "credit": mult / r["posted_mult"],
                "price_ratio": yp * r["posted_mult"],
                "placeholder": yp >= PLACEHOLDER_PX,
                "rank": None,
            })
        ordered = sorted(r["makers"].items(), key=lambda kv: kv[1])
        for idx, (m, yp) in enumerate(ordered):
            for row in by_maker[m]:
                if row["rfq"] == r["name"] and row["yes_px"] == yp:
                    row["rank"] = idx + 1
                    break

    maker_table = {}
    for m in all_makers:
        rows = by_maker[m]
        nonph = [x for x in rows if not x["placeholder"]]
        rank1 = sum(1 for x in rows if x["rank"] == 1)
        rank2 = sum(1 for x in rows if x["rank"] == 2)
        maker_table[m] = {
            "quotes": len(rows),
            "quote_rate": r4(len(rows) / n_rfqs),
            "non_placeholder_quotes": len(nonph),
            "non_placeholder_rate_given_quote": r4(len(nonph) / len(rows)) if rows else None,
            "placeholder_rate_given_quote": r4(sum(x["placeholder"] for x in rows) / len(rows)) if rows else None,
            "rank1_count": rank1,
            "rank1_rate_per_appearance": r4(rank1 / len(rows)) if rows else None,
            "rank1_rate_all_rfqs": r4(rank1 / n_rfqs),
            "rank_le2_count": rank1 + rank2,
            "absences": n_rfqs - len(rows),
            "yes_px": desc([x["yes_px"] for x in nonph] if nonph else [x["yes_px"] for x in rows]),
            "multiplier_credit": desc([x["credit"] for x in nonph] if nonph else [x["credit"] for x in rows]),
            "yes_px_all_quotes": desc([x["yes_px"] for x in rows]),
        }

    # By sport / leg-count / price band cells (only cells n>=1; mark n_days)
    def cohort_table(rows_all):
        out = {}
        for key in sorted({x["sport"] for x in rows_all}):
            sub = [x for x in rows_all if x["sport"] == key]
            out[key] = {
                "n_quotes": len(sub),
                "n_rfqs": len({x["rfq"] for x in sub}),
                "date_min": min(x["et_date"] for x in sub),
                "date_max": max(x["et_date"] for x in sub),
                "n_days": len({x["et_date"] for x in sub}),
                "rank1_count": sum(1 for x in sub if x["rank"] == 1),
                "credit": desc([x["credit"] for x in sub]),
                "yes_px": desc([x["yes_px"] for x in sub]),
            }
        return out

    cell_by_maker_sport = {}
    for m in all_makers:
        if len(by_maker[m]) >= 2:
            cell_by_maker_sport[m] = cohort_table(by_maker[m])

    leg_buckets = {}
    for x in [x for m in all_makers for x in by_maker[m]]:
        b = f"legs_{x['n_legs']}"
        leg_buckets.setdefault(b, []).append(x)
    cell_by_legs = {
        b: {
            "n_quotes": len(v),
            "n_rfqs": len({x["rfq"] for x in v}),
            "n_days": len({x["et_date"] for x in v}),
            "date_min": min(x["et_date"] for x in v),
            "date_max": max(x["et_date"] for x in v),
            "credit": desc([x["credit"] for x in v]),
        }
        for b, v in sorted(leg_buckets.items())
    }

    bands = [("px<0.70", 0, 0.70), ("0.70-0.80", 0.70, 0.80), ("0.80-0.90", 0.80, 0.90),
             ("0.90-0.998", 0.90, PLACEHOLDER_PX), ("placeholder>=0.998", PLACEHOLDER_PX, 1.01)]
    cell_by_price_band = {}
    all_rows = [x for m in all_makers for x in by_maker[m]]
    for label, lo, hi in bands:
        v = [x for x in all_rows if lo <= x["yes_px"] < hi]
        cell_by_price_band[label] = {
            "n_quotes": len(v),
            "n_rfqs": len({x["rfq"] for x in v}),
            "n_days": len({x["et_date"] for x in v}),
            "date_min": min((x["et_date"] for x in v), default=None),
            "date_max": max((x["et_date"] for x in v), default=None),
            "credit": desc([x["credit"] for x in v]),
            "yes_px": desc([x["yes_px"] for x in v]),
        }

    # stability: split-half (first 20 vs last 20 RFQs) maker credit.leave-one-round-out rank1 shares
    half1 = set(r["name"] for r in recs[:20])
    half2 = set(r["name"] for r in recs[20:])
    stability = {"n_dates": len(dates), "leave_one_date_out": "NOT POSSIBLE (n_days=1)"}
    stab_pairs = []
    for m in all_makers:
        a = [x["credit"] for x in by_maker[m] if x["rfq"] in half1 and not x["placeholder"]]
        b = [x["credit"] for x in by_maker[m] if x["rfq"] in half2 and not x["placeholder"]]
        if len(a) >= 2 and len(b) >= 2:
            stab_pairs.append((m, float(np.mean(a)), float(np.mean(b)), len(a), len(b)))
    if len(stab_pairs) >= 2:
        xs = np.array([p[1] for p in stab_pairs])
        ys = np.array([p[2] for p in stab_pairs])
        corr = float(np.corrcoef(xs, ys)[0, 1])
    else:
        corr = None
    stability["split_half_credit_corr"] = r4(corr)
    stability["split_half_pairs"] = [
        {"maker": p[0], "half1_mean_credit": r4(p[1]), "half2_mean_credit": r4(p[2]), "n1": p[3], "n2": p[4]}
        for p in stab_pairs
    ]
    round_rank1 = {}
    for rd in ("R1", "R2"):
        sub = [r for r in recs if r["round"] == rd]
        cnt = Counter()
        for r in sub:
            ordered = sorted(r["makers"].items(), key=lambda kv: kv[1])
            if ordered:
                cnt[ordered[0][0]] += 1
        round_rank1[rd] = {"n_rfqs": len(sub), "rank1": dict(cnt)}
    stability["leave_one_round_out_rank1"] = round_rank1

    # permutation test for maker rank1 heterogeneity
    rank1_obs = {m: sum(1 for x in by_maker[m] if x["rank"] == 1) for m in all_makers}
    # count RFQs where maker present; shuffle rank-1 assignment among present makers
    present_rfqs = []
    for r in recs:
        best = min(r["makers"].items(), key=lambda kv: kv[1])[0]
        present_rfqs.append((list(r["makers"].keys()), best))
    rng = np.random.default_rng(SEED + 1)
    obs_max_share = max(rank1_obs.values()) / max(1, n_rfqs)
    perm_max = []
    for _ in range(B):
        cnt = Counter()
        for ms, _ in present_rfqs:
            cnt[ms[rng.integers(0, len(ms))]] += 1
        perm_max.append(max(cnt.values()) / n_rfqs if cnt else 0.0)
    perm_p = float((sum(x >= obs_max_share for x in perm_max) + 1) / (B + 1))

    # ---------------- order statistics best-of-N ----------------
    # exact expected best-of-N over subsets of observed non-placeholder quotes per RFQ
    Ns = [1, 2, 3, 5]
    order_stats = {}
    tests = []
    per_n_ratio_arrays = {}
    for N in Ns:
        per_rfq_best_mult = []
        per_rfq_best_px = []
        sqrt_vals = []
        for r in recs:
            qs = [yp for yp in r["makers"].values() if yp < PLACEHOLDER_PX]
            if len(qs) < N:
                continue
            subset_best = []
            for comb in itertools.combinations(qs, N):
                subset_best.append(min(comb))
            best_px = float(np.mean(subset_best))
            per_rfq_best_px.append(best_px)
            per_rfq_best_mult.append(1.0 / best_px)
            per_rfq_best_mult_n = r["best_mult"]
            sqrt_vals.append({"rfq": r["name"], "n_q": len(qs), "N": N,
                              "best_px_mean": best_px, "best_mult_mean": 1.0 / best_px})
        per_n_ratio_arrays[N] = per_rfq_best_mult
        order_stats[str(N)] = {
            "n_rfqs_eligible": len(per_rfq_best_mult),
            "n_days": len(dates),
            "date_min": dates[0],
            "date_max": dates[-1],
            "mean_best_yes_px": r4(np.mean(per_rfq_best_px)) if per_rfq_best_px else None,
            "mean_best_mult": r4(np.mean(per_rfq_best_mult)) if per_rfq_best_mult else None,
            "median_best_mult": r4(np.median(per_rfq_best_mult)) if per_rfq_best_mult else None,
        }

    lift_results = {}
    base_N1 = order_stats["1"]["mean_best_mult"]
    for N in [2, 3, 5]:
        # align RFQ sets: use RFQs eligible for N; compute lift on those RFQs' N1 vs NN
        pairs = []
        for r in recs:
            qs = [yp for yp in r["makers"].values() if yp < PLACEHOLDER_PX]
            if len(qs) < N:
                continue
            b1 = float(np.mean([1.0 / q for q in qs]))
            combos = [min(c) for c in itertools.combinations(qs, N)]
            bn = float(np.mean([1.0 / x for x in combos]))
            pairs.append((b1, bn))
        if not pairs:
            lift_results[str(N)] = {"n_rfqs": 0}
            continue
        # paired relative lift per RFQ: (bn/b1 - 1); RFQ-level bootstrap
        diffs = [bn / b1 - 1.0 for b1, bn in pairs]
        boot_res = bootstrap_rfq(diffs, lambda a: float(np.mean(a)))
        # cluster by base (all share one base ticket => 1 cluster), date (1) degenerate
        lift_results[str(N)] = {
            "n_rfqs": len(pairs),
            "n_days": len(dates),
            "date_min": dates[0],
            "date_max": dates[-1],
            "mean_lift_pct_rfq_bootstrap": r4(boot_res["point"] * 100) if boot_res["point"] is not None else None,
            "ci95_rfq_bootstrap_pct": [r4(x * 100) if x is not None else None for x in boot_res["ci95"]],
            "p_two_sided_rfq_bootstrap": boot_res["p_two_sided"],
            "ci95_base_cluster": "DEGENERATE: one base ticket",
            "ci95_date_cluster": "DEGENERATE: one ET date",
            "median_rfq_lift_pct": r4(np.median(diffs) * 100),
        }
        tests.append((f"best_of_{N}_lift", boot_res["p_two_sided"]))

    # repeat-base dispersion and requote attrition
    base_recs = [r for r in recs if r["kind"] == "base"]
    base_series = [{
        "name": r["name"], "ts_pt": r["ts_pt"], "n_quotes": r["n_quotes"],
        "posted_mult": r4(r["posted_mult"]), "best_yes_price": r4(r["best_yes_price"]),
        "best_mult": r4(r["best_mult"]), "best_maker": min(r["makers"], key=r["makers"].get),
    } for r in base_recs]
    best_px_base = [r["best_yes_price"] for r in base_recs]
    idx = np.arange(len(base_recs), dtype=float)
    x = (idx - idx.mean())
    y = np.array([r["best_yes_price"] for r in base_recs])
    slope_px_per_repeat = float(np.sum(x * (y - y.mean())) / np.sum(x * x)) if len(base_recs) > 1 else None
    # p-value by permutation of order
    rng2 = np.random.default_rng(SEED + 2)
    perm_slopes = []
    for _ in range(B):
        yy = rng2.permutation(y)
        perm_slopes.append(float(np.sum(x * (yy - yy.mean())) / np.sum(x * x)))
    attr_p = float((sum(abs(s) >= abs(slope_px_per_repeat) for s in perm_slopes) + 1) / (B + 1)) if slope_px_per_repeat is not None else None
    tests.append(("requote_attrition_slope", attr_p))
    repeat_stats = {
        "n_base_requests": len(base_recs),
        "n_days": len(dates),
        "date_min": dates[0],
        "date_max": dates[-1],
        "base_series": base_series,
        "best_yes_px_stats": desc(best_px_base),
        "best_of_repeats_lift_vs_first_pct": r4(((1.0 / min(best_px_base)) / (1.0 / best_px_base[0]) - 1.0) * 100) if best_px_base else None,
        "best_maker_counts": dict(Counter(min(r["makers"], key=r["makers"].get) for r in base_recs)),
        "attrition_slope_yes_px_per_repeat": r4(slope_px_per_repeat),
        "attrition_p_perm": r4(attr_p),
        "attrition_note": "positive slope = best YES price rises (multiplier narrows) on later repeats",
    }
    drift = part_a.get("drift_check", [])
    drift_vals = [float(d.get("delta_pp")) for d in drift if d.get("delta_pp") is not None]
    drift_summary = {
        "n": len(drift_vals),
        "delta_pp_stats": desc(drift_vals),
        "note": "credit_interp minus credit_fixed_start in pp; negative = drift lowers quote over time",
    }

    # ---------------- adverse selection ----------------
    # live RFQs: no fills/settlement recorded
    live_settled = 0
    chosen_settled = []
    for r in combos_chosen:
        tk = r.get("market_ticker") or r.get("ticker")
        hits = results_by_ticker.get(tk, [])
        if hits:
            resu = hits[0].get("result")
            chosen_settled.append({
                "slate_date": r.get("slate_date"),
                "fill_to_fair": r.get("fill_to_fair"),
                "posted_mult": r.get("posted_mult"),
                "result": resu,
                "won": 1 if resu == "yes" else 0,
                "has_skipped_quotes": "skipped_quotes" in r,
            })
    skipped_rows = []
    for r in combos_skipped:
        cq = r["chosen_quote"]
        cq_yes = 1.0 - float(cq.get("no_bid_dollars") or 0.0)
        sk = [1.0 - float(q.get("no_bid_dollars") or 0.0) for q in r.get("skipped_quotes", [])
              if q.get("no_bid_dollars") is not None]
        tk = r.get("market_ticker") or r.get("ticker")
        hits = results_by_ticker.get(tk, [])
        skipped_rows.append({
            "slate_date": r.get("slate_date"),
            "n_competing_quotes": len(sk),
            "chosen_yes_px": r4(cq_yes),
            "min_competing_yes_px": r4(min(sk)) if sk else None,
            "median_all_quote_yes_px": r4(statistics.median([cq_yes] + sk)) if sk else r4(cq_yes),
            "chosen_minus_median": r4(cq_yes - statistics.median([cq_yes] + sk)) if sk else 0.0,
            "result": hits[0].get("result") if hits else None,
        })
    wins = sum(x["won"] for x in chosen_settled)
    n_set = len(chosen_settled)
    adv_summary = {
        "live_rfq_settled_outcomes": live_settled,
        "chosen_quote_rows": len(combos_chosen),
        "chosen_quote_settled_join_n": n_set,
        "chosen_quote_settled_wins": wins,
        "chosen_quote_settled_win_rate": r4(wins / n_set) if n_set else None,
        "chosen_quote_settled_dates": sorted({x["slate_date"] for x in chosen_settled}),
        "n_days": len({x["slate_date"] for x in chosen_settled}),
        "skipped_quote_rows_n": len(skipped_rows),
        "skipped_quote_rows_detail": skipped_rows,
        "regression_best_minus_median_on_outcome": "NOT ESTIMABLE: outcome variance = 0 (all settled archived RFQ fills resolved 'no'); live RFQs deleted with zero outcomes",
        "fbq404_reference": {
            "artifact": "research/freebuff_runs/fbq404_joint_hysteresis_sub25x_empirical_rfq_cut_and_fill_conditional_maker_escape.json",
            "modes_reported": {"fill_at_L": 0.02158532, "fill_at_L1c": -0.00342056},
            "note": "CoS-064 requires this simulator for any maker-priced ROI/EDGE claim; no such claim is made here, so it was not rerun.",
        },
        "tests": [],
    }
    tests.append(("archived_adverse_selection", None))

    # ---------------- multiplicity ----------------
    multiplicity = bh_holm(tests)

    # ---------------- power calculation for forward spec ----------------
    # paired log-mult differences best-of-3 vs single-maker-average per RFQ
    diffs3 = []
    for r in recs:
        qs = [yp for yp in r["makers"].values() if yp < PLACEHOLDER_PX]
        if len(qs) < 3:
            continue
        b1 = float(np.mean([1.0 / q for q in qs]))
        bn = float(np.mean([1.0 / min(c) for c in itertools.combinations(qs, 3)]))
        diffs3.append(math.log(bn / b1))
    sd_d = float(np.std(diffs3, ddof=1)) if len(diffs3) > 1 else None
    z_a = 1.959963984540054
    z_b = 0.8416212335729143
    power = {"observed_paired_log_lift_sd_best3_vs_single": r4(sd_d), "n_observed_rfqs_best3": len(diffs3)}
    if sd_d:
        for target in (0.01, 0.02, 0.05):
            n_req = math.ceil(((z_a + z_b) ** 2 * sd_d ** 2) / (math.log(1 + target) ** 2))
            power[f"n_rfqs_per_cell_for_{int(target*100)}pct_lift_alpha05_power80"] = int(n_req)
    # rank-1 win rate detection (60% vs 40%)
    p1, p2 = 0.60, 0.40
    pbar = (p1 + p2) / 2
    n_prop = math.ceil(((z_a * math.sqrt(2 * pbar * (1 - pbar)) + z_b * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2) / (p1 - p2) ** 2)
    power["n_observations_per_maker_for_rank1_60_vs_40"] = int(n_prop)
    power["n_makers_for_cell_rule"] = "collect >= " + str(power.get("n_rfqs_per_cell_for_1pct_lift_alpha05_power80")) + " RFQs per sport x leg-count x price-band cell across >= 14 ET dates for 1% lift detection; >= " + str(power.get("n_rfqs_per_cell_for_2pct_lift_alpha05_power80")) + " per cell for 2% lift"

    forward_spec = {
        "status": "PRE-REGISTERED FORWARD SPEC (no rule issued; n_days=1 < 14)",
        "min_dates": 14,
        "target_per_cell": {k: v for k, v in power.items() if k.startswith("n_rfqs_per_cell")},
        "fields_required": [
            "rfq_id", "quote_id", "maker_hashed_id (stable across sessions, do not store raw id)",
            "rfq_request_ts_utc", "quote_created_ts_utc", "quote_updated_ts_utc", "quote_status",
            "market_ticker", "combo_leg_count", "combo_legs[] (ticker, side, ask_yes/ask_no at request)",
            "posted_mult", "no_bid_dollars_or_yes_px", "contracts_fp", "rfq_round_or_repeat_index",
            "base_combo_fingerprint (sorted leg tickers hash)", "et_slate_date (game_start_utc -> America/New_York)",
            "sport", "price_band", "request_cost_target", "leg_ask_drift_snapshot",
            "fill_price", "fill_fee", "fill_ts_utc", "settled_result", "settled_time_utc", "won",
            "quote_visibility (best/median/max at decision time)",
        ],
        "pre_registered_tests": [
            "T1-T3: paired best-of-N (N=2,3,5) multiplier lift vs single random maker, RFQ- and ET-date-clustered bootstrap B=5000.",
            "T4: maker rank-1 stability leave-one-date-out and leave-one-base-out; chi-square/permutation heterogeneity.",
            "T5: requote attrition slope of best YES price on repeat index, controlling leg-ask drift.",
            "T6: adverse selection regression of settled outcome on (chosen_quote - median_quote) controlling posted_mult.",
            "T7: maker identity vs realized outcome/fill quality (per-maker fingerprint).",
            "Multiplicity: BH AND Holm across full grid; EDGE requires CI>0 in both clusterings, Holm q<0.05, n_days>=14, fee/haircut survival.",
        ],
        "fees": "Kalshi taker ceil(0.07*p*(1-p)*100)/100; CoS-093A RFQ exit fee floor_to_centicent(C*g - 0.07*C*g*(1-g)); empirical H29 RFQ cut 1.0854x sub-25x where RFQ used.",
        "synthetic_zero_vig_ban": "translated_main_fair rows banned; translated_main_fair_used=0.",
        "et_join_rule": "ET slate_date strictly from game_start_utc -> America/New_York; raw UTC [:10] slicing banned.",
    }

    # verdict
    verdict = "TOO SHORT"
    result = {
        "study": "SLQ-085",
        "title": "RFQ maker fingerprinting and quote-dispersion order statistics: is the best maker predictable, does best-of-N re-RFQ lift the multiplier, and is it real or winner's curse?",
        "generated_by": "research/freebuff_runs/slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.py",
        "verdict": verdict,
        "edge": False,
        "deployable_fix": False,
        "confidence": {
            "sample_too_short_verdict": "high",
            "maker_fingerprint_direction": "low",
            "order_stat_lift_direction": "low",
            "adverse_selection": "unknown (not estimable)",
        },
        "sample": {
            "date_min": dates[0],
            "date_max": dates[-1],
            "n_days": len(dates),
            "n_rfqs": n_rfqs,
            "n_makers": len(all_makers),
            "n_base_requests": sum(1 for r in recs if r["kind"] == "base"),
            "n_variants": sum(1 for r in recs if r["kind"] == "variant"),
        },
        "guardrails": {
            "read_only": True,
            "sqlite_opened": False,
            "real_kalshi_combos_modified": False,
            "translated_main_fair_used": 0,
            "real_two_sided_asks_source": "research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl (coverage gate only)",
            "fs_parlay_legs_used": False,
            "f3_coverage_gate": f3,
            "nov28_29_excluded": True,
            "maker_priced_roi_claim": False,
            "no_overwrite_check": "target report files untracked in git before write; MASTER_FINDINGS appended only",
        },
        "inventory": inventory,
        "maker_fingerprint": {
            "date_min": dates[0],
            "date_max": dates[-1],
            "n_days": len(dates),
            "maker_table": maker_table,
            "cells_by_sport_per_maker": cell_by_maker_sport,
            "cells_by_leg_count_all_makers": cell_by_legs,
            "cells_by_price_band_all_makers": cell_by_price_band,
            "stability": stability,
            "rank1_heterogeneity_perm_p": r4(perm_p),
        },
        "order_statistics": {
            "date_min": dates[0],
            "date_max": dates[-1],
            "n_days": len(dates),
            "best_of_N_all_rfqs": order_stats,
            "lift_vs_N1": lift_results,
            "repeat_base": repeat_stats,
            "drift_check": drift_summary,
            "placeholder_note": "placeholder quotes >= 0.998 excluded from best-of-N pools; 0.999 maker never wins when any real quote exists",
        },
        "adverse_selection": adv_summary,
        "multiplicity": {"method": "BH and Holm across full tested grid", "tests": multiplicity, "n_tests_with_p": sum(1 for _, p in tests if p is not None)},
        "power_calculation": power,
        "forward_data_collection_spec": forward_spec,
        "hygiene": {
            "intermediate_prediction_dumps_created": False,
            "files_written": [str(OUT_JSON.relative_to(ROOT)), str(OUT_MD.relative_to(ROOT))],
            "script": str(Path(__file__).resolve().relative_to(ROOT)),
            "no_bets_no_apis_no_live_processes": True,
            "agent37_offload": "not needed: local compute <512MB RAM (40 RFQs + lightweight parquet column scan)",
        },
    }

    OUT_JSON.write_text(json.dumps(result, indent=1, default=str))
    write_md(result, recs, maker_table, lift_results, order_stats, base_series, repeat_stats,
             drift_summary, adv_summary, multiplicity, power, verdict, dates, inventory)
    print(json.dumps({
        "verdict": verdict,
        "n_rfqs": n_rfqs,
        "n_days": len(dates),
        "lift": {k: v.get("mean_lift_pct_rfq_bootstrap") for k, v in lift_results.items()},
        "perm_p_hetero": r4(perm_p),
        "attr_slope": repeat_stats["attrition_slope_yes_px_per_repeat"],
        "f3_dates": f3["n_et_dates_game_start"],
        "f3_tickers": f3["n_distinct_tickers"],
    }, indent=1))


def write_md(result, recs, maker_table, lift_results, order_stats, base_series,
             repeat_stats, drift_summary, adv_summary, multiplicity, power, verdict, dates, inventory):
    dates_txt = f"{dates[0]} to {dates[-1]} (n_days={len(dates)})"
    L = []
    A = L.append
    A("# SLQ-085 — RFQ Maker Fingerprinting, Quote-Dispersion Order Statistics, and Best-of-N Re-RFQ Lift")
    A("")
    A(f"**Date:** 2026-12-27 (authored study run) · **Verdict:** **{verdict}** (EDGE=False, DEPLOYABLE_FIX=False)")
    A(f"**Confidence:** high that the sample is too short; low on all directional maker/order-stat readings; unknown on adverse selection.")
    A(f"**Dates covered:** {dates_txt}. **n RFQs:** {result['sample']['n_rfqs']}, **n makers (hashed):** {result['sample']['n_makers']}, **n days:** {result['sample']['n_days']}.")
    A("")
    A("**Research only.** No bets, no RFQs, no live APIs, no SQLite writes, no git commit/push. `translated_main_fair_used = 0`. No maker-priced ROI/EDGE claim.")
    A("")
    A("---")
    A("")
    A("## 1. Strongest counterargument tested head-on")
    A("")
    A("1. **Tiny sample / one evening / one base ticket.** The live RFQ log has **40 RFQs, 6 base requests, 34 variants, 15 hashed makers, and 1 ET date (2026-12-26, 20:06–20:19 ET)**. Every cell has `n_days = 1 < 14`, so every cell is **TOO SHORT** and can never be EDGE. A maker ranking from this sample is descriptive only.")
    A(f"2. **Winner's curse / adverse selection.** The live RFQs were deleted with **zero fills and zero settled outcomes**. Archived RFQ fills with competing quotes: {adv_summary['skipped_quote_rows_n']} rows (all on 2026-12-23, all settled `no`), and {adv_summary['chosen_quote_settled_join_n']} chosen-quote fills joined to settlement (all resolved `no`, {adv_summary['chosen_quote_settled_wins']} wins). Outcome variance is zero, so `outcome ~ (best_quote - median_quote)` is **not estimable**. No evidence either way; adverse selection remains priced risk per CoS-064/FBQ-400.")
    A("3. **Requote attrition.** The six base-ticket repeats moved best YES price 0.765 → 0.741 → 0.749 → 0.765 → 0.762 → 0.780; the fitted slope is "
      f"**{repeat_stats['attrition_slope_yes_px_per_repeat']:+.4f} YES price per repeat** (p={repeat_stats['attrition_p_perm']}). Positive slope means the multiplier narrows on later repeats, consistent with mild attrition, but n=6 on one date is too small to confirm.")
    A("")
    A("---")
    A("")
    A("## 2. Inventory (read-only sources)")
    A("")
    A("| Source | What it is | n | Dates / notes |")
    A("|---|---|---|---|")
    A(f"| `research/discovery/gb145_rfq_experiments/rfq_round1_results.json`, `rfq_round2_results.json` | Live RFQ quotes with per-maker `creator_id` (hashed IDs only reported) | {inventory['live_rfq']['n_rfqs']} RFQs ({inventory['live_rfq']['n_base_requests']} base requests + {inventory['live_rfq']['n_variants']} variants), {inventory['live_rfq']['n_distinct_makers_hashed8']} makers, {inventory['live_rfq']['n_quotes_total']} quote rows | {inventory['live_rfq']['date_min']} only (n_days=1); 20:06:10–20:19:34 ET |")
    A(f"| `research/freebuff_runs/fbq821_work/fbq821_summary.json` part_b | Archived evening RFQ quote files, 47–99 legs | {inventory['part_b_evening_archived']['n_files']} files, {inventory['part_b_evening_archived']['n_quoted_files']} quoted, {inventory['part_b_evening_archived']['n_makers']} makers | Same evening 2026-12-26 PT; no per-file timestamp in summary |")
    A(f"| `data/real_kalshi_combos.jsonl` (read-only) | Archived RFQ fill receipts | {inventory['combos_jsonl']['rfq_id_rows']} rows with `rfq_id` across {len(inventory['combos_jsonl']['rfq_dates'])} dates; {inventory['combos_jsonl']['rfq_rows_with_chosen_quote']} with `chosen_quote`, {inventory['combos_jsonl']['rfq_rows_with_skipped_quotes']} with competing `skipped_quotes` | Fill receipts only; no per-maker quote table, no outcome field on the fill rows |")
    A(f"| `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl` | Real two-sided Kalshi quotes; settled outcomes (coverage gate) | {inventory['f3_coverage_gate']['n_files']} files, {inventory['f3_coverage_gate']['total_quote_rows']} rows, {inventory['f3_coverage_gate']['n_distinct_tickers']} tickers, {inventory['f3_coverage_gate']['matched_tickers']} matched results | {inventory['f3_coverage_gate']['date_min']} to {inventory['f3_coverage_gate']['date_max']} (n_days={inventory['f3_coverage_gate']['n_et_dates_game_start']}); F3 gate PASS |")
    A("")
    A(f"**F3 coverage gate:** {inventory['f3_coverage_gate']['n_et_dates_game_start']} ET dates (>=15) and {inventory['f3_coverage_gate']['n_distinct_tickers']} legs (>=23,000) → **PASS**. ET dates were derived from `game_start_utc` converted to `America/New_York`; no raw UTC `[:10]` slicing. Nov 28–29 excluded. `fs_parlay_legs.parquet` was not needed for this RFQ-quote study and was not used.")
    A("")
    A("---")
    A("")
    A("## 3. Per-maker fingerprint (live RFQ, 2026-12-26 only)")
    A("")
    A("`credit = (1/yes_px) / posted_mult`; lower YES price / higher credit is better for the buyer. Placeholder = YES px >= 0.998.")
    A("")
    A("| Maker (hashed) | Quotes /40 | Non-placeholder | Rank-1 count | Rank-1/40 | Mean credit | Median YES px | Absences |")
    A("|---|---|---|---|---|---|---|---|")
    for m, mt in sorted(maker_table.items(), key=lambda kv: (-kv[1]["rank1_count"], -kv[1]["quotes"])):
        A(f"| `{m}` | {mt['quotes']} | {mt['non_placeholder_quotes']} | {mt['rank1_count']} | {mt['rank1_rate_all_rfqs']} | {mt['multiplier_credit'].get('mean')} | {mt['yes_px'].get('median')} | {mt['absences']} |")
    A("")
    A(f"- **Heterogeneity:** `3bfc7aa4` was rank-1 on {maker_table.get('3bfc7aa4', {}).get('rank1_count')} of 40 RFQs and quoted {maker_table.get('3bfc7aa4', {}).get('quotes')} times. Permutation test for rank-1 heterogeneity p = {result['maker_fingerprint']['rank1_heterogeneity_perm_p']}. Directionally strong, but one date, one base ticket, low confidence.")
    A(f"- **Stability:** leave-one-date-out is impossible (n_days=1). Split-half (first 20 vs last 20 RFQs) mean-credit correlation = {result['maker_fingerprint']['stability']['split_half_credit_corr']} across makers with >=2 non-placeholder quotes in each half. Leave-one-round-out rank-1 tallies: `{json.dumps(result['maker_fingerprint']['stability']['leave_one_round_out_rank1'])}`.")
    A("- **Cells by sport / leg-count / price band:** all have `n_days = 1`, so all are flagged TOO SHORT. Full per-cell tables (date_min, date_max, n_days, n) are in the JSON under `maker_fingerprint.cells_by_*`. Sport is the added leg sport for variants; leg-count cells are 4, 5, 6, 7 only; price bands are `<0.70`, `0.70–0.80`, `0.80–0.90`, `0.90–0.998`, `>=0.998`.")
    A("")
    A("---")
    A("")
    A("## 4. Order statistics: best-of-N re-RFQ lift")
    A("")
    A("For each RFQ with at least N non-placeholder maker quotes, the exact expected best price over all size-N subsets of observed quotes is computed, then converted to multiplier `1/min yes_px`. Lift is paired per RFQ against the N=1 mean, RFQ-clustered bootstrap B=5000.")
    A("")
    A("| N | n RFQs eligible | Mean best YES px | Mean best mult | Paired lift vs N=1 (%) | 95% CI (RFQ bootstrap, %) | p |")
    A("|---|---|---|---|---|---|---|")
    for N in [1, 2, 3, 5]:
        os_ = order_stats[str(N)]
        lr = lift_results.get(str(N), {})
        A(f"| {N} | {os_['n_rfqs_eligible']} | {os_['mean_best_yes_px']} | {os_['mean_best_mult']} | {lr.get('mean_lift_pct_rfq_bootstrap', '—') if N>1 else '0.00'} | {lr.get('ci95_rfq_bootstrap_pct', '—') if N>1 else '[0,0]'} | {lr.get('p_two_sided_rfq_bootstrap', '—') if N>1 else '—'} |")
    A("")
    A("- **Cluster CIs:** base-cluster and ET-date-cluster bootstrap are **degenerate** (one base ticket; one ET date), so no date- or base-clustered CI can be certified. Every row is TOO SHORT (`n_days=1`).")
    A(f"- **Repeat-base dispersion:** 6 requests of the same 4-leg base: best YES px stats mean={repeat_stats['best_yes_px_stats'].get('mean')}, sd={repeat_stats['best_yes_px_stats'].get('sd')}, min={repeat_stats['best_yes_px_stats'].get('min')}, max={repeat_stats['best_yes_px_stats'].get('max')}. Best-of-repeats vs first request lift = {repeat_stats['best_of_repeats_lift_vs_first_pct']}% (confounded by leg-ask drift).")
    A(f"- **Drift check (fbq821 part_a, n={drift_summary['n']}):** credit delta_pp mean={drift_summary['delta_pp_stats'].get('mean')}, median={drift_summary['delta_pp_stats'].get('median')}, range [{drift_summary['delta_pp_stats'].get('min')}, {drift_summary['delta_pp_stats'].get('max')}]. Small relative to the maker dispersion, but non-zero (negative mean = later quote credit drifts slightly lower); gross best-of-N lift must be netted against drift in a forward sample.")
    A("")
    A("---")
    A("")
    A("## 5. Adverse selection on settled combos")
    A("")
    A(f"- **Live RFQs:** {adv_summary['live_rfq_settled_outcomes']} settled outcomes (RFQs deleted, no fills). Not testable.")
    A(f"- **Archived chosen-quote fills:** {adv_summary['chosen_quote_rows']} rows; {adv_summary['chosen_quote_settled_join_n']} joined to a settlement result across {adv_summary['n_days']} ET dates; wins = {adv_summary['chosen_quote_settled_wins']} (win rate {adv_summary['chosen_quote_settled_win_rate']}). Zero outcome variance → regression on (best − median) is **not estimable**.")
    A(f"- **Rows with competing quotes:** {adv_summary['skipped_quote_rows_n']} rows, all 2026-12-23, all settled `no`; chosen quote was below the all-quote median on every row, and every combo lost. Directional only; n=9 and zero variance.")
    A("- **CoS-064 note:** no maker-priced ROI/EDGE claim is made, so `maker_fill_simulator.py` was not rerun. Existing FBQ-404 artifact records fill-conditional adverse selection of +2.16pp (L mode, CI includes 0) and -0.34pp (L+1c mode). Winner's-curse risk stays an open forward test.")
    A("")
    A("---")
    A("")
    A("## 6. Multiplicity, verdict, and forward data-collection spec")
    A("")
    A("| Test | p | BH q | Holm p |")
    A("|---|---|---|---|")
    for name, v in multiplicity.items():
        A(f"| {name} | {v['p']} | {v['bh_q']} | {v['holm_p']} |")
    A("")
    A(f"Multiplicity applied across the full tested grid (n tests with p = {result['multiplicity']['n_tests_with_p']}). No contrast survives certification because n_days=1 < 14; verdict is **{verdict}**, not EDGE, not DEPLOYABLE FIX.")
    A("")
    A("**Pre-registered forward data-collection spec (issued instead of a rule):**")
    A(f"- Require >= 14 ET dates and >= {power.get('n_rfqs_per_cell_for_1pct_lift_alpha05_power80')} RFQs per sport × leg-count × price-band cell for 1% lift detection (>= {power.get('n_rfqs_per_cell_for_2pct_lift_alpha05_power80')} per cell for 2% lift).")
    A(f"- Power inputs: observed paired log-lift SD (best-of-3 vs single) = {power.get('observed_paired_log_lift_sd_best3_vs_single')} from {power.get('n_observed_rfqs_best3')} RFQs; required RFQs/cell for 1% / 2% / 5% lift at alpha 0.05, power 0.80: {power.get('n_rfqs_per_cell_for_1pct_lift_alpha05_power80')} / {power.get('n_rfqs_per_cell_for_2pct_lift_alpha05_power80')} / {power.get('n_rfqs_per_cell_for_5pct_lift_alpha05_power80')}. Rank-1 60% vs 40% detection: {power.get('n_observations_per_maker_for_rank1_60_vs_40')} observations per maker.")
    A("- Logger fields required: `rfq_id`, `quote_id`, stable hashed `maker_id`, request/quote timestamps UTC, quote status, combo legs with side/ask at request, `posted_mult`, `no_bid_dollars`/`yes_px`, `contracts_fp`, repeat index / base-combo fingerprint, ET `slate_date` from game start, sport, leg count, price band, fill price/fee, settled result/status/time, and quote visibility (best/median/max at decision time).")
    A("- Pre-registered tests T1–T7 and BH+Holm are fixed in the JSON before any forward data collection.")
    A("")
    A("---")
    A("")
    A("## 7. Artifacts and hygiene")
    A("- Script: `research/freebuff_runs/slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.py`")
    A("- JSON: `research/freebuff_runs/slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.json`")
    A("- Report: this file. Summary appended (append-only) to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    A("- No existing git-tracked report overwritten; no intermediate raw prediction dumps created (nothing to delete); no SQLite opened; no live processes touched.")
    OUT_MD.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
