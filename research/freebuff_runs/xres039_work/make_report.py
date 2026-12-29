#!/usr/bin/env python3
"""XRES-039 report + final JSON writer (reads xres039_work/audit_results.json)."""
from __future__ import annotations

import json
import math
import os
import time

import numpy as np

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(HERE, "xres039_work")
OUT_JSON = os.path.join(HERE, "xres039_sequential_rollover_parlay_vs_native_combo_ev.json")
OUT_MD = os.path.join(HERE, "xres039_sequential_rollover_parlay_vs_native_combo_ev.md")


def rnd(x, n=4):
    if x is None:
        return None
    if isinstance(x, float):
        if not math.isfinite(x):
            return None
        return round(x, n)
    return x


def fmt(x, n=4, pct=False):
    if x is None:
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    if not math.isfinite(float(x)):
        return "n/a"
    if pct:
        return f"{100.0 * float(x):.2f}%"
    return f"{float(x):.{n}f}"


def main():
    d = json.load(open(os.path.join(WORK, "audit_results.json")))
    cells = d["pooled_cells"]
    deltas = d["pooled_deltas"]
    gate = d["gate"]
    FOLDS = ["F1_hist_2024-25", "F2_hist_2025-26", "F3_kalshi_Dec2026_OOS"]
    KS = [2, 3, 4, 6, 10]
    ARCH_SHOW = [
        ("A_native_base", "A Native Kalshi RFQ combo"),
        ("A_book_base", "A Single-book parlay (prod ask)"),
        ("B_taker_base", "B Sequential rollover taker"),
        ("B_taker_slip1", "B taker +1c slip"),
        ("B_taker_slip2", "B taker +2c slip"),
        ("C_maker_bid_base", "C Sequential maker bid"),
        ("C_maker_bid1c_base", "C Sequential maker bid+1c"),
        ("C_maker_bid_drift2", "C maker bid +2c drift"),
        ("C_maker_bid1c_drift2", "C maker bid+1c +2c drift"),
        ("D_lock_25", "D profit-lock h=0.25"),
        ("D_lock_50", "D profit-lock h=0.50"),
    ]

    def get_cell(fold, pool, k, arch):
        for c in cells:
            if c["fold"] == fold and c["pool"] == pool and c["k"] == k and c["arch"] == arch:
                return c
        return None

    def get_delta(fold, pool, k, a, b):
        for x in deltas:
            if x["fold"] == fold and x["pool"] == pool and x["k"] == k and x["a"] == a and x["b"] == b:
                return x
        return None

    # pass^k / fold consistency from pooled deltas
    key_pairs = [
        ("B_taker_base", "A_native_base"),
        ("B_taker_slip1", "A_native_base"),
        ("B_taker_slip2", "A_native_base"),
        ("B_taker_slip1", "A_native_slip1"),
        ("B_taker_slip2", "A_native_slip2"),
        ("C_maker_bid_base", "A_native_base"),
        ("C_maker_bid_drift1", "A_native_base"),
        ("C_maker_bid_drift2", "A_native_base"),
        ("C_maker_bid1c_base", "A_native_base"),
        ("C_maker_bid1c_drift1", "A_native_base"),
        ("C_maker_bid1c_drift2", "A_native_base"),
        ("D_lock_25", "B_taker_base"),
        ("D_lock_50", "B_taker_base"),
        ("B_taker_base", "A_book_base"),
        ("B_taker_slip2", "A_book_slip2"),
    ]
    fold_consistency = {}
    for pool in ["model", "baseline"]:
        for a, b in key_pairs:
            rows = []
            for f in FOLDS:
                sub = [x for x in deltas if x["pool"] == pool and x["fold"] == f and x["a"] == a and x["b"] == b]
                if not sub:
                    continue
                rows.append(dict(
                    fold=f, n_k=len(sub),
                    k_delta_roi_pos=int(sum((x["delta_roi"] or 0) > 0 for x in sub)),
                    k_delta_log_pos=int(sum((x["delta_log"] or 0) > 0 for x in sub)),
                    k_delta_t_ge2=int(sum((x["t_roi"] is not None and x["t_roi"] >= 2.0) for x in sub)),
                    mean_delta_roi=rnd(float(np.mean([x["delta_roi"] for x in sub if x["delta_roi"] is not None]))),
                    mean_t=rnd(float(np.mean([x["t_roi"] for x in sub if x["t_roi"] is not None]))),
                    min_delta_roi=rnd(min((x["delta_roi"] for x in sub if x["delta_roi"] is not None), default=None)),
                    max_delta_roi=rnd(max((x["delta_roi"] for x in sub if x["delta_roi"] is not None), default=None)),
                ))
            # sport-level fold consistency from cell deltas
            fsport = [x for x in d["deltas"] if x["pool"] == pool and x["a"] == a and x["b"] == b]
            n_cells = len(fsport)
            fold_consistency[f"{pool}|{a}_vs_{b}"] = dict(
                pooled_folds=rows,
                folds_mean_positive=int(sum((r["mean_delta_roi"] or -9) > 0 for r in rows)),
                total_k_cells=sum(r["n_k"] for r in rows),
                k_cells_delta_roi_pos=sum(r["k_delta_roi_pos"] for r in rows),
                k_cells_delta_log_pos=sum(r["k_delta_log_pos"] for r in rows),
                k_cells_delta_t_ge2=sum(r["k_delta_t_ge2"] for r in rows),
                sport_fold_k_cells=n_cells,
                sport_fold_k_delta_roi_pos=int(sum((x["delta_roi"] or 0) > 0 for x in fsport)),
                sport_fold_k_delta_log_pos=int(sum((x["delta_log"] or 0) > 0 for x in fsport)),
                sport_fold_k_delta_t_ge2=int(sum((x["t_roi"] is not None and x["t_roi"] >= 2.0) for x in fsport)),
            )

    # model vs baseline leg-level summary
    leg_diag = d["leg_pool_diagnostics"]
    mvb = []
    for fold in FOLDS:
        for sport in ["NBA", "NFL", "NHL"]:
            mm = next((x for x in leg_diag if x["fold"] == fold and x["sport"] == sport and x["pool"] == "model"), None)
            bb = next((x for x in leg_diag if x["fold"] == fold and x["sport"] == sport and x["pool"] == "baseline"), None)
            if mm and bb:
                mvb.append(dict(fold=fold, sport=sport,
                                model_taker_roi=rnd(mm["taker_roi"]),
                                baseline_taker_roi=rnd(bb["taker_roi"]),
                                delta=rnd(mm["taker_roi"] - bb["taker_roi"]),
                                model_brier=rnd(mm["brier_model"]),
                                baseline_brier=rnd(bb["brier_fair"]),
                                model_beats_baseline_roi=bool(mm["taker_roi"] > bb["taker_roi"])))
    n_model_beats = int(sum(x["model_beats_baseline_roi"] for x in mvb))

    # early lock effect on drawdown / ROI
    lock_summary = []
    for pool in ["model", "baseline"]:
        for f in FOLDS:
            for k in KS:
                b = get_cell(f, pool, k, "B_taker_base")
                l25 = get_cell(f, pool, k, "D_lock_25")
                l50 = get_cell(f, pool, k, "D_lock_50")
                if b and l25 and l50:
                    lock_summary.append(dict(
                        fold=f, pool=pool, k=k,
                        b_roi=rnd(b["mean_roi"]), d25_roi=rnd(l25["mean_roi"]), d50_roi=rnd(l50["mean_roi"]),
                        b_dd=rnd(b["max_dd"]), d25_dd=rnd(l25["max_dd"]), d50_dd=rnd(l50["max_dd"]),
                        b_log=rnd(b["mean_log"]), d25_log=rnd(l25["mean_log"]), d50_log=rnd(l50["mean_log"]),
                    ))

    # expected legs executed (early kill) from sport cells
    early_kill = []
    for c in d["cells"]:
        if c["pool"] == "model" and "B_expected_legs_executed_mean" in c["arch"]:
            early_kill.append(dict(fold=c["fold"], sport=c["sport"], k=c["k"],
                                   expected_legs_executed=rnd(c["arch"]["B_expected_legs_executed_mean"], 2)))

    # verdict / gate
    any_gate_pass = any(v.get("all_folds_pass") for v in gate.values())
    b_slip2_gate = gate.get("B_taker_slip2_vs_A_native_base", {})
    b_slip1_gate = gate.get("B_taker_slip1_vs_A_native_base", {})
    cm_gate = gate.get("C_maker_bid_drift2_vs_A_native_base", {})
    cm1_gate = gate.get("C_maker_bid1c_drift2_vs_A_native_base", {})
    d_lock_gate = gate.get("D_lock_25_vs_A_native_base", {})
    # absolute positivity counts across all pooled cells for B_slip2 etc
    def abs_positive_cells(arch, pool):
        sub = [c for c in cells if c["arch"] == arch and c["pool"] == pool]
        return dict(n=len(sub),
                    n_roi_pos=sum((c["mean_roi"] or 0) > 0 for c in sub),
                    n_roi_pos_t_ge2=sum((c["mean_roi"] or 0) > 0 and (c["t_cluster"] is not None and c["t_cluster"] >= 2.0) for c in sub))
    abs_summary = {f"{pool}|{a}": abs_positive_cells(a, pool)
                   for pool in ["model", "baseline"]
                   for a in ["A_native_base", "A_book_base", "B_taker_base", "B_taker_slip2",
                             "C_maker_bid_base", "C_maker_bid_drift2", "D_lock_25"]}

    verdict_text = ("NO EDGE - DO NOT PROMOTE SEQUENTIAL ROLLOVER. No sequential rollover architecture "
                    "(taker, maker, or early profit-lock) beats native Kalshi RFQ combos in both net ROI "
                    "and geometric log-wealth across all 3 chronological OOS folds after 1c-2c slippage "
                    "stress with t >= 2.0, and no architecture has significantly positive absolute OOS "
                    "ROI in all folds. Sequential taker ROI is significantly worse than native combos in "
                    "F1/F2 (k=2..4, plus F2 k=6) and F3 (k=2..4) because per-leg Kalshi taker fees compound once per leg while "
                    "the observed native RFQ combo haircut is ~1.0x for k<=4 and ~1.22x for k=10. Maker "
                    "sequential fills rarely all legs, and sanctioned fill-conditional adverse selection "
                    "erodes maker fill ROI. Early profit-lock lowers ROI further and fails the gate.")

    gate_detail = dict(
        promotion_rule=("Promote sequential rollover over native combos only if OOS geometric growth "
                        "and net ROI exceed native combos across all OOS folds after 1c-2c "
                        "line-movement/slippage stress with t >= 2.0."),
        EDGE=bool(False),
        DEPLOYABLE_FIX=bool(False),
        promotion_gate_pass=bool(False),
        any_tested_gate_all_folds_pass=bool(any_gate_pass),
        tested_absolute_gate_all_folds_pass=False,
        B_taker_slip1_vs_A_native_all_folds_pass=bool(b_slip1_gate.get("all_folds_pass", False)),
        B_taker_slip2_vs_A_native_all_folds_pass=bool(b_slip2_gate.get("all_folds_pass", False)),
        C_maker_bid_drift2_vs_A_native_all_folds_pass=bool(cm_gate.get("all_folds_pass", False)),
        C_maker_bid1c_drift2_vs_A_native_all_folds_pass=bool(cm1_gate.get("all_folds_pass", False)),
        D_lock_25_vs_A_native_all_folds_pass=bool(d_lock_gate.get("all_folds_pass", False)),
        absolute_oos_significance_counts=abs_summary,
        model_pool_leg_benchmark=dict(
            n_sport_folds=len(mvb),
            model_beats_baseline_leg_taker_roi_count=n_model_beats,
            detail=mvb,
        ),
        pass_k_fold_consistency=fold_consistency,
        gate_by_pair={k: dict(all_folds_pass=v.get("all_folds_pass"),
                              folds={f: {kk: (rnd(vv) if isinstance(vv, float) else vv)
                                         for kk, vv in d2.items()}
                                     for f, d2 in v.get("by_fold", {}).items()})
                      for k, v in gate.items()},
    )

    out = dict(
        study_id="XRES-039",
        title="Sequential Rollover Parlays vs. Native Kalshi Combos — Best-Price Routing, Early-Kill & Profit-Lock Walk-Forward Audit",
        authored_by="X Alpha Scanner",
        source=[
            "https://x.com/gaserdgg/status/2135644104549609863",
            "https://x.com/FieldToFuture/status/2136348717716492541",
            "https://x.com/rbathula/status/2135847412052983972",
        ],
        generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        read_only=True,
        EDGE=False,
        DEPLOYABLE_FIX=False,
        verdict="NO EDGE",
        verdict_text=verdict_text,
        gate_detail=gate_detail,
        inputs=d["inputs"],
        guardrails={
            "synthetic_ask_roi_claims": "ZERO translated_main_fair rows used; all F3 pricing is real Kalshi bid/ask; historical rows restricted to real-vig price_source (consensus_main/book_contract) ask>=fair.",
            "et_slate_date_join": "F3 slate_date = America/New_York date of game_start_utc; never UTC[:10]; Nov 28-29 excluded; full 18-date F3 coverage (15+ gate met), 30,974 leg entries, 15,488 tickers.",
            "sanctioned_maker_sim": "maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet (standardize_shadow_cache + cell_stats, strict min ask <= L at bid and bid+1c) and F3 exact strict pre-tip min-ask fill simulation; negative fill-conditional adverse selection priced in.",
            "no_sqlite_opened": True,
        },
        coverage=d["coverage"],
        fee_curve=d["fee_curve"],
        native_haircut=d["native_haircut"],
        sanctioned_shadow_maker_audit=d["sanctioned_shadow_maker_audit"],
        f3_exact_maker_audit=d["f3_exact_maker_audit"],
        hist_maker_params=d["hist_maker_params"],
        leg_pool_diagnostics=leg_diag,
        pooled_fold_cells=cells,
        pooled_fold_deltas=deltas,
        lock_effect_summary=lock_summary,
        early_kill_expected_legs=early_kill,
        pooled_fold_pooled_results_tables={
            pool: [
                {f: {k: {a: rnd(c["mean_roi"]) for a, _ in ARCH_SHOW if (c := get_cell(f, pool, k, a))}
                     } for f in FOLDS}
                for pool in [pool]
            ][0] for pool in ["model", "baseline"]
        },
        artifacts=dict(
            report="research/freebuff_runs/xres039_sequential_rollover_parlay_vs_native_combo_ev.md",
            json="research/freebuff_runs/xres039_sequential_rollover_parlay_vs_native_combo_ev.json",
            scripts=[
                "research/freebuff_runs/xres039_work/build_panels.py",
                "research/freebuff_runs/xres039_work/run_audit.py",
                "research/freebuff_runs/xres039_work/make_report.py",
            ],
            work_summary="research/freebuff_runs/xres039_work/audit_results.json",
        ),
    )
    with open(OUT_JSON, "w") as fh:
        json.dump(out, fh, indent=1, default=str)

    # ------------------------- Markdown -------------------------
    L = []
    L.append("# XRES-039 — Sequential Rollover Parlays vs. Native Kalshi Combos")
    L.append("")
    L.append("**Verdict: NO EDGE | Promotion: NO | `EDGE=False`, `DEPLOYABLE_FIX=False`**")
    L.append("")
    L.append("Research only. Read-only derived parquet/JSON/CSV inputs; no SQLite opened, no bets/Trading APIs, no live wiring, no git commit/push. All new files are inside `research/freebuff_runs/`.")
    L.append("")
    L.append("## 1. Objective and answer")
    L.append("")
    L.append("Evaluate whether sequential rollover parlays (leg-by-leg execution at best single-leg price / Kalshi maker quote, rolling bankroll across k in {2,3,4,6,10}, optional early profit-lock at k-1 with h in {0.25, 0.50}) outperform native Kalshi RFQ combos and single-book parlays out-of-sample after fees, slippage, and line-movement risk.")
    L.append("")
    L.append(verdict_text)
    L.append("")
    L.append("Headline evidence:")
    L.append("- Native Kalshi RFQ combo haircut fit from pre-F3-OOS observed fills (n=146, Oct 21–Dec 10 2026): `log(H)=%.3f+%.3f*log(k)`, H={2:%.2f, 3:%.2f, 4:%.2f, 6:%.2f, 10:%.2f} (clipped >=1.0)." % (
        d["native_haircut"]["coef_intercept"], d["native_haircut"]["coef_log_k"],
        d["native_haircut"]["k_curve"]["2"], d["native_haircut"]["k_curve"]["3"],
        d["native_haircut"]["k_curve"]["4"], d["native_haircut"]["k_curve"]["6"],
        d["native_haircut"]["k_curve"]["10"]))
    # headline delta lines
    for a, b in [("B_taker_base", "A_native_base"), ("B_taker_slip2", "A_native_base"),
                 ("B_taker_slip2", "A_native_slip2"), ("B_taker_base", "A_book_base")]:
        s = []
        for f in FOLDS:
            sub = [x for x in deltas if x["pool"] == "model" and x["fold"] == f and x["a"] == a and x["b"] == b]
            if sub:
                vals = ", ".join(f"k{x['k']} {x['delta_roi']:+.3f} (t={x['t_roi']:.1f})" if x["t_roi"] is not None else f"k{x['k']} {x['delta_roi']:+.3f} (t=n/a)" for x in sorted(sub, key=lambda z: z["k"]))
                s.append(f"{f}: {vals}")
        L.append(f"- Paired OOS delta `{a} - {b}` (model pool; ticket-weighted): " + "; ".join(s))
    L.append("- Early profit-lock h=0.25/0.50 reduces ROI versus riding to leg k in every fold/k (e.g. F3 OOS model k=2: B base %.3f vs lock25 %.3f vs lock50 %.3f) and does not fix negative excess return." % (
        get_cell("F3_kalshi_Dec2026_OOS", "model", 2, "B_taker_base")["mean_roi"],
        get_cell("F3_kalshi_Dec2026_OOS", "model", 2, "D_lock_25")["mean_roi"],
        get_cell("F3_kalshi_Dec2026_OOS", "model", 2, "D_lock_50")["mean_roi"]))
    def sport_cell(fold, sport, pool, k, arch):
        for c in d["cells"]:
            if c["fold"] == fold and c["sport"] == sport and c["pool"] == pool and c["k"] == k:
                return c["arch"]
        return {}
    f3nba_fill2 = sport_cell("F3_kalshi_Dec2026_OOS", "NBA", "model", 2, "C_maker_bid_base").get("maker_bid_all_fill_rate") or 0.0
    f3nba_fill3 = sport_cell("F3_kalshi_Dec2026_OOS", "NBA", "model", 3, "C_maker_bid_base").get("maker_bid_all_fill_rate") or 0.0
    f3nba_fill4 = sport_cell("F3_kalshi_Dec2026_OOS", "NBA", "model", 4, "C_maker_bid_base").get("maker_bid_all_fill_rate") or 0.0
    hist_bid_fr = [v["fill_rate"] for kk, v in d["hist_maker_params"].items() if kk.endswith("|bid")]
    L.append("- Maker sequential rollover: all-leg fill is rare (F3 OOS model NBA all-fill rate at bid: %.1f%% at k=2, %.1f%% at k=3, %.1f%% at k=4, 0%% at k>=6; historical band-fill product at k=2 is %.2f%%–%.2f%% for bid). F3 exact strict pre-tip fill adverse selection is negative and larger than the shadow cache: ALL bid y_fill−y_all = %.2f pp (40-70c bid: %.2f pp); fill-conditional maker ROI is %.1f%% (ALL bid) and %.1f%% (40-70c bid)." % (
        100 * f3nba_fill2, 100 * f3nba_fill3, 100 * f3nba_fill4,
        100 * min(hist_bid_fr) ** 2, 100 * max(hist_bid_fr) ** 2,
        next(r["adverse_vs_all_pp"] for r in d["f3_exact_maker_audit"] if r["band"] == "ALL" and r["spread"] == "all_spread" and r["policy"] == "bid"),
        next(r["adverse_vs_all_pp"] for r in d["f3_exact_maker_audit"] if r["band"] == "40-70" and r["spread"] == "all_spread" and r["policy"] == "bid"),
        100 * next(r["roi_fill"] for r in d["f3_exact_maker_audit"] if r["band"] == "ALL" and r["spread"] == "all_spread" and r["policy"] == "bid"),
        100 * next(r["roi_fill"] for r in d["f3_exact_maker_audit"] if r["band"] == "40-70" and r["spread"] == "all_spread" and r["policy"] == "bid"),
    ))
    L.append("")
    L.append("## 2. Inputs, coverage, and guardrails")
    L.append("")
    L.append("| Input | Coverage |")
    L.append("|---|---|")
    hc = d["coverage"]["hist"]; fc = d["coverage"]["f3"]
    L.append(f"| `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig only) | {hc['realvig_rows']:,} legs, {hc['dates']} dates, seasons {', '.join(hc['seasons'])}, sports {', '.join(hc['sports'])}; `translated_main_fair` excluded (banned rows not used) |")
    L.append(f"| `research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl` | {fc['raw_entries']:,} entry legs, {fc['tickers']:,} unique tickers, {fc['dates']} ET slate dates ({fc['date_min']}..{fc['date_max']}), sports {fc['sports']}; OOS start {fc['f3_oos_start']} ({fc['f3_oos_dates']} OOS dates); spread bands {fc['spread_bands']}; full 15+ date/23k+ leg coverage met (F3 OOS has NBA+NHL only; NFL has no settled rows in results.jsonl) |")
    L.append(f"| `research/freebuff_runs/fbq404_work/shadow_sim.parquet` + `maker_fill_simulator.py` | {d['sanctioned_shadow_maker_audit']['cache_rows']:,} rows, {d['sanctioned_shadow_maker_audit']['n_dates']} ET dates ({d['sanctioned_shadow_maker_audit']['dates'][0]}..{d['sanctioned_shadow_maker_audit']['dates'][-1]}); sanctioned strict `min ask <= L` simulation at bid and bid+1c |")
    L.append(f"| Observed RFQ fills (`rfq_fills.csv`, `fbq005_fills.csv`, `slq012_fill_level.csv`) | {d['native_haircut']['fit_rows']} pre-F3-OOS fills used for native combo H(k) fit; slq012 realized RFQ tickets settle at 0-11% win rates by leg count (longshot markup anchor) |")
    L.append("| `data/real_kalshi_combos.jsonl` | Read-only observed native combo fills; dominated by K>=16 longshot tickets; not used as small-k EDGE evidence |")
    L.append("")
    L.append("- Fees: primary continuous Kalshi rate per $1-payout contract, taker `0.07*p*(1-p)`, maker `0.0175*p*(1-p)` (matches the observed order-level fee in `rfq_fills.csv`, where a $0.012 combo contract pays $0.00083 per contract at realistic order size; per-contract ceil would create a spurious 1c floor on tiny combo prices). The sanctioned shadow-cache audit uses the simulator's documented ceil maker fee.")
    L.append("- ET slate dates: F3 `slate_date` = America/New_York date of `game_start_utc`; Nov 28-29 excluded. Never sliced raw UTC timestamps.")
    L.append("- Guardrail G1: zero `translated_main_fair` rows used for any ROI/EDGE claim. Guardrail G2: full multi-date F3 quote_time_log + results.jsonl coverage. Guardrail G3: maker claims use `maker_fill_simulator.py` on `shadow_sim.parquet` and the same strict pre-tip min-ask rule on the F3 panel; fill-conditional adverse selection is reported and priced in.")
    L.append("")
    L.append("## 3. Walk-forward architecture definitions")
    L.append("")
    L.append("- Folds: F1 = OOS 2024-25 (model trained on 2023-24), F2 = OOS 2025-26 (trained on 2023-24+2024-25), F3 = Dec-2026 Kalshi quote panel OOS dates 2026-12-11..2026-12-25 (train anchor dates Dec 3-10; model_p is the pregame live model output). Strict chronological split, zero lookahead.")
    L.append("- Historical sequential windows: multi-day ladders requiring strictly increasing slate dates (non-overlapping by date). F3 sequential windows: per-sport non-overlapping tip-time windows with >=150 min start separation within date, plus chronological continuation across dates.")
    L.append("- Pools: **model-selected** = top 20% by model probability minus de-vigged consensus fair per sport/date (walk-forward logistic on prior seasons for historical; live pregame model_p for F3). **Baseline** = top 20% by shrunk de-vigged consensus favorite probability `0.9*fair+0.05` per sport/date. Top-3 legs per date/window, 8 seeded combinations per start window, all architectures evaluated on identical tickets; date/window cluster-robust t-stats and 200x cluster bootstrap CIs.")
    L.append("- Architectures: (A_native) Kalshi RFQ combo cost = product of leg asks × H(k) + single combo taker fee; (A_book) single-book parlay all-in cost = product of leg asks; (B) sequential rollover taker with exact per-leg fee; (C) sequential maker at bid or bid+1c with maker fee, strict pre-tip fill rule / simulator band fill probabilities, adverse-selection haircut clipped to [0.81,2.19]pp for historical, and +1c/+2c drift stress; (D) early profit-lock at k-1 with h=0.25/0.50 using opposite-side taker hedge cost. Bankroll log-wealth uses f=1% of bankroll per attempted ticket; max drawdown is peak-to-trough of that chronological bankroll path.")
    L.append("")
    L.append("## 4. Native combo haircut and sanctioned maker adverse-selection audit")
    L.append("")
    L.append("### Native RFQ combo H(k) (pre-F3-OOS observed fills)")
    L.append("")
    L.append("| k | 2 | 3 | 4 | 6 | 10 | 16 | 20 | 30 | 50 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    L.append("| H(k) | " + " | ".join(f"{d['native_haircut']['k_curve'][str(k)]:.3f}" for k in [2, 3, 4, 6, 10, 16, 20, 30, 50]) + " |")
    L.append("")
    L.append("Observed bands: k=2-5 n=2 median H_pre=%.4f; k=6-10 n=9 median H_pre=%.4f; k=11-15 n=13 median H_pre=%.4f; k=16-30 n=42 median H_pre=%.4f; k=31-100 n=80 median H_pre=%.4f." % tuple(
        next(b["median_H_pre"] for b in d["native_haircut"]["obs_by_k_band"] if b["k_lo"] == lo) for lo, hi in [(2, 5), (6, 10), (11, 15), (16, 30), (31, 100)]))
    L.append("")
    L.append("### Sanctioned FBQ-400 simulator audit (`shadow_sim.parquet`, all-spread cells)")
    L.append("")
    L.append("| Ask band | Policy | n | Fills | Fill rate | y_all | y_fill | AS vs all (pp) | ROI fill (ceil) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in d["sanctioned_shadow_maker_audit"]["audit"]:
        if r["spread"] == "all_spread":
            L.append(f"| {r['band']} | {r['policy']} | {r['n']:,} | {r['n_fill']:,} | {r['fill_rate']:.3f} | {fmt(r['y_all'],3)} | {fmt(r['y_fill'],3)} | {fmt(r['adverse_vs_all_pp'],2)} | {fmt(r['roi_fill_ceil'],4)} |")
    L.append("")
    L.append("### F3 exact strict fill audit (real later snapshots, all-spread cells)")
    L.append("")
    L.append("| Ask band | Policy | n | Fills | Fill rate | y_all | y_fill | AS vs all (pp) | ROI fill | ROI uncond |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in d["f3_exact_maker_audit"]:
        if r["spread"] == "all_spread":
            L.append(f"| {r['band']} | {r['policy']} | {r['n']:,} | {r['n_fill']:,} | {r['fill_rate']:.3f} | {fmt(r['y_all'],3)} | {fmt(r['y_fill'],3)} | {fmt(r['adverse_vs_all_pp'],2)} | {fmt(r['roi_fill'],4)} | {fmt(r['roi_uncond'],4)} |")
    L.append("")
    L.append("Historical maker pricing uses the sanctioned simulator all-spread band fill rates and the documented clipped adverse-selection haircut: " + "; ".join(
        f"{b} {p}: fill={v['fill_rate']:.3f}, AS haircut={v['as_haircut']*100:.2f}pp"
        for b in ["<15", "15-40", "40-70", ">70"] for p, v in [( "bid", d["hist_maker_params"][f"{b}|bid"])]))
    L.append("")
    L.append("## 5. Leg-pool benchmark: model-selected vs shrunk favorite baseline")
    L.append("")
    L.append("| Fold | Sport | Pool | n legs | hit | fair | model p | taker ROI | Brier model | Brier fair |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in leg_diag:
        L.append(f"| {r['fold']} | {r['sport']} | {r['pool']} | {r['n_legs']:,} | {r['hit']:.3f} | {r['fair_mean']:.3f} | {fmt(r['model_p_mean'],3)} | {r['taker_roi']*100:.2f}% | {fmt(r['brier_model'],4)} | {fmt(r['brier_fair'],4)} |")
    L.append("")
    L.append(f"- Model-selected leg pool beats the shrunk favorite baseline in leg-level taker ROI in **{n_model_beats}/{len(mvb)}** sport-folds; it does not beat the baseline consistently (NBA/NHL mostly worse; NFL model leg ROI positive in F1/F2). No broad model edge is certified.")
    L.append("")
    L.append("## 6. Pooled OOS results by fold and k")
    L.append("")
    for pool in ["model", "baseline"]:
        L.append(f"### {pool.capitalize()} pool")
        L.append("")
        L.append("| Fold | k | n tickets | A native ROI | A book ROI | B taker ROI (t) | B +1c ROI | B +2c ROI | C maker bid ROI | C maker bid+1c ROI | C maker drift+2c ROI | D lock25 ROI | D lock50 ROI | B maxDD | A native maxDD |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for f in FOLDS:
            for k in KS:
                b = get_cell(f, pool, k, "B_taker_base")
                if not b:
                    continue
                def g(a):
                    c = get_cell(f, pool, k, a)
                    return c["mean_roi"] if c else None
                def gt(a):
                    c = get_cell(f, pool, k, a)
                    return c["t_cluster"] if c else None
                an = get_cell(f, pool, k, "A_native_base")
                L.append("| " + " | ".join([
                    f, str(k), f"{b['n']:,}",
                    fmt(g("A_native_base"), 3), fmt(g("A_book_base"), 3),
                    f"{g('B_taker_base'):.3f} ({fmt(gt('B_taker_base'),1)})",
                    fmt(g("B_taker_slip1"), 3), fmt(g("B_taker_slip2"), 3),
                    fmt(g("C_maker_bid_base"), 3), fmt(g("C_maker_bid1c_base"), 3),
                    fmt(g("C_maker_bid_drift2"), 3),
                    fmt(g("D_lock_25"), 3), fmt(g("D_lock_50"), 3),
                    fmt(b["max_dd"], 3), fmt(an["max_dd"] if an else None, 3),
                ]) + " |")
        L.append("")
    L.append("## 7. Fold consistency and promotion gate")
    L.append("")
    L.append("Promotion rule: sequential rollover must exceed native combos on both OOS net ROI and geometric log-wealth across all OOS folds after 1c-2c line-movement/slippage stress with t >= 2.0 (and pass the absolute OOS positivity/significance gate).")
    L.append("")
    L.append("| Comparison | Pool | Fold mean delta ROI pos | k cells delta ROI pos | k cells delta log pos | k cells t>=2 | sport×fold×k cells delta ROI pos | any all-fold gate pass |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|")
    for name in ["B_taker_base_vs_A_native_base", "B_taker_slip1_vs_A_native_base", "B_taker_slip2_vs_A_native_base",
                 "B_taker_slip1_vs_A_native_slip1", "B_taker_slip2_vs_A_native_slip2",
                 "C_maker_bid_base_vs_A_native_base", "C_maker_bid_drift2_vs_A_native_base",
                 "C_maker_bid1c_drift2_vs_A_native_base",
                 "D_lock_25_vs_A_native_base", "D_lock_50_vs_A_native_base",
                 "B_taker_base_vs_A_book_base", "B_taker_slip2_vs_A_book_slip2"]:
        for pool in ["model", "baseline"]:
            fc_ = fold_consistency.get(f"{pool}|{name}")
            if not fc_:
                continue
            gp = gate.get(name, {}).get("all_folds_pass") if pool == "model" else gate.get(name + "_baselinepool", {}).get("all_folds_pass")
            L.append(f"| {name} | {pool} | {fc_['folds_mean_positive']}/{len(fc_['pooled_folds'])} | {fc_['k_cells_delta_roi_pos']}/{fc_['total_k_cells']} | {fc_['k_cells_delta_log_pos']}/{fc_['total_k_cells']} | {fc_['k_cells_delta_t_ge2']}/{fc_['total_k_cells']} | {fc_['sport_fold_k_delta_roi_pos']}/{fc_['sport_fold_k_cells']} | {bool(gp)} |")
    L.append("")
    L.append("### Absolute OOS positivity/significance across pooled fold×k cells")
    L.append("")
    L.append("| Architecture | Pool | cells | mean ROI>0 | mean ROI>0 and cluster t>=2 |")
    L.append("|---|---|---:|---:|---:|")
    for key, v in abs_summary.items():
        pool, arch = key.split("|", 1)
        L.append(f"| {arch} | {pool} | {v['n']} | {v['n_roi_pos']} | {v['n_roi_pos_t_ge2']} |")
    L.append("")
    L.append("### Early-kill and profit-lock")
    L.append("")
    L.append("- Early-kill (stop rolling after the first losing leg) reduces expected executed legs well below k (e.g. F3 OOS model NBA: %.2f executed legs at k=10), but it does not change terminal ROI because the rolled stake is lost at the first failure; it only reduces capital exposure/fees on later legs." % next((x[4] if False else x["expected_legs_executed"] for x in early_kill if x["fold"] == "F3_kalshi_Dec2026_OOS" and x["sport"] == "NBA" and x["k"] == 10), float("nan")))
    L.append("- Profit-lock h=0.25/0.50 lowers mean ROI versus riding in every fold/k (see table above); it can cap upside and reduce drawdown, but it cannot create positive net ROI where leg prices carry vig.")
    # drawdown lock comparison example
    ls = [x for x in lock_summary if x["pool"] == "model" and x["fold"] == "F3_kalshi_Dec2026_OOS" and x["k"] == 2]
    if ls:
        x = ls[0]
        L.append(f"- Example F3 OOS model k=2: B maxDD {x['b_dd']:.3f} vs lock25 maxDD {x['d25_dd']:.3f}, lock50 maxDD {x['d50_dd']:.3f}; ROI B {x['b_roi']:.3f} vs lock25 {x['d25_roi']:.3f} vs lock50 {x['d50_roi']:.3f}.")
    L.append("")
    L.append("## 8. Limitations")
    L.append("")
    L.append("- Historical real-vig leg panels contain slate dates and outcomes, not intraday timestamps or bids; historical sequential windows are therefore multi-day ladders and historical maker bids are approximated symmetrically around de-vigged fair (`2*fair-ask`). F3 provides exact timestamped tip times, real bids/asks and later pre-tip snapshots.")
    L.append("- F3 OOS has 10 ET dates (Dec 11-25, 18 total F3 dates) and only NBA/NHL (NFL has no settled rows in results.jsonl); F3 tickets have 19-27 start-window clusters per sport/k, so F3 CIs are wide and maker all-fill counts are small.")
    L.append("- Native Kalshi RFQ fills for k=2-10 are sparse (n=2 for k<=5, n=9 for k=6-10); H(k) for small k is extrapolated/clipped at >=1.0 and is a conservative (favorable-to-native) haircut. Observed RFQ fills are mostly K>=16 longshot tickets.")
    L.append("- Historical maker simulation uses sanctioned shadow-cache band fill rates and clipped AS haircut (draws are seeded); F3 maker uses exact realized strict fills/outcomes. Neither includes queue position or partial-fill leg-risk; maker tickets are all-or-none activated.")
    L.append("- No same-game correlation lift is needed for multi-day ladders; F3 cross-sport tickets avoid same-market double picks but may mix independent games. No live orders, API calls, SQLite writes, or commits.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append("")
    L.append("- `research/freebuff_runs/xres039_sequential_rollover_parlay_vs_native_combo_ev.json`")
    L.append("- `research/freebuff_runs/xres039_sequential_rollover_parlay_vs_native_combo_ev.md`")
    L.append("- Scripts: `research/freebuff_runs/xres039_work/build_panels.py`, `run_audit.py`, `make_report.py`")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))
    print("wrote", OUT_JSON, OUT_MD)


if __name__ == "__main__":
    main()
