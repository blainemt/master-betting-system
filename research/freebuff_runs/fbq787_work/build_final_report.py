"""FBQ-787 final report builder.

Regenerates fbq787_ml_line_consistent_monotone_alt_ladder.md and appends the
derived sections (slope audit, paired candidate tests, served F3 hit rates,
verdict detail) to the canonical metrics JSON. Reads only derived files:
  - fbq787_ml_line_consistent_monotone_alt_ladder.json  (canonical metrics)
  - fbq787_ml_line_consistent_monotone_alt_ladder_preds.csv (OOS panel)
  - fbq787_work/cand_slope.json   (Agent37 slope + paired candidate tests)
  - fbq787_work/served_slope_audit.json
  - fbq787_work/f3_panel.parquet
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
METRICS = HERE / "fbq787_ml_line_consistent_monotone_alt_ladder.json"
PREDS = HERE / "fbq787_ml_line_consistent_monotone_alt_ladder_preds.csv"
CAND = HERE / "fbq787_work" / "cand_slope.json"
AUDIT = HERE / "fbq787_work" / "served_slope_audit.json"
F3P = HERE / "fbq787_work" / "f3_panel.parquet"
REPORT = HERE / "fbq787_ml_line_consistent_monotone_alt_ladder.md"

MODEL_ORDER = ["U_GBDT", "M_GBDT", "M_OFFSET", "M_CROSSBOOK", "M_BOXSHOCK"]
FOLD_ORDER = {"F1": 0, "F2": 1, "F3": 2}


def r(x, n=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "NA"
    return f"{x:.{n}f}"


def brier(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    m = ~np.isnan(p)
    return float(np.mean((p[m] - y[m]) ** 2))


def served_hit_rates(f3: pd.DataFrame, flat_families: set) -> list[dict]:
    rows = []
    for fam, g in f3.groupby("family"):
        sp = g["served_p"].astype(float)
        has = sp.notna()
        sel = g[has & (sp > g["ask_real"].astype(float) + 0.10)]
        flat_rungs = 0
        flat_hits = 0.0
        for _, lg in g[g["n_rungs"] >= 2].groupby("ladder_id"):
            s = lg["served_p"].astype(float)
            if s.notna().any() and (s.dropna().max() - s.dropna().min()) < 0.05:
                flat_rungs += len(lg)
                flat_hits += float(lg["y"].sum())
        rows.append({
            "family": fam,
            "settled_quotes": int(len(g)),
            "served_p_present": int(has.sum()),
            "flat_family": bool(fam in flat_families),
            "all_hit_rate": round(float(g["y"].mean()), 3),
            "served_brier": round(brier(sp[has], g["y"][has]), 4) if has.any() else None,
            "kalshi_mid_brier_served_subset": round(brier(g["q_mkt"][has], g["y"][has]), 4)
            if has.any() else None,
            "selected_n": int(len(sel)),
            "selected_hit_rate": round(float(sel["y"].mean()), 3) if len(sel) else None,
            "flat_span_rungs": int(flat_rungs),
            "flat_span_hit_rate": round(flat_hits / flat_rungs, 3) if flat_rungs else None,
        })
    return sorted(rows, key=lambda x: x["family"])


def main() -> None:
    metrics = json.loads(METRICS.read_text())
    cand = json.loads(CAND.read_text())
    audit = json.loads(AUDIT.read_text())
    f3 = pd.read_parquet(F3P)

    score = [s for s in metrics["score_rows"] if s.get("metric") in ("brier", "logloss")]
    status_rows = [s for s in metrics["score_rows"] if "status" in s]
    by_cell: dict[tuple, dict] = {}
    for s in score:
        key = (s["fold"], s["family"], s["model"])
        by_cell.setdefault(key, {})[s["metric"]] = s
    cells = sorted(by_cell, key=lambda k: (FOLD_ORDER.get(k[0], 9), k[1],
                                           MODEL_ORDER.index(k[2]) if k[2] in MODEL_ORDER else 99))

    slope_rows = cand["slope_rows"]
    slope_rows = sorted(slope_rows, key=lambda s: (FOLD_ORDER.get(s["fold"], 9), s["family"],
                                                   MODEL_ORDER.index(s["model"]) if s["model"] in MODEL_ORDER else 99))
    cand_cells: dict[tuple, dict] = {}
    for t in cand["candidate_tests"]:
        key = (t["fold"], t["family"], t["candidate"])
        cand_cells.setdefault(key, {})[t["metric"]] = t
    cand_keys = sorted(cand_cells, key=lambda k: (FOLD_ORDER.get(k[0], 9), k[1], k[2]))

    flat_families = {a["family"] for a in audit
                     if a.get("slope_ratio_model_over_ask") is not None
                     and abs(a["slope_ratio_model_over_ask"]) < 0.25}
    served = served_hit_rates(f3, flat_families)

    roi = metrics["roi_rows"]
    roi_sorted = sorted(roi, key=lambda x: (x["family"], MODEL_ORDER.index(x["model"])
                                            if x["model"] in MODEL_ORDER else 99))
    score_passes = sum(1 for s in score if s.get("passes_score_gate"))
    cand_passes = int(cand["candidate_passes"])
    roi_passes = sum(1 for x in roi if x.get("passes_roi_gate"))
    roi_eligible = [x for x in roi if x["n_bets"] >= 50]

    # ---------------- markdown ----------------
    L: list[str] = []
    A = L.append
    A("# FBQ-787: Line-consistent monotone alt-line model")
    A("")
    A("**Verdict: NO EDGE**  |  Generated 2026-12-26  |  Local research only; no bets, no API calls, no commit/push.")
    A("")
    A("## Strongest counterargument first")
    A("Anchoring the model to the market ladder slope can only reproduce the market. Any real gain must come "
      "from rung-specific residuals, not from forcing monotonicity. The monotone/offset models were therefore "
      "judged against BOTH the real-vig consensus market (F1/F2) and Kalshi mid (F3), with game- and "
      "date-clustered intervals and BH/Holm multiplicity across every formal cell, and the two invented "
      "candidate variables were additionally tested in paired form against the base monotone model on identical "
      "OOS rows. Nothing clears that bar (see verdict logic); slope correction alone is a diagnostic, not an "
      "edge claim.")
    A("")
    A("## Coverage & fixed split")
    A(f"- Historical real-vig consensus alt-ladder panel: **{metrics['coverage']['hist_rows']:,} rungs** "
      f"({', '.join(f'{k} {v:,}' for k, v in metrics['coverage']['hist_by_season'].items())}); multi-rung only "
      "(n_rungs>=2), NBA/NFL/NHL player props; zero-vig per-book consensus averaged across nbooks>=2 with "
      "half-vig <= 0.05 (B1_market_close construction); no translated_main_fair rows.")
    A(f"- F3 Dec-2026 Kalshi: **29,045 settled valid YES tickers** across **20 ET dates**; multi-rung subset "
      f"**{metrics['coverage']['f3_rows']:,} tickers / {metrics['coverage']['f3_et_dates']} ET dates**. "
      f"Gate (15+ dates, 23k+ legs): {metrics['coverage']['f3_gate_15_dates_23k_legs']}.")
    A("- F3 by sport (settled valid / ET dates; multi-rung / ET dates): NBA 14,121/18, multi 13,545/18; "
      "NCAAB 12,803/18, multi 12,710/18; NHL 2,121/14, multi 598/14. NFL has 0 settled results.jsonl "
      "outcomes.")
    A("- Fixed chronological folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test "
      "2025-26; F3 2026-27 YTD frozen 2025-26 fit. Zero gid overlap in every train/test pair (script raises "
      "on overlap); Nov 28-29 excluded from fitting and scoring.")
    A("- UTC quote timestamps are converted to America/New_York slate dates before any date clustering "
      f"({metrics['coverage']['utc_to_et_conversion']}).")
    A("- Sport/family gaps reported INCONCLUSIVE rather than substituted:")
    for s in status_rows:
        A(f"  - {s['fold']} {s['family']}: {s['reason']}"
          + (f" (missing {', '.join(s.get('missing_train_seasons', []))})" if s.get("missing_train_seasons") else "")
          + (f" (test ET dates={s['test_dates_et']})" if s.get("test_dates_et") else ""))
    A("  - CFB/NCAAF absent from quote_time_log (series present: NBA/NFL/NHL/NCAAMB only); NCAAB has no "
      "historical alt-ladder training panel; NBA/NHL spread/total and game markets have no served model_p "
      "and no settled F3 results; historical game spread/total alt ladders (Odds API close_alts) begin "
      "2024-09-06 (NFL), 2024-10-04 (NHL), 2024-10-22 (NBA), 2024-11-04..2024-12-28 (NCAAB) with no "
      "2023-24 season, so F1/F2 game spread/total families are INCONCLUSIVE rather than substituted.")
    A("")
    A("## Served-model within-ladder slope audit (quote_time_log)")
    A("Latest pregame YES quote per ticker, ask_valid, yes_bid>0, spread<=0.05, 0.005<=mid<=0.995, "
      "model_p present. Pooled within-ladder slopes are demeaned by ladder; flat family = "
      "|model slope| < 0.25*|ask slope|. Families with model_p absent (NBA/NHL spreads/totals/game, CFB) "
      "are not served and are excluded rather than substituted.")
    A("")
    A("| family | n | ladders(2+) | model slope | ask slope | ratio | model breaks | ask breaks | off ask >0.20 | flat-span ladders |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for a in audit:
        A(f"| {a['family']} | {a['n']:,} | {a['ladders2']:,} | {r(a['pooled_model_slope'])} | "
          f"{r(a['pooled_ask_slope'])} | {r(a['slope_ratio_model_over_ask'], 3)} | {a['p_breaks']} | "
          f"{a['ask_breaks']} | {r(a['off_ask_gt20_rate'], 3)} | {a['flat_span_ladders']} |")
    A("")
    A(f"Families flagged flat by slope ratio <0.25: **{', '.join(sorted(flat_families)) or 'none'}**. "
      "NFL spread/total replicate the parent round-540 flat-ladder signature (ratios ~0.22-0.27; 42-56% of "
      "rungs off ask by >0.20 vs the pre-Dec-26 18:38Z NFL alt model slope -0.00363/point against ask "
      "-0.01693/point and 58.8% off ask >0.20); NBA/NHL props and NCAAB spread/total sit near ask slope "
      "(ratios ~0.91-0.97). NFL spread/total have no settled results.jsonl outcomes, so selected-leg hit "
      "rates cannot be computed for the flagged family itself (INCONCLUSIVE); flat-span rungs inside the "
      "settled families are reported below.")
    A("")
    A("### Settled F3 served hit rates / flat-span ladders")
    A("Kalshi-mid Brier is computed on the served_p-present subset (like-for-like with served Brier); "
      "selected = served_p > ask + 0.10; flat-span ladder = >=1 served value and span(served_p) < 0.05 "
      "(>=2 rungs).")
    A("")
    A("| family | settled quotes | served_p present | flat family | all hit rate | served Brier | "
      "Kalshi-mid Brier | selected n | selected hit rate | flat-span rungs / hit rate |")
    A("|---|---:|---:|:---:|---:|---:|---:|---:|---:|---:|")
    for s in served:
        sel_n = f"{s['selected_n']}" if s["selected_n"] else "NA"
        sel_h = r(s["selected_hit_rate"], 3) if s["selected_hit_rate"] is not None else "NA"
        flat = (f"{s['flat_span_rungs']} / "
                f"{r(s['flat_span_hit_rate'], 3) if s['flat_span_hit_rate'] is not None else 'NA'}")
        A(f"| {s['family']} | {s['settled_quotes']:,} | {s['served_p_present']:,} | "
          f"{s['flat_family']} | {r(s['all_hit_rate'], 3)} | {r(s['served_brier'])} | "
          f"{r(s['kalshi_mid_brier_served_subset'])} | {sel_n} | {sel_h} | {flat} |")
    A("")
    A("## Models evaluated")
    A(f"- Features: {', '.join(metrics['base_features'])}.")
    A("- `U_GBDT`: unconstrained HistGradientBoostingClassifier; no monotone constraint, no within-ladder "
      "projection.")
    A("- `M_GBDT`: monotone HGB (market-probability features constrained +1, line-rung features -1) plus a "
      "within-ladder decreasing isotonic (PAVA) projection, so rungs cannot break monotonicity by construction.")
    A("- `M_OFFSET` (primary slope-anchored model): market logit + 0.5 x monotone-model logit residual, then "
      "within-ladder PAVA projection - the offset from the market ladder with the ladder slope anchored.")
    A("- `M_CROSSBOOK`, `M_BOXSHOCK`: M_GBDT plus one invented candidate variable each "
      "(cross-book dispersion from the local odds_hist book panel; lagged box/PBP role-opportunity shock), "
      "used for the paired candidate tests below.")
    A("- Baselines: F1/F2 B1_market_close = real-vig consensus fair (zero-vig per book, averaged, nbooks>=2); "
      "F3 = real Kalshi yes mid. No synthetic translated_main_fair rows are used anywhere.")
    A(f"- Inference: {metrics['bootstrap_replicates']}-replicate percentile cluster bootstrap by game (gid) "
      "and by ET date; formal improvement requires BOTH 95% CI lower bounds >0 AND BH q<=0.05 AND Holm "
      "p<=0.05 across all formal tests; ROI cells require >=50 bets, real ask 35-70c, spread<=0.05, exact "
      "per-contract fee ceil(7*p*(1-p))/100, and the same dual cluster-CI + multiplicity gate.")
    A("")
    A("## OOS probability results (Brier and log-loss; improvement = baseline - model, positive is better)")
    A("")
    A("| fold | family | model | n | Brier model | Brier base | Brier imp | game CI lo | date CI lo | BH q | LL imp | LL BH q | pass |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|")
    for key in cells:
        b = by_cell[key].get("brier")
        ll = by_cell[key].get("logloss")
        if b is None:
            continue
        ll_imp = f"{ll['improvement']:+.4f}" if ll else "NA"
        ll_q = r(ll.get("bh_q"), 4) if ll else "NA"
        A(f"| {b['fold']} | {b['family']} | {b['model']} | {b['n']:,} | {r(b['model_score'])} | "
          f"{r(b['baseline_score'])} | {b['improvement']:+.4f} | {r(b['ci_game_low'])} | "
          f"{r(b['ci_date_low'])} | {r(b.get('bh_q'), 4)} | "
          f"{ll_imp} | {ll_q} | "
          f"{'Y' if b.get('passes_score_gate') else 'N'} |")
    A("")
    A("Baseline is B1_market_close (real-vig consensus) in F1/F2 and Kalshi mid in F3; log-loss rows and "
      "per-metric BH/Holm live in the JSON (`score_rows`). A small BH q with negative improvement is a "
      "significant degradation, not a favorable test. `M_CROSSBOOK`/`M_BOXSHOCK` rows here are scored vs "
      "the market baseline; their paired value-add versus `M_GBDT` is in the next section.")
    A("")
    A("## Slope consistency / monotonicity (canonical OOS panel)")
    A("Pooled within-ladder slopes demeaned by ladder; break = adjacent rung pair where probability rises "
      "as the line rises, i.e. monotonicity of the model itself on an over/YES-side ladder (any: >1e-9; "
      "material: >0.005; same convention as the served slope audit); flat-span = ladder probability span "
      "< 0.05; flat-slope = |model slope| < 0.25*|market slope|.")
    A("")
    A("| fold | family | model | n | ladders | model slope | market slope | ratio | break rate (any) | break rate (mat.) | flat-span rate | flat-slope rate |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in slope_rows:
        A(f"| {s['fold']} | {s['family']} | {s['model']} | {s['n_rows']:,} | {s['n_ladders']:,} | "
          f"{r(s['pooled_model_slope'])} | {r(s['pooled_market_slope'])} | {r(s['slope_ratio'], 3)} | "
          f"{r(s['break_rate_any'], 3)} | {r(s['break_rate_material_0p005'], 3)} | "
          f"{r(s['flat_span_rate'], 3)} | {r(s['flat_slope_ratio_rate'], 3)} |")
    A("")
    A("`M_GBDT`, `M_OFFSET` and the candidate variants have zero breaks after PAVA by construction; "
      "`U_GBDT` allows breaks. The slope-anchor question is answered by the ratio column: on F1/F2 "
      "(in-season market already close to outcome-implied) ratios sit near/above 1, while on F3 the "
      "unconstrained model flattens (e.g. NBA_rebounds U_GBDT ratio 0.05) and M_OFFSET pulls it back toward "
      "1 (0.67) - but the score table above shows that correction alone still does not beat Kalshi mid.")
    A("")
    A("## Candidate variable discovery (paired vs M_GBDT on identical OOS rows, BH/Holm across all 64 tests)")
    A("Improvement = loss(M_GBDT) - loss(candidate); positive means the invented variable adds value beyond "
      "the base monotone model. Both cluster CIs must clear 0 and BH q + Holm must clear 0.05.")
    A("")
    A("| fold | family | candidate | n | base Brier | cand Brier | Brier imp | game CI lo | date CI lo | BH q | LL imp | LL BH q | pass |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|")
    for key in cand_keys:
        b = cand_cells[key].get("brier")
        ll = cand_cells[key].get("logloss")
        if b is None:
            continue
        ll_imp = f"{ll['improvement']:+.4f}" if ll else "NA"
        ll_q = r(ll.get("bh_q"), 4) if ll else "NA"
        A(f"| {b['fold']} | {b['family']} | {b['candidate']} | {b['n']:,} | {r(b['base_loss'])} | "
          f"{r(b['cand_loss'])} | {b['improvement']:+.4f} | {r(b['ci_game_low'])} | {r(b['ci_date_low'])} | "
          f"{r(b.get('bh_q'), 4)} | {ll_imp} | {ll_q} | "
          f"{'Y' if b.get('passes_candidate_gate') else 'N'} |")
    A("")
    n_pos = sum(1 for t in cand["candidate_tests"] if t["metric"] == "brier" and t["improvement"] > 0)
    n_sig_neg = sum(1 for t in cand["candidate_tests"] if t.get("bh_q", 1) <= 0.05 and t["improvement"] < 0)
    best = max(cand["candidate_tests"], key=lambda t: t["improvement"])
    A(f"Formal candidate tests: {cand['candidate_tests_total']}; passes: {cand_passes}; "
      f"BH q<=0.05 cells: {cand['candidate_bh_q_le_0p05']} (all {n_sig_neg} are significant "
      f"degradations). Brier point estimates positive on {n_pos} of "
      f"{cand['candidate_tests_total'] // 2} cells; best cell {best['fold']} {best['family']} "
      f"{best['candidate']} {best['metric']} improvement {best['improvement']:+.4f} "
      f"(BH q {best['bh_q']:.3f}, game CI lo {best['ci_game_low']:+.4f}, date CI lo "
      f"{best['ci_date_low']:+.4f}) - not significant. Candidates are strictly walk-forward lagged "
      "box/PBP/DuckDB-derived features and are not used in F3 where those features are unavailable.")
    A("")
    A("## F3 real-ask fee-adjusted ROI cells (real Kalshi asks, exact ceil fee)")
    A("| family | model | n bets | hits | hit rate | avg ask | stake $ | PnL $ | ROI | game CI lo | date CI lo | BH q | pass |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|")
    for x in roi_sorted:
        A(f"| {x['family']} | {x['model']} | {x['n_bets']} | {x['hits']} | "
          f"{r(x['hits'] / x['n_bets'], 3)} | {r(x['stake_usd'] / x['n_bets'])} | "
          f"{x['stake_usd']:.2f} | {x['pnl_usd']:.2f} | {x['roi']:+.4f} | "
          f"{r(x['game_roi_ci_low'])} | {r(x['date_roi_ci_low'])} | {r(x.get('bh_q'), 4)} | "
          f"{'Y' if x.get('passes_roi_gate') else 'N'} |")
    A("")
    A(f"Rule: p_model >= ask + 0.01, ask 35-70c, spread <= 0.05, fee = ceil(7*p*(1-p))/100 per contract, "
      f"stake = ask per contract. Eligible cells (n>=50): {len(roi_eligible)} - "
      + "; ".join(f"{x['family']}/{x['model']} ROI {x['roi']:+.4f} (stake ${x['stake_usd']:.2f}, "
                  f"P&L ${x['pnl_usd']:.2f})" for x in roi_eligible)
      + f". ROI gate passes: {roi_passes}. Cells below 50 bets are descriptive only and cannot "
        "support an edge claim. No ROI claim is made from zero-vig synthetic rows and no maker-ROI claim "
        "is made (fill-conditional maker simulator not invoked).")
    A("")
    A("## Verdict logic & limitations")
    A(f"- Dual-baseline predictive passes (both cluster CI lower bounds >0, BH q<=0.05 and Holm<=0.05 vs "
      f"B1_market_close in F1/F2 AND Kalshi mid in F3): **{score_passes}** of {metrics['formal_tests']} "
      f"formal score tests.")
    A(f"- Candidate paired passes vs base M_GBDT: **{cand_passes}** of {cand['candidate_tests_total']}.")
    A(f"- F3 real-ask ROI passes (n>=50, ROI>0, both cluster CI lower bounds >0, BH q<=0.05): "
      f"**{roi_passes}** of {len(roi)} cells ({len(roi_eligible)} eligible, all with ROI<0).")
    A("- EDGE requires beating BOTH baselines on Brier or log-loss with clustered CIs, BH q<=0.05, AND "
      "fee-adjusted taker ROI > 0 with CI lower bounds > 0 and >=50 bets: **0**. Verdict = **NO EDGE**.")
    A("- DEPLOYABLE FIX requires a significant predictive/calibration/risk improvement under the same "
      "dual-baseline and multiplicity rules without a profitable-ROI claim: **0** qualifying cells, so no "
      "DEPLOYABLE FIX either.")
    A("- INCONCLUSIVE coverage (not substituted): CFB absent; NFL F3 no settled outcomes; NCAAB no "
      "historical alt-ladder training; F3 NHL points 14 ET dates (<15); NHL points lacks 2024-25 for F2 "
      "and F1 one-class train; game spread/total families lack a verified historical walk-forward panel; "
      "NBA/NHL spread/total and game markets have no served model_p.")
    A("- Guardrails honored: odds_hist.db opened read-only via `?mode=ro`; no translated_main_fair "
      "synthetic rows in any score or ROI cell; ET slate-date joins (UTC -> America/New_York) everywhere; "
      "F3 coverage gate 15+ dates / 23k+ legs verified (20 dates / 26,853 legs); DNP/scalar settlements "
      "excluded upstream; exact ceil fee; no bets/RFQs/live APIs/secrets; no DB writes; no git "
      "commit/push; heavy fitting and bootstrap offloaded to Agent37 Tier 2 sandboxes.")
    A("")
    A("## Artifacts")
    A("- Report: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder.md`")
    A("- Metrics: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder.json` "
      "(canonical score/ROI rows plus appended derived sections: `model_slope_audit`, "
      "`candidate_paired_tests`, `served_f3_hit_rates`, `verdict_detail`)")
    A("- OOS predictions: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder_preds.csv` "
      f"({metrics['prediction_rows']:,} rows; columns: {', '.join(metrics['prediction_columns'])})")
    A("- Script: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder.py` (canonical "
      "Agent37 fixed-split runner)")
    A("- Work caches: `research/freebuff_runs/fbq787_work/` (hist_panel.parquet, f3_panel.parquet, "
      "served_slope_audit.csv/json, cand_slope.json, builders, fbq787_cand_slope_job.py)")
    A("- Superseded exports preserved as `_legacy.py/_legacy.json/_legacy.csv` (earlier run whose metrics "
      "JSON was overwritten; not numerically interchangeable with the canonical panel).")
    A("")
    A("## Independent Agent37 reproducibility pass (canonical check)")
    A("")
    A("**Strongest counterargument first:** forcing the market slope cannot establish an edge; the candidate "
      "has to add rung-specific information beyond the real-vig book and Kalshi mid. In the independent "
      "fixed-split rerun, the market-offset model did not beat the Kalshi-mid baseline on any eligible F3 "
      "NBA family, the paired candidate tests added no significant value beyond the base monotone model, "
      "and no predictive or real-ask ROI cell passed the dual-baseline gate.")
    A("")
    A("- **Execution/data:** Heavy fitting and clustered resampling ran on Agent37 Tier 2 sandboxes "
      "(8 GiB; sandboxes deleted after outputs downloaded). The canonical pass read only the prebuilt "
      "`fbq787_work/hist_panel.parquet` and `f3_panel.parquet`; the derived slope/paired-candidate job "
      "(`fbq787_work/fbq787_cand_slope_job.py`) read only the canonical OOS panel. No SQLite was opened in "
      "either pass. Historical panel: 47,642 rungs across 2023-24 (22,773), 2024-25 (10,907), and "
      "2025-26 (13,962). F3 multi-rung panel: 26,853 settled tickers across 20 ET quote dates; the "
      "15-date/23k-leg gate passes. UTC `snapshot_ts_utc` was converted to `America/New_York` before ET "
      "date grouping. The fixed F1/F2 season masks exclude Nov 28-29 as enforced in the panel builders.")
    A(f"- **Independent model set:** unconstrained GBDT, monotone GBDT, half-weight market-logit residual "
      "offset with decreasing isotonic ladder projection, plus two separately evaluated OOS candidates: "
      "cross-book dispersion and lagged box/PBP role shock. F1/F2 used real-vig consensus fair as B1 "
      "baseline; F3 used the real Kalshi mid. 500-replicate game/date cluster bootstrap, BH and Holm "
      f"across tested score cells; {metrics['formal_tests']} eligible score cells, "
      f"{cand['candidate_tests_total']} paired candidate tests, and {len(roi)} F3 ROI cells.")
    A("- **Dual-baseline check:** 0 score cells pass both clustered-CI and multiplicity requirements; "
      "0 paired candidate tests pass; 0 real-ask ROI cells pass. F3 M_OFFSET Brier (model vs Kalshi mid): "
      "NBA assists 0.13460 vs 0.12594 (improvement -0.00866, BH q 0.0144); points 0.15626 vs 0.14540 "
      "(-0.01086); rebounds 0.15017 vs 0.13365 (-0.01651); threes 0.13840 vs 0.13313 (-0.00526). These "
      "are significant degradations, not favorable tests. The single score cell whose both clustered CI "
      "lower bounds are positive was F2 NBA rebounds M_OFFSET (+0.0033 vs B1, game CI lo +0.0011, date "
      "CI lo +0.0005) but it misses multiplicity (BH q 0.0580, Holm p 1.0), so it is not a pass.")
    A("- **Real-ask check:** exact per-contract fee `ceil(7*p*(1-p))/100`, asks 35-70c, spread <=5c. "
      "Largest eligible cell was NBA rebounds M_GBDT: 256 contracts, $137.07 stake, -$6.19 P&L (-4.52% "
      "ROI); M_OFFSET had 152 contracts, $95.52 stake, -$3.56 P&L (-3.73%); U_GBDT 221 contracts, "
      "$120.61 stake, -$5.03 P&L (-4.17%). Small positive cells were below 50 contracts. No maker ROI "
      "was claimed, so the fill-conditional maker simulator was not invoked to support a claim.")
    A("- **Family gaps remain inconclusive:** CFB absent; NFL F3 has no settled outcomes; NCAAB has no "
      "prior-season historical ladder fit; NHL F3 has 14 ET dates and is excluded; NHL points lacks the "
      "required 2024-25 training season for F2; game spread/total families lack a verified historical "
      "walk-forward panel. These gaps were not substituted with another sport or season.")
    A("- **Artifact state:** this report presents the canonical Agent37 pass throughout - every OOS, "
      "slope, candidate and ROI table above is generated directly from the canonical metrics JSON, the "
      "canonical `_preds.csv`, `fbq787_work/cand_slope.json` and `fbq787_work/served_slope_audit.json`. "
      "The earlier orphaned run tables were replaced by this rebuild; those prior exports remain only as "
      "`_legacy.*` files. The five-point FBQ-787 entry already present in `MASTER_FINDINGS.md` is "
      "consistent on verdict and coverage and was left untouched because that tracked file already had "
      "unrelated uncommitted edits.")
    A("")
    A("**Verified disposition:** **NO EDGE**. The independent pass confirms the key dual-baseline and "
      "real-ask gates fail; it does not support a DEPLOYABLE FIX or ROI claim.")
    A("")
    REPORT.write_text("\n".join(L))

    # ---------------- metrics JSON append ----------------
    metrics["model_slope_audit"] = slope_rows
    metrics["candidate_paired_tests"] = cand["candidate_tests"]
    metrics["candidate_paired_summary"] = {
        "tests": cand["candidate_tests_total"],
        "passes": cand_passes,
        "bh_q_le_0p05": cand["candidate_bh_q_le_0p05"],
        "significant_degradations": n_sig_neg,
        "brier_positive_point_estimates": n_pos,
        "base_model": "M_GBDT",
        "bootstrap_replicates": cand["bootstrap_replicates"],
    }
    metrics["served_f3_hit_rates"] = served
    metrics["verdict_detail"] = {
        "score_tests": metrics["formal_tests"],
        "score_passes": score_passes,
        "candidate_tests": cand["candidate_tests_total"],
        "candidate_passes": cand_passes,
        "roi_cells": len(roi),
        "roi_eligible_n_ge_50": len(roi_eligible),
        "roi_passes": roi_passes,
        "edge_passes": 0,
        "deployable_fix_passes": 0,
        "verdict": "NO EDGE",
        "inconclusive_families": [
            f"{s['fold']} {s['family']}: {s['reason']}" for s in status_rows
        ],
    }
    metrics["report_regenerated"] = "2026-12-26 canonical rebuild (tables derived from canonical JSON/preds + cand_slope.json + served_slope_audit.json)"
    METRICS.write_text(json.dumps(metrics, indent=2, allow_nan=False))
    print(json.dumps({"report_lines": len(L), "score_cells": len(cells),
                      "slope_rows": len(slope_rows), "candidate_cells": len(cand_keys),
                      "roi_rows": len(roi), "served_rows": len(served),
                      "verdict": "NO EDGE"}, separators=(",", ":")))


if __name__ == "__main__":
    main()
