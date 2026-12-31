# GB200-036-R1 — NCAAF same-game correlation (D_correlation), refill pass 1

**Lane:** 00_FBQ-GB200-036-R1 (GB200-036, D_correlation, NCAAF only) · **Date:** 2026-12-30 ·
**Research only — no bets, no orders, no DB writes, no live/model edits, no git commit/push.**

This task produced two lane reports (the original pass-1 attempt left its lane report in place; this run appends a non-overlapping second pass):

- `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-036-R1.md` — pass 1a, 70 variants (pairs only): side-conditioning of Spread+Spread / Total+Total / ML+Spread / Spread+Total, real-ticket audit, historical external sanity check. Left unchanged.
- `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-036-R1_refill1b.md` — pass 1b (this report's analysis), **16 new variants**, 0 overlap with pass 1a.

## Summary

- **Universe:** 10,798 NCAAF legs (Kalshi 85-95c pregame extract, 2026-08-27 → 2026-11-28, 1,303 games; 9 dual-side tickers dropped), 56,039 same-game pairs, 199,754 same-game triples, 107,266 cross-game control pairs. Base leg hit 87.47%, mean ask 90.06%.
- **Variant count:** pass 1a = 70 rows (62 new + 8 prior rechecks); pass 1b = **16 new** (15 in BH/Bonferroni family m=15, 1 leg-level single test). Cumulative 86 rows for this lane. Pass 1b discovery: **14/15** pass joint-vs-independence, **7/15** also pass joint-vs-real-ask.
- **Answer to the lane question:** combo pricing **does** treat correlated same-game legs as independent, and the miss grows with combo size.
  - 3-leg same-team same-side spreads: realized joint **87.30%** vs product of real asks **73.97%** → **+13.33pp** (13,483 triples / 660 games, 3/3 folds, BH q_ask 1.1e-08).
  - 3-leg same-side totals: **+11.09pp** vs ask; all-no totals **+13.41pp**.
  - 2-leg same-team same-side spreads at 85-90c: **+8.48pp** vs ask; at 90-95c: joint **89.47%**, **+3.61pp** vs ask.
  - Both legs quoted exactly 60 min pre-start (`SS_both60`): joint **91.05%** vs ask **81.42%** → **+9.63pp** (n=5,566, q_ask 1.2e-06) — strongest 2-leg cell.
- **Independence control passes:** cross-game pairs at the same prices give Δ = **−0.07pp** vs the independence product (BH q=0.47, null as required) and **−4.93pp** vs ask product (the vig baseline). Same-game cells therefore sit ~8–18pp above the correct baseline, so the gap is correlation, not overround arithmetic.
- **Leg-level, Blaine's 80-95% band:** within the 85-95c band, legs that have ≥1 same-team same-side spread partner in the same game hit **88.54%** (n=5,446) vs **86.38%** for legs without one (n=5,352), **+2.16pp**, cluster p=8.3e-06. Best single leg-selection hint this lane produced; unconfirmed without holdout.
- **Holdout:** 0 Kalshi NCAAF rows ≥2026-12-28 (max 2026-11-28); 0 `real_distinct_legs` cfb holdout rows (max placed 2026-12-26); supplemental export has 8 holdout same-game 2-leg groups of which **5 settled from one game** (HOU-ORE): frozen rule (all same-game 2-leg groups) = **100% vs 80.78% fill product (+19.22pp)** — one game, and pass 1a measured the same rule at **−5.47pp** on discovery. This pass's own frozen rule (same-team same-side spread pairs) has **holdout n=0**.
- **Same-player combos:** structurally unmeasurable in NCAAF (0 player-prop rows in every source). Empty cell, not a null.
- **Verdict: 0 CONFIRMED.** 8 INCONCLUSIVE (discovery-supported on Δ, 7 of them also on ask gap, no holdout), 7 NOT CONFIRMED, 1 control OK.

## Candidate table (pass 1b; pass 1a table is in its own report)

`sport | rule | discovery n / hit / price | fold stability | holdout n / hit / price | verdict`

| sport | rule | n | joint | indep | Δ | ask product | Δ vs ask | folds | holdout | verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | `TRI_SSS_same_team_same_side` | 13483 | 87.30% | 73.74% | +13.56pp | 73.97% | +13.33pp | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAF | `TRI_TTT_same_side` | 1083 | 85.50% | 73.56% | +11.95pp | 74.41% | +11.09pp | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAF | `TRI_TTT_same_no` | 698 | 86.96% | 76.66% | +10.30pp | 73.55% | +13.41pp | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAF | `LO8590_SS_same_team_same_side` | 2276 | 85.11% | 74.79% | +10.31pp | 76.62% | +8.48pp | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAF | `LO8590_TT_same_side` | 648 | 81.79% | 71.37% | +10.42pp | 76.69% | +5.10pp | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAF | `HI9095_SS_same_team_same_side` | 3220 | 89.47% | 82.95% | +6.52pp | 85.86% | +3.61pp | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAF | `SS_both60` | 5566 | 91.05% | 86.27% | +4.78pp | 81.42% | +9.63pp | 3/3 | 0 | INCONCLUSIVE (no holdout) |
| NCAAF | `TRI_SSS_same_side_mixedteam` | 20845 | 76.24% | 71.82% | +4.42pp | 72.15% | +4.10pp | 3/3 | 0 | NOT CONFIRMED (ask-gap BH fails) |
| NCAAF | `TRI_MST` | 8403 | 72.95% | 66.55% | +6.40pp | 72.71% | +0.24pp | 3/3 | 0 | NOT CONFIRMED (ask-gap BH fails) |
| NCAAF | `HI9095_TT_same_side` | 836 | 88.40% | 83.41% | +4.99pp | 86.34% | +2.06pp | 3/3 | 0 | NOT CONFIRMED (ask-gap BH fails) |
| NCAAF | `HI9095_TT_same_no` | 442 | 89.82% | 85.15% | +4.67pp | 86.26% | +3.56pp | 3/3 | 0 | NOT CONFIRMED (ask-gap BH fails) |
| NCAAF | `TT_both60` | 1927 | 82.98% | 74.42% | +8.56pp | 81.26% | +1.72pp | 3/3 | 0 | NOT CONFIRMED (ask-gap BH fails) |
| NCAAF | `TT_same_no_both60` | 1159 | 83.43% | 75.52% | +7.92pp | 81.08% | +2.35pp | 3/3 | 0 | NOT CONFIRMED (ask-gap BH fails) |
| NCAAF | `BAND_noop_all_pairs` (falsification) | 56039 | 79.29% | 77.50% | +1.79pp | 80.98% | −1.69pp | 3/3 | 0 | NOT CONFIRMED (control: gate is a no-op) |
| NCAAF | `XGAME_control_8595` | 107266 | 76.18% | 76.24% | −0.07pp | 81.11% | −4.93pp | 2/3 | 0 | CONTROL OK (null as required) |
| NCAAF | `LEG_band_ladder_partner` (leg-level) | 10798 | 88.54% | 86.38% | +2.16pp | 90.06% | −1.56pp | n/a | 0 | INCONCLUSIVE (p=8.3e-06; no holdout) |

## Validation guardrails observed

1. **No synthetic-ask ROI claims.** Every price is a real Kalshi bid/ask from `kalshi_legs_85_95.csv.gz`; no `fs_parlay_legs.parquet` `translated_main_fair` row was used. All gaps are descriptive hit-vs-price-product measurements; no ROI/EDGE/maker claim, hence no maker-fill simulation was required.
2. **No raw UTC slicing / no box scores.** This pass reads only the derived Kalshi extract (its `date` is already a pregame calendar date) and CSV/parquet research files; no `nba_box/*.json` or box-score JSON was opened, so the ET slate-date join rule is not engaged. Holdout gating on the supplemental export uses the ET-converted placed timestamp, matching pass 1a.
3. **Multiple testing.** Every variant tested in this pass is in `ledger_new_NCAAF_036R1b.csv` with cluster-robust (game, date) p-values; BH q=0.10 and Bonferroni 0.05/15 applied; fold stability required (same-sign, n≥30 per evaluable fold).
4. **Read-only / control plane.** No database was opened; no recorder, watchdog, port 8787, live model, or `fb_*` tmux session was touched; no bets or trading API calls; nothing committed to git. Local Python peaked at **472 MB RSS** with system memory ≥3 GiB throughout.
5. **No-overwrite.** Pass 1a's report and all pre-existing study files were left byte-identical; this pass wrote only new files (lane report `00_FBQ-GB200-036-R1_refill1b.md`, this report, and the `..._refill1b_work/` directory).

## Bottom line for the 4:30 AM ladder

Same-game NCAAF combos must **not** be priced as independent products: nested same-team spread ladders and same-side total ladders realize 3.6–13.3pp above the product of real asks, and 90-95c same-team spread ladders realized **89.47%** joint. The single leg-level selector this lane can offer is: **prefer an 80%+ leg that has a same-team same-side spread partner in the same game (88.54% vs 86.38%, +2.16pp)**. Both remain **INCONCLUSIVE — no NCAAF holdout exists** — so they are inputs to judgment, not confirmed rules.

## Artifacts

- Pass 1b script: `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/gb200_036_r1_refill1b.py`
- Pass 1b ledger: `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/ledger_new_NCAAF_036R1b.csv`
- Pass 1b summary: `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/summary_036R1b.json`
- Pass 1a report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-036-R1.md` (unchanged)
- Pass 1b report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-036-R1_refill1b.md`
