# GB200-040 — NCAAF H_calibration (base pass): calibration upgrades and the price

**Lane:** GB200-040 (`H_calibration`, **NCAAF only**, never pooled) · **Pass:** base (new variants, no repeat of R1/R2/R3) · **Date:** 2026-12-30 (PT) · **Research only:** no bets, no orders, no database access/writes, no live-system edits, no git commit/push.

New versioned report (`00_FBQ-GB200-040_ncaaf_H_calibra.md`; not git-tracked before this pass). Earlier R1 report and R1/R2/R3 ledgers were read for dedup only; no existing report or ledger was modified. Work dir: `research/freebuff_runs/00_FBQ-GB200-040_ncaaf_H_calibra_work/`.

## Summary

- **Question:** do new calibration upgrades beat the Kalshi price on Brier / log loss out of sample, and what is the right-side accuracy in the 80–95% band?
- **Universe (NCAAF only, read-only derived extract):** `kalshi_legs_85_95.csv.gz` NCAAF — **10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28**, **0 official holdout rows (≥ 2026-12-28)**. Baseline hit **87.41%** vs mean ask **90.06%** (**−2.65pp**) vs mean mid **87.44%** (**−0.03pp**); Brier ask **0.109830**, mid **0.108237**; log loss ask **0.377941**, mid **0.370383**.
- **New maps tested (13, not in R1/R2/R3 lists):** logistic splines on logit(p) (`spline3_logit`, `spline5_logit`), quantile binning with Laplace shrinkage (`qbin10_s2`, `qbin10_s10`, `qbin20_s5`), probability ensembles (`platt_beta_mix`, `platt_iso_beta_mix`), count-weighted n/(n+k) partial-pooling Platt by market/price-band/side (`pool_n_platt_market_k100`, `_k300`, `_band_k100`, `_side_k100`), and upper-tail caps (`cap_0.95`, `cap_0.97`). Bases: **PRICE_ASK** and **PRICE_MID**.
- **Validation:** LODO (58 date folds), GKF10 (10 game-blocked folds), and two **strictly forward** rolling-origin schemes (`FWD_EXP` expanding past dates; `FWD_ROLL15` last 15 dates) for 8 selected maps. 10 slices; cluster-robust p by game and date (conservative p = max).
- **Headline: 0 CONFIRMED, 0 discovery candidates.** **0/840** new non-raw tests pass BH q≤0.10 (within base × scheme or global) or Bonferroni (within pass or combined with 9,733 prior NCAAF variants). Minimum cluster-robust p = **0.005965** (FWD_ROLL15 `qbin10_s10` PRICE_MID 60m, but gain vs mid is **−0.001208**); minimum ask-side BH q is **0.190** (GKF10 `platt_beta_mix` Total). Global BH q minimum = **0.334**. Bonferroni **0/0**.
- **Best new ask corrections (all lose to mid):** `pool_n_platt_side_k100` Total **+0.001446** Brier vs ask but **−0.001503 vs mid**; `platt_beta_mix` Total **+0.001278** (LODO) / **+0.001319** (GKF10) vs ask, 3/3 folds, p 0.0093 / 0.0082, q 0.241 / 0.190, but **−0.001671 / −0.001630 vs mid**. Forward validation shows the same pattern: `logit_shrink_0.90` Total **+0.001170** vs ask, 3/3 folds, p 0.0080, q 0.228 (FWD_EXP) / 0.336 (FWD_ROLL15), but **−0.001344 vs mid**. These maps correct the ask's overpricing, not a new probability edge; none is fold-unstable in sign (most ask maps 3/3 positive vs ask), but all fail multiplicity and lose to mid.
- **Recalibrating mid gains nothing:** PRICE_MID **0/420** BH passes; best LODO gain vs mid is **−0.000175** (`pool_n_platt_market_k100`, narrow≤1c); best forward gain vs mid is **−0.000620**. Raw mid is already calibrated in the 85–95 band.
- **Caps are inert:** `cap_0.95` / `cap_0.97` change no row (ask max ≤ 0.95); gain vs ask 0, vs mid equals the raw ask–mid gap (−0.002949 Total).
- **80–95 right-side accuracy (descriptive, not a tested filter):** the ask overprices the hit rate in **every** sub-band (−1.67pp to −4.16pp). Mid is close overall but the **0.89–0.91** band is the weak spot: hit **85.33%** vs mid **87.33%** (**−2.00pp**); inside it **side=yes hits 82.18% vs mid 86.90%** (**−4.72pp**) and side=no hits 86.59% vs mid 87.50% (−0.91pp). In 0.93–0.96, side=no hits **92.45%** vs mid 90.66% (**+1.79pp**), and the bin overall is +1.44pp vs mid. In 0.85–0.87, overall hit 83.86% vs mid 83.59% (+0.27pp; no +0.67pp, yes −0.89pp).
- **No independent NCAAF model exists in the derived inputs.** `real_distinct_legs` cfb has **68 rows** (5 dates, 29 games); 46 have `model_p` on 2 dates (corr with price **0.9992**, mean diff −0.0055, Brier model **0.123357** vs price **0.122913**, gain **−0.000444**); 7 have `cal_p` on 1 date (identical to price, gain 0); **0 holdout rows**. No model-vs-price claim is possible from these rows.
- **Holdout (scored once, frozen after discovery):** official NCAAF holdout rows = **0**. Supplemental `real_ticket_legs_export.csv` (UTC→America/New_York ET `slate_date`): 24 rows ≥ 2026-12-28 ET, **13 settled rows, one game (HOU-ORE, 2026-12-29 ET), 13/13 hit, mean fill 0.8823**. Frozen new maps all **lose** vs raw fill on this all-hit one-game sample (Brier 0.01932–0.02641 vs raw 0.01627; gain −0.00305 to −0.01014). One game cannot confirm or reject any map. **CONFIRMED = 0.**

## Candidate table (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

`price` = mean Kalshi ask (prior-lane convention) with mid shown for reference; `ΔBrier` = raw benchmark Brier − map Brier (positive = map better); `vs mid` in parentheses. Fold stability = chronological date folds F1/F2/F3 (n≥15 each). All rows are **NCAAF**. Holdout column is the official holdout (**0 rows for every row**); the supplemental one-game score is reported separately. BH q is within base × scheme.

| Sport | Rule (base \| map \| slice) | Disc. n / hit / ask (mid) | Disc. ΔBrier vs ask (vs mid), LODO / GKF10 | Fold stability (F1/F2/F3) | BH q base×scheme LODO / GKF10 | Holdout n / hit / price | Verdict |
|---|---|---|---:|---|---|---:|---|
| NCAAF | PRICE_ASK \| `pool_n_platt_side_k100` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | **+0.001446** (−0.001503) / **+0.001484** (−0.001465) | 3/3 | 0.241 / 0.190 | 0 / — / — | **NOT CONFIRMED** (fails q; loses to mid) |
| NCAAF | PRICE_ASK \| `pool_n_platt_market_k300` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001397 (−0.001552) / +0.001384 (−0.001566) | 3/3 | 0.269 / 0.190 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | PRICE_ASK \| `platt_beta_mix` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001278 (−0.001671) / **+0.001319** (−0.001630) | 3/3 | 0.241 / 0.190 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | PRICE_ASK \| `platt_iso_beta_mix` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001314 (−0.001635) / +0.001337 (−0.001612) | 3/3 | 0.241 / 0.190 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | PRICE_ASK \| `spline3_logit` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001269 (−0.001680) / +0.001282 (−0.001668) | 3/3 | 0.241 / 0.190 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | PRICE_ASK \| `qbin10_s10` \| Total | 4,353 / 86.24% / 90.09% (86.67%) | +0.001230 (−0.001719) / +0.001276 (−0.001673) | 3/3 | 0.241 / 0.190 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | PRICE_ASK \| `pool_n_platt_market_k300` \| all | 10,816 / 87.41% / 90.06% (87.44%) | +0.000702 (−0.000891) / +0.000688 (−0.000904) | 3/3 | 0.279 / 0.190 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | PRICE_ASK \| `logit_shrink_0.90` \| Total, **forward** | 4,278 / 86.28% / 90.08% (86.78%) | FWD_EXP +0.001170 (−0.001344); FWD_ROLL15 +0.001170 (−0.001344) | 3/3 | 0.228 / 0.336 (forward) | 0 / — / — | **NOT CONFIRMED** (fails q; loses to mid) |
| NCAAF | PRICE_MID \| `qbin10_s10` \| all, **forward** | 10,629 / 87.44% / 90.07% (87.44%) | FWD_EXP gain vs mid −0.000620; vs ask +0.000796 | 0/3 | 0.279 / 0.272 (forward) | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | PRICE_MID \| `pool_n_platt_market_k100` \| narrow≤1c | 5,574 / 88.98% / 89.77% (89.27%) | gain vs mid −0.000175; vs ask −0.000122 (LODO) | 0/3 | 0.467 | 0 / — / — | **NOT CONFIRMED** |

**Forward rolling-origin check (selected maps, PRICE_ASK Total):** `logit_shrink_0.90` +0.001170 vs ask / −0.001344 vs mid (3/3 folds); `platt` +0.001131 / −0.001383; `platt_beta_mix` +0.001100 / −0.001414; `beta` +0.001038 / −0.001476; `spline3_logit` +0.001014 / −0.001500; `isotonic` +0.000974 / −0.001540; `qbin10_s10` +0.000838 / −0.001676 (3/3 expanding, 2/3 rolling); `shrink_base_0.20` +0.000230 / −0.002284. Same conclusion: all beat ask, none beats mid, none passes BH.

## 80–95 band right-side breakdown (NCAAF, 10,816 legs; descriptive)

| Ask bin | Side | n | Hit | Ask | Mid | Edge vs ask | Edge vs mid | Brier mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0.85–0.87 | ALL | 1,772 | 83.86% | 85.53% | 83.59% | −1.67pp | +0.27pp | 0.1341 |
| 0.85–0.87 | no | 1,311 | 84.36% | 85.54% | 83.69% | −1.17pp | +0.67pp | 0.1319 |
| 0.85–0.87 | yes | 461 | 82.43% | 85.51% | 83.31% | −3.08pp | −0.89pp | 0.1405 |
| 0.87–0.89 | ALL | 2,149 | 84.88% | 87.53% | 85.24% | −2.66pp | −0.37pp | 0.1282 |
| 0.87–0.89 | no | 1,656 | 85.33% | 87.55% | 85.23% | −2.22pp | +0.10pp | 0.1257 |
| 0.87–0.89 | yes | 493 | 83.37% | 87.49% | 85.30% | −4.12pp | −1.93pp | 0.1368 |
| 0.89–0.91 | ALL | 1,868 | 85.33% | 89.50% | 87.33% | −4.16pp | −2.00pp | 0.1241 |
| 0.89–0.91 | no | 1,335 | 86.59% | 89.50% | 87.50% | −2.91pp | −0.91pp | 0.1157 |
| 0.89–0.91 | yes | 533 | 82.18% | 89.48% | 86.90% | −7.30pp | −4.72pp | 0.1452 |
| 0.91–0.93 | ALL | 2,101 | 88.67% | 91.53% | 88.93% | −2.86pp | −0.26pp | 0.0990 |
| 0.91–0.93 | no | 1,570 | 88.98% | 91.54% | 89.21% | −2.56pp | −0.23pp | 0.0965 |
| 0.91–0.93 | yes | 531 | 87.76% | 91.50% | 88.11% | −3.74pp | −0.35pp | 0.1063 |
| 0.93–0.96 | ALL | 2,926 | 91.83% | 93.97% | 90.39% | −2.14pp | +1.44pp | 0.0744 |
| 0.93–0.96 | no | 2,186 | 92.45% | 93.96% | 90.66% | −1.51pp | +1.79pp | 0.0698 |
| 0.93–0.96 | yes | 740 | 90.00% | 94.01% | 89.60% | −4.01pp | +0.40pp | 0.0880 |

## Variant count and multiplicity

- **New maps:** 13 × **2 bases** (PRICE_ASK, PRICE_MID) × **2 outer schemes** (LODO, GKF10) = **52 fitted variant-scheme-base rows**, 10 slices = **520 non-raw tests**.
- **Forward re-tests:** 8 selected maps × 2 bases × 2 forward schemes (FWD_EXP, FWD_ROLL15) = **32 fitted rows**, 10 slices = **320 non-raw tests**.
- **Total:** **84 fitted variant-scheme-base rows**, **840 non-raw test rows** (+80 raw reference rows; 920-row ledger). Prior NCAAF variants for combined Bonferroni: **9,733** (9,601 prior + R1 132); total considered 10,573.
- **Multiplicity:** BH q=0.10 within base × scheme: **0/840** pass; global BH: **0/840**; Bonferroni within pass: **0/840**; combined with prior: **0/840**. **Discovery candidates: 0. CONFIRMED: 0.**

## Companion passes in this study (separate work dirs, for the 4:30 AM ladder picture)

- **R1** (report `00_FBQ-GB200-040-R1_ncaaf_H_cali.md`): 4 bases × 33 maps = 132 fitted variants; 0 confirmed; 55 discovery-candidate rows (21 unique ask-shrinkage maps, all INCONCLUSIVE_NO_HOLDOUT), all lose to mid; recalibrating mid gains nothing.
- **R2** (work dir `gb200_040_r2_work/out/` at report time): historical 2023→2024 NCAAF closing-line transfer + 2026 Kalshi; 138 fitted variants / 313 tests; 8 candidate rows, all Kalshi ask-only (lose to mid); model-universe holdout 9 rows, one game (2026-12-29), 9/9 hit.
- **R3** (work dir `00_FBQ-GB200-040-R3_ncaaf_H_cali_work/` at report time): 6 bases × 18 maps = 108 fitted variants / 2,916 tests; 62 discovery-candidate rows; `blend_mid_w25` on PRICE_ASK has small positive gains vs mid on all (+0.000027 Brier, p 0.0065, q 0.029 LODO, 3/3 folds), ask92–95 (+0.000263, q 0.050), and Spread (+0.000133, q 0.050), all INCONCLUSIVE_NO_HOLDOUT; other positive-mid rows (MODEL_NOPRICE/MODEL_PFEAT/MODEL_PIT 60m or Total) are ≤ +0.000255 Brier and q close to 0.10. No confirmed rule.

## Measured progress toward the target (plainly)

- In the NCAAF 85–95 Kalshi band the **mid is already calibrated**: 87.44% mid vs 87.41% hit (Brier 0.108237). The executable **ask is 2.65pp above** the hit rate (Brier 0.109830).
- New spline, quantile-bin, ensemble, partial-pooling, cap and forward-rolling calibration maps **do correct the ask overpricing** in discovery (up to +0.00145 Brier on Total, 3/3 time folds) but **none beats the mid**, none passes BH q≤0.10 or Bonferroni, and none is confirmed. Recalibrating mid does not beat mid (best −0.000175 LODO / −0.000620 forward).
- **For 80%+ legs:** treat mid as the calibrated probability and ask as cost. The weakest 80–95 sub-band is 0.89–0.91 (hit 85.33% vs mid 87.33%), especially side=yes (82.18% hit vs 86.90% mid, −4.72pp). The 0.93–0.96 side=no cells are the strongest (92.45% hit vs 90.66% mid, +1.79pp). These are descriptive; no NCAAF holdout exists to confirm any rule.
- **Needed:** official NCAAF holdout outcomes (≥ 2026-12-28), not more calibration variants.

## Guardrails, integrity, and files

- **NCAAF only, never pooled.** Holdout cutoff `placed/dated ≥ 2026-12-28`; official holdout has 0 NCAAF rows. Supplemental export uses UTC→America/New_York ET `slate_date` (no raw UTC `[:10]` slicing). Discovery never reads holdout outcomes; frozen maps scored once on the 13 settled rows and reported separately.
- **No synthetic-ask / ROI / EDGE claims.** Uses real observed Kalshi asks/mids only; no `translated_main_fair` rows; no maker-priced claim, so no maker fill simulation was needed. No ROI or selection claim is made; proper scoring (Brier/log loss) of probability level only.
- **Read-only inputs; no databases, recorders, live models, :8787, credentials, bets, or git operations touched.** New untracked report (no git-tracked target existed); no existing report/ledger overwritten. No raw prediction dumps created (compact CSV/JSON only). Prior shared inputs untouched. Work dir ~0.2 MB.
- **Compute:** lightweight local run, single process, ~7 s, <512 MB RAM, 10,816 rows — no heavy offload needed.
- **Files** (all under `research/freebuff_runs/00_FBQ-GB200-040_ncaaf_H_calibra_work/`): `gb200_040_base_calib.py`; `ledger_calibration_base_NCAAF.csv` (920 rows); `summary_base_NCAAF.json`; `band_80_95_right_side_base.csv`; `multiple_testing_ledger_base.jsonl`; `run.log`.
