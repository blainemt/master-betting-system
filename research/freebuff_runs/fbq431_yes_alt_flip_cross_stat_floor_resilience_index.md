# FBQ-431 — Cross-Stat Extension of NO->YES Alt-Rung Flip + Floor-Resilience Index

**Date:** 2026-12-24 · **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) · **F3:** 17 ET dates, 31,086 valid legs

## 1. Verdict and gate results

Hypothesis: a causal Floor-Resilience Index (FRI: share of prior bottom-quartile-workload games clearing 75% of player median, gated by NB2 variance/mean overdispersion >= 1) generalizes the 80-94c NO -> lowered 80-96c YES alt-rung flip across NBA reb/ast/tpm, NHL pts/sog, NFL rec/rec_yds/rush_yds.

**Strongest counterargument (leads the result):** the strength of the historical real-vig evidence is structurally absent, not merely weak. In `fs_parlay_legs.parquet`, real-vig sources (`consensus_main` / `book_contract`) carry only posted main/adjacent lines; the full alt ladder exists only in banned `translated_main_fair` zero-vig rows (excluded entirely here). Therefore we cannot certify the required F1+F2 multi-fold gate (0 matched F1/F2 test-fold pairs across all 9 cells). In addition, the low-count stats (NBA tpm, NHL points) show the predicted zero-inflation failure: F3 `KXNHLPTS` has only 3 lines (0.5/1.5/2.5), NO 80-94c exists at line 1.5/0.5 but lowered YES alt pairs at 80-96c are virtually absent (n=1 matched). NFL and NHL SOG have zero F3 prop coverage in `quote_time_log`/`results.jsonl`.

| Gate criterion | Result |
|---|---|
| F1+F2 real-vig matched alt-rung arms (NO_ORIG + lowered YES) estimable for >=2 cells | ❌ NO |
| F1+F2 bust reduction >=2.5pp with BH & Holm q<=0.05 | ❌ not estimable (near-zero matched real-vig pairs) |
| F1+F2 positive OOS fee-adjusted ROI with BH & Holm q<=0.05 | ❌ not estimable |
| F3 confirmation (>=15 ET dates, 23k+ legs) | ✅ coverage pass; real-ask results exploratory |
| EDGE | **False** |
| DEPLOYABLE FIX | **False** |

## 2. Data, splits, and CoS-064 guardrail compliance

- **F1/F2 historical:** `fs_parlay_legs.parquet` real-vig rows only (`price_source` in `consensus_main`, `book_contract`, `book_game_contract`; `ask != fair`, real vig). **Zero `translated_main_fair` rows were used.** Nov 28-29 excluded.
- **Historical real-vig target-cell rows:** 247,956; sources={'consensus_main': 146292, 'book_contract': 101664}.
- **F3 Dec-2026 real Kalshi:** 17 ET slate dates (2026-12-03..2026-12-23), 31,086 valid settled pregame leg-sides, 203 games; scalar/void_scalar dropped=365, DNP dropped=0, Nov28-29 excluded=0. ET `slate_date` computed from `game_start_utc` -> America/New_York (never raw UTC slicing).
- **F3 by sport:** {"NBA": {"n_legs": 26842, "n_dates": 16, "n_games": 104, "date_min": "2026-12-03", "date_max": "2026-12-23", "n_pid_matched": 26842, "n_box_covered": 26842, "n_dnp_dropped": 0}, "NHL": {"n_legs": 4244, "n_dates": 14, "n_games": 99, "date_min": "2026-12-03", "date_max": "2026-12-21", "n_pid_matched": 4154, "n_box_covered": 3904, "n_dnp_dropped": 0}}
- **Fees:** exact cent-rounded Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; spread filter <= 0.05.
- **Maker-ROI:** none claimed; FBQ-400 fill-conditional maker simulator not triggered.
- **F3 series available:** KXNBAPTS/REB/AST/3PT + KXNHLPTS only. No KXNHLSog or NFL prop series exist.

## 3. Causal Floor-Resilience Index (FRI) definition and summary

Pre-registered rule (no outcome tuning): last 30 prior played games strictly before slate date; workload = minutes (NBA) / TOI (NHL) / snap share (NFL); bottom quartile = prior workload <= 25th percentile; `FRI_RAW` = share of prior bottom-quartile-workload games with stat >= 0.75 * prior median stat; `NB2_OVERDISP` = prior variance / prior mean; `FRI_GATE` = prior_n>=10 & bottom_n>=3 & median>0 & FRI_RAW>=0.50 & NB2_OVERDISP>=1.00.

| Cell | played rows | prior_n>=10 | FRI median | FRI mean | FRI gate rate | NB2 overdisp median |
|---|---:|---:|---:|---:|---:|---:|
| NBA_pts | 29,441 | 23,439 | 0.444 | 0.446 | 0.471 | 3.037 |
| NBA_reb | 29,441 | 23,439 | 0.500 | 0.501 | 0.400 | 1.266 |
| NBA_ast | 29,441 | 23,439 | 0.500 | 0.494 | 0.362 | 1.176 |
| NBA_tpm | 29,441 | 23,439 | 0.375 | 0.374 | 0.224 | 1.094 |
| NHL_points | 162,583 | 151,108 | 0.000 | 0.147 | 0.057 | 0.954 |
| NHL_sog | 162,583 | 151,108 | 0.556 | 0.537 | 0.374 | 1.040 |
| NFL_rec | 44,677 | 29,973 | 0.375 | 0.367 | 0.264 | 1.174 |
| NFL_rec_yds | 44,677 | 29,973 | 0.333 | 0.330 | 0.368 | 18.684 |
| NFL_rush_yds | 44,677 | 29,973 | 0.000 | 0.133 | 0.146 | 14.892 |

**Counterargument check on low counts:** NBA tpm and NHL points have lower FRI gate rates and high zero-inflation; their FRI gate selects only a minority of player-games, which matches the hypothesis's stated failure mode.

## 4. Historical F1/F2 real-vig arm coverage (estimability audit)

Matched arms require the same player-game-stat to have a real-vig NO rung in 80-94c and a lowered-threshold YES alt rung in 80-96c. `fs_parlay_legs` real-vig sources do not carry such alt ladders.

| Cell | Fold | NO_ORIG | YES_ALT_BASE matched | YES_ALT_FRI matched | NO_N1 matched | F1/F2 estimable |
|---|---|---:|---:|---:|---:|---|
| NBA_pts | F1 (2024-25) | 0 | 0 | 0 | 0 | NO |
| NBA_pts | F2 (2025-26) | 0 | 0 | 0 | 0 | NO |
| NBA_reb | F1 (2024-25) | 0 | 0 | 0 | 0 | NO |
| NBA_reb | F2 (2025-26) | 0 | 0 | 0 | 0 | NO |
| NBA_ast | F1 (2024-25) | 0 | 0 | 0 | 0 | NO |
| NBA_ast | F2 (2025-26) | 0 | 0 | 0 | 0 | NO |
| NBA_tpm | F1 (2024-25) | 111 | 0 | 0 | 0 | NO |
| NBA_tpm | F2 (2025-26) | 44 | 0 | 0 | 0 | NO |
| NHL_points | F1 (2024-25) | 7 | 0 | 0 | 0 | NO |
| NHL_points | F2 (2025-26) | 1 | 0 | 0 | 0 | NO |
| NHL_sog | F1 (2024-25) | 1 | 0 | 0 | 0 | NO |
| NHL_sog | F2 (2025-26) | 0 | 0 | 0 | 0 | NO |
| NFL_rec | F1 (2024-25) | 173 | 0 | 0 | 0 | NO |
| NFL_rec | F2 (2025-26) | 0 | 0 | 0 | 0 | NO |
| NFL_rec_yds | F1 (2024-25) | 238 | 0 | 0 | 0 | NO |
| NFL_rec_yds | F2 (2025-26) | 5 | 0 | 0 | 0 | NO |
| NFL_rush_yds | F1 (2024-25) | 137 | 0 | 0 | 0 | NO |
| NFL_rush_yds | F2 (2025-26) | 2 | 0 | 0 | 0 | NO |

Because matched real-vig pairs are 0 in the F1/F2 test folds for all 9 cells (only 1 matched pair exists anywhere, in the 2023-24 training season for NHL points), **no F1/F2 arm comparison can satisfy the pre-registered gate**. No synthetic substitute was used (CoS-064 Guardrail 1).

## 5. F3 Dec-2026 Real Kalshi Ask Results (exploratory; no historical confirmation)

F3 cell coverage (all pre-registered cells; NFL and NHL SOG have no F3 prop series):

| Cell | F3 series | has F3 | legs | dates | games | NO_ORIG | YES_ALT_FRI matched | NO_N1 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| NBA_pts | KXNBAPTS | YES | 7,016 | 16 | 104 | 1256 | 346 | 0 |
| NBA_reb | KXNBAREB | YES | 7,590 | 16 | 104 | 1129 | 362 | 0 |
| NBA_ast | KXNBAAST | YES | 5,206 | 16 | 104 | 912 | 221 | 0 |
| NBA_tpm | KXNBA3PT | YES | 7,030 | 16 | 104 | 1131 | 181 | 476 |
| NHL_points | KXNHLPTS | YES | 4,154 | 14 | 99 | 1294 | 0 | 24 |
| NHL_sog | none | NO | 0 | 0 | 0 | 0 | 0 | 0 |
| NFL_rec | none | NO | 0 | 0 | 0 | 0 | 0 | 0 |
| NFL_rec_yds | none | NO | 0 | 0 | 0 | 0 | 0 | 0 |
| NFL_rush_yds | none | NO | 0 | 0 | 0 | 0 | 0 | 0 |

Arm definitions: `NO_ORIG` = 80-94c NO closest to 87c; `YES_ALT_BASE` = lowered YES threshold in 80-96c closest to 90c; `YES_ALT_FRI` = same gated by FRI_GATE; `NO_N1` = exact N+1 higher NO threshold. NO_ORIG_FRI is the paired NO_ORIG subset on FRI_GATE keys.

| Cell | Arm | n | games/days | hit | bust | bust gid CI95 | bust date CI95 | mean ask | ROI ceil | ROI gid CI95 | ROI date CI95 | p(date ROI>0) |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---|---|---:|
| NBA_pts | NO_ORIG | 1256 | 104/16 | 86.86% | 13.14% | [11.47%, 14.83%] | [11.59%, 15.08%] | 0.8755 | -2.07% | [-4.02%, -0.06%] | [-4.34%, -0.30%] | 0.9895 |
| NBA_pts | NO_ORIG_FRI | 656 | 103/16 | 86.89% | 13.11% | [11.04%, 15.13%] | [11.65%, 14.80%] | 0.8727 | -1.75% | [-4.10%, +0.66%] | [-3.72%, -0.09%] | 0.9825 |
| NBA_pts | YES_ALT_FRI | 346 | 102/16 | 86.71% | 13.29% | [9.86%, 16.97%] | [10.00%, 16.39%] | 0.8636 | -0.96% | [-5.20%, +2.88%] | [-4.64%, +2.93%] | 0.6982 |
| NBA_pts | YES_ALT_BASE | 593 | 104/16 | 84.65% | 15.35% | [12.70%, 18.18%] | [12.35%, 18.82%] | 0.8579 | -2.72% | [-6.33%, +0.20%] | [-6.65%, +0.68%] | 0.9315 |
| NBA_pts | NO_N1 | 0 | — | — | — | — | — | — | — | — | — | — |
| NBA_reb | NO_ORIG | 1129 | 104/16 | 86.45% | 13.55% | [11.63%, 15.50%] | [12.22%, 15.58%] | 0.8743 | -2.42% | [-4.62%, -0.38%] | [-4.58%, -0.96%] | 0.9995 |
| NBA_reb | NO_ORIG_FRI | 462 | 104/16 | 87.66% | 12.34% | [9.42%, 15.47%] | [10.36%, 14.82%] | 0.8763 | -1.28% | [-4.56%, +1.99%] | [-4.02%, +0.85%] | 0.8781 |
| NBA_reb | YES_ALT_FRI | 362 | 102/16 | 90.33% | 9.67% | [6.63%, 12.85%] | [6.73%, 12.47%] | 0.8823 | +1.08% | [-2.50%, +4.30%] | [-1.57%, +4.27%] | 0.2379 |
| NBA_reb | YES_ALT_BASE | 885 | 104/16 | 87.12% | 12.88% | [10.78%, 14.84%] | [10.67%, 14.61%] | 0.8798 | -2.23% | [-4.40%, -0.03%] | [-4.37%, +0.02%] | 0.9740 |
| NBA_reb | NO_N1 | 0 | — | — | — | — | — | — | — | — | — | — |
| NBA_ast | NO_ORIG | 912 | 104/16 | 85.64% | 14.36% | [12.37%, 16.39%] | [12.34%, 16.42%] | 0.8743 | -3.33% | [-5.60%, -1.03%] | [-5.44%, -1.14%] | 0.9965 |
| NBA_ast | NO_ORIG_FRI | 390 | 104/16 | 83.08% | 16.92% | [13.43%, 20.26%] | [13.17%, 20.16%] | 0.8741 | -6.21% | [-9.88%, -2.31%] | [-9.76%, -1.89%] | 0.9955 |
| NBA_ast | YES_ALT_FRI | 221 | 95/16 | 85.52% | 14.48% | [10.38%, 18.69%] | [8.86%, 21.06%] | 0.8873 | -4.84% | [-9.50%, -0.54%] | [-11.86%, +0.84%] | 0.9510 |
| NBA_ast | YES_ALT_BASE | 456 | 103/16 | 87.72% | 12.28% | [9.38%, 15.25%] | [9.37%, 15.20%] | 0.8850 | -2.14% | [-5.48%, +1.12%] | [-5.38%, +0.94%] | 0.9200 |
| NBA_ast | NO_N1 | 0 | — | — | — | — | — | — | — | — | — | — |
| NBA_tpm | NO_ORIG | 1131 | 104/16 | 86.30% | 13.70% | [11.73%, 15.60%] | [11.46%, 15.80%] | 0.8725 | -2.34% | [-4.48%, -0.38%] | [-4.73%, -0.01%] | 0.9760 |
| NBA_tpm | NO_ORIG_FRI | 312 | 101/16 | 85.90% | 14.10% | [10.26%, 18.18%] | [8.93%, 19.29%] | 0.8730 | -2.86% | [-7.31%, +1.42%] | [-8.63%, +2.62%] | 0.8356 |
| NBA_tpm | YES_ALT_FRI | 181 | 87/16 | 87.85% | 12.15% | [7.47%, 16.95%] | [8.16%, 16.67%] | 0.8667 | -0.08% | [-5.65%, +5.30%] | [-4.94%, +4.58%] | 0.5062 |
| NBA_tpm | YES_ALT_BASE | 607 | 104/16 | 86.66% | 13.34% | [10.60%, 16.26%] | [11.55%, 15.11%] | 0.8635 | -1.05% | [-4.20%, +1.96%] | [-2.92%, +1.12%] | 0.8461 |
| NBA_tpm | NO_N1 | 476 | 102/16 | 94.12% | 5.88% | [3.90%, 7.92%] | [4.16%, 7.50%] | 0.9536 | -2.33% | [-4.41%, -0.42%] | [-4.13%, -0.61%] | 0.9965 |
| NHL_points | NO_ORIG | 1294 | 99/14 | 88.10% | 11.90% | [9.54%, 14.36%] | [9.98%, 14.14%] | 0.8773 | -0.86% | [-3.65%, +1.66%] | [-3.39%, +1.45%] | 0.7531 |
| NHL_points | NO_ORIG_FRI | 149 | 75/14 | 91.95% | 8.05% | [3.60%, 12.95%] | [4.72%, 12.20%] | 0.8724 | +3.95% | [-1.65%, +9.16%] | [-0.80%, +7.48%] | 0.0420 |
| NHL_points | YES_ALT_FRI | 0 | — | — | — | — | — | — | — | — | — | — |
| NHL_points | YES_ALT_BASE | 1 | 1/1 | 100.00% | 0.00% | n/a | n/a | 0.8000 | +21.95% | n/a | n/a | nan |
| NHL_points | NO_N1 | 24 | 19/12 | 91.67% | 8.33% | [0.00%, 21.74%] | [0.00%, 25.00%] | 0.9596 | -5.46% | [-19.36%, +3.30%] | [-21.62%, +3.29%] | 0.8791 |

### Paired comparisons (F3)

| Cell | Comparison | n | bust diff pp (alt-base) | bust gid CI95 | bust date CI95 | ROI diff pp | ROI gid CI95 | ROI date CI95 | dBrier (alt-base, <0 better) | dLogLoss (alt-base, <0 better) |
|---|---|---:|---:|---|---|---:|---|---|---:|---:|
| NBA_pts | YES_ALT_FRI_vs_NO_ORIG_FRI_SUBSET | 346 | -0.58 | [-0.06061, +0.04735] | [-0.05667, +0.04142] | +1.10 | [-0.04864, +0.07136] | [-0.03936, +0.07155] | -0.005088 | -0.013145 |
| NBA_pts | YES_ALT_BASE_vs_NO_ORIG | 593 | +0.67 | [-0.03722, +0.05074] | [-0.04090, +0.05650] | +0.42 | [-0.04722, +0.05669] | [-0.05468, +0.05739] | +0.004516 | +0.011831 |
| NBA_pts | YES_ALT_FRI_vs_NO_N1 | 0 | — | — | — | — | — | — | — | — |
| NBA_reb | YES_ALT_FRI_vs_NO_ORIG_FRI_SUBSET | 362 | -2.21 | [-0.07337, +0.02574] | [-0.06529, +0.01253] | +2.02 | [-0.03970, +0.08055] | [-0.01726, +0.06752] | -0.018689 | -0.050458 |
| NBA_reb | YES_ALT_BASE_vs_NO_ORIG | 885 | -0.68 | [-0.03761, +0.02368] | [-0.03535, +0.01841] | +0.23 | [-0.03444, +0.03662] | [-0.02518, +0.03404] | -0.005621 | -0.015356 |
| NBA_reb | YES_ALT_FRI_vs_NO_N1 | 0 | — | — | — | — | — | — | — | — |
| NBA_ast | YES_ALT_FRI_vs_NO_ORIG_FRI_SUBSET | 221 | -4.52 | [-0.11574, +0.02337] | [-0.12654, +0.04603] | +3.39 | [-0.04126, +0.10777] | [-0.06682, +0.11834] | -0.029686 | -0.072218 |
| NBA_ast | YES_ALT_BASE_vs_NO_ORIG | 456 | -3.07 | [-0.07559, +0.01509] | [-0.07408, +0.01896] | +1.92 | [-0.03206, +0.06777] | [-0.03476, +0.07073] | -0.020708 | -0.050303 |
| NBA_ast | YES_ALT_FRI_vs_NO_N1 | 0 | — | — | — | — | — | — | — | — |
| NBA_tpm | YES_ALT_FRI_vs_NO_ORIG_FRI_SUBSET | 181 | +1.66 | [-0.04577, +0.07955] | [-0.03409, +0.06704] | -0.94 | [-0.08186, +0.06706] | [-0.06524, +0.04739] | +0.014154 | +0.041762 |
| NBA_tpm | YES_ALT_BASE_vs_NO_ORIG | 607 | +0.82 | [-0.02956, +0.04737] | [-0.02645, +0.04022] | -0.10 | [-0.04560, +0.04134] | [-0.03763, +0.03852] | +0.005323 | +0.013631 |
| NBA_tpm | YES_ALT_FRI_vs_NO_N1 | 52 | +7.69 | [-0.03636, +0.19306] | [-0.01854, +0.19618] | +2.52 | [-0.10259, +0.14752] | [-0.11234, +0.12956] | +0.063766 | +0.192140 |
| NHL_points | YES_ALT_FRI_vs_NO_ORIG_FRI_SUBSET | 0 | — | — | — | — | — | — | — | — |
| NHL_points | YES_ALT_BASE_vs_NO_ORIG | 1 | -100.00 | n/a | n/a | +121.95 | n/a | n/a | -0.587925 | -1.349023 |
| NHL_points | YES_ALT_FRI_vs_NO_N1 | 0 | — | — | — | — | — | — | — | — |

**Reading the F3 table:** a positive ROI diff means the alt arm beat the base arm per-leg after exact fees; a negative bust diff means the alt arm had lower bust rate. F3 is a single Dec-2026 window with 16-17 ET dates and no historical confirmation; these numbers are exploratory and carry multiple-testing risk.

## 6. Multiplicity and formal test family

- Formal records: 112 total, 112 finite; BH q<=0.05: 0; Holm p<=0.05: 0; minimum BH q=0.9995002498750625.
- Bootstrap: 2000 cluster resamples for every CI/p-value; both `gid` (game) and `date` clusters reported.
- Because historical real-vig matched arms are absent, the pre-registered F1+F2 EDGE gate is false regardless of F3 multiplicity results; F3 signals cannot elevate the verdict to EDGE under the protocol.

## 7. Explicit confidence levels and limitations

- **Confidence: HIGH** on the data-coverage finding: real-vig historical F1/F2 alt ladders are absent (0/9 matched test-fold pairs; 1 training-only NHL points match). **Confidence: LOW** on any F3 cell-level ROI inference, because it is a single 16-17 date window with no walk-forward confirmation and multiple comparisons.
- No `translated_main_fair`, no synthetic ask ROI claims, no maker-ROI claims, no bets/API calls.
- F3 DNP exclusion used ET-converted NBA box JSONs (`nba_v2/box` + `nba_box`) and NHL box JSONs; missing box coverage cases were retained only when no DNP evidence existed (reported in JSON).
- Consensus-main historical NBA data only quotes main lines (1 line per player-game), and NHL/NFL `book_contract` only quotes adjacent lines; the full alt ladder exists only in the banned zero-vig translated rows. This is the binding limitation of the cross-stat extension.
- `frozen_evaluator.py` was not run because no compact per-row survivor prediction table is kept; no raw prediction dumps remain in `research/freebuff_runs/`.

## 8. Artifacts

- `fbq431_yes_alt_flip_cross_stat_floor_resilience_index.json` (all metrics, CIs, q-values, coverage)
- `fbq431_yes_alt_flip_cross_stat_floor_resilience_index.md` (this report)
- `fbq431_yes_alt_flip_cross_stat_floor_resilience_index.py` (reproducible script)

