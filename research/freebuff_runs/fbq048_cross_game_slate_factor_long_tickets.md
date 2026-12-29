# FBQ-048 — Cross-game slate (date) latent factor and long multi-game 90%+ ticket joint miscalibration

## Hypothesis
After per-fold per-leg tail recalibration, are failures of long multi-game 90%+ tickets independent given leg probabilities, or is there a shared cross-game date latent factor? If a date random intercept exists, calibrated per-leg independence should underpredict (or mispredict) the joint ticket win rate, and a date-latent-factor copula should improve joint Brier/log-loss over calibrated independence.

## Data
- Reconstructed full leg panel: **1,001,770 rows** across NBA/NFL/NHL/NCAAB (2023-24 through 2026-27 NOV); read-only source DBs.
- Primary OOS test rows: **668,546 legs**; primary leg headline tail cohort (`p_raw >= 0.90`): **153,264 legs** (3,331 games, 2024-09-05 to 2026-11-27).
- Excluded dates **2026-11-28, 2026-11-29** from all fitting (0 rows in panel). No gid overlap between train/test in any fold.
- Same-date pseudo-tickets: pool all sports per date, dedupe gid, sample `T=200` tickets/date/K conditioned on distinct games and tail cohort `p_raw >= 0.90`.
- Ticket ask proxy: product of leg asks (`p_market`); leg primary uses stored leg ask. These are proxies, not executable long-ticket prices.

## Folds (strict walk-forward, no refit)
| Sport | Train | Test |
|---|---|---|
| NBA, NFL, NHL | 2023-24 | 2024-25 |
| NBA, NFL, NHL | 2023-24..2024-25 | 2025-26 |
| NCAAB | 2024-25 | 2025-26 |
| NCAAB | 2024-25..2025-26 | 2026-27 NOV (primary extension) |

Train/test gid overlap = 0; chronology verified. Dec 1-16 2026 is secondary forward (NCAAB zero-refit; all-sport proxy sanity).

## Results

### Date factor rho (tail cohort, train -> OOS test)
Season-pooled test rho: **2024-25 0.0312** CI[0.0225, 0.04]; **2025-26 0.0262** CI[0.02, 0.0325]; **2026-27 0.1466** CI[0.11, 0.19]; all BH q < 1e-5. Train rho: 2024-25 0.0230 [0.0175,0.0275]; 2025-26 0.0257 [0.02,0.03]; 2026-27 0.201 [0.1,0.33]. Per-sport train/test values and CIs are in the JSON (`rho_report`); e.g. NFL test 0.1188 (2024-25) and 0.1932 (2025-26), NBA test 0.0310/0.0256, NCAAB test 0.0217 (2025-26) and 0.1466 (2026-27); NHL test rho 0 (no tail-date variation). Market-type rho is heterogeneous: game_ml 0.222, other 0.1736, points 0.0878, rebounds 0.0591, threes 0.0482, assists 0.0477; side YES 0.1307 vs NO 0.0325.

### Pooled OOS same-date tickets (all sports)
Realized joint vs model ratio (predicted/realized; 1 = calibrated), Brier, log-loss; beta_cop and beta_bb are date-copula and beta-binomial alternatives to calibrated per-leg independence (`beta_ind`).

| K | n tickets / dates | Realized joint [95% CI] | Model | Ratio [95% CI] | Ratio q_BH | Brier | LogLoss |
|---|---:|---:|---|---:|---:|---:|---:|
| 5 | 35,600 / 178 | 0.5612 [0.5080,0.6149] | beta_ind | 0.966 [0.893,1.055] | 0.507 | 0.2137 | 0.6613 |
| 5 | | | beta_cop | 0.986 [0.912,1.073] | 0.789 | 0.2102 | 0.6544 |
| 5 | | | beta_bb | 1.147 [1.047,1.267] | 0.0115 | 0.2520 | 0.6977 |
| 5 | | | raw_ind | 1.517 [1.383,1.677] | 8.4e-16 | 0.3368 | 1.1780 |
| 10 | 19,200 / 96 | 0.4117 [0.3365,0.4826] | beta_ind | 0.688 [0.597,0.832] | 3.3e-5 | 0.2398 | 0.6691 |
| 10 | | | beta_cop | 0.781 [0.684,0.931] | 0.0051 | 0.2221 | 0.6275 |
| 10 | | | beta_bb | 1.042 [0.891,1.272] | 0.719 | 0.2407 | 0.6745 |
| 10 | | | raw_ind | 1.647 [1.409,2.017] | 1.5e-7 | 0.3125 | 0.8387 |
| 20 | 8,000 / 40 | 0.2810 [0.1789,0.3906] | beta_ind | 0.318 [0.225,0.490] | 2.4e-8 | 0.2346 | 0.7432 |
| 20 | | | beta_cop | 0.648 [0.478,0.960] | 0.0262 | 0.1942 | 0.5584 |
| 20 | | | beta_bb | 0.752 [0.545,1.165] | 0.194 | 0.2042 | 0.5994 |
| 20 | | | raw_ind | 1.643 [1.200,2.537] | 0.0163 | 0.2234 | 0.6388 |
| 40 | 3,000 / 15 | 0.2463 [0.0723,0.4570] | beta_ind | 0.041 [0.019,0.150] | 1.9e-8 | 0.2417 | 1.2284 |
| 40 | | | beta_cop | 0.466 [0.247,1.589] | 0.185 | 0.2049 | 0.6395 |
| 40 | | | beta_bb | 0.289 [0.156,0.985] | 0.0233 | 0.2163 | 0.7066 |
| 40 | | | raw_ind | 1.092 [0.563,3.774] | 0.882 | 0.1979 | 0.5886 |

Paired `beta_cop - beta_ind` pooled OOS:
- K=5: dBrier **-0.0035** CI[-0.0051,-0.0019] q=8.6e-5; dLogLoss **-0.0069** CI[-0.0105,-0.0037] q=1.9e-4.
- K=10: dBrier **-0.0179** CI[-0.0270,-0.0103] q=7.0e-5; dLogLoss **-0.0420** CI[-0.0634,-0.0236] q=7.0e-5.
- K=20: dBrier **-0.0405** CI[-0.0690,-0.0166] q=0.0058; dLogLoss **-0.1850** CI[-0.3103,-0.0812] q=0.0037.
- K=40: dBrier -0.0373 CI[-0.0852,+0.0005] q=0.134; dLogLoss -0.5908 CI[-1.1892,-0.0984] q=0.0609 (directionally favorable, not BH<=0.05).

### Per-season same-date tickets
- **2024-25:** K=5 n=6,400/32 dates, realized 0.318; beta_ind ratio 1.559 [1.154,2.453], beta_cop 1.572; copula **worsens** dBrier +0.0008 q=0.012 / dLogLoss +0.0027 q=0.004. K=10 n=1,000/5 dates, realized **0.000** (ratio undefined); beta_ind Brier 0.0069, beta_cop 0.0082 (copula worse, q=0.002 Brier).
- **2025-26:** K=5 n=24,000/120, realized 0.576; beta_ind 0.960 [0.869,1.070], beta_cop 0.968; dBrier ~0 q=0.398. K=10 n=13,000/65, realized 0.354; beta_ind 0.821 [0.661,1.087], beta_cop 0.857; dBrier -0.001 q=0.304. K=20 n=3,200/16, realized 0.093; beta_ind 0.872, beta_cop 1.051; dBrier ~0 q=0.881.
- **2026-27 NOV:** K=5 n=5,200/26, realized 0.793; beta_ind 0.693 [0.636,0.762], beta_cop 0.755; dBrier -0.024 q<0.001. K=10 n=5,200/26, realized 0.635; beta_ind 0.480 [0.403,0.587], beta_cop 0.651; dBrier -0.063 q<0.001. K=20 n=4,800/24, realized 0.406; beta_ind 0.233 [0.160,0.358], beta_cop 0.586; dBrier -0.067 q=0.002. K=40 n=3,000/15, realized 0.246; beta_ind 0.041 [0.019,0.159], beta_cop 0.466 [0.240,1.764]; dBrier -0.037 q=0.147, dLogLoss -0.585 q=0.067.

The pooled improvement is driven mainly by the 2026-27 NCAAB tail season shift/underprediction; copula is null in 2025-26 and worsens calibration in the small 2024-25 K=10 zero-realization slice.

### Per-sport K=5 diagnostics (pooled OOS)
NBA n=3,200/16 dates realized 0.835, beta_ind ratio 1.181, beta_cop 1.181; NFL n=6,000/30 realized 0.048, ratios 2.597/3.298; NCAAB n=21,200/106 realized 0.658, ratios 0.785/0.896; NCAAB K=10 n=12,800/64 realized 0.480, ratios 0.576/0.868. NHL had no same-date K=5 tail tickets.

### Leg-level tail calibration and executable ROI
Primary leg tail **n=153,264**: beta Brier 0.07098, LogLoss 0.27183 vs raw Brier 0.07251 / LogLoss 0.30447; dBrier -0.00153 CI[-0.00209,-0.00105] q=4.8e-8, dLogLoss -0.03265 CI q=4.7e-14 (Platt practically identical). Market Brier 0.06749 is better than beta model. Executable post-fee ROI is negative: leg raw -2.41%, beta -3.13% (date-clustered CI [-4.32,-1.95]); frozen evaluator arms: leg primary `roi_one_contract_post_fee=-0.02349`, cluster 95% CI [-0.02546,-0.02032], n=153,264.

### Frozen evaluator variants (all variants run)
| Variant | n | hit rate | Brier | LogLoss | ROI one-contract post-fee |
|---|---:|---:|---:|---:|---:|
| legs_beta_primary | 153,264 | 0.92206 | 0.070975 | 0.271835 | -0.02349 |
| tickets_raw_ind | 65,800 | 0.46915 | 0.309565 | 0.986557 | -0.18831 |
| tickets_platt_ind | 65,800 | 0.46915 | 0.225120 | 0.699607 | -0.18831 |
| tickets_beta_ind | 65,800 | 0.46915 | 0.225118 | 0.699408 | -0.18831 |
| tickets_platt_cop | 65,800 | 0.46915 | 0.211468 | 0.634416 | -0.18831 |
| tickets_beta_cop | 65,800 | 0.46915 | 0.211465 | 0.634211 | -0.18831 |
| tickets_beta_bb | 65,800 | 0.46915 | 0.241269 | 0.679387 | -0.18831 |

`blind_recompute.py` on headline leg slice and pooled ticket beta_cop slice: **PROMOTE_OK** (n=153,264 and n=65,800; 0 blocks/mismatches).

### Dec 2026 forward sanity check (zero-refit, secondary)
NCAAB Dec 1-16 2026 (using stored fold-2 beta/platt/rho):
| K | n / dates | Realized joint | beta_ind ratio | beta_cop ratio |
|---|---:|---:|---:|---:|
| 5 | 3,000 / 15 | 0.931 | 0.775 | 0.803 |
| 10 | 3,000 / 15 | 0.859 | 0.610 | 0.696 |
| 20 | 2,000 / 10 | 0.758 | 0.350 | 0.544 |
| 40 | 800 / 4 | 0.527 | 0.137 | 0.478 |

All-sport forward proxy sanity (`f_p_model` raw proxy, `fair` beta proxy): K=5 realized 0.873 ratios 1.053/1.053; K=10 0.766 ratios 1.098/1.100; K=20 0.710 ratios 1.041/1.044; K=40 0.466 ratios 1.277/1.290. NCAAB forward confirms strong tail underprediction after season shift; all-sport forward near 1.

## Multiplicity
**436 tests** total in `fbq048_cross_game_slate_factor_long_tickets_tests.csv` with global and family BH/Holm q-values (ticket_diff 152, ticket_ratio 108, ticket_diff_sens_beta09 32, fwd_ticket_diff 32, fwd_ticket_ratio 24, ticket_ratio_sens_beta09 16, leg_roi 12, fwd_allsport_ratio 12, rho_market 9, rho_train_tail 8, rho_test_tail 8, leg_brier_vs_raw 8, leg_logloss_vs_raw 8, rho_pooled_train 3, rho_test_pooled 3, fwd_rho 1). Pooled copula improvements at K=5/10/20 survive BH<=0.05; K=40 does not; 2026-27 per-season K=5/10/20 survive.

## Verdict
**DEPLOYABLE FIX** (calibration/risk only; **no EDGE**). The date latent factor is real OOS and the beta date-copula significantly improves joint Brier/log-loss over calibrated per-leg independence in pooled OOS at K=5/10/20 (K=40 directionally but not significant). There is no standalone trading edge: every leg and ticket variant has negative executable post-fee ROI (leg primary -2.35%; pooled tickets -18.83% per one-contract) and independent leg calibration is still worse than market Brier. Use the copula for multi-game long-ticket joint probability/risk estimates rather than independence, with the season-heterogeneity caveat below.

## Limitations
- Effect is season-heterogeneous: copula worsens 2024-25 K=10 (only 5 dates, realized 0/1000) and is null in 2025-26; pooled gains are driven largely by 2026-27 NCAAB tail miscalibration.
- Copula still underpredicts realized joint at pooled K=10/K=20/K=40 (ratios 0.781/0.648/0.466); beta recalibration over-shrinks the 2026-27 NCAAB tail. Not a complete calibration fix.
- Ticket prices are products of leg asks (proxy), not executable long-ticket asks; no ticket-level executable edge can be claimed. Forward Dec NCAAB has only 15 dates; all-sport forward uses proxy `f_p_model`/`fair`.
- Tail-cohort restricted (`p_raw >= 0.90`), four sports, pseudo-ticket sampling T=200/date/K; sparse high-K dates limit bootstrap precision (K=40, 15 dates).

## 5-line summary
1. **OOS:** strict walk-forward NBA/NFL/NHL/NCAAB (1,001,770-leg panel; 668,546 primary test legs; 153,264 tail legs; 65,800 pooled same-date pseudo-tickets; zero train/test gid overlap), date random-intercept probit rho>0 in every season-pooled OOS test: 2024-25 0.0312 [0.0225,0.0400], 2025-26 0.0262 [0.0200,0.0325], 2026-27 0.1466 [0.1100,0.1900], all q_BH<1e-5.
2. **95% CIs / multiplicity:** 436 BH/Holm tests; pooled beta_cop vs beta_ind Brier/logloss improvements K=5 -0.0035/-0.0069, K=10 -0.0179/-0.0420, K=20 -0.0405/-0.1850 (q_BH<=0.006), K=40 -0.0373/-0.5908 (q_BH 0.134/0.061); no executable edge (leg post-fee ROI -2.35%, cluster CI [-2.55%,-2.03%]; tickets -18.83%).
3. **Mechanism:** cross-game date latent factor is real but season-shifting: beta_recal shrinks 2026-27 NCAAB tail too hard (K=20 ratio 0.233, K=40 0.041), copula lifts K=20/40 ratios to 0.586/0.466 and improves Brier by up to -0.067; 2024-25 K=10 realized 0/1000 flips sign, and copula remains underdispersed at K>=10.
4. **Verdict:** **DEPLOYABLE FIX** (joint calibration/risk fix: replace multi-game independence with date-latent copula; residual miscalibration and season heterogeneity remain; **NO EDGE**; blind_recompute PROMOTE_OK; all 7 frozen-evaluator variants logged).
5. **Artifacts:** `fbq048_cross_game_slate_factor_long_tickets.md/.json/.py/_preds.csv/_tests.csv`, `fbq048_tickets_{beta_ind,beta_cop,beta_bb,raw_ind,platt_ind,platt_cop}_preds.csv`, `fbq048_eval_*.json`, `fbq048_blind_*.json`, `fbq048_claims_*.json`, `fbq048_run.log`.
