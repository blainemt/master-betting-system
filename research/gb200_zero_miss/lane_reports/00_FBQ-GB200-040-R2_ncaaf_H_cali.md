# GB200-040-R2 — NCAAF H_calibration (refill pass 2): new universes, holdout score, and red-team of R1

**Lane:** GB200-040 (`H_calibration`, **NCAAF only**, never pooled) · **Pass:** refill pass 2 · **Date:** 2026-12-30 (PT) · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push, no credentials.

New versioned report: `00_FBQ-GB200-040-R2_ncaaf_H_cali.md` (not git-tracked before this pass). R1 report and its ledger were read for dedup and red-team only; no earlier report, shared input, or data was changed. Work dir: `research/freebuff_runs/gb200_040_r2_work/`.

## Summary

- **Question:** can recalibration (isotonic, Platt, beta, temperature, ridge-to-identity, shrinkage, recency, per-market / per-side / per-quote, blending) make a NCAAF probability forecast beat the price on Brier and log loss out of sample, and does it help the 80–95% band?
- **Main Kalshi universe (NCAAF only):** 10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28, **0 official holdout rows (≥ 2026-12-28)**. Hit **87.41%** vs mean ask **90.06%** (ECE 2.65pp, slope 0.809) vs mean mid **87.44%** (ECE 0.73pp, slope 0.923). Brier ask **0.109830**, mid **0.108237**; log loss ask **0.377941**, mid **0.370383**. Mid is already calibrated; the ask carries about +2.65pp overpricing.
- **New historical closing universe (2023 discovery / 2024 validation):** pregame-only NCAAF closing lines, after removing `ESPN Bet - Live Odds` live-quote contamination: moneyline 2,517 games (1,457 / 1,060), spread 3,011 (1,493 / 1,518), total 3,049 (1,520 / 1,529). Pregame fair odds are calibrated: 2023 hit 73.92% vs fair 74.35%; 2024 hit 71.98% vs fair 72.04%. In band 80–95, hit is above fair (2023 89.82% vs 87.71%, n=491; 2024 92.39% vs 87.18%, n=289), but no calibration map beats fair OOS.
- **New 2026 unified model extract:** 61 distinct settled legs (52 discovery: 26 games, 2 ET dates; 9 holdout: 1 game HOU-ORE, 2026-12-29 ET; 5 unfinalized legs not scored). Discovery hit 82.69%, model mean 83.01%, price mean 83.54%, corr 0.9993; model is **worse** than price (Brier 0.132413 vs 0.132127; log loss 0.426829 vs 0.425234). This is not an independent model.
- **Variant count:** **313 tests, 138 fitted variants** (C_ask 81, C_mid 81, H_ml 63, H_spread 19, H_total 19, A_model 28, A_price 22). After removing **18 all-slice C_ask/C_mid replication rows** (9 map families × 2 bases that overlap R1's PRICE_ASK/PRICE_MID grid), **295 tests / 120 fitted variants are new**. R1 had 132 fitted variants, 2,376 tests, 55 candidate rows (21 unique variants), 0 CONFIRMED. R2 red-team adds 126 tests of R1's 21 candidates; 0 CONFIRMED.
- **Headline: 0 CONFIRMED.** Discovery BH (family, positive raw direction) passes 25 rows for raw and 23 for price; global BH passes 5 rows; global Bonferroni passes 4 rows (all C_ask ask-shrinkage). **8 discovery candidates** (all C_ask `all` slice, all ask-shrinkage/recalibration maps) beat raw ask by +0.000138 to +0.000661 Brier with 3/3 time folds and pass the per-date gate, but **every one loses to raw mid** (−0.000932 to −0.001455). They are **INCONCLUSIVE** because official 2026 holdout rows = 0. No C_mid map beats mid (best +0.000069, p 0.318, BH 1.0). No H_ml/H_spread/H_total map beats its fair baseline with replication. No A_model/A_price map beats price. **No recalibrated forecast beats the price.**
- **Holdout (scored once, frozen):** official NCAAF holdout rows = 0. Frozen maps were applied once to 9 settled distinct supplemental legs (one game, 9/9 hit; model mean 0.9142 vs price mean 0.8678; Brier model 0.009110 vs price 0.019211). No frozen map beats the model; the best map vs raw fill (C_mid `per_market_side_platt`, +0.002213) still loses to the model by −0.007888. One game cannot confirm any map. **CONFIRMED = 0.**
- **Red-team of R1's 21 candidates (126 new tests, 6 slices):** 0/126 beat mid after BH (11/126 positive vs mid, all BH q≈1.0). R1's top map `logit_shrink_0.80 \| Total` reproduces +0.001450 Brier vs ask (vs mid −0.001499), but on the priority clean `narrow60m` slice it is **−0.003003** (0/3 folds), and only 47.5% of Total dates with n≥10 are positive (under the 0.60 gate). R1's ask-shrink candidates fix ask overpricing, not probability level.
- **Red-team of prior closing-line baseline (GB200-034/035):** prior numbers included live odds (`ESPN Bet - Live Odds`), which inflated 2024 hit to 80.72% vs fair 72.83% (+7.89pp), 117/117 at fair≥0.95 and 41/41 at fair≥0.97. After removing live rows: 2024 hit 71.98% vs fair 72.04%, 112/113 at fair≥0.95, 38/38 at fair≥0.97; 2023 hit 73.92% vs fair 74.35%. Prior live-included closing-edge claims must not be used.

## Prior state and non-duplication (REFILL PASS 2)

R1 (`00_FBQ-GB200-040-R1_ncaaf_H_cali.md`) tested 4 bases × 33 maps = 132 fitted variants on 9 slices × 2 schemes (LODO, GKF10) = 2,376 tests. R1 found 55 candidate rows / 21 unique ask-shrinkage variants, all lose to mid, 0 confirmed, 0 official holdout rows. R2 does not repeat R1's grid. R2 adds: (1) lighter-penalty/new map definitions (`platt_quad`, `temp_mle`, `linear_ols`, `hist_bin_10`, `iso_blend`, per-side/per-quote/per-market shrinkage, per-market ridge, new ridge/recency grids, new shrinkage strengths); (2) new slices `narrow60m` (60m and width ≤1c) and `side_no`; (3) pregame-only historical closing universes H_ml/H_spread/H_total with 2024 temporal validation; (4) the 2026 unified model extract A_model/A_price; (5) stricter finite-sample gates: fold stability, per-date positive fraction ≥0.60, and 2024 validation for historical bases; (6) red-team of R1's 21 candidates on new slices and holdout. The 18 C_ask/C_mid `all`-slice rows corresponding to R1 map families are marked replication only and are not counted as new.

## Candidate table (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

Kalshi `price` = mean ask; mid in parentheses. Brier gain is raw Brier − map Brier (positive = map better); vs mid/price shown in parentheses. Fold stability = chronological date folds F1/F2/F3 (LODO, n≥15 each). `unit_pos` = fraction of dates with n≥10 where the map is positive vs raw. All rows are **NCAAF**. Official holdout = 0 rows for every row; supplemental one-game score is separate.

| Sport | Rule (universe \| base \| map \| slice) | Discovery n / hit / price (mid) | Discovery ΔBrier vs raw (vs mid) | Fold stability / unit_pos | BH q family / global | Holdout n / hit / price | Verdict |
|---|---|---|---:|---|---:|---:|---|
| NCAAF | Kalshi \| C_ask \| `platt_quad` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000656 (−0.000937) | 3/3 / 0.60 | 0.0349 / 0.1347 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid) |
| NCAAF | Kalshi \| C_ask \| `ridge_id_2` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000658 (−0.000935) | 3/3 / 0.60 | 0.0349 / 0.1347 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid) |
| NCAAF | Kalshi \| C_ask \| `ridge_id_10` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000657 (−0.000936) | 3/3 / 0.60 | 0.0349 / 0.1347 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid) |
| NCAAF | Kalshi \| C_ask \| `ridge_id_50` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000655 (−0.000937) | 3/3 / 0.62 | 0.0349 / 0.1347 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid) |
| NCAAF | Kalshi \| C_ask \| `beta` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000657 (−0.000936) | 3/3 / 0.60 | 0.0349 / 0.1347 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid) |
| NCAAF | Kalshi \| C_ask \| `temp_mle` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000661 (−0.000932) | 3/3 / 0.60 | 0.0349 / 0.1347 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid) |
| NCAAF | Kalshi \| C_ask \| `recency_platt_hl14` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000606 (−0.000987) | 3/3 / 0.62 | 0.0349 / 0.1347 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid) |
| NCAAF | Kalshi \| C_ask \| `per_side_shrink10` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000138 (−0.001455) | 3/3 / 0.62 | 0.000284 / 0.001098 | 0 / — / — | **INCONCLUSIVE** (no 2026 holdout; loses to mid; passes Bonferroni global) |
| NCAAF | Kalshi \| C_ask \| `per_market_ridge10` \| all (not a candidate) | 10,816 / 87.41% / 90.06% (87.44%) | +0.000710 (−0.000883) | 3/3 / 0.56 | 0.0349 / 0.1347 | 0 / — / — | **NOT CONFIRMED** (fails per-date gate 0.56; loses to mid) |
| NCAAF | Kalshi \| C_mid \| `per_quote_platt` \| narrow60m | 2,964 / 90.65% / 89.70% (89.20%) | vs mid +0.000069 (vs ask −0.000052) | 2/3 / 0.53 | 1.0 / 1.0 | 0 / — / — | **NOT CONFIRMED** (p 0.318; folds fail; no holdout) |
| NCAAF | Hist. closing \| H_ml \| `per_ranked_platt` \| band80–95 | 491 / 89.82% / fair 87.71% (vig 90.48%) | vs fair +0.000879 (vs vig +0.001473) | 4/5 / 0.71 | 0.819 / 1.0 | 0 / — / — | **NOT CONFIRMED** (folds fail; p 0.122; 2024 val +0.000309 vs fair but −0.002584 vs vig) |
| NCAAF | Hist. closing \| H_spread \| `shrink_half_0.1` \| all | 1,493 / 49.16% / fair 50.26% (vig 50.86%) | vs fair −0.000003 (vs vig +0.000573) | 2/5 / 0.54 | 1.0 / 1.0 | 0 / — / — | **NOT CONFIRMED** (best map still below fair) |
| NCAAF | Hist. closing \| H_total \| `shrink_half_0.1` \| all | 1,520 / 50.86% / fair 50.16% (vig 51.22%) | vs fair −0.000007 (vs vig +0.000747) | 2/5 / 0.43 | 0.983 / 1.0 | 0 / — / — | **NOT CONFIRMED** (best map still below fair) |
| NCAAF | 2026 model \| A_model \| `blend_price_0.75` \| all | 52 / 82.69% / model 83.01% (price 83.54%) | vs model +0.000223 (vs price −0.000063) | 1/2 / 0.50 | 1.0 / 1.0 | 0 / — / — | **NOT CONFIRMED** (loses to price; 2 dates; not independent) |
| NCAAF | 2026 model \| A_price \| `shrink_half_0.10` \| band80–95 | 42 / 85.71% / price 88.07% (model 87.54%) | vs price −0.000196 (vs model +0.000203) | 0/1 / 0.50 | 1.0 / 1.0 | 0 / — / — | **NOT CONFIRMED** (all A_price maps lose to raw price) |

Holdout column for R2 candidates is the official holdout (0 rows). Supplemental one-game score: see below. Verdict labels follow the R2 ledger: 305 NOT CONFIRMED and 8 INCONCLUSIVE (discovery-only candidates with no 2026 holdout). **CONFIRMED = 0.**

## Red-team of R1's 21 candidate variants

R1's 21 PRICE_ASK candidate maps were refit with LODO on R2 Kalshi and scored on 6 slices (126 tests): `all`, `Total`, `narrow60m`, `side_no`, `Total_narrow60m`, `ask89_91`. Results (`out/redteam_R1_ledger.csv`):

- **100/126** rows are positive vs raw ask; **65/126** pass BH q≤0.10 vs ask. Only **11/126** are positive vs raw mid, and **0/126** pass BH q≤0.10 vs mid.
- Top R1 map `logit_shrink_0.80 \| Total`: n=4,353, hit 86.24%, ask 90.09%, mid 86.67%; ΔBrier vs ask **+0.001450** (p_cons 0.0086, BH q 0.021), vs mid **−0.001499**; folds 3/3 vs ask but `unit_pos_frac_n10` = **0.475** (fails 0.60 gate).
- Same map on priority clean slice `narrow60m`: n=2,964, ΔBrier vs ask **−0.003003** (p≈1.0, 0/3 folds), vs mid −0.002882. On `side_no`: −0.000220 vs ask. On `Total_narrow60m`: −0.000241 vs ask.
- Best R1 map vs mid is `logit_shrink_0.90 \| Total_narrow60m` +0.000244 (p_cons 0.292, BH q 1.0, folds fail); `xfer_Spread_to_Total \| narrow60m` +0.000234 vs mid (p 0.046, BH q 1.0, folds fail). Neither replicates.
- **R1 red-team verdict: NOT CONFIRMED.** R1's ask-shrink candidates correct ask overpricing only; they do not beat mid and do not survive the priority clean slice.
- On the 9 settled holdout legs (`out/redteam_R1_holdout.csv`): R1 `shrink_base_0.10/0.20/0.30/0.50` maps beat raw fill slightly (+0.0005 to +0.0021 Brier) only because the fill mean 0.8678 is below the discovery base 87.4% and all 9 legs hit; every one loses to the model by about −0.008 to −0.010 Brier. `platt`, `beta`, `logit_shrink_*`, `hier_platt_*`, `isotonic`, `wplatt_*`, `xfer_*` lose vs raw fill (up to −0.0069). One game; no confirmation.

## Live-odds contamination red-team (prior GB200-034/035)

Sources: NCAAF closing lines 2023–2024. Prior baseline included `ESPN Bet - Live Odds` rows; `out/redteam_live_contamination.csv`:

| Dataset | Scope | n | Hit | Fair mean | Vig mean | Hit − fair | Brier fair |
|---|---|---:|---:|---:|---:|---:|---:|
| pregame-only | all | 2,517 | 73.10% | 73.38% | 74.97% | −0.27pp | 0.172694 |
| pregame-only | 2023 | 1,457 | 73.92% | 74.35% | 76.06% | −0.43pp | 0.168208 |
| pregame-only | 2024 | 1,060 | 71.98% | 72.04% | 73.48% | −0.06pp | 0.178861 |
| prior includes live | 2024 | 1,084 | 80.72% | 72.83% | 74.24% | **+7.89pp** | 0.141031 |
| pregame-only | fair≥0.95 | 113 | 99.12% (112/113) | 96.47% | 98.74% | +2.65pp | 0.009505 |
| prior includes live | fair≥0.95 | 117 | 100% (117/117) | 96.52% | 98.76% | +3.48pp | 0.001283 |
| pregame-only | fair≥0.97 | 38 | 100% (38/38) | 97.42% | 99.26% | +2.58pp | 0.000671 |
| prior includes live | fair≥0.97 | 41 | 100% (41/41) | 97.42% | 99.28% | +2.58pp | 0.000668 |

The prior closing-line zero-miss result was driven by live odds contamination. Corrected pregame-only closing fair odds are calibrated overall; the residual favorable tail is small (113 and 38 games) and does not give a confirmed calibration edge. Prior live-included closing numbers must be discarded.

## Holdout (frozen rule scored once)

- **Official holdout (≥ 2026-12-28 ET):** 0 NCAAF rows in Kalshi 85–95; 0 rows in the main `real_distinct_legs` universe.
- **Supplemental settled holdout:** 9 distinct settled legs from `real_ticket_legs_export.csv`, all one game (HOU-ORE, 2026-12-29 ET), **9/9 hit**, mean fill 0.8678, mean model 0.9142. Model Brier 0.009110 vs price 0.019211; model log loss 0.09078 vs price 0.14297. The model beats the price on these 9 legs, but the sample is one game and the discovery model is worse than price with corr 0.9993; no confirmation is possible.
- **Frozen maps:** 79 rows scored once (`out/holdout_ledger.csv`, maps frozen from discovery only in `out/frozen_maps.json`). No map beats the model (best map vs model is still about −0.0079 Brier). Best vs raw fill: C_mid `per_market_side_platt` +0.002213 Brier (pred mean 0.8742; vs model −0.007888); C_ask `shrink_base_0.25` +0.001170 (vs model −0.008931); most maps (`platt`, `beta`, `logit_shrink_*`, `recency_platt_*`, `per_market_*`, `iso*`) lose vs raw fill, down to −0.0069. Shrinkage maps gain slightly only because fill is below the 87.4% base and all 9 legs hit. **Holdout verdict: INCONCLUSIVE; CONFIRMED = 0.**

## Variant count and multiple testing

- **R2 calibration ledger:** 313 tests, 138 fitted variants (family × variant); 295 new tests / 120 new fitted variants after excluding 18 C_ask/C_mid all-slice R1-family replications. Slices: C_ask/C_mid = all, narrow60m, side_no (LODO); H_ml = all, band80_95, band85_95 (LODO + 2024 temporal validation); H_spread/H_total = all (LODO + 2024 validation); A_model/A_price = all, band80_95 (leave-one-group/date out, 2 dates).
- **Discovery BH q≤0.10:** 25 positive rows vs raw, 23 vs price; **global BH:** 5 positive rows; **global Bonferroni:** 4 positive rows (all C_ask ask-shrinkage, all lose to mid). **Discovery candidates:** 8 rows, all C_ask all-slice; all INCONCLUSIVE_NO_HOLDOUT. **CONFIRMED: 0.**
- **R1 red-team:** 126 tests; 65 BH passes vs ask; **0 BH passes vs mid**. Not counted as new candidate variants.
- **Combined view:** R1 prior NCAAF variants 9,601 + R1 pass 132 fitted + R2 120 new = 9,853+ fitted calibration variants without a confirmed beat of the price. The multiple-testing ledger is in `out/variant_ledger.csv` (313 rows) and `out/redteam_R1_ledger.csv` (126 rows).

## Measured progress toward the target (plainly)

- In the NCAAF 85–95 Kalshi band the **mid is already calibrated**: 87.44% mid vs 87.41% hit (Brier 0.108237). The executable ask is 2.65pp above hit.
- Recalibration **does correct the ask overpricing** in discovery: up to +0.000710 Brier vs ask (per-market ridge) and 8 gated candidates at +0.000138..+0.000661, with 3/3 time folds. But every one **loses to raw mid**, and no map beats mid in C_mid. This is cost correction, not a probability edge.
- The 2023–2024 pregame closing-line universes confirm the same pattern: fair closing odds are calibrated overall; no map beats them OOS in 2024. The 80–95 band has hit above fair historically, but calibration maps do not convert that into a replicated OOS gain.
- The 2026 model extract has model ≈ price (corr 0.9993) and is slightly worse in discovery. On the 9-leg, one-game holdout it beats price, but this cannot confirm anything. No deployable probability edge or confirmed rule comes from this lane. For 80%+ legs, treat **mid as the calibrated probability** and ask as cost; more official 2026-12-28+ settled dates — not more calibration variants — are needed to confirm any rule.

## Guardrails, compute, and files

- **NCAAF only, never pooled.** Holdout cutoff `placed/dated ≥ 2026-12-28` ET; supplemental export uses UTC→America/New_York ET `slate_date` (no raw UTC `[:10]` slicing). Discovery never reads holdout outcomes; frozen maps written before holdout scoring and applied once.
- **No synthetic-ask / ROI / EDGE claims.** Uses real observed Kalshi asks/mids and real closing lines only; no `translated_main_fair` rows; no maker-priced claim, so no maker fill simulation was needed. No bets, orders, recorders, live models, :8787, credentials, or git operations touched. All databases were read-only and not opened for writing; no raw prediction dumps created (compact CSVs/JSON only). Work dir is about 3.1 MB; shared inputs and other studies' files untouched.
- **Compute:** discovery run and R1 red-team were offloaded to Agent37 via the fleet router (discovery succeeded in 54 s, est. $0.0006; red-team succeeded in 23.7 s after a 33.5 s failed first run, est. ~$0.00042 each). Holdout scoring (9 rows) and summary checks ran locally and stayed lightweight (<512 MB RAM).
- **Files** (all under `research/freebuff_runs/gb200_040_r2_work/`): `prep_inputs.py`; `inputs/` compact source extracts (`kalshi_ncaaf.csv`, `model_ncaaf_discovery.csv`, `holdout_model.csv`, `hist_ml.csv`, `hist_ml_liveinj.csv`, `hist_spread.csv`, `hist_total.csv`); `prep_diag.json`; `gb200_040_r2_calib.py`; `gb200_040_r2_redteam.py`; `out/variant_ledger.csv` (313 rows); `out/references.csv`; `out/discovery_summary.json`; `out/frozen_maps.json`; `out/holdout_ledger.csv` (79 rows); `out/holdout_summary.json`; `out/redteam_live_contamination.csv`; `out/redteam_R1_ledger.csv` (126 rows); `out/redteam_R1_holdout.csv`; `out/redteam_summary.json`; Agent37 logs/results under `agent37_discovery/`, `agent37_redteam/`, `agent37_redteam2/`.
