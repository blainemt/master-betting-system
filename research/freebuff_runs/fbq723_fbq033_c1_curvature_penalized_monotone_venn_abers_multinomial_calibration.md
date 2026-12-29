# FBQ-723: Curvature-Penalized Monotone Calibration, Inductive Venn-Abers Intervals & Multinomial Alt-Rung Recalibration

## Verdict

**NO EDGE**. This is a research-only, zero-refit F3 evaluation.

## Results

- Historical NBA real-vig `consensus_main` panel: 147,886 eligible rows; F1/F2 are chronological and use no `translated_main_fair` rows.
- F3 real Kalshi panel: 52,859 ticker-sides across 20 ET dates and 808 games; sources are `quote_time_log` plus `results.jsonl`; UTC game starts were converted to `America/New_York`.
- F3 coverage gate: PASS (52,859 rows, 20 dates; required 23,000 rows and 15 dates).
- Best F3 Brier delta versus raw Kalshi ask: `raw` = 0.005815488781379358 with clustered game 95% CI [0.004308119235947903, 0.0075030718528208695].
- No promotion claim is made unless Brier and ECE both improve with clustered CIs excluding zero, multiplicity correction passes, and post-fee ROI is non-negative. The observed gate/verdict is therefore fail-closed.

## Methods and Guardrails

C1 is a monotone 32-bin calibration fit with curvature and derivative-entropy penalties. C2 is an inductive Venn-Abers interval midpoint, with lower-bound gating retained as a diagnostic. C3 multinomial/alt-rung recalibration is not promoted because the supplied F3 panel is binary ticker-side data without a leak-free alt-rung outcome tensor; it is represented by the explicit no-claim guard rather than synthetic reconstruction. Platt, Beta, isotonic, and raw arms are controls.

All fee-adjusted calculations use real Kalshi asks and exact `ceil(7*p*(1-p))/100` fees. `translated_main_fair` rows available in the source: 631,421; used: 0. DNP/scalar-void rows are absent from finalized binary results. No SQLite was opened.

The required maker diagnostic ran via `maker_fill_simulator.py` definitions on `fbq404_work/shadow_sim.parquet`: 9,989 rows, 10 ET dates, 1,260 fills, adverse selection 2.1327905140098524 percentage points, fill-conditional ROI -0.009738565015733835. Because the cache has fewer than 15 dates, it is diagnostic only and is not a maker promotion claim.

## Artifacts

- `fbq723_fbq033_c1_curvature_penalized_monotone_venn_abers_multinomial_calibration.md`
- `fbq723_fbq033_c1_curvature_penalized_monotone_venn_abers_multinomial_calibration.json`
- `fbq723_fbq033_c1_curvature_penalized_monotone_venn_abers_multinomial_calibration_preds.csv`
- `fbq723_fbq033_c1_curvature_penalized_monotone_venn_abers_multinomial_calibration.py`
