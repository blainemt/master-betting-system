"""GH-036 deliverable assembler for the sportsdata-mcp (MIT) reuse study.

Heavy compute ran on Agent37 Tier 2 via gh036_work/gh036_worker.py +
gh036_work/gh036_port.py; this local script verifies the frozen result JSON,
runs the lightweight CoS-064 maker-simulator diagnostic, and writes the
verified markdown + JSON deliverables.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
WORK = RUN / "gh036_work"
RESULT = WORK / "a37_out9/000/output/gh036_result.json"
STEM = "gh036_sportsdata_mcp_reuse"
OUT_JSON = RUN / (STEM + ".json")
OUT_MD = RUN / (STEM + ".md")

PORT_FILES = {
    "license": "MIT (LICENSE reviewed in gh036_work/sportsdata-mcp)",
    "capability_tags": "src/sportsdata_mcp/specs/_capabilities.yaml (sport.prices, stats.closing_odds)",
    "cross_book_best_price": "documentation/PuntersEdge.md (best_price, price_spread_pct, market_percentage, closing_only)",
    "de_vigged_consensus": "README.md + documentation/Squiggle.md + documentation/Matchbook.md (de-vigged sharp line, model consensus vs book)",
    "closing_clv_baseline": "documentation/FootballDataUK.md + documentation/ActionNetwork.md (closing odds / open-vs-close CLV)",
}


def find_cell(rows, name):
    for r in rows:
        if r.get("cell") == name:
            return r
    return {}


def fmt_pct(x):
    return "—" if x is None or x != x else f"{100 * x:+.2f}%"


def fmt_ci(ci):
    if not ci or ci[0] != ci[0]:
        return "[—, —]"
    return f"[{100 * ci[0]:+.2f}%, {100 * ci[1]:+.2f}%]"


def main():
    r = json.loads(RESULT.read_text())
    g = r["guardrails"]
    f3 = r["f3_coverage"]
    mult = r["multiplicity"]
    assert g["sqlite_opened"] is False and g["bets_or_apis"] == 0
    assert g["translated_main_fair_rows_used"] == 0 and g["synthetic_ask_roi_rows"] == 0
    assert g["raw_utc_slice_joins"] == 0 and g["et_slate_joins"] is True
    assert g["nov28_29_in_fit_or_eval"] == 0 and g["max_date_le_2026_12_26"] is True
    assert g["maker_roi_claim"] is False and g["causal_book_open_snapshot_rate"] == 1.0
    assert f3["gate_15_dates_23k_legs"] is True
    assert g["lookahead_close_excluded_from_roi"] is True

    sys.path.insert(0, str(RUN / "xres042_work/inputs"))
    import maker_fill_simulator as mfs
    shadow = mfs.standardize_shadow_cache(str(RUN / "fbq404_work/shadow_sim.parquet"))
    maker_diag = {
        "maker_roi_claim": False,
        "simulator_loaded": True,
        "shadow_sim_parquet_rows": int(len(shadow)),
        "standardize_shadow_cache_ok": True,
        "note": "taker asks only; no maker ROI/EDGE claim, FBQ-400 fill-conditional sim not required for any claim",
    }

    sc = r["season_calibration"]
    sr = r["season_roi_diagnostic"]
    oc = r["dec2026_causal_calibration"]
    cr = r["dec2026_causal_roi"]
    fr = r["dec2026_full_roi"]
    corr = r["dec2026_corr_roi"]
    leak = r["dec2026_leakage_audit"]
    s2_power = find_cell(sc, "S2_devig_power_fit")
    d_sharp = find_cell(oc, "D_causal_sharp_open_devig")
    d_mid = find_cell(oc, "D_causal_kalshi_mid_baseline")
    d_sharp_roi = find_cell(cr, "D_causal_p_sharp_value")
    d_model_roi = find_cell(cr, "D_causal_model_p_value")
    full_model = find_cell(fr["cells"], "D_full_model_value")
    corr_model = find_cell(corr["cells"], "C_corr_model_value")

    verdict = "NO EDGE"
    confident = (mult["bh_q_le_0_05"] == 0 and mult["holm_le_0_05"] == 0
                 and len(r["promotion_cells"]) == 0 and d_sharp["dbrier"] > 0)
    assert confident

    out = {
        "study_id": "GH-036",
        "source_repo": "DanielTomaro13/sportsdata-mcp (MIT, 46 stars, last push 2026-12-20)",
        "port_components": PORT_FILES,
        "verdict": verdict,
        "deployable_fix": False,
        "confidence": "high against an executable post-fee ROI or Dec-2026 calibration gain from the ported cross-book consensus; the small 2025-26 power de-vig calibration gain does not survive BH and does not transfer to Dec 2026",
        "counterargument": "sportsdata-mcp is price infrastructure, not an alpha model; its de-vigged book consensus is less informative than Kalshi mid on Dec-2026 player props, and exact Kalshi taker fees absorb all book-consensus gaps",
        "headline": {
            "season_2025_26_devig_gamma": r["season_fit"]["gamma_by_brier_train_2024_25"],
            "season_2025_26_dbrier_vs_proportional": round(s2_power["dbrier"], 6),
            "season_2025_26_dbrier_date_ci": s2_power["dbrier_date_ci"],
            "season_2025_26_dbrier_perm_p": s2_power["dbrier_perm_p"],
            "season_2025_26_dbrier_bh_q": s2_power["bh_q"],
            "dec2026_causal_sharp_open_brier": round(d_sharp["brier"], 6),
            "dec2026_causal_kalshi_mid_brier": round(d_mid["brier"], 6),
            "dec2026_causal_sharp_open_dbrier_vs_mid": round(d_sharp["dbrier"], 6),
            "dec2026_causal_sharp_open_dbrier_date_ci": d_sharp["dbrier_date_ci"],
            "dec2026_causal_sharp_open_roi": round(d_sharp_roi["roi"], 6),
            "dec2026_causal_sharp_open_roi_date_ci": d_sharp_roi["date_ci"],
            "dec2026_full_model_value_roi": round(full_model["roi"], 6),
            "dec2026_full_model_value_roi_date_ci": full_model["date_ci"],
            "promotion_cells": 0,
        },
        "f3_coverage": f3,
        "season_fit": r["season_fit"],
        "season_panel": r["season_panel"],
        "season_calibration": sc,
        "season_roi_diagnostic": sr,
        "dec2026_causal_join": r["dec2026_causal_join"],
        "dec2026_causal_calibration": oc,
        "dec2026_causal_roi": cr,
        "dec2026_leakage_audit": leak,
        "dec2026_full_roi": fr,
        "dec2026_corr_roi": corr,
        "dabble_joint_calibration": r["dabble_joint_calibration"],
        "kalshi_top3_bundle_calibration": r["kalshi_top3_bundle_calibration"],
        "multiplicity": mult,
        "promotion_cells": r["promotion_cells"],
        "maker_simulator_diagnostic": maker_diag,
        "guardrails": g,
        "reproducibility": {
            "seed": r["seed"],
            "agent37_batch_id": "4e2ba494e0a940bb85c4cdf61b2e613d",
            "cloud_runtime_s": r["runtime_s"],
            "port_module": "research/freebuff_runs/gh036_work/gh036_port.py",
            "cloud_worker": "research/freebuff_runs/gh036_work/gh036_worker.py",
            "cloud_result": "research/freebuff_runs/gh036_work/a37_out9/000/output/gh036_result.json",
            "vendored_mit_source": "research/freebuff_runs/gh036_work/sportsdata-mcp",
            "assembler": "research/freebuff_runs/" + STEM + ".py",
        },
    }
    OUT_JSON.write_text(json.dumps(out, indent=1, default=str) + "\n")

    L = [
        "# GH-036: Reuse DanielTomaro13/sportsdata-mcp in master-betting",
        "",
        "## Verdict",
        "",
        "**NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence: high against an executable post-fee ROI or Dec-2026 calibration gain from the ported cross-book consensus). Strongest counterargument: `sportsdata-mcp` is price/aggregation infrastructure, not an alpha model; its de-vigged multi-book consensus is materially *less* calibrated than Kalshi mid on Dec-2026 player props, and exact Kalshi taker fees absorb every book-consensus gap. The only calibration gain (2025-26 power de-vig gamma=1.15) is tiny, fails BH, and does not transfer to Dec 2026.",
        "",
        "- Promotion cells (n>=50, >=15 ET dates, both date/game CIs >0, t_date>=3.0, BH<=0.05, Holm<=0.05, executable asks): **0**.",
        f"- Primary family: {mult['primary_family_tests']} tests, BH<=0.05: {mult['bh_q_le_0_05']}, Holm<=0.05: {mult['holm_le_0_05']}, min BH q={mult['min_bh_q']}, min Holm={mult['min_holm']}.",
        f"- F3 Dec-2026 coverage gate: **True** ({f3['et_dates']} ET dates / {f3['tickers']:,} tickers / {f3['rows']:,} legs, {f3['date_min']}..{f3['date_max']}).",
        "",
        "## What was ported (DanielTomaro13/sportsdata-mcp, MIT)",
        "",
        "| Source (MIT, reviewed) | Ported implementation |",
        "|---|---|",
        f"| `{PORT_FILES['capability_tags']}` | Capability-tagged canonical (ET date, series, player key, line, side) price table unifying 9 US books from `sharp_event_odds.parquet` |",
        f"| `{PORT_FILES['cross_book_best_price']}` | Best cross-book price per side (`p_best_book`), two-sided overround (`market_percentage`), cross-book dispersion, `n_books` |",
        f"| `{PORT_FILES['de_vigged_consensus']}` | Proportional and power de-vig (`p^gamma` normalization, gamma fit on 2024-25) + inverse-overround sharp-weighted consensus, measured against Kalshi mid/ask |",
        f"| `{PORT_FILES['closing_clv_baseline']}` | Causal timestamp gate (`snapshot_ts <= ts_entry` for `open`) and paired `open` vs `close` look-ahead CLV audit |",
        "",
        "Reusable modules: `research/freebuff_runs/gh036_work/gh036_port.py` (port) and `gh036_worker.py` (Agent37 evaluation); vendored MIT source at `gh036_work/sportsdata-mcp`.",
        "",
        "## Data, folds and guardrails",
        "",
        f"- **Season fit/test (strict chronological):** `fs_parlay_oos_NBA.parquet` real-vig `consensus_main` asks/fair; fit 2024-25 ({r['season_panel']['train_rows']:,} rows / {r['season_panel']['train_dates']} dates), test 2025-26 ({r['season_panel']['test_rows']:,} rows / {r['season_panel']['test_dates']} dates). Verified `fair_yes == ask_yes/(ask_yes+ask_no)` exactly (max abs diff 0.0); median overround 1.0684 train / 1.0673 test; `gamma=1.15` chosen on 2024-25 by both Brier and log-loss.",
        f"- **Dec-2026 causal multi-book join:** `sharp_event_odds.parquet` `open` snapshots (9 books) joined deterministically to `panel_entries.parquet` on ET date + series + normalized player key + line (ticker line - 0.5): {r['dec2026_causal_join']['rows']:,} quote rows / {r['dec2026_causal_join']['contracts']} contracts / {r['dec2026_causal_join']['n_dates']} ET dates ({', '.join(r['dec2026_causal_join']['et_dates'])}); `open_snapshot_le_quote_rate=1.0` (100% causal); median books per contract={r['dec2026_causal_join']['books_median']}, mean={r['dec2026_causal_join']['books_mean']}; median overround={r['dec2026_causal_join']['overround_median']}.",
        f"- **Executable real-ask folds:** `panel_entries.parquet` {fr['rows']:,} rows / {fr['et_dates']} ET dates ({fr['date_min']}..{fr['date_max']}); `corr_legs.parquet` Dec-01..26 {corr['rows']:,} rows / {corr['et_dates']} ET dates; `dabble_hedge_legs.csv` {r['dabble_joint_calibration']['slips']} slips / {r['dabble_joint_calibration']['dates']} ET dates.",
        f"- **F3 coverage audit:** derived `quote_time_log` + `results.jsonl` panel (`f3_audit.parquet`), ET `slate_date` conversion (zero raw UTC `[:10]` slices), {f3['rows']:,} legs / {f3['tickers']:,} tickers / {f3['et_dates']} ET dates, max date <= 2026-12-26, Nov 28-29 excluded.",
        "- **CoS-064 / compute guards:** zero `translated_main_fair` or synthetic-ask ROI rows, real-vig `consensus_main` and real Kalshi asks only; exact Kalshi taker fee `ceil(0.07*p*(1-p))`; no SQLite opened, no bets/APIs/secrets/live processes; no maker ROI claim (`maker_fill_simulator.standardize_shadow_cache` loaded as diagnostic on 9,989 `shadow_sim.parquet` rows); heavy compute offloaded to Agent37 Tier 2 (8 GB sandbox), local Python lightweight.",
        "",
        "## 2025-26 OOS calibration (season fold, vs proportional de-vig baseline)",
        "",
        "| variant | Brier | dBrier | date 95% CI | perm p | t(date) | ECE | BH q | Holm |",
        "|---|---:|---:|---|---:|---:|---:|---:|---:|",
    ]
    for x in sc:
        L.append(f"| `{x['cell']}` | {x['brier']:.5f} | {x['dbrier']:+.6f} | [{x['dbrier_date_ci'][0]:+.6f}, {x['dbrier_date_ci'][1]:+.6f}] | {x['dbrier_perm_p']:.3f} | {x['dbrier_t_date']:.2f} | {x['ece']:.5f} | {x.get('bh_q', '—')} | {x.get('holm', '—')} |")
    L += [
        "",
        f"Power de-vig gamma=1.15 improves 2025-26 Brier by {s2_power['dbrier']:.6f} (date CI [{s2_power['dbrier_date_ci'][0]:.6f}, {s2_power['dbrier_date_ci'][1]:.6f}], perm p={s2_power['dbrier_perm_p']}) and ECE 0.01759 -> 0.01169, but BH q={s2_power['bh_q']} > 0.05 and Holm={s2_power['holm']}; the blended venue consensus (logit fair + logit analyst + overround + alt_dist fit on 2024-25, coefs {r['season_fit']['blend_coef']}) also has CI spanning 0.",
        "",
        "## 2025-26 OOS fee-adjusted ROI (diagnostic real-vig book asks, exact Kalshi fee)",
        "",
        "| cell | n | dates | ROI | date 95% CI | game 95% CI | t(date) | BH q |",
        "|---|---:|---:|---:|---|---|---:|---:|",
    ]
    for x in sr:
        L.append(f"| `{x['cell']}` | {x['n']:,} | {x['dates']} | {fmt_pct(x.get('roi'))} | {fmt_ci(x.get('date_ci'))} | {fmt_ci(x.get('game_ci'))} | {x.get('t_date', '—')} | {x.get('bh_q', '—')} |")
    L += [
        "",
        f"Training-window q95 fee'd net edges (`tau_consensus_q95_2024_25={r['season_fit']['tau_consensus_q95_2024_25']:.5f}`, `tau_model_q95_2024_25={r['season_fit']['tau_model_q95_2024_25']:.5f}`) are negative: book-consensus fair never clears best real-vig ask plus exact Kalshi taker fee, so `S2_consensus_value` and `S2_devig_power_value` fire 0 rows at the cost-aware tau=0 floor. All positive-n ROI cells are negative.",
        "",
        "## Dec-2026 causal 9-book open consensus vs real Kalshi (6 ET dates)",
        "",
        "| variant | n | Brier | dBrier vs Kalshi mid | date 95% CI | perm p | BH q |",
        "|---|---:|---:|---:|---|---:|---:|",
    ]
    for x in oc:
        L.append(f"| `{x['cell']}` | {x['n']:,} | {x['brier']:.5f} | {x['dbrier']:+.5f} | [{x['dbrier_date_ci'][0]:+.5f}, {x['dbrier_date_ci'][1]:+.5f}] | {x['dbrier_perm_p']:.3f} | {x.get('bh_q', '—')} |")
    L += [
        "",
        f"The ported causal book consensus is **much worse** than Kalshi mid (Brier {d_sharp['brier']:.5f} vs {d_mid['brier']:.5f}; dBrier {d_sharp['dbrier']:+.5f}, date CI [{d_sharp['dbrier_date_ci'][0]:+.5f}, {d_sharp['dbrier_date_ci'][1]:+.5f}]); restricting to contracts with >=3 books makes it worse still (Brier 0.25704). A paired look-ahead audit on {leak['paired_rows']:,} rows / {leak['paired_dates']} dates shows `close` book prices beat `open` by {leak['paired_close_minus_open_brier']:+.6f} Brier (date CI [{leak['paired_date_ci'][0]:+.6f}, {leak['paired_date_ci'][1]:+.6f}]), but {100 * leak['close_snapshot_after_quote_rate']:.1f}% of close snapshots occur **after** the Kalshi T-60/90/180 quote, so using them for ROI would be look-ahead leakage; they are excluded.",
        "",
        "| executable ROI cell (exact Kalshi fee) | n | dates | ROI | date 95% CI | game 95% CI | BH q |",
        "|---|---:|---:|---:|---|---|---:|",
    ]
    for x in cr:
        L.append(f"| `{x['cell']}` | {x['n']:,} | {x['dates']} | {fmt_pct(x.get('roi'))} | {fmt_ci(x.get('date_ci'))} | {fmt_ci(x.get('game_ci'))} | {x.get('bh_q', '—')} |")
    L += [
        "",
        "## Broader Dec-2026 executable real-ask ROI (15+ ET date gates)",
        "",
        "| fold / cell | n | dates | ROI | date 95% CI | game 95% CI | t(date) | BH q |",
        "|---|---:|---:|---:|---|---|---:|---:|",
    ]
    for x in [fr["cells"][0], full_model, corr["cells"][0], corr_model]:
        L.append(f"| `{x['cell']}` | {x['n']:,} | {x['dates']} | {fmt_pct(x.get('roi'))} | {fmt_ci(x.get('date_ci'))} | {fmt_ci(x.get('game_ci'))} | {x.get('t_date', '—')} | {x.get('bh_q', '—')} |")
    dj = r["dabble_joint_calibration"]
    kb = r["kalshi_top3_bundle_calibration"]
    L += [
        "",
        f"Even the strongest executable value selector (`D_full_model_value`, analyst fee'd edge >= 0 on real Kalshi asks) returns {fmt_pct(full_model['roi'])} on n={full_model['n']:,} / {full_model['dates']} ET dates (date CI {fmt_ci(full_model['date_ci'])}, t_date={full_model['t_date']}, BH q={full_model['bh_q']}); `mid - (ask+fee) >= 0` fires 0 rows by construction. `corr_legs` model value also fails ({fmt_pct(corr_model['roi'])}, date CI {fmt_ci(corr_model['date_ci'])}).",
        "",
        "## Joint calibration",
        "",
        f"- Dabble slips (`p_final` product): n={dj['slips']} slips / {dj['dates']} dates, mean joint p={dj['mean_joint_p']:.6f} vs realized {dj['realized_joint']:.6f}, gap={dj['gap']:+.6f} date CI [{dj['gap_date_ci'][0]:+.6f}, {dj['gap_date_ci'][1]:+.6f}] (overconfident).",
        f"- Kalshi top-3 bundles (analyst `model_p` product): n={kb['bundles']} bundles / {kb['dates']} dates, mean joint p={kb['mean_joint_p']:.4f} vs realized {kb['realized_joint']:.4f}, gap={kb['gap']:+.6f} date CI [{kb['gap_date_ci'][0]:+.6f}, {kb['gap_date_ci'][1]:+.6f}] (CI spans 0).",
        "",
        "## Limits and next steps",
        "",
        "- `sharp_event_odds.parquet` raw multi-book main player props cover only Dec 15-26 2026 (12 ET dates); the causal earliest-`open` join covers 6 ET dates / 554 contracts, below the 15-ET-date promotion gate. The 2025-26 season fold uses the precomputed real-vig `consensus_main` two-sided asks rather than raw per-book quotes, so sharp-book weighting/dispersion cannot be recomputed there.",
        "- The port targets *price aggregation, line shopping and de-vigging*, not outcome prediction; Kalshi mid already incorporates sharper venue information than the 9 tracked sportsbooks on these props.",
        "- Next: (i) obtain multi-season raw per-book open snapshots to run the full 9-book de-vig/sharp-weighting pipeline across >=15 ET dates, (ii) test timestamp-gated `open`-to-Kalshi lead-lag on a larger slate, (iii) keep `sportsdata-mcp` strictly as a read-only price-normalization/CLV utility rather than an alpha signal.",
        "",
        "## Reproducibility",
        "",
        f"- Seed {r['seed']}; Agent37 Tier 2 batch `4e2ba494e0a940bb85c4cdf61b2e613d` (8 GB sandbox, {r['runtime_s']}s cloud runtime; ~$0.0013). Local assembler `research/freebuff_runs/{STEM}.py` reads `gh036_work/a37_out9/000/output/gh036_result.json` and writes `{STEM}.json` / `.md`.",
        "- Guardrails: no SQLite, no bets/APIs/secrets/live processes, no git push, no overwrite of git-tracked reports.",
        "",
    ]
    OUT_MD.write_text("\n".join(L))
    print("WROTE", OUT_JSON, OUT_MD, "verdict", verdict)


if __name__ == "__main__":
    main()
