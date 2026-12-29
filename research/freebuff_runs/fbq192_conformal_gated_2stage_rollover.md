# FBQ-192: 2-Stage Sequential Rollovers on GH-008 Conformal-Gated 95%+ Legs

**Verdict: NO EDGE**

## Scope and data integrity
- Primary walk-forward folds: train 2023-24 → test 2024-25 (F1), then train 2023-24 + 2024-25 → test 2025-26 (F2).
- Source is the allowed `research/freebuff_runs/fs_nba_base.parquet`, six YES alternate rungs, AST/REB only, pregame prior probability ≥0.95; Nov 28-29 are excluded in all seasons.
- Each fold verifies zero `gid` overlap and strict chronology. No 2026-27 YTD outcomes are present; the parquet ends in 2026-04.
- There are no historical Kalshi single-leg asks in the allowed odds-history database: its quote table contains sportsbook providers. `p_implied_yes_k` is used as a book-implied price proxy, so single-leg ROI is not executable Kalshi ROI.
- The supplied RFQ fills cover only 2026-11-25 to 2026-12-16; Nov 28-29 fills are excluded. Their observed all-in fill/fair ratios are used as pooled execution haircuts for historical simulated combos. This future-period calibration is not a strict historical OOS execution test.
- Dec 1-16/21 real-ask forward sanity test is unavailable: the allowed derived NBA panel ends 2026-04, and the supplied RFQ file contains combo fills, not matched AST/REB real-ask legs.

## Gate and economics
- Per fold, the ≥95% AST/REB training rows are sorted by date; the earliest 70% of training dates fit the isotonic/inductive Venn-Abers map and the final 30% calibrate the one-sided 90% absolute-error lower bound.
- A test leg passes only when `p_low > p_market + ceil(0.07 × p_market × (1 − p_market) × 100) / 100`. This is a conservative proxy-price gate; it corrects the fee formula used in the prior GH-008 script.
- Maker singles use the requested cent-rounded 1.75% fee formula; zero-fee maker is reported as a stress check. Taker singles use 7%.
- Maker singles assume every resting order fills at the book-implied proxy price; no historical Kalshi maker execution/queue data exist in these sources.
- Combo payout uses `posted_multiple × median observed all-in RFQ fill/fair` by posted-multiple bucket. The factor already includes execution fees, is capped at 1.0, and is not fee-charged twice.
- Ticket legs are ranked by conformal surplus and added until their nominal product price enters the requested target band. A rollover uses the next chronological test slate as stage 2; pairs do not overlap. The 250-1000x single is built over the same two-slate window.
- Terminal wealth compounds 1% of current wealth per two-slate block; singles split this 0.5% per slate. “Ruin” is a path falling to ≤50% of starting wealth. Ticket settlements use observed leg outcomes, so results are historical reconstructed combos, not observed Kalshi combo settlements.

## Fold gate counts and ticket availability
| Fold | Test high-p rows | Gate accepted | Accepted dates | 5-15x stage tickets | 25-50x stage tickets | Zero-fee maker ROI stress |
|---|---:|---:|---:|---:|---:|---:|
| F1_2024-25 | 9070 | 1442 | 156 | 66 | 15 | +0.0772 |
| F2_2025-26 | 9658 | 1829 | 158 | 86 | 22 | +0.0774 |

## Empirical RFQ haircut inputs
| Posted multiple bucket | n fills | Median all-in fill/fair |
|---|---:|---:|
| lt25 | 19 | 0.9534 |
| 25_100 | 24 | 0.6651 |
| 100_300 | 36 | 0.6345 |
| 300_1000 | 32 | 0.6207 |
| ge1000 | 24 | 0.4037 |

## OOS architecture results
ROI is mean realized net payout per unit initial stake in each architecture unit. CIs are 2,000-replicate percentile bootstraps. The game CI for multi-game tickets is a component-game multi-membership bootstrap: a ticket receives the mean resampled multiplicity of its component `gid`s; date CI resamples non-overlapping two-slate blocks.

| Fold | Architecture | Units | ROI | Date 95% CI | Game 95% CI | Hit rate | Median terminal wealth | P(ruin) | BH q date/game | Holm p date/game |
|---|---|---:|---:|---|---|---:|---:|---:|---|---|
| F1_2024-25 | maker_singles | 76 | +0.0646 | [+0.0453, +0.0832] | [+0.0558, +0.0735] | 0.9055 | 1.0504 | 0.000 | 0.001/0.001 | 0.011/0.011 |
| F1_2024-25 | taker_singles | 76 | +0.0616 | [+0.0410, +0.0806] | [+0.0520, +0.0708] | 0.9055 | 1.0481 | 0.000 | 0.001/0.001 | 0.011/0.011 |
| F1_2024-25 | rollover_2x_5_15 | 10 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 0.0000 | 0.9044 | 0.000 | 1.000/1.000 | 1.000/1.000 |
| F1_2024-25 | rollover_2x_25_50 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| F1_2024-25 | single_250_1000 | 3 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 0.0000 | 0.9703 | 0.000 | 1.000/1.000 | 1.000/1.000 |
| F1_2024-25 | maker_zero_fee_stress | 76 | +0.0772 | [+0.0567, +0.0960] | [+0.0681, +0.0862] | 0.9055 | 1.0607 | 0.000 | 0.001/0.001 | 0.011/0.011 |
| F2_2025-26 | maker_singles | 78 | +0.0648 | [+0.0454, +0.0823] | [+0.0564, +0.0736] | 0.9168 | 1.0520 | 0.000 | 0.001/0.001 | 0.011/0.011 |
| F2_2025-26 | taker_singles | 78 | +0.0617 | [+0.0437, +0.0787] | [+0.0533, +0.0701] | 0.9168 | 1.0495 | 0.000 | 0.001/0.001 | 0.011/0.011 |
| F2_2025-26 | rollover_2x_5_15 | 19 | +8.9185 | [-1.0000, +20.1626] | [+4.7048, +13.5012] | 0.1579 | 3.5784 | 0.000 | 0.060/0.001 | 0.328/0.011 |
| F2_2025-26 | rollover_2x_25_50 | 3 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 0.0000 | 0.9703 | 0.000 | 1.000/1.000 | 1.000/1.000 |
| F2_2025-26 | single_250_1000 | 14 | +20.3544 | [-1.0000, +63.0633] | [+7.9416, +36.4486] | 0.0714 | 3.4922 | 0.000 | 0.480/0.001 | 1.000/0.011 |
| F2_2025-26 | maker_zero_fee_stress | 78 | +0.0774 | [+0.0581, +0.0946] | [+0.0689, +0.0855] | 0.9168 | 1.0628 | 0.000 | 0.001/0.001 | 0.011/0.011 |

## Interpretation and pass/fail
- `EDGE` requires a positive exact post-fee executable OOS ROI whose date-clustered 95% CI is entirely above zero in both F1 and F2, and multiplicity-adjusted q ≤0.05. The historical single-leg prices here are sportsbook-implied proxies, so that deployable edge condition cannot be established from this data.
- `DEPLOYABLE FIX` additionally requires strict rollover dominance over the 250-1000x ticket on OOS expected payout and terminal wealth across both folds. Any unavailable architecture or non-positive evidence fails this gate.
- Overall verdict follows the requested gate: **NO EDGE**. This is not a finding that a particular strategy loses on executable Kalshi prices; the primary executable quote panel is absent, and the rollover ticket sample may be sparse.

## Multiplicity and limitations
- Benjamini-Hochberg and Holm corrections cover all five primary architectures plus the zero-fee maker stress variant × fold × cluster type (up to 24 tests).
- Outcomes within a ticket are observed jointly, but fills, market-side prices, and ticket settlements are reconstructed/proxied; no bets, RFQs, or live APIs were used.
- Table hit rate is leg-level for singles and full-ticket/full-rollover success rate for combo architectures. A slate-date portfolio contains alternate rungs of AST/REB markets, which can be correlated within player and game. Game-cluster CIs use multi-membership weights as described above; date-cluster CIs retain full date/block outcomes.
- The RFQ fill/fair sample is small and later than the historical walk-forward outcomes. Its bucket medians are conditional observed fills, not fill probabilities; this study cannot establish the probability that a hypothetical ticket would execute.
- No Nov 28-29 observations are included in training, calibration, execution estimation, or evaluation.

## Artifacts
- `fbq192_conformal_gated_2stage_rollover.py`
- `fbq192_conformal_gated_2stage_rollover.json`
- `fbq192_conformal_gated_2stage_rollover.md`
