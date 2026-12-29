# MR-68 audit batch: FBQ-314/326, NCAAB C1-C4, NFL 80%+ fix (Dec 23, 2026)

Paper/research only. 0 live wiring. No live daemon, live DB, :8787, supervisor or production engine file touched. `master.db` opened read-only (`?mode=ro`). SEED=20261223, B=2000 bootstrap, game-clustered AND date-clustered 95% CIs. Fee: exact Kalshi taker ceil fee `ceil(7*ask*(1-ask))/100`, continuous `0.07*ask*(1-ask)` alongside.

Reproduce: `python3 audit_batch.py` (runs part_a326, part_a314, part_b, part_b2, part_c and writes results.json). FBQ-314 corrected rerun predictions come from `fbq314_f3_fixed.py` -> `fbq314_f3_fixed_preds.parquet`.

Forward tracker load: 199,698 valid log rows, 28,643 valid results rows, 0 corrupt lines in the current files (4 corrupt rows were already quarantined earlier), 0 post-tip rows, 28,262 graded dedup legs (NBA 11,736; NCAAB 14,390; NHL 2,136; no NFL). The tracker logs a leg only when max(model_p, cal_p) >= 0.70, so it is a selected high-confidence sample.

## Verdict summary

| Item | Verdict | Confidence |
|---|---|---|
| FBQ-326 VETO_MARKET (F3) | UNVALIDATED / DO NOT WIRE | Moderate |
| FBQ-314 residual-logit EDGE | COLLAPSES / DO NOT WIRE | High (bugs confirmed), Moderate (corrected performance) |
| NCAAB C1-C4 | Defensive calibration only, no demonstrated edge. NO-GO for live wiring; paper shadow-logging of C1 is acceptable | Moderate |
| NFL Specialist 80%+ fix | Diagnosis verified; ready for shadow-logging approval only (separate p_nfl column, freshness gate, no leg_floor edit). Not a live change | High on diagnosis numbers, Moderate on shadow readiness |

---

## Part A1: FBQ-326 VETO_MARKET

**Counterarguments first.**
- The direction is mildly positive on real asks, so "no signal at all" would be wrong.
- The flagged NBA markets do hit below their ask on the tracker (ast -2.49 pp, game CI [-4.36, -0.67] pp; pts -1.45 pp, CI spans 0), so the veto targets real losers. The problem is size and significance, not sign.
- The tracker is a selected >=70% sample and the window is 18 dates, so power is limited.

**Forensics.**
- Training flags recomputed: ast (train err -2.286 pp, n=54,725), pts (-2.254 pp, n=63,110), player_reception_yds (-6.965 pp, n=181), player_receptions (-3.504 pp, n=167).
- Historical high-tail NO rows are an ask==fair proxy: NBA 243,286 rows, ask==fair on 99.99%, price_source translated_main_fair on 243,268. The NFL/NHL/NCAAB historical rows are not (ask==fair 0%).
- Their own F3 parquet: n=20,040, fair==ask on 100% of rows, dates 2026-10-29..2026-12-16 (NBA 3,268, NCAAB 16,175, NHL 597). So the published F3 is scored against a price that equals the "fair" it is compared with, not an independent executable quote for most rows.
- Their deployable gate needs F1 AND F2 only; F3 is described as a secondary sanity check. Their Holm q<=0.05 count was 0 across 207 tests.
- No lookahead found in the VETO_MARKET flags themselves (flags are fit on training rows only, and our rerun is zero-refit).

**Reproduction of their F3 parquet (baseline = fair).** n=20,040, vetoed 1,476. dBrier -0.000036 (game CI [-0.00010, +0.00003]); dLogLoss -0.00029. Bet-all ceil-fee ROI -3.205%; retained -3.168%; dROI +0.00037, game CI [-0.00128, +0.00197]. Vetoed legs hit 87.0%, ROI -3.69%.

Their parquet, Dec 3-16 only: n=7,479, vetoed 1,437, dBrier -0.000114 (game CI [-0.000292, +0.000056]), dROI +0.00260 (game CI [-0.00182, +0.00715]). Baseline ROI -2.82%, retained -2.56%.

**Clean zero-refit F3 shadow on real tracker asks, NO side, ask >= 0.80, tip dates Dec 3-22.** n=13,518, 897 games, 18 dates. Vetoed 2,448 (NBA ast 1,099 + NBA pts 1,349).

| Baseline prob | Brier base -> policy | dBrier (game CI) | dBrier (date CI) | dLogLoss (game CI) | ECE base -> policy |
|---|---|---|---|---|---|
| ask, all sports | 0.09184 -> 0.09178 | -0.000065 [-0.000177, +0.000051] | [-0.00017, +0.00006] | -0.000489 [-0.001249, +0.000196] | 0.0125 -> 0.0084 |
| cal_p, all sports | 0.09372 -> 0.09370 | -0.000023 [-0.00013, +0.00009] | [-0.00013, +0.00010] | +0.000027 [-0.00055, +0.00060] | 0.0190 -> 0.0198 |
| model_p, all sports | 0.09268 -> 0.09293 | +0.000252 [+0.000131, +0.000376] (worse) | [+0.00010, +0.00041] | +0.00062 [-0.00013, +0.00129] | 0.0270 -> 0.0308 |
| ask, NBA only (n=5,238, 89 games) | 0.10566 -> 0.10549 | -0.000167 [-0.000474, +0.000137] | [-0.00048, +0.00015] | -0.001261 [-0.003270, +0.000664] | 0.0170 -> 0.0064 |

ROI (ceil fee), all sports: bet-all hit 89.47%, ROI -2.55% (game CI [-3.37%, -1.74%]); retained 11,070 legs, hit 89.93%, ROI -2.37% ([-3.30%, -1.51%]); vetoed legs hit 87.42%, ROI -3.36%. dROI +0.175 pp, game CI [-0.116, +0.471] pp, date CI [-0.178, +0.471] pp.
NBA only: ROI -3.12% -> -2.92%; dROI +0.204 pp, game CI [-0.670, +1.034] pp.

**Verdict: UNVALIDATED / DO NOT WIRE.** Every Brier, log-loss and ROI difference has a CI spanning 0 (except model_p baseline, where the shift makes Brier worse), and retained ROI stays negative. Confidence: Moderate.

---

## Part A2: FBQ-314 residual-logit conformal abstain

**Counterarguments first.**
- Some corrected variants are statistically indistinguishable from the market on Brier, and pooled lgbm_ev is slightly better than the ask on tracker rows (dBrier -0.00043, game CI [-0.00087, -0.00003]). That is a tiny calibration gain, not a betting edge.
- A few small corrected taker cells are positive (NBA xgb_focal_g1, 39 legs, +10.2%), but CIs are very wide and no multiplicity correction survives.

**Forensic bugs (confirmed in source).**
1. X_fwd bug, same family as FBQ-316: X_fwd is loaded (line 807) but never passed; `Xte = Xmat[idx_te]` indexes the HISTORICAL feature matrix with forward-row indices (historical dates 2023-09-07..2023-10-08 at those indices). Identical-row fraction vs X_fwd = 0.
2. Market-code bug: forward market names (points/rebounds/assists/threes) are not mapped to historical vocabulary (pts/reb/ast/tpm/player_points), so every forward row gets unseen market code 9.
3. Lookahead: `conf_ok = |p_test - y_test| <= threshold`, and the "ungated" strategies also apply conf_ok. The gate uses the test outcome. Legs it drops have hit rate about 0; legs it keeps hit about 0.89-0.98.
4. Forward fair == ask on 100% of FBQ-314 F3 rows.
5. Multiplicity: 1,790 tests; min Holm p = 1.0; min BH q = 0.00465; 805 tests have BH q<=0.05 (not attributed further here). Of 15 EDGE cells, 9 are maker_stress and 6 are baseline lgbm_bce.

**F3 parquet reruns (three ways, by source patch).**
- Published-bug rerun reproduces the published F3 Brier exactly (NBA lgbm_bce VA 0.139773; market 0.139933).
- NBA published-bug, taker ROI without conformal vs with published conformal: lgbm_bce 98 legs +5.47% vs +8.03%; lgbm_tailmiss_w3 725 legs -0.99% vs +9.08%; lgbm_ev 848 legs -6.38% vs +6.95%; lgbm_focal_g1 6,602 legs -2.95% vs +15.29%.
- Corrected (X_fwd + market mapped), NBA, no conformal: lgbm_bce 294 legs -1.31% (game CI [-5.44, +2.61]); tailmiss_w3 291 legs +0.79% ([-4.84, +6.40]); lgbm_ev 411 legs -5.17% ([-10.06, -0.11]); focal_g1 26 legs -4.33%. With the lookahead conformal gate the same cells show +9.92%, +8.30%, +6.37%, +4.12%.
- Corrected Brier stays at market level: NBA lgbm_bce 0.13986 vs market 0.13993; lgbm_tailmiss_w3 0.15854 (worse).

**Tracker transfer scoring (corrected predictions joined to forward_tracker legs).** Join by event code, player, market, side, line; only legs whose tracker ask equals the parquet ask exactly are scored. Matched 7,094 of 13,872 NBA/NHL tracker legs (NBA 6,841, NHL 253); after exact-ask filter NBA 6,725 legs over 11 dates (Dec 3-16; NBA after Dec 16 is not in the parquet), NHL 156 legs over 3 dates. Outcome agreement parquet vs tracker 99.94% (NBA), 100% (NHL). NHL is too small and price-mismatched to interpret.

Corrected (xfwd_market_mapped), tracker asks, causal taker rule p > ask + ceil fee, no conformal:

| Group / variant | Brier | dBrier vs ask (game CI) | causal taker n | hit | ROI ceil (game CI) | (date CI) | ROI with lookahead conformal |
|---|---|---|---|---|---|---|---|
| NBA lgbm_bce | 0.14196 | -0.00023 [-0.00073, +0.00027] | 281 | 0.858 | -1.29% [-5.40, +2.62] | [-5.00, +2.90] | +10.43% |
| NBA lgbm_tailmiss_w3 | 0.16005 | +0.01785 [+0.0155, +0.0203] | 265 | 0.834 | +0.90% [-4.73, +6.55] | [-4.45, +8.68] | +9.09% |
| NBA lgbm_ev | 0.14232 | +0.00013 [-0.00065, +0.00098] | 408 | 0.762 | -4.61% [-9.66, +0.27] | [-11.40, +1.14] | +7.08% |
| NBA xgb_focal_g1 | 0.14191 | -0.00029 [-0.00072, +0.00015] | 39 | 0.744 | +10.18% [-12.52, +29.68] | [-5.33, +31.58] | +10.18% |
| POOLED lgbm_bce | 0.14171 | -0.00033 [-0.00086, +0.00015] | 129 | 0.860 | +0.63% [-6.69, +7.50] | [-5.83, +5.92] | +14.95% |
| POOLED lgbm_ev | 0.14161 | -0.00043 [-0.00087, -0.00003] | 214 | 0.832 | -0.06% [-6.15, +5.46] | [-4.16, +5.00] | +15.49% |
| POOLED xgb_focal_g2 | 0.14197 | -0.00007 [-0.00044, +0.00027] | 750 | 0.831 | -3.46% [-6.37, -0.53] | [-6.41, +0.66] | +16.20% |

Tracker ask Brier on these NBA rows is 0.14220. Published-bug NBA xgb_focal_g1 on tracker rows: 66 legs, +15.94% (game CI [+0.80, +29.73]); this is the buggy-feature version, on 66 legs, and is not multiplicity-adjusted, so it is not evidence.

**Verdict: COLLAPSES / DO NOT WIRE.** The published F3 edge depends on the X_fwd bug plus an outcome-using conformal gate. With both fixed, no cell shows a positive causal taker ROI with a CI above 0. Confidence: High that the bugs exist and drive the published ROI; Moderate on corrected performance (11 dates, NBA only through Dec 16).

---

## Part B: NCAAB Specialist ask-gap fix (C1-C4)

**Counterarguments first.**
- C1 does improve log-loss versus the ask slightly on Dec tracker rows (dLL -0.00373, game CI [-0.00771, -0.00035]), and its ECE is lower than the ask (0.0054 vs 0.0130). So it is not useless; it is a calibration improvement that reaches parity with the market.
- C1 taker ROI is +1.44% on 1,170 legs, but the CI spans 0 (game [-2.92, +5.43], date [-1.18, +5.37]).
- The Dec window is development data in the spec itself; the confirmatory K3 holdout (>=14 PT dates, >=300 games, untouched) does not exist yet.
- Multi-season proxy uses sportsbook closes, not Kalshi asks.

**Diagnosis reproduced.** Fresh full-game YES n=23,132, 761 games, 18 dates: model minus ask Brier +0.00960 [+0.00656, +0.01273]. WF FULLGAME_3 n=14,803, 13 dates: model gap +0.01165; Platt removes about 0%; width about 2.2%; blend model+mid removes 94.0%; mid recalibrated removes 95.1%.

**Multi-season proxy WF (weekly refit on strictly earlier games).**
- Encompassing regression model weight is about 0 every season: margin b_model -0.005 (2025), -0.037 (2026), -0.040 (2027), market about 1.02-1.04.
- C1 residual model coefficient is small: margin 0.014-0.086; total about -0.01 to -0.09.
- C1 minus close margin MAE: 2025 -0.0036 [-0.0127, +0.0062]; 2026 +0.0090 [+0.0017, +0.0160] (worse); 2027 +0.0026 [-0.0140, +0.0183]. Totals: 2026 C1 worse by +0.0279 [+0.0076, +0.0480].
- C2 improves the model vs itself (margin MAE 2025 -0.333, 2026 -0.395, 2027 -0.243) but stays worse than the market.
- C1 home-cover and over-close Brier are about the coin flip 0.25.
- Model underrates major-conference teams vs non-majors: 2025 4.81 pts vs market 1.02; 2026 3.93 vs -0.24; 2027 6.51 vs -0.17.

**Dec 3-22 real Kalshi NCAAB asks (paper).** 14,390 NCAAB tracker legs, 13,992 matched to capture; official reproduction max abs diff 0.0. Structural coefficients fit on 17,961 games before Dec 3 (C1 margin b_model_resid +0.0171, MAJ +0.568). Scored after a 5-date C3 burn-in: Dec 8-22, n=10,145, 512 games, 14 dates.

| Candidate | Brier | ECE | dBrier vs ask (game CI) | reliability slope | taker n (p > ask + fee) | ROI ceil (game CI) |
|---|---|---|---|---|---|---|
| ASK | 0.11734 | 0.0130 | - | 0.862 | - | - |
| MID | 0.11730 | 0.0070 | -0.00003 | 0.999 | - | - |
| TRACKER cal_p | 0.12797 | 0.0193 | +0.01064 [+0.00707, +0.01423] | 0.647 | 3,883 | -3.15% |
| B0 official | 0.12456 | 0.0148 | +0.00722 [+0.00433, +0.01016] | 0.744 | 3,418 | -3.25% |
| TRAVEL alone | 0.12887 | 0.0270 | +0.01153 | - | 4,140 | -2.47% |
| C2 structural | 0.12253 | 0.0105 | +0.00519 [+0.00278, +0.00757] | 0.797 | 3,120 | -4.08% [-7.66, -0.31] |
| MKT anchor | 0.11730 | 0.0084 | -0.00004 [-0.00088, +0.00084] | 0.998 | 421 | -1.74% |
| C1 | 0.11717 | 0.0054 | -0.00017 [-0.00095, +0.00063] | 0.955 | 1,170 | +1.44% [-2.92, +5.43] |
| C4 (travel in C1) | 0.11717 | 0.0059 | -0.00016 | - | 1,156 | +1.37% [-2.94, +5.33] |
| C3 on C1 | 0.11725 | 0.0047 | -0.00009 [-0.00074, +0.00051] | 0.959 | 427 | -1.95% [-7.33, +3.48] |
| MID recal | 0.11739 | 0.0041 | +0.00005 | - | 144 | -10.86% |

C1 date CI for dBrier vs ask: [-0.00086, +0.00039]. C1 vs tracker cal_p: dBrier -0.01080 [-0.01435, -0.00721].

**Conclusion.** C1-C4 is strictly a defensive calibration / anti-overconfidence fix: it removes the model-vs-ask Brier gap (+0.0106 for tracker cal_p, +0.0072 for B0) and brings reliability slope from 0.65-0.74 to about 0.96, landing at parity with the ask. It does not beat the ask on Brier, and no candidate has a positive real-ask ROI with a CI above 0. C2 and travel alone remain worse than the ask.

**Recommendation: NO-GO for live wiring or shadow-wiring into any decision path.** Paper shadow-logging of C1 (optionally C3-on-C1) as a separate calibration label is acceptable, with promotion gated on the spec's untouched K3 forward holdout. Confidence: Moderate.

---

## Part C: NFL Specialist 80%+ overconfidence fix (b88ad107c)

**Counterarguments first.**
- The shrink beats the raw model clearly, but on priced rows it is not significantly better than the market: shrink minus market Brier -0.00209, game CI [-0.00481, +0.00066].
- The markdown report and the specialist's own saved artifacts disagree (below). Direction is unchanged, but the reported headline numbers are not the ones in the saved files.
- The Dec 13-15 forward check is not possible: latest graded NFL model rows start 2026-12-11T01:15Z (Dec 10 evening PT).
- Leg floor patch is not the spec: it does not implement p_nfl, the shadow column or the disagreement flag.

**Diagnosis verified (master.db read-only).** Nightly set n=2,965, slates 2026-10-22..2026-12-10.
- 80-90%: n=184, raw 0.8414, hit 0.5978, gap -24.36 pp.
- 90-95%: n=43, raw 0.9224, hit 0.6744, gap -24.80 pp.
- 95%+: n=20, raw 0.9641, hit 0.6000, gap -36.41 pp.
- 80%+: n=247, raw 0.8654, hit 0.6113, gap -25.41 pp; cal_p mean 0.8684.
- Venues at 80%+: Dabble n=183 hit 57.9% (raw 86.8%); Kalshi n=63 hit 71.4% (raw 85.8%); Underdog n=1.
- Sides at 80%+: unders n=180 hit 56.1%; overs n=67 hit 74.6%.
- Raw minus market at 80%+: <=0 n=30 hit 83.3%; 0-10 n=24 hit 62.5%; 10-20 n=16 hit 62.5%; 20-30 n=78 hit 61.5%; >30 n=98 hit 53.1% (raw 89.7%).
- Stale-snap window (Nov 12 - Nov 23 1:33 PM PT): inside n=152 hit 57.2%; outside n=95 hit 67.4%; share of excess misses inside = 72.7% (report says 72.8%).

**Independent weekly walk-forward (eval weeks Nov 8 - Dec 13, n=2,341, 66 games).** k by week: 0.13, 0.21, 0.21, 0.21, 0.19, 0.23.

| Prob | Brier | ECE | legs >=80% | hit of those |
|---|---|---|---|---|
| raw | 0.26470 | 0.1092 | 169 | 58.0% |
| market (prior-week Platt fallback) | 0.24814 | 0.0122 | 12 | 75.0% |
| shrink to market, weekly k | 0.24647 | 0.0096 | 9 | 66.7% |
| shrink, fixed k=0.21 | 0.24630 | 0.0094 | 9 | 66.7% |
| Platt | 0.24805 | 0.0061 | 0 | - |
| shrink + floor caps | 0.24654 | - | 0 | - |

Shrink minus raw dBrier -0.01823, game CI [-0.02727, -0.00892], date CI [-0.02932, -0.00175].
Priced only (n=1,873): raw 0.26585, market 0.24672, shrink 0.24463, Platt 0.24661, Issues Bot style 0.24424.

**Discrepancy.** The markdown reports shrink Brier 0.24772, ECE 0.0177, 10 legs >=80% hitting 70%, dBrier vs raw -0.01697 [-0.02636, -0.00819]. The saved `ns5_wf_preds.pkl` / `ns5_results.json` give shrink 0.24647, ECE 0.0096, 9 legs hitting 66.7%. My independent recompute matches the saved artifacts on all 2,341 ids. The specialist should correct the markdown.

**Code check (read-only).** `engine/leg_floor.py` reads raw model_prob keys and does not mention NFL. `leg_floor_nfl_props.patch` exists and is NOT applied; it makes NFL prop legs use only `nfl_props_fixed_p` and fail closed, which is a different mechanism from the spec's p_nfl. INPUTS_CHECK checked 2026-12-23T14:22:34Z (6:22 AM PT), coverage ok, latest_stat_week 15. Eval legs with raw >=80% and a venue price: n=129, ROI ceil -0.05%, CI about +/-16 pp.

**Assessment of the 5-step spec.** The shrink `p_nfl = m + k*(p_served - m)` with k fit on prior weeks only is causal. The freshness gate is a sound precondition. The floor cap and disagreement flag are conservative guards. Conditions for shadow-logging approval: log p_nfl in a separate column without overwriting model_prob; require the freshness gate; do not apply the leg_floor patch or edit leg_floor; reconcile the markdown numbers with the saved artifacts first. It is not ready as a live change.

**Verdict: ready for shadow-logging approval only, 0 live edits.** Confidence: High on reproduced diagnosis; Moderate on shadow readiness.

---

## Files
- audit_batch.py (driver), audit_common.py, ft_load.py, part_a326.py, part_a314.py, part_b.py, part_b2.py, part_c.py
- fbq314_f3_fixed.py, fbq314_f3_fixed_preds.parquet, fbq314_run.log
- results.json, REPORT.md
