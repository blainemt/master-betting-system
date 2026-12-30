# FBQ-FS-20261229-1353-0075: NCAAB large-spread favorite alt-spread cushions at 85-95c

**Verdict: FAIL (no deployable edge certified).** Primary F3 real-ask calibration gap is positive in point estimate but the date-clustered CI includes zero, the early F3 subset that was positive reverses in the late F3 window, and no F2 replication exists. Book closing-line F1 gap is positive (favorite-longshot direction) but is not an executable ask. No maker-priced claim is made (no maker fill simulation run).

Artifacts: `fbq_fs_20261229_1353_0075_ncaab_spread_fav_cushions.md`, `fbq_fs_20261229_1353_0075_ncaab_spread_fav_cushions.json`, `fbq_fs_20261229_1353_0075_ncaab_spread_fav_cushions_ledger.csv`, `fbq_fs_20261229_1353_0075_build_panels.py`, `fbq_fs_20261229_1353_0075_analyze.py`.

## Data, cutoff, leakage
- Study cutoff: data dated <= **2026-12-26** ET. Kalshi quote_time_log NCAAB spread dates used: 2026-12-03 to 2026-12-23 (17 ET dates, one T-30 snapshot per event). Quote_time_log + results.jsonl F3 coverage: 17 dates, 9041 spread tickers in panel (5906 settled). Full NCAAB quote_time_log Dec 3-23 pregame coverage has 24,655 tickers (12,730 total + 10,371 spread + 1,554 game series) across 19 ET dates; the spread series has 10,371 tickers across 19 ET dates (>=15 dates, 23k+ legs).
- ET slate dates are converted from `game_start_utc`/`commence_time` with `America/New_York`; no UTC string slicing. Nov 28-29 excluded in book panels.
- Kalshi F3: real side asks (`side` ask, `ask_valid=true`), side width `ask-bid<=0.06`, pregame, 5<=minutes_to_tip<=240, nearest snapshot to T-30 per event. Outcomes come only from `research/forward_tracker/results.jsonl` (`result` yes/no).
- Historical F1 reference: Odds API `close_alts` 2024-25 NCAAB alternate spreads (Nov 4-Dec 28 2024), bookmaker/line paired de-vigged fair probability (`p_fair`), joined to `data/cbb/games.parquet` by ET date + team pair. F1 is used only to fit the logistic calibration and as a closing-line reference; no ROI is computed on de-vigged fair probabilities.
- F3 book check: Odds API `kind=close` Dec 15-23 2026 alternate spreads. Dog prices in this file cap at +600, so `p_fair<=0.866` and extreme favorite rungs are understated; treat as a secondary coverage-limited check.
- Leakage checks: `F1_F3_book_game_overlap=0`, `selection_uses_outcome=False`, `one_snapshot_per_event=True`, F1 fit dates end 2024-12-28 before F3 test starts 2026-12-03. Settlement coverage caveat: 852/1460 (58.4%) of favorite-cushion YES quotes are settled in results.jsonl; settlement fraction rises with price band, so low-price tail rows are under-covered.

## Primary F3 real-ask cells (Kalshi NCAAB, main_line>=6.5, favorite cushion YES)

| Cell | n rows | events | dates | hit | mean ask | hit-ask | date 95% CI | game 95% CI | ROI taker | ROI date 95% CI | p gap (date) | p ROI (date) |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| primary_yes_85_95 | 248 | 182 | 17 | 0.9274 | 0.9072 | 0.0202 | [-0.0250, 0.0617] | [-0.0280, 0.0580] | 0.0112 | [-0.0379, 0.0574] | 0.393 | 0.657 |
| yes_75_85 | 154 | 146 | 16 | 0.7792 | 0.7963 | -0.0171 | [-0.0957, 0.0591] | [-0.0886, 0.0530] | -0.0409 | [-0.1369, 0.0557] | 0.655 | 0.401 |
| yes_85_90 | 84 | 83 | 17 | 0.9048 | 0.8676 | 0.0371 | [-0.0037, 0.0926] | [-0.0346, 0.0965] | 0.0301 | [-0.0167, 0.0895] | 0.120 | 0.279 |
| yes_90_95 | 164 | 150 | 17 | 0.9390 | 0.9275 | 0.0115 | [-0.0422, 0.0647] | [-0.0377, 0.0512] | 0.0015 | [-0.0593, 0.0590] | 0.688 | 0.962 |
| yes_95_98 | 146 | 115 | 14 | 0.9863 | 0.9734 | 0.0129 | [-0.0026, 0.0270] | [-0.0089, 0.0270] | 0.0030 | [-0.0142, 0.0173] | 0.102 | 0.716 |
| primary_yes_main_6p5_20p5 | 77 | 67 | 15 | 0.8831 | 0.8974 | -0.0143 | [-0.0600, 0.0300] | [-0.0897, 0.0497] | -0.0280 | [-0.0797, 0.0188] | 0.521 | 0.245 |
| primary_yes_main_ge_21p5 | 171 | 115 | 16 | 0.9474 | 0.9116 | 0.0357 | [-0.0183, 0.0880] | [-0.0253, 0.0799] | 0.0288 | [-0.0318, 0.0854] | 0.235 | 0.373 |
| primary_yes_early_Dec03_12 | 117 | 85 | 10 | 0.9658 | 0.9062 | 0.0596 | [0.0302, 0.0831] | [0.0224, 0.0875] | 0.0537 | [0.0201, 0.0810] | 0.000 | 0.000 |
| primary_yes_late_Dec16_23 | 122 | 90 | 6 | 0.8852 | 0.9075 | -0.0223 | [-0.0748, 0.0445] | [-0.1062, 0.0473] | -0.0348 | [-0.0912, 0.0375] | 0.486 | 0.318 |

### Inverse side (side NO on the same favorite cushion tickers)

| YES-ask band selecting tickers | n | hit(NO) | mean NO ask | hit-ask | date 95% CI | ROI taker | ROI date 95% CI |
|---|---:|---:|---:|---:|---|---:|---|
| primary_85_95 | 248 | 0.0726 | 0.1103 | -0.0377 | [-0.0791, 0.0068] | -0.4324 | [-0.7855, -0.0522] |
| 75_85 | 154 | 0.2208 | 0.2173 | 0.0034 | [-0.0735, 0.0821] | -0.0396 | [-0.3878, 0.3402] |
| 85_90 | 84 | 0.0952 | 0.1505 | -0.0552 | [-0.1075, -0.0159] | -0.4415 | [-0.7563, -0.2158] |
| 90_95 | 164 | 0.0610 | 0.0897 | -0.0287 | [-0.0829, 0.0273] | -0.4278 | [-0.9319, 0.0911] |
| 95_98 | 146 | 0.0137 | 0.0449 | -0.0312 | [-0.0466, -0.0138] | -0.7309 | [-1.0000, -0.4412] |

## Closing-line reference (book alternate ladders, de-vigged fair probability)

No ROI is claimed on book fair probabilities (they are not executable asks).

| Dataset | Cohort | Side | Cell | n | events | hit | mean fair | hit-fair | date 95% CI | game 95% CI |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| book_F1_hist | fav_cushion_large | fav | 85_95 | 1398 | 293 | 0.9285 | 0.8809 | 0.0476 | [0.0193, 0.0719] | [0.0195, 0.0733] |
| book_F1_hist | fav_cushion_large | fav | 75_85 | 3880 | 815 | 0.8268 | 0.8035 | 0.0233 | [-0.0042, 0.0479] | [-0.0019, 0.0497] |
| book_F1_hist | fav_cushion_large | fav | 85_90 | 1383 | 293 | 0.9277 | 0.8806 | 0.0471 | [0.0169, 0.0693] | [0.0176, 0.0745] |
| book_F1_hist | fav_cushion_large | fav | 90_95 | 15 | 12 | 1.0000 | 0.9074 | 0.0926 | n/a | [0.0926, 0.0926] |
| book_F1_hist | fav_cushion_large | fav | 95_98 | 0 | 0 | n/a | n/a | n/a | n/a | n/a |
| book_F1_hist | fav_cushion_all_main | fav | 85_95 | 2088 | 432 | 0.9219 | 0.8807 | 0.0412 | [0.0193, 0.0631] | [0.0163, 0.0645] |
| book_F1_hist | inverse_dog_cushion | dog | primary_85_95 | 1398 | 293 | 0.0715 | 0.1191 | -0.0476 | [-0.0712, -0.0199] | [-0.0738, -0.0201] |
| book_F1_hist | inverse_dog_cushion | dog | 85_90 | 1383 | 293 | 0.0723 | 0.1194 | -0.0471 | [-0.0695, -0.0191] | [-0.0741, -0.0196] |
| book_F3_dec2026 | fav_cushion_large | fav | 85_95 | 229 | 212 | 0.8952 | 0.8589 | 0.0363 | [-0.0100, 0.0711] | [-0.0033, 0.0753] |
| book_F3_dec2026 | fav_cushion_large | fav | 75_85 | 1163 | 247 | 0.8426 | 0.8005 | 0.0421 | [-0.0133, 0.0854] | [-0.0018, 0.0829] |
| book_F3_dec2026 | fav_cushion_large | fav | 85_90 | 229 | 212 | 0.8952 | 0.8589 | 0.0363 | [-0.0140, 0.0716] | [-0.0062, 0.0765] |
| book_F3_dec2026 | inverse_dog_cushion | dog | primary_85_95 | 229 | 212 | 0.1048 | 0.1411 | -0.0363 | [-0.0709, 0.0117] | [-0.0756, 0.0036] |

- Matched Kalshi-vs-book Dec-2026 overlap: 22 lines / 22 events out of 248 primary Kalshi rows; hit agreement 1.000; mean ask-book fair = 0.0462; hit-ask = -0.0136; hit-book = 0.0326. Book dog price cap +600 makes this a limited, biased comparison.

## Out-of-sample calibration model (fit only on data <= cutoff)
- F1 (2024-25) logistic calibration -> F3 (Dec 2026 Kalshi primary): fit beta=[-0.1628, 1.2274], n_test=248, hit=0.9274, p_model_mean=0.9317, calib_gap_model=-0.0043, Brier model=0.0664 vs ask=0.0668 (skill 0.0059), dLogLoss=-0.0027.
- Temporal F3 split (fit Dec 3-12 -> test Dec 16-23 primary): fit n=429, test n=122, hit=0.8852, p_model=0.9463, Brier skill vs ask=-0.0314.

## Multiple-testing ledger
- Tested variants counted: **38** (see `fbq_fs_20261229_1353_0075_ncaab_spread_fav_cushions_ledger.csv`). BH/Holm correction applied separately to all calibration-gap tests (m=30) and real-ask ROI tests (m=15).
- BH q<0.05 cells exist, but none is a robust positive OOS edge: significant ROI cells are the inverse-side longshot NO bets (strongly negative, as expected after fee) and the early Dec 3-12 YES subset, which reverses to negative in the late Dec 16-23 window. Primary and late F3 cells have q_bh_roi > 0.05.

## Gate evaluation
- **EDGE: FAIL.** Not evaluable across F1/F2/F3: F2 historical alt ladders (2025-26) do not exist locally; F3 real-ask ROI CI includes zero and F3 primary gap does not pass date-cluster + multiplicity gates.
- **F2: INCONCLUSIVE** (missing 2025-26 NCAAB closing alt-spread ladder).
- **Calibration finding:** At 85-90c favorite cushions, realized cover rate is above the price/fair probability in both F1 closing lines and F3 Kalshi real asks (favorite-longshot direction); 90-95c is flatter. Near-miss 75-85c cell has negative gap; inverse NO side has negative gap. Temporal split: early Dec 3-12 YES gap/ROI positive, late Dec 16-23 negative; this instability blocks deployment. Do not deploy on these CIs.
- Caveats: Kalshi results.jsonl only covers settled tickers (852/1460 = 58.4% of favorite-cushion YES quotes; settlement fraction rises with price band); Dec-2026 book dog prices capped at +600; small F3 cell n; no maker claims.

