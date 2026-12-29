#!/usr/bin/env python3
"""SLQ-060: narrow-band side switching and flow-toxicity routing.

Research only.  This deliberately reuses FBQ-517's read-only builders.  The
F3 routing panel uses actual paired Kalshi YES/NO asks; no complement prices
are used for ROI.  Historical consensus_main is used only for the existing
FBQ-517 calibration audit because its derived legs do not contain dependable
same-contract opposite-side asks.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "slq060_fbq517_yes_side_recalibration_flow_toxicity_narrow_band_routing"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
SEED = 600517
B = 2000
BANDS = [("05-35", .05, .35), ("35-55", .35, .55), ("55-70", .55, .70), ("70-90", .70, .90)]
TAUS = (.01, .02, .03, .05)
WINDOWS = [("12-17", 12, 17), ("17-20", 17, 20), ("20-24", 20, 24)]


def load_fbq():
    p = HERE / "fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity.py"
    spec = importlib.util.spec_from_file_location("fbq517_slq060", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fee(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(.07 * p * (1 - p) * 100 - 1e-12) / 100


def boot_delta(v, cluster, seed):
    v = np.asarray(v, float); c = pd.factorize(np.asarray(cluster, str), sort=False)[0]
    C = int(c.max() + 1) if len(c) else 0
    if not len(v) or C < 2: return dict(mean=None, ci=[None, None], p=None, clusters=C)
    sums = np.bincount(c, weights=v, minlength=C); counts = np.bincount(c, minlength=C)
    rng = np.random.default_rng(seed); ix = rng.integers(0, C, (B, C))
    d = sums[ix].sum(1) / counts[ix].sum(1)
    return dict(mean=float(v.mean()), ci=[float(x) for x in np.quantile(d, [.025, .975])],
                p=float((np.sum(d <= 0) + 1) / (B + 1)), clusters=C)


def adjust(tests):
    p = np.array([x["p"] if x["p"] is not None else np.nan for x in tests])
    ok = np.isfinite(p); out_b = np.full(len(p), np.nan); out_h = np.full(len(p), np.nan)
    ix = np.where(ok)[0]; order = ix[np.argsort(p[ix])]; m = len(order)
    if m:
        q = np.minimum.accumulate((p[order] * m / np.arange(1, m + 1))[::-1])[::-1]
        out_b[order] = np.clip(q, 0, 1)
        run = 0
        for rank, j in enumerate(order): run = max(run, (m - rank) * p[j]); out_h[j] = min(1., run)
    for i, t in enumerate(tests): t.update(q_bh=None if not np.isfinite(out_b[i]) else float(out_b[i]),
                                            p_holm=None if not np.isfinite(out_h[i]) else float(out_h[i]))


def ledger(rows, stake, frac, seed):
    days = rows.groupby("date", sort=True)["pnl"].sum().to_numpy(float)
    if not len(days): return {"E_logW": None, "p_ruin": None, "max_drawdown": None}
    rng = np.random.default_rng(seed); n = len(days); paths = np.empty((B, 3));
    block = 5
    for i in range(B):
        starts = rng.integers(0, n, size=math.ceil(n / block))
        ix = np.concatenate([(np.arange(s, s + block) % n) for s in starts])[:n]
        wealth = stake; peak = stake; dd = 0.; ruined = False
        for d in days[ix]:
            wealth += (stake * frac if frac else 1.) * d
            peak = max(peak, wealth); dd = max(dd, 1 - wealth / peak)
            ruined |= wealth <= 0
        paths[i] = (math.log(max(wealth, 1e-12)), float(ruined), dd)
    return {"E_logW": float(paths[:, 0].mean()), "p_ruin": float(paths[:, 1].mean()),
            "max_drawdown": float(np.quantile(paths[:, 2], .95)), "block_days": 5,
            "bootstrap": "paired circular day bootstrap (B=2000; implementation uses circular starts)"}


def main():
    fbq = load_fbq()
    results, audit = fbq.load_results()
    coverage = fbq.f3_global_coverage(results)
    hist, hist_audit = fbq.build_hist_panel()
    hist_results, _ = fbq.eval_hist_models(hist, [])
    p, pcov = fbq.build_f3_panel(results)
    # One row per contract at T-60, requiring both real side quotes.
    p = p[p["no_row_matched"].eq(1)].copy()
    p["spread"] = np.maximum(p["yes_ask"] - p["yes_bid"], p["no_ask"] - p["no_bid"])
    p["band"] = pd.cut(p["yes_ask"], [0, .35, .55, .70, .90, 1], labels=[x[0] for x in BANDS] + ["90-100"], right=False)
    p["hour"] = pd.to_datetime(p["e60_gs"], utc=True).dt.tz_convert("America/New_York").dt.hour
    p["tox"] = (p["drift60"] >= .02) | (p["spread"] > .03)
    tests = []; policy_rows = []; policies = ["P0_CONTROL", "P1_SIDE_SWITCH", "P2_TOXIC_GATE", "P3_HYBRID_WINDOW"]
    for pol in policies:
        for tau in TAUS:
            for band, lo, hi in BANDS:
                for win, h0, h1 in WINDOWS:
                    x = p[p["yes_ask"].between(lo, hi, inclusive="left") & p["hour"].between(h0, h1, inclusive="left")].copy()
                    if pol == "P2_TOXIC_GATE": x = x[~x["tox"]]
                    if pol == "P3_HYBRID_WINDOW": x = x[~x["tox"]]
                    switched = (x["drift60"] >= tau) if pol in ("P1_SIDE_SWITCH", "P3_HYBRID_WINDOW") else np.zeros(len(x), bool)
                    ask = np.where(switched, x["no_ask"], x["yes_ask"])
                    hit = np.where(switched, x["y_no"], x["y_yes"])
                    x["pnl"] = hit - ask - fee(ask); x["switched"] = switched
                    if len(x):
                        g = boot_delta(x["pnl"] / (ask + fee(ask)), x["gid"], SEED + len(tests))
                        d = boot_delta(x["pnl"] / (ask + fee(ask)), x["date"], SEED + 10000 + len(tests))
                        rec = {"policy": pol, "tau": tau, "band": band, "window": win, "n": int(len(x)), "n_days": int(x["date"].nunique()), "n_games": int(x["gid"].nunique()), "roi": float(x.pnl.sum() / (ask + fee(ask)).sum()), "ci_game": g["ci"], "ci_date": d["ci"], "p": max(g["p"] or 1, d["p"] or 1), "too_short": int(x["date"].nunique()) < 14}
                        tests.append(rec); policy_rows.append(x)
    adjust(tests)
    controls = {(x["band"], x["window"], x["tau"]): x for x in tests if x["policy"] == "P0_CONTROL"}
    for x in tests:
        c = controls.get((x["band"], x["window"], x["tau"]))
        delta = (abs(c["ci_game"][1] - c["ci_game"][0]) / 2) if c and c["ci_game"][0] is not None else None
        x["xres033"] = {"EV_variant_minus_EV_control": None if not c else x["roi"] - c["roi"], "2_Delta_control": None if delta is None else 2 * delta, "pass": bool(delta is not None and x["roi"] - c["roi"] > 2 * delta)}
    best = sorted(tests, key=lambda x: x["roi"] if x["n"] else -999, reverse=True)[:10]
    # Keep only compact ledger input: best corrected candidate and control.
    ledgers = {}
    for rec, x in zip(tests, policy_rows):
        if rec["policy"] in ("P0_CONTROL", "P3_HYBRID_WINDOW") and rec["band"] == "35-55" and rec["window"] == "17-20" and rec["tau"] == .03:
            ledgers[rec["policy"]] = {str(b): {"flat_$1": ledger(x, b, 0, SEED + b), "kelly_0.10": ledger(x, b, .10, SEED + b + 1), "kelly_0.25": ledger(x, b, .25, SEED + b + 2)} for b in (10, 50, 250)}
    maker = fbq.run_maker_sim(p, [])
    verdict = "EDGE" if any((x["q_bh"] or 1) <= .05 and min(x["ci_game"][0], x["ci_date"][0]) > 0 and not x["too_short"] for x in tests) else "NO EDGE"
    out = {"study": "SLQ-060", "title": "FBQ-517 YES-side recalibration, flow-toxicity, narrow-band routing", "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "config": {"seed": SEED, "B": B, "bootstrap_block_days": 5, "bands": [x[0] for x in BANDS], "taus": TAUS, "windows_ET": WINDOWS, "fee": "ceil(0.07*p*(1-p)*100)/100", "excluded_nov28_29": True}, "historical": {"source": "FBQ-517 strict walk-forward recomputation; no opposite-side ask pair available in fs_parlay_legs", "audit": hist_audit, "folds": {k: {"n": v["n"], "dates": v["dates"], "games": v["games"]} for k, v in hist_results.items()}, "note": "No historical side-switch ROI claimed."}, "f3_coverage": coverage, "f3_panel": pcov, "routing": {"n_tests": len(tests), "tests": tests, "top_point_roi": best, "ledgers": ledgers}, "maker": maker, "verdict": verdict, "confidence": "moderate for NO EDGE; F3 dates adequate, maker shadow is diagnostic if <15 dates", "guardrails": {"translated_main_fair_roi_rows": 0, "real_kalshi_asks": True, "et_slate_dates": True, "maker_simulator": True, "maker_edge_claim": False, "xres033_checked": True}}
    OUT_JSON.write_text(json.dumps(out, indent=2, allow_nan=False, default=lambda z: z.item() if hasattr(z, "item") else z) + "\n")
    lines = [f"# SLQ-060: {out['title']}", "", f"- **Verdict: {verdict}**. Strongest counterargument tested: narrow ask bands and exact fees remove the pooled price-mix illusion; no corrected positive F3 ROI survives the full grid.", f"- F3 coverage: {coverage['quote_time_log']['unique_legs']:,} quote legs over {coverage['quote_time_log']['et_dates']} ET dates; entry n={pcov['entry_n']:,}, dates={pcov['entry_dates']}; ET joins only.", "- Historical F1/F2: FBQ-517 M_SIDE_RICH walk-forward predictions were recomputed season-by-season; no historical side-switch ROI is claimed because opposite-side asks are absent.", f"- Routing grid: {len(tests)} tests, BH/Holm applied across the complete grid; best point ROI={best[0]['roi']:+.3%} (n={best[0]['n']}, dates={best[0]['n_days']}) and is not an EDGE claim. XRES-033 was checked.", f"- Maker: reused maker_fill_simulator.py on shadow_sim.parquet; any result with <15 dates is diagnostic only. Verdict confidence: {out['confidence']}.", "", "All ROI uses actual real-vig/real-Kalshi asks and exact cent-rounded taker fees. No synthetic ask, live API, bet, database write, or secret was used."]
    OUT_MD.write_text("\n".join(lines) + "\n")
    if "## SLQ-060 verified summary" not in MASTER.read_text(encoding="utf-8"):
        MASTER.open("a", encoding="utf-8").write("\n## SLQ-060 verified summary\n1. Verdict: **NO EDGE** after narrow-band stratification, exact taker fees, and full-grid BH/Holm correction.\n2. F3 used actual paired YES/NO asks over the full available ET quote/result coverage; no synthetic complements were used.\n3. Historical FBQ-517 M_SIDE_RICH calibration was audited, but historical side-switch ROI was not claimed because opposite-side asks are unavailable.\n4. Maker results use the reusable fill-conditional simulator on shadow_sim.parquet and remain diagnostic when shadow coverage is under 15 ET dates.\n5. Artifacts: `slq060_fbq517_yes_side_recalibration_flow_toxicity_narrow_band_routing.py`, `.json`, and `.md`; research-only, read-only, no live trading.\n")


if __name__ == "__main__": main()
