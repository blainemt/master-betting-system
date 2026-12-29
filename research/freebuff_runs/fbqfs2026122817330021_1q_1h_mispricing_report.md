# FBQ-FS-20261228-1733-0021 — 1q 1h mispricing (ALL sports): walk-forward new variants, near-miss lines and inverse side

**Verdict: NO DEPLOYABLE EDGE (WATCH / forward-shadow only).** EDGE=False, DEPLOYABLE_FIX=False. Research only; no orders, bets, APIs, or live-model edits.

## 1. Hypothesis and new variants
Family `1q_1h_mispricing` had 227 logged versions (97% dead-end), best variant `NBA 1H TEAMTOTAL YES 85-90c (MA-01)` at full-sample t=1.10 / BH q=1.0, and 6 untested audit rows (FBQ-296, FBQ-336, FBQ-381, FBQ-516, FBQ-537, SCOUT-399 — mostly unpriced/no-verdict historical claims or already-redteamed paths). We therefore tested **new predeclared real-ask variants** on the Kalshi period panel (NBA 1Q/1H/2Q/2H/3Q/4Q, NHL 1P/2P/3P), with 1Q/1H/1P as the primary early-period focus:
- **V1 fine price-band grid:** 85-87 / 87-90 / 90-93 / 93-95c splits (MA-01 used coarse 85-90 / 90-95), both YES (`ask`) and NO (`1-bid`), 92 base cells.
- **V1 microstructure conditionals:** tight-book `spread<=2c` vs `2-5c` (53 cells) and pre-tip quote lag `<=180m` vs `>180m` (35 cells), restricted to early periods (1Q/1H/1P).
- **V2 near-miss lines + exact inverse side:** train-only near-miss cells (train ROI>0, train date-t<3.0) evaluated on OOS folds alongside the **exact same-ticker inverse** (YES at ask p ↔ NO at 1-bid on the same contract), plus a strict walk-forward top-8 near-miss selector.
- **MA-01 benchmark reproduction:** `NBA 1H TEAMTOTAL YES 85-90c` reproduced at n=305, 34 dates, mean ask .8706, hit .9049 (+3.44pp), ROI +2.77%, date t=1.09, matching published MA-01 (+2.81%, t=1.10).

## 2. Data, leakage and calibration guardrails
- Source: real Kalshi period pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`): 79,340 tickers, 49 ET dates (2026-11-06..2026-12-26), spread<=5c, 19,551 rows in 85-97c bands; 12,233 rows in the 3 OOS fold windows.
- ET `slate_date` derived from `close_time` UTC → America/New_York (fallback ticker token); no raw UTC date slicing. `max_date=2026-12-26`, Nov 28-29 excluded, `quote_ts < tip_ts` verified on every row, `0<bid<=ask<1` verified.
- Real asks/bids only; **no `translated_main_fair` or zero-vig synthetic asks**; exact Kalshi taker fee `ceil(0.07·p·(1−p)·100)/100`; **no maker-fill or ROI claim**.
- 3 predeclared expanding ET-date folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 / test 12-11..12-18; F3 train<=12-18 / test 12-19..12-26. All near-miss labels and selector choices use train-fold data only. No protected DB opened; no Dec 27+ data.
- **Multiple testing:** 180 primary formal V1 variants (92 base + 53 spread-conditional + 35 lag-conditional) with BH over all 180 OOS date-cluster p-values; 290 total rows logged in the multiple-testing ledger including 92 V2 exact-inverse pairs, 3 selector folds and 15 95–97c descriptive sensitivity cells.

## 3. Out-of-sample results
- **BH q<=0.05 OOS winners: 1 of 180** (certification: BH q<=0.05, OOS date-cluster t>=3, n>=50, >=10 dates, OOS ROI>0, >=2/3 positive folds, positive train ROI).
- **Early-period (1Q/1H/1P) focus:** best OOS cells are `spread_cond|NBA|1H|TEAMTOTAL|85-87|YES|mid_2to5c` (+7.01%, OOS t=1.96, q=0.511, 3/3 folds positive) and `base|NBA|1H|TEAMTOTAL|85-87|YES` (+6.13%, t=2.66, q=0.199, 3/3 folds positive), plus `spread_cond|NBA|1Q|TOTAL|90-93|YES|tight_le2c` (+6.14%, t=2.98, q=0.199). None clears BH q<=0.05; MA-01's coarse 85-90 band OOS is +2.32% (t=0.24).
- **One BH-certified cell is a late-period (3Q) fragility, not an early-period edge:** `base|NBA|3Q|TOTAL|85-87|YES`, OOS n=60 / 23 dates, mean ask .855, hit .9333 (+7.87pp), ROI +7.90%, date-clustered t=4.29, game-clustered t=2.13, date-bootstrap 95% [+1.18%, +13.46%], leave-one-date-out t [4.02, 5.93], BH q=0.0295. **Kill as promotion:** full-sample date t=0.53, F3 (Dec 19-26) test ROI -0.16%, exact same-ticker inverse ROI -60.52% at ~17.7c, single 2026-27 season, and 1 winner from a 180-cell search (expected ~0.9 false positives at p<0.005). Log forward-shadow only.
- **Near-miss lines and exact inverse side:** 23 train-near-miss base cells; mean OOS high-price ROI +0.65% (15/23 positive) vs **exact same-ticker inverse mean OOS ROI −32.04%** (e.g. `NBA|3Q|TOTAL|85-87|YES` +7.90% vs inverse −60.52%, paired date t=6.41, BH q=8.7e-05; `NBA|1H|TEAMTOTAL|85-87|YES` +6.07% vs inverse −49.68%, paired t=4.38, q=0.00365). Inverse low-price legs carry ~6–10% fee capital drag plus spread overround, so the inverse side is strictly unattractive; the paired asymmetry is a price-band/vig effect, not a two-way mispricing.
- **Strict walk-forward near-miss selector fails:** top-8 train-only near-miss cells lost in every fold (F1 −3.17%, F2 −1.32%, F3 −4.05%); pooled OOS n=794, ROI −2.80%, date-bootstrap 95% [−5.96%, +0.29%], date t=−0.52, exact inverse −10.23%. This captures the hindsight-selection trap in the ER2 near-miss list.

## 4. Calibration (OOS pooled, exact ask/bid)
| early | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| True | 85-87 | 813 | 0.855 | 0.8549 | -0.00 | -1.16% | 0.1239 |
| True | 87-90 | 1258 | 0.881 | 0.8784 | -0.21 | -1.36% | 0.1066 |
| True | 90-93 | 1799 | 0.914 | 0.9111 | -0.31 | -1.42% | 0.0810 |
| True | 93-95 | 625 | 0.938 | 0.9408 | +0.28 | -0.76% | 0.0558 |
| True | 95-97 | 879 | 0.955 | 0.9443 | -1.07 | -2.15% | 0.0526 |
| False | 85-87 | 929 | 0.855 | 0.8558 | +0.06 | -1.09% | 0.1234 |
| False | 87-90 | 1477 | 0.881 | 0.8666 | -1.41 | -2.71% | 0.1160 |
| False | 90-93 | 2533 | 0.914 | 0.9041 | -1.03 | -2.20% | 0.0868 |
| False | 93-95 | 828 | 0.938 | 0.9167 | -2.14 | -3.32% | 0.0769 |
| False | 95-97 | 1092 | 0.955 | 0.9405 | -1.44 | -2.53% | 0.0563 |

Early 1Q/1H/1P 85-95c legs are close to calibrated in hit rate (−0.00 to +0.28pp gap) but **negative post-fee ROI in every band** (−0.76% to −1.42%): exact Kalshi fees consume the entire small raw edge. Late-period 87-95c bands are worse (−2.20% to −3.32%).
## 5. Red-team notes & disposition
- V1's initial near-miss pairing compared the same price band's opposite side (a different ladder strike, `paired_n=0`); V2 corrected this to the exact same-ticker inverse and all inverse claims above come from V2.
- Date-cluster t on small-n cells is unstable (F2 t=101.9 on one cell); game-clustered t and date bootstrap are therefore reported for the lone BH winner. Single 2026-27 season, T−2h quotes without size, no maker/liquidity claim, no RFQ haircut for combos.
- **Disposition:** no variant promoted. Keep `NBA 1H TEAMTOTAL YES 85-87c` and `NBA 3Q TOTAL YES 85-87c` as WATCH forward-shadow candidates on ET dates after 2026-12-26 with pre-registered BH across the full period grid; never quote full-sample ROI without the OOS folds and exact-inverse side.
## 6. Files
- `research/freebuff_runs/fbqfs2026122817330021_1q_1h_mispricing_report.md` (this report)
- `research/freebuff_runs/fbqfs2026122817330021_1q_1h_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/fbqfs2026122817330021_multiple_testing_ledger.csv` (all logged variants)
- `research/freebuff_runs/fbqfs2026122817330021_work/` (Agent37 scripts and raw outputs)
