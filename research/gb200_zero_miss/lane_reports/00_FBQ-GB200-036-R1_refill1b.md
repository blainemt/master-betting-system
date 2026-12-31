# GB200-036-R1 refill pass 1b — NCAAF same-game correlation (D_correlation)

Research only · derived extracts, read-only · no bets/orders · no DB writes · no live model changes · no git push.

**Relationship to prior work:** this pass **appends** to, and does not repeat, the 70-variant refill pass 1 report at `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-036-R1.md` (left unchanged) and the original lane report `00_FBQ-GB200-036_ncaaf_D_correla.md`. Variant-name overlap with pass 1's ledger: **0 / 16**. Families added here that pass 1 never tested: 3-leg triples, 85-90 / 90-95 sub-band splits, quote-timing gates on Spread+Spread and Total+Total (pass 1 gated timing only on Spread+Total), a cross-game independence control, and a leg-level ladder-membership test.

## Summary

- **Universe (identical loading rules as pass 1):** 10,798 NCAAF legs after dropping the 9 dual-side tickers; **56,039 same-game pairs**, **199,754 same-game triples**, **107,266 cross-game control pairs**, 1,303 games, 2026-08-27 → 2026-11-28. Base leg hit 87.47%, mean ask 90.06%, mean mid 87.50%.
- **Variant count:** **16 new variants** (15 in the BH/Bonferroni family, m=15; 1 leg-level test reported in its own single-test family). Discovery (BH q≤0.10 **and** Bonferroni 0.05/15 **and** all evaluable folds same-sign): **14/15** on joint-vs-independence, **7/15** on joint-vs-real-ask-product. Ledger: `ledger_new_NCAAF_036R1b.csv`.
- **Headline:** combo pricing treats logically nested same-game legs as independent — and the gap is *larger* for 3-leg combos than for 2-leg pairs. `TRI_SSS_same_team_same_side` (3 same-team same-side spreads) realizes **87.30%** joint vs a **73.97%** product of real asks (**+13.33pp**, 13,483 triples / 660 games, 3/3 folds, BH q_ask 1.1e-08). `TRI_TTT_same_side` +11.09pp vs ask, `TRI_TTT_same_no` +13.41pp vs ask.
- **2-leg confirmation on the ladder band:** same-team same-side spreads quoted at **85-90c** hit 85.11% vs 76.62% ask product (**+8.48pp**, q_ask 4.0e-08); at **90-95c** they hit **89.47%** vs 85.86% (**+3.61pp**, q_ask 0.0158). Both legs quoted exactly 60 min pre-start (`SS_both60`) is the strongest 2-leg cell: **91.05%** joint vs 81.42% ask product (**+9.63pp**, n=5,566, q_ask 1.2e-06).
- **Independence control passes:** cross-game pairs at the same prices give Δ = **−0.07pp** vs independence (BH q=0.47, null as required) while their ask-product gap is **−4.93pp** (the vig/overround baseline). Same-game cells sit 3.5–13.3pp *above* ask product, i.e. ~8–18pp above the correct cross-game baseline — correlation, not a pricing artifact.
- **Leg-level (Blaine's 80–95% band):** inside the 85-95c band, legs that have ≥1 same-team same-side spread partner in the same game hit **88.54%** (n=5,446) vs **86.38%** for legs without one (n=5,352), **+2.16pp**, cluster p=8.3e-06. Directionally the right way to pick the side of an 80%+ leg, but no holdout ⇒ not confirmed.
- **Holdout:** Kalshi NCAAF **0 rows** on/after 2026-12-28 (max date 2026-11-28); `real_distinct_legs` cfb **0** `is_holdout` rows (max placed 2026-12-26). Supplemental export: 24 holdout legs, 8 same-game 2-leg groups, **5 settled from a single game** (HOU-ORE). Frozen rule (all same-game 2-leg groups, joint vs product of fills): **5/5 = 100% vs 80.78% (+19.22pp)** — one game, and pass 1 measured the same rule at **−5.47pp** on discovery. My specific frozen rule (same-team same-side spread pairs) has **holdout n = 0**. **No rule is CONFIRMED.**
- **Same-player combos:** structurally absent in NCAAF (0 player-prop rows in the Kalshi extract, `real_distinct_legs`, `fs_parlay_legs`, and the supplemental export). Empty cell, not a null.

## Candidate table

`sport | rule | discovery n / hit / price | fold stability | holdout n / hit / price | verdict`

| sport | rule | n | joint hit | indep | Δ vs indep | ask product | Δ vs ask | folds | holdout | verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | `TRI_SSS_same_team_same_side` (3 same-team same-side spreads) | 13483 | 87.30% | 73.74% | +13.56pp | 73.97% | +13.33pp | 3/3 | 0 | INCONCLUSIVE (discovery-supported on Δ and ask gap; no NCAAF holdout) |
| NCAAF | `TRI_TTT_same_side` (3 totals, same side) | 1083 | 85.50% | 73.56% | +11.95pp | 74.41% | +11.09pp | 3/3 | 0 | INCONCLUSIVE (discovery-supported; no holdout) |
| NCAAF | `TRI_TTT_same_no` (3 totals, all no) | 698 | 86.96% | 76.66% | +10.30pp | 73.55% | +13.41pp | 3/3 | 0 | INCONCLUSIVE (discovery-supported; no holdout) |
| NCAAF | `LO8590_SS_same_team_same_side` (both asks ≤0.90) | 2276 | 85.11% | 74.79% | +10.31pp | 76.62% | +8.48pp | 3/3 | 0 | INCONCLUSIVE (discovery-supported; no holdout) |
| NCAAF | `LO8590_TT_same_side` (both asks ≤0.90) | 648 | 81.79% | 71.37% | +10.42pp | 76.69% | +5.10pp | 3/3 | 0 | INCONCLUSIVE (discovery-supported; no holdout) |
| NCAAF | `HI9095_SS_same_team_same_side` (both asks ≥0.90) | 3220 | 89.47% | 82.95% | +6.52pp | 85.86% | +3.61pp | 3/3 | 0 | INCONCLUSIVE (discovery-supported; no holdout) |
| NCAAF | `SS_both60` (both legs quoted 60 min pre-start) | 5566 | 91.05% | 86.27% | +4.78pp | 81.42% | +9.63pp | 3/3 | 0 | INCONCLUSIVE (discovery-supported; no holdout) |
| NCAAF | `TRI_SSS_same_side_mixedteam` | 20845 | 76.24% | 71.82% | +4.42pp | 72.15% | +4.10pp | 3/3 | 0 | NOT CONFIRMED (correlation only; ask-gap BH fails) |
| NCAAF | `TRI_MST` (ML+Spread+Total) | 8403 | 72.95% | 66.55% | +6.40pp | 72.71% | +0.24pp | 3/3 | 0 | NOT CONFIRMED (correlation only; ask-gap BH fails) |
| NCAAF | `HI9095_TT_same_side` | 836 | 88.40% | 83.41% | +4.99pp | 86.34% | +2.06pp | 3/3 | 0 | NOT CONFIRMED (correlation only; ask-gap BH fails) |
| NCAAF | `HI9095_TT_same_no` | 442 | 89.82% | 85.15% | +4.67pp | 86.26% | +3.56pp | 3/3 | 0 | NOT CONFIRMED (correlation only; ask-gap BH fails) |
| NCAAF | `TT_both60` | 1927 | 82.98% | 74.42% | +8.56pp | 81.26% | +1.72pp | 3/3 | 0 | NOT CONFIRMED (correlation only; ask-gap BH fails) |
| NCAAF | `TT_same_no_both60` | 1159 | 83.43% | 75.52% | +7.92pp | 81.08% | +2.35pp | 3/3 | 0 | NOT CONFIRMED (correlation only; ask-gap BH fails) |
| NCAAF | `BAND_noop_all_pairs` (falsification control) | 56039 | 79.29% | 77.50% | +1.79pp | 80.98% | −1.69pp | 3/3 | 0 | NOT CONFIRMED (control: extract is entirely 85-95c, gate is a no-op) |
| NCAAF | `XGAME_control_8595` (cross-game, same prices) | 107266 | 76.18% | 76.24% | −0.07pp | 81.11% | −4.93pp | 2/3 | 0 | CONTROL OK (null vs independence as required) |
| NCAAF | `LEG_band_ladder_partner` (leg-level, 85-95c band) | 10798 | 88.54% vs 86.38% | — | +2.16pp | 90.06% (mean ask) | −1.56pp | n/a | 0 | INCONCLUSIVE (leg-level split, p=8.3e-06; no holdout) |

`Δ vs indep` is realized joint frequency minus the product of the legs' own realized hit rates; `Δ vs ask` is realized joint minus the product of the legs' **real Kalshi asks**. Both are descriptive pricing-gap measurements, **not ROI/EDGE claims** — no maker-fill simulation was run because no maker-priced or ROI claim is made, and no `translated_main_fair`/zero-vig row was used (every price here is a real Kalshi ask/bid from the 85-95 extract).

## Multiplicity and stability

- Ledger of every variant tested in this pass: `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/ledger_new_NCAAF_036R1b.csv` (16 rows). Pass 1a's 70-row ledger is at `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work/ledger_new_NCAAF_036R1.csv`.
- BH q=0.10 and Bonferroni 0.05/m with m=15 over the pair/triple family; the leg-level test is a single pre-specified test reported with its cluster p only.
- Inference: analytic cluster-robust variance by **game** and by **date**, conservative p = max(game, date); triples use the exact influence function of `E[Y1Y2Y3] − E[Y1]E[Y2]E[Y3]`. Folds are the lane-standard F1 ≤2026-10-17, F2 2026-10-20…2026-11-07, F3 ≥2026-11-10; fold stability counts same-sign folds with n≥30.
- 7/15 clear **both** the Δ test and the real-ask pricing-gap test with all folds same-sign; 7 more clear only Δ (event dependence that is already priced at ask) and are marked NOT CONFIRMED.

## Red-team notes and data audit

1. **The band gate is degenerate by construction.** The extract *is* the 85-95c universe, so an `[0.80,0.95]` gate returns all 56,039 pairs (kept as the single `BAND_noop_all_pairs` falsification row rather than six identical duplicates). The informative splits are 85-90 vs 90-95 — those are the sub-band rows above and were not tested by pass 1.
2. **Cross-game control is the correct baseline.** Multiplying asks overstates cross-game joint outcomes by **4.93pp** (vig/overround on two independent yes-prices). Any same-game "gap vs ask" must be read relative to that −4.93pp, which makes the same-game numbers *larger*, not smaller.
3. **Nesting explains the magnitude, and that is the finding.** Same-team same-side spread ladders are monotone events (covering −10 implies covering −7), so joint frequency tracks the hardest leg, not the product. The lane question — *does combo pricing treat correlated legs as independent?* — answers **yes**: a product of real asks understates the realized joint by 3.6–13.3pp depending on cell. This is a measurement about independence-assumption pricing, **not** a claim that any Kalshi ticket was mis-executed (Kalshi does not quote these combos; nothing was bought or sold).
4. **Dual-side tickers:** 9 tickers quoted on both sides are dropped exactly as in pass 1 (10,816 → 10,798 legs); universes match pass 1 (56,039 pairs), so the two passes are directly comparable.
5. **Same-player:** still unmeasurable — 0 player-prop rows everywhere. Not a null result.
6. **No UTC slicing:** the Kalshi extract's `date` column is already a pregame calendar date and is used as-is; no box-score JSON or `nba_box/*` file was read in this pass, so the ET slate-date rule is not engaged.
7. **Compute:** single local pass, peak RSS **472 MB** (<512 MB control-plane ceiling), available memory stayed ≥3 GiB; no Runpod/Agent37 round-trip was needed for a 11k-row derived extract.

## Holdout score (frozen rules, scored once, reported separately)

| source | scope | n | joint | price product | gap | note |
|---|---|---:|---:|---:|---:|---|
| Kalshi `kalshi_legs_85_95` NCAAF | rows ≥2026-12-28 | 0 | — | — | — | max date 2026-11-28 |
| `real_distinct_legs` cfb | `is_holdout=1` | 0 | — | — | — | max placed 2026-12-26 |
| `real_ticket_legs_export.csv` | settled same-game 2-leg groups, placed-ET ≥2026-12-28 | 5 groups / 1 game (HOU-ORE) | 100.00% | 80.78% | +19.22pp | independent re-derivation of pass 1's frozen rule; **one game**, and discovery was −5.47pp |
| `real_ticket_legs_export.csv` | frozen rule *this* pass (same-team same-side spread pairs) | 0 | — | — | — | no such pair exists in the holdout |
| `real_ticket_legs_export.csv` | unfinalized holdout groups | 3 groups (PSU-UK, LOU-AUB) | not settled | — | — | excluded from scoring |

**Nothing is CONFIRMED.** Every discovery-supported row above is **INCONCLUSIVE** because NCAAF has zero Kalshi holdout legs, and the only settled holdout is a single game moving in the opposite direction from discovery. The +19.22pp is not evidence of a rule (effective n = 1 game).

## Variant count

**16 new variants** in this pass (15 in the BH/Bonferroni family + 1 leg-level single test), 0 name-overlap with pass 1's 70; cumulative across the two refill passes for lane 036-R1: **86 variant rows**. Verdicts: 8 INCONCLUSIVE, 7 NOT CONFIRMED, 1 CONTROL OK, 0 CONFIRMED.

## Artifacts

- Script: `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/gb200_036_r1_refill1b.py`
- Ledger: `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/ledger_new_NCAAF_036R1b.csv`
- Summary JSON: `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/summary_036R1b.json`
- Prior pass (unchanged): `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-036-R1.md`, `research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work/`
