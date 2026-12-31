# GB200-040-R1 — NCAAF H_calibration (refill pass 1): calibration upgrades vs the Kalshi price

**Lane:** GB200-040 (`H_calibration`, **NCAAF only**, never pooled) · **Pass:** refill pass 1 · **Date:** 2026-12-30 (PT) · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

New versioned report (`00_FBQ-GB200-040-R1_ncaaf_H_cali.md`; not git-tracked before this pass). Earlier NCAAF lane reports (033-R3, 034-R3, 035-R3, 036-R3, 037-R3, 038-R3, 039-R2 refill3) and their ledgers were read for dedup and red-team only; none were modified. No prior NCAAF H_calibration pass existed (NBA/NFL H_calibration are separate sports). Work dir: `research/freebuff_runs/00_FBQ-GB200-040-R1_ncaaf_H_cali_work/`.

## Summary

- **Question:** do calibration upgrades (Platt, beta, isotonic, shrinkage, logit-shrink, ridge-to-identity, recency weights, per-market, hierarchical partial pooling, cross-market transfer) make a NCAAF probability forecast beat the Kalshi price on Brier / log loss out of sample?
- **Data / universe (NCAAF only):** `kalshi_legs_85_95.csv.gz` NCAAF — **10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28**, **0 official holdout rows (≥ 2026-12-28)**. Baseline hit **87.41%** vs mean ask **90.06%** (**−2.65pp**) vs mean mid **87.44%** (**−0.03pp**); Brier ask **0.109830**, mid **0.108237**; log loss ask **0.377941**, mid **0.370383**. Ask calibration slope 0.809 (intercept +0.144, ECE **2.65pp**); mid slope 0.923 (intercept +0.143, ECE **0.80pp**).
- **No independent NCAAF model exists in the derived inputs.** `real_distinct_legs` cfb has only **68 rows** (5 dates, 29 games; 46 with `model_p` on 2 dates), and `model_p ≈ price − 0.0055` (**not** an independent model; Brier 0.123357 vs price 0.122913, **−0.000444**; 0 holdout rows). `real_legs_preholdout` has 49 NCAAF rows; `fs_parlay_legs` and `live_states_preholdout` have **0** NCAAF rows. Calibration was therefore tested on four forecasts: **PRICE_ASK** (Kalshi ask), **PRICE_MID** (mid reference), **MODEL_NOPRICE** (L2 logistic on pregame features, no price input), **MODEL_PFEAT** (L2 logistic on pregame features + `logit(mid)` + width).
- **Variant count:** **4 bases × 33 maps = 132 fitted calibration variants**; 9 slices × 2 outer schemes (LODO 58 date folds; GKF10 10-fold game-blocked CV) = **2,376 non-raw tests** (+72 raw reference rows; 2,448-row ledger). Prior NCAAF variants for combined Bonferroni: 9,601.
- **Headline: 0 CONFIRMED.** Discovery BH q≤0.10 (within base × scheme) positive-direction passes: **159 rows** (PRICE_ASK 60 LODO / 66 GKF10; MODEL_PFEAT 15 / 18; MODEL_NOPRICE 0 / 0; PRICE_MID 0 / 0). Global BH positive-direction: 113. **Bonferroni 0/0** (within pass α=0.05/2,376; combined with 9,601 prior = 0/0).
- **55 discovery-candidate rows (21 unique variants), all PRICE_ASK ask-shrinkage maps, all INCONCLUSIVE_NO_HOLDOUT.** They beat raw **ask** on Brier by +0.00012 to +0.00145 (3/3 time folds positive, both schemes, BH q 0.03–0.09), but **every one loses to raw mid** (gain vs mid −0.00073 to −0.00265). The gain is correcting the ask's ~2.65pp overpricing, not a new probability edge.
- **Recalibrating mid gains nothing:** PRICE_MID **0/594 BH passes**; best mid map is `logit_shrink_0.95` (ask89–91) +0.000184 Brier vs mid (p_cons 0.315, q 0.53–0.59, 2/3 folds). Raw mid is already calibrated in the 85–95 band.
- **No calibrated model beats the price (mid).** MODEL_NOPRICE raw Brier **0.110343** vs ask **0.109830** and mid **0.108237** (worse than both; 0 positive BH passes; best vs ask +0.001435 in ask89–91 but vs mid −0.000787, q 0.17–0.19, folds fail). MODEL_PFEAT raw Brier **0.109302** vs ask 0.109830 (+0.000528, p 0.365, 3/3 folds) but vs mid **−0.001065**; its best calibrated ask-gain is `shrink_base_0.20` Total **+0.002119 / +0.002130** (LODO/GKF10, p 0.033, 3/3) but vs mid **−0.000831 / −0.000819** and q_bh 0.128 / 0.112 (fails q≤0.10). All MODEL bases fail the predeclared mid gate → **0 model discovery candidates**.
- **Holdout (scored once, frozen):** official NCAAF holdout rows = **0** (Kalshi max 2026-11-28; `real_distinct_legs` cfb max placed 2026-12-26). Supplemental `real_ticket_legs_export.csv` (UTC→America/New_York ET): 24 rows ≥ 2026-12-28 ET, **13 settled rows, one game (HOU-ORE, 2026-12-29 ET), 13/13 hit, mean fill 0.8823**. Frozen top-3 global ask maps (`logit_shrink_0.90`, `platt`, `beta`) all **lose** vs raw fill price on this all-hit one-game sample: Brier 0.021932 / 0.022700 / 0.019108 vs raw 0.016269 (gain −0.005663 / −0.006431 / −0.002839; log loss gain −0.02445 / −0.02888 / −0.01673). One game cannot confirm or reject any map. **CONFIRMED = 0.**
- **Red-team of prior NCAAF lane candidates (descriptive):** all prior KEEP cells stay positive after calibration adjustment (residual vs calibrated probability **+7.6pp to +10.6pp**; global calibration maps slightly worsen Brier inside these 96–100% cells), so their edge is **not** a calibration artifact. Prior AVOID cells remain negative. Not counted as new candidate tests.

## Candidate table (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

`price` = mean Kalshi ask (prior-lane convention) with mid shown for reference; `ΔBrier` = raw ask Brier − map Brier (positive = map better); `vs mid` in parentheses. Fold stability = chronological date folds F1/F2/F3 (LODO, n≥15 each). All rows are **NCAAF**. Holdout column is the official holdout (0 rows for every row); the supplemental one-game score is reported separately below.

| Sport | Rule (base \| map \| slice) | Disc. n / hit / ask (mid) | Disc. ΔBrier vs ask (vs mid), LODO / GKF10 | Fold stability (F1/F2/F3) | BH q base×scheme LODO / GKF10 | Holdout n / hit / price | Verdict |
|---|---|---|---:|---|---|---:|---|
| NCAAF | PRICE_ASK \| `logit_shrink_0.80` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | **+0.001450** (+0.001450) / **+0.001450** (+0.001450); vs mid −0.001499 | 3/3 (+0.000841 / +0.003150 / +0.000400) | 0.092 / 0.084 | 0 / — / — | **INCONCLUSIVE** (no official holdout; loses to mid) |
| NCAAF | PRICE_ASK \| `per_mkt_isotonic` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001439 (−0.001511) / +0.001341 (−0.001608) | 3/3 | 0.085 / 0.077 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_ASK \| `hier_platt_a0.75` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001398 (−0.001551) / +0.001395 (−0.001555) | 3/3 | 0.056 / 0.053 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_ASK \| `isotonic` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001358 (−0.001591) / +0.001347 (−0.001603) | 3/3 (+0.001117 / +0.002333 / +0.000617) | 0.042 / 0.040 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_ASK \| `hier_platt_a0.50` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001381 (−0.001568) / +0.001391 (−0.001558) | 3/3 | 0.052 / 0.047 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_ASK \| `platt` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001293 (−0.001656) / +0.001326 (−0.001623) | 3/3 (+0.001008 / +0.002204 / +0.000677) | 0.038 / 0.034 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_ASK \| `xfer_Spread_to_Total` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000435 (−0.001158) / +0.000460 (−0.001133) | 3/3 | 0.030 / 0.027 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_ASK \| `platt` \| ask89–91 | 2,859 / 86.36% / 90.02% (87.73%) | +0.001193 (−0.001029) / +0.001240 (−0.000982) | 3/3 (+0.001120 / +0.002191 / +0.000049) | 0.092 / 0.071 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_ASK \| `platt` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000657 (−0.000936) / +0.000683 (−0.000910) | 3/3 (+0.000316 / +0.001413 / +0.000222) | 0.092 / 0.071 | 0 / — / — | **INCONCLUSIVE** (supplemental 13-row one-game ΔBrier −0.00643) |
| NCAAF | PRICE_ASK \| `shrink_base_0.10` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000122 (−0.001471) / +0.000124 (−0.001469) | 3/3 | 0.031 / 0.030 | 0 / — / — | **INCONCLUSIVE** |
| NCAAF | PRICE_MID \| `logit_shrink_0.95` \| ask89–91 (best mid map) | 2,859 / 86.36% / 90.02% (87.73%) | vs ask +0.002406; **vs mid +0.000184** | 2/3 (F3 −0.000189) | 0.525 / 0.589 (p 0.315) | 0 / — / — | **NOT CONFIRMED** (BH fail) |
| NCAAF | MODEL_PFEAT \| raw (no calibration) \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000528 (−0.001065) / +0.000515 (−0.001078), p 0.365 / 0.400 | 3/3 | — | 0 / — / — | **NOT CONFIRMED** (loses to mid) |
| NCAAF | MODEL_PFEAT \| `shrink_base_0.20` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.002119 (−0.000831) / +0.002130 (−0.000819), p 0.033 | 3/3 (+0.002400 / +0.001676 / +0.002234) | 0.128 / 0.112 | 0 / — / — | **NOT CONFIRMED** (BH fail; loses to mid) |
| NCAAF | MODEL_PFEAT \| `platt` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000774 (−0.000818) / +0.000710 (−0.000883) | 3/3 | 0.180 / 0.194 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | MODEL_NOPRICE \| raw \| all | 10,816 / 87.41% / 90.06% (87.44%) | −0.000513 (−0.002106) / −0.000535 (−0.002127) | 0/3 | — | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | Real `model_p` (46 rows, 2 dates) | 46 / 84.78% / 84.61% price (model 84.05%) | Brier 0.123357 vs price 0.122913 (−0.000444) | n/a (2 dates) | n/a | 0 / — / — | **INCONCLUSIVE** (insufficient data) |

*Full 2,448-row ledger and all 55 discovery-candidate rows are in `ledger_calibration_R1_NCAAF.csv` and `summary_R1_NCAAF.json`.*

## Family results and multiplicity

| Forecast base | BH q≤0.10 positive passes (LODO / GKF10) | Best ΔBrier vs primary | Best map / slice | Min q (base×scheme) | Beats raw mid? |
|---|---:|---:|---|---:|---|
| PRICE_ASK (base = ask) | 60 / 66 of 297 | +0.001450 vs ask | `logit_shrink_0.80` Total | 0.0082 | **No** (all negative vs mid) |
| PRICE_MID (base = mid) | 0 / 0 of 297 | +0.000184 vs mid | `logit_shrink_0.95` ask89–91 | 0.2085 | n/a (0 BH pass) |
| MODEL_NOPRICE | 0 / 0 of 297 | +0.001435 vs ask (ask89–91) | `shrink_base_0.50` ask89–91 | 0.0084 | **No** (−0.000787) |
| MODEL_PFEAT | 15 / 18 of 297 | +0.002119 vs ask (Total) | `shrink_base_0.20` Total | 0.0089 | **No** (best vs mid −0.000051 in 60m) |

- **Multiplicity:** BH q=0.10 within base × scheme over 297 variant×slice tests per base/scheme (33 maps × 9 slices); global BH over all 2,376 non-raw tests; Bonferroni α=0.05/2,376 (threshold 2.1e-5) and combined with **9,601 prior NCAAF variants** (threshold 4.2e-6). **Bonferroni passes: 0 within pass, 0 combined.** Global BH positive-direction passes: 113 rows (all ask-correction or MODEL_PFEAT vs ask; none beats mid).
- **Cluster testing:** conservative p = max(game-cluster score p [1,306 games], date-cluster score p [58 dates]); paired per-row Brier loss difference; log-loss gains stored in ledger for every row. Predeclared discovery gate: non-raw, n≥100, BH q≤0.10 in **both** schemes, ΔBrier > 1e-5 in both, fold stability (≥2 valid folds, all positive) in both; MODEL bases additionally require positive ΔBrier vs raw mid in both. **55 rows (21 unique maps) pass; all PRICE_ASK; all INCONCLUSIVE_NO_HOLDOUT; 0 CONFIRMED.**

## Calibration diagnostics (discovery, n=10,816)

- **Ask:** mean 0.9006 vs hit 0.8741; ECE 2.65pp; Platt slope **0.809**, intercept +0.144. By market: Spread hit 88.14% vs ask 90.05% (−1.91pp); Total 86.24% vs 90.09% (−3.85pp); ML 88.91% vs 89.96% (−1.05pp). The overpricing is worst in **Total** (this drives the top candidate rows).
- **Mid:** mean 0.8744 vs hit 0.8741; ECE 0.80pp; Platt slope **0.923**, intercept +0.143. By market: Spread +0.29pp, Total −0.43pp, ML −0.51pp (mid edge). Same-width pattern: narrow ≤1c hit 88.98% vs mid 89.27%; wide >25c hit 80.0% vs mid 74.2% (mid under-predicts hit in very wide quotes) — but no map improves mid OOS overall (all q > 0.20).
- **Why ask maps “win” and mid maps do not:** ask is a biased probability benchmark (you pay the offer); shrinking ask down toward the base rate or mid lowers Brier vs raw ask by 0.0001–0.0015, while raw mid is already at the hit rate (87.44% vs 87.41%). None of the maps beats raw mid, so this is a price-level correction, not a forecasting edge. Time-fold consistency reflects the ask gap being negative in all three folds (F1 −1.94pp, F2 −4.08pp, F3 −1.95pp).
- **Model vs price:** the no-price feature model is worse than both ask and mid. The price+features model is slightly better than raw ask on Brier but worse than raw mid; calibration does not close the gap to mid (best gain vs mid −0.000051, not significant, n=6,798 60m).

## Holdout (frozen, scored once, reported separately)

- **Official holdout:** `kalshi_legs_85_95` NCAAF max date **2026-11-28**; `real_distinct_legs` cfb max placed **2026-12-26**; **0 rows ≥ 2026-12-28** in either. `fs_parlay_legs` / `live_states` have 0 NCAAF rows. Thus no official NCAAF holdout exists; **no rule can be CONFIRMED**.
- **Supplemental export** (`real_ticket_legs_export.csv`, UTC placed → America/New_York ET `slate_date`): 24 NCAAF rows ≥ 2026-12-28 ET; **13 settled rows** (2026-12-29, one game NCAAF:26DEC29HOUORE), all side=no Total/TeamTotal, **13/13 hit**, mean fill **0.8823**. 11 rows on 2026-12-30 are unfinalized.
- **Frozen maps selected on discovery only** (top-3 global ask maps, BH/fold pass): `logit_shrink_0.90`, `platt` (b=[0.1435, 0.8094]), `beta` (b=[−2.711, −7.261, −1.659]). On the 13 settled rows: raw fill Brier **0.016269**, log loss **0.126774**; maps: logit_shrink_0.90 Brier 0.021932 (gain **−0.005663**), log loss 0.151224 (−0.02445); platt Brier 0.022700 (−0.006431), log loss 0.155658 (−0.02888); beta Brier 0.019108 (−0.002839), log loss 0.143508 (−0.01673). All maps shrink the 88.2% price down to 85.7–86.7% and lose on an all-hit sample. **One game, 13 all-hit rows: not confirmable or rejectable.** Frozen selection uses no holdout outcomes (`frozen_maps_R1.json`).

## Red-team of prior NCAAF lane candidates under calibration framing (descriptive, not counted as new candidates)

`resid` = hit rate − mean calibrated probability (positive = rule still adds accuracy after global calibration); `Brier gain` = raw Brier − calibrated Brier inside the cell (positive = calibration helps the cell). Calibration maps used: LODO `PRICE_ASK | shrink_base_0.20` and `PRICE_MID | isotonic`.

| Prior candidate | n | Hit | Ask | Mid | Edge ask | Edge mid | Resid vs ask-map | Resid vs mid-map | Brier gain ask-map | Brier gain mid-map |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 033-R2/R3 KEEP `Spread&line≤7&no&60m&≤1c` | 298 | 97.99% | 89.35% | 88.85% | +8.64pp | +9.14pp | +9.03pp | +9.44pp | −0.0006 | −0.0007 |
| 033-R3 KEEP + `pos=away` | 196 | 99.49% | 89.74% | 89.24% | +9.74pp | +10.24pp | +10.21pp | +10.56pp | −0.0007 | −0.0008 |
| 033-R3 KEEP + `ask≥0.89` | 168 | 100.0% | 91.45% | 90.95% | +8.55pp | +9.05pp | +9.36pp | +9.46pp | −0.0013 | −0.0011 |
| 033-R3 KEEP `ladder=7&no&60m&≤1c` | 319 | 98.43% | 90.30% | 89.80% | +8.13pp | +8.63pp | +8.71pp | +8.74pp | −0.0006 | −0.0007 |
| 038-R3 KEEP `60m&Spread&yes&≤1c` | 134 | 96.27% | 89.04% | 88.54% | +7.22pp | +7.72pp | +7.57pp | +8.17pp | −0.0002 | −0.0003 |
| 038-R3 KEEP `game_spread 8–14&no&≤2c` | 193 | 97.93% | 90.65% | 90.02% | +7.27pp | +7.90pp | +7.92pp | +7.91pp | −0.0008 | −0.0003 |
| 033-R3 AVOID `tickers 7–10` | 3,112 | 83.90% | 90.37% | 85.09% | −6.47pp | −1.19pp | −5.88pp | −1.39pp | +0.0006 | −0.0001 |
| 033-R3 AVOID `rows 5–8` | 1,964 | 83.45% | 90.44% | 84.30% | −6.99pp | −0.85pp | −6.38pp | −1.07pp | +0.0006 | −0.0001 |
| 033-R3 AVOID `yes&width>5c&noML` | 544 | 75.92% | 91.19% | 82.17% | −15.27pp | −6.25pp | −14.51pp | −6.67pp | +0.0015 | −0.0022 |
| 039-R3 LEAD `Spread&no&60m` | 3,347 | 89.60% | 90.12% | 87.53% | −0.51pp | +2.07pp | +0.02pp | +2.16pp | −0.0000 | −0.0000 |

- **Reading:** prior KEEP edges are **not** explained by a global calibration error (residual stays +7.6pp to +10.6pp; the global maps actually worsen Brier slightly inside these high-hit cells). Prior AVOID cells remain negative after adjustment. This does not confirm any prior rule (they still have 0 official holdout); it shows calibration corrections and situation filters are separate effects. `Spread&no&60m` (broader lead) is slightly negative vs ask but +2.07pp vs mid; ask-map adjustment leaves ~0 residual vs ask.

## Variant count and multiple testing

- **Variant count:** **4 forecast bases × 33 calibration maps = 132 fitted calibration variants** (`platt`, `beta`, `isotonic`, `shift_only`, 4 `shrink_base_w`, `shrink_half_0.20`, 4 `logit_shrink_s`, 5 `ridge_id_lam`, 3 `wplatt_hl`, 4 `per_mkt_*`, 3 `hier_platt_a`, 5 `xfer_*`). **Tests:** × 9 slices × 2 schemes = **2,376 non-raw tests** (+72 raw reference rows = 2,448 ledger rows). **Red-team checks:** 10 descriptive prior-candidate checks (not counted as new candidates). **Prior NCAAF variants** (033–039 lanes) ≈ 9,601; combined Bonferroni denominator 11,977.
- **BH q=0.10** within base × scheme (297 tests each): 600/2,376 rows pass any direction, **159 positive-direction** (all ask-correction or MODEL_PFEAT-vs-ask); **0** PRICE_MID, **0** MODEL_NOPRICE positive passes. **Global BH:** 113 positive. **Bonferroni:** 0 within pass, 0 combined. **Discovery candidates:** 55 rows / 21 unique maps (all PRICE_ASK, all INCONCLUSIVE_NO_HOLDOUT). **CONFIRMED: 0.**

## Measured progress toward the target (plainly)

- In the NCAAF 85–95 Kalshi band the price midpoint is already calibrated: **87.44% mid vs 87.41% hit** (Brier 0.108237). The executable offer (ask) sits **2.65pp above** the hit rate (Brier 0.109830).
- Calibration upgrades **do correct the ask overpricing** in discovery: 55 map×slice cells beat raw ask on Brier by up to **+0.00145** (Total), fold-stable 3/3, BH q 0.03–0.09. But every one **loses to raw mid**, and no map or model beats the price midpoint or reaches statistical confirmation (0 Bonferroni; 0 official holdout). The no-price model is worse than the price; the price+features model does not beat mid.
- Therefore there is **no new deployable probability edge or confirmed rule** from this lane. The practical takeaway for 80%+ legs: treat the **mid** as the calibrated probability and the **ask** as cost; do not read the ask as probability. Prior situation filters (e.g. `Spread&line≤7&no&60m&≤1c`, +8.6pp; `pos=away`, +9.7pp) retain their edge after calibration adjustment but still lack an official 2026 NCAAF holdout.
- More dates with official holdout outcomes (≥ 2026-12-28) — not more calibration variants — are needed to confirm anything here.

## Guardrails, integrity, and files

- **NCAAF only, never pooled.** Holdout cutoff `placed/dated ≥ 2026-12-28`; official holdout has 0 NCAAF rows. The supplemental export uses UTC→America/New_York ET `slate_date` (no raw UTC `[:10]` slicing). Discovery never reads holdout outcomes; frozen maps written before holdout scoring (`frozen_maps_R1.json`, selection uses discovery only) and applied once to 13 settled rows.
- **No synthetic-ask / ROI / EDGE claims.** Uses real observed Kalshi asks/mids only; no `translated_main_fair` rows; no maker-priced claim, so no maker fill simulation was needed. No ROI or selection claim is made; this lane tests proper scoring (Brier/log loss) of probability level only.
- **Read-only inputs only; no databases, recorders, live models, :8787, credentials, bets, or git operations touched.** No existing report/ledger was overwritten (new untracked file; `git ls-files` check showed no tracked target). No raw prediction dumps created (compact CSV/JSON only; no `*_preds.csv` / prediction parquet); work dir ~2 MB. Prior shared inputs untouched.
- **Compute:** lightweight local run, single process, ~40 s, <512 MB RAM, 10,816 rows — no heavy offload needed (no large joins, GBDT/MLP, or Monte Carlo loops).
- **Files** (all under `research/freebuff_runs/00_FBQ-GB200-040-R1_ncaaf_H_cali_work/`): `gb200_040_r1_calib.py`; `ledger_calibration_R1_NCAAF.csv` (2,448 rows); `references_R1_NCAAF.csv`; `redteam_prior_candidates_R1_NCAAF.csv`; `summary_R1_NCAAF.json`; `diagnostics_R1.json`; `frozen_maps_R1.json`; `multiple_testing_ledger_R1.jsonl`; `run_full.log`.
