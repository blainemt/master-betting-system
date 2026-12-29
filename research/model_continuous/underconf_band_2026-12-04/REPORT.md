# IDEA-239: do raw LIVE p in [.75, .80) hit >=.80 in Exp 183's underconfident buckets? — REPORT (Fri Dec 4 2026, PT)
Paper only; no live code or DB touched; nothing promoted. PREREG committed first: 670232dca. Script score.py (~65 s), results.json. B=2000, seed 20261203, game-clustered 95% CI. TRAIN = 2024-25 (76,586 alts, 144 dates, 438 games); TEST = 2025-26 (74,558 alts / 74,442 with mu, 143 dates, 432 games). Replica of the live floor path (commits 62843f83d / d9245a3fc).

## VERDICT
**PASS** (pre-registered rule): on LIVE_shipped (the Exp 183 path), every one of the six underconfident buckets has a TEST hit-rate CI lower bound >= .78 for raw p in [.75, .80), and none is TOO THIN. Holm one-sided p for H0: hit < .80 is <= .036 in all six.
LIVE_pre24 (constants fit only on data <= 2024-06-30) also PASSES, but only in pts 10-15, pts 15-20, assists, and 3PM (rebounds CI lower .7778 misses .78; pts >=20 is TOO THIN).
**This is not a licence to admit those legs live.** Read the counters. Recommendation is a sealed forward log of a short list of buckets, nothing more.

## Counterarguments first (blunt)
1. **Kalshi rungs are the transfer test, and they weaken the headline.** Exp 183 already found LIVE p>=.80 on points rungs at -1.99pp. On rungs, LIVE_shipped .75-.80 **fails** the pass rule in the two headline points buckets: main 10-15 hit .793 [0.741, 0.839] (n 300, 227 games); main 15-20 hit .788 [0.718, 0.860] (n 118, 105 games). The all-alts pass is carried by off-rung half-lines that Kalshi does not list. LIVE_shipped rungs still PASS overall because reb / ast / 3PM / pts>=20 clear .78, but Holm after the rung cut is significant only for 3PM (p_holm .006). LIVE_pre24 rungs pass only in pts 10-15 and 15-20; rebounds rungs go the other way (hit .756 [0.723, 0.789]).
2. **The control does exactly what it should, and it is a warning.** Points main<10, raw LIVE_shipped .75-.80: hit **.751 [0.730, 0.772]**, n 1,559, 415 games — CI upper is below .78. A blanket ".75-.80 hits .80" rule is false. Any admit list that forgets the bucket is a mistake.
3. **This is still the replica, not the live path.** Same caveats as the floor-path rescore: contracts.pkl mean-devig anchor (quotes_nba modal keys agree on 75,286 / 75,614; 328 differ; we did not swap); mu from player_features.pkl, not the live Runtime's box-score history (113 raw files on this box); no injury / spread / quote-age flags; no Kalshi asks. LIVE_shipped constants leak into both TRAIN and TEST (floor r and coef r were chosen on overlapping dates). LIVE_pre24 removes that leak and still passes, but rebounds drops out. Confidence that this is what live Model % would have done in 2025-26 is only moderate, and lower on rungs.
4. **A TRAIN map does not "fix" calibration so much as relabel.** In the underconfident buckets the isotonic map almost never demotes a raw p>=.80 leg (demo n=0). It lifts .75-.80 to mapped p>=.80, often all of them (map at 0.75 already >=.80 for pts 10-15 / 15-20 / reb / ast). So the secondary "mapped p>=.80 holds on TEST" is mostly the old p>=.80 set plus the new admits, not a selective filter. pts 15-20 mapped p>=.80 is still miscalibrated by the pre-registered rule (gap -2.36pp [-4.16, -0.55], underconfident). pts main<10 isotonic remains overconfident (+2.39pp [1.27, 3.53]) and even promotes 426 raw .75-.80 legs that only hit .782 [0.743, 0.822]. Some isotonic maps saturate at 1.0 by p=.85 (pts 15-20, pts>=20): do not treat those mapped probabilities as quotes.
5. **pts main>=20 is not the same story as 15-20.** Exp 183's LIVE p>=.80 cell for main>=20 was n=24, gap +2.02 (thin, slightly overconfident). The .75-.80 band is larger (n 242, hit .855 [0.806, 0.904]) and passes, but this bucket was never shown to be underconfident at p>=.80. Do not bundle it with 15-20.
6. **Our 3PM universe is d=2..8 only.** Exp 183's 3PM p>=.80 n=2,078 / -3.16pp included extra main=1.5, d=1 legs. Our 3PM p>=.80 repro is n=1,558 / -3.82pp. The .75-.80 3PM cell is almost all rungs (same 183 legs). Not a silent mismatch on the primary points/reb/ast cells: those reproduce Exp 183 exactly (see gate below).
7. **PASS is "at least one bucket."** All six LIVE_shipped cells passing is stronger than the minimum, but the rule would still have passed if only 3PM had cleared. The recommendation below is narrower than the formal PASS.

## Reproduction of Exp 183 (LIVE_shipped, TEST, p>=.80)
pts main<10 n=8,878 gap +2.66; 10-15 n=4,538 gap -3.17; 15-20 n=1,012 gap -6.11; reb n=14,635 gap -2.67; ast n=7,345 gap -3.94. Exact match to Exp 183. pts>=20 n=24 gap +2.02 (thin, as they said). 3PM differs as in counter 6.

LIVE_pre24 constants (fit <= 2024-06-30): floor r 3/8/8/6, coef r 2/4/2/2, book size 5.83/18.99/19.72/15.06. LIVE_clean ( <= 2025-06-30, sensitivity): floor r 3/8/8/8, coef r 2/4/4/4, book size 5.71/19.00/21.06/15.33. Shipped: floor r 6/4/20/4, coef r 2/4/2/4, book size 8/12/12/5.

## Primary table — TEST raw LIVE p in [.75, .80)
hit = realized rate; CI = game-clustered 95%; p_holm = Holm one-sided p for H0: hit < .80 within that family of 6. Control is not in Holm / pass family.

LIVE_shipped (primary for "does the live path's .75-.80 band hit .80?"):
| Bucket | n | games | hit | game CI | player CI | mean p | Holm p | pass? |
|---|---|---|---|---|---|---|---|---|
| pts 10-15 | 2,008 | 423 | .821 | [.802, .840] | [.800, .838] | .775 | .036 | YES |
| pts 15-20 | 913 | 376 | .866 | [.840, .892] | [.840, .891] | .774 | .003 | YES |
| pts >=20 | 242 | 165 | .855 | [.806, .904] | [.811, .896] | .769 | .036 | YES |
| rebounds | 2,030 | 429 | .821 | [.804, .836] | [.803, .838] | .776 | .021 | YES |
| assists | 798 | 363 | .876 | [.850, .900] | [.852, .899] | .776 | .003 | YES |
| 3PM | 183 | 147 | .880 | [.831, .922] | [.832, .921] | .774 | .004 | YES |
| pts <10 (control) | 1,559 | 415 | .751 | [.730, .772] | [.731, .771] | .775 | — | NO (as expected) |

LIVE_pre24 (primary for the no-leakage path):
| Bucket | n | games | hit | game CI | Holm p | pass? |
|---|---|---|---|---|---|---|
| pts 10-15 | 1,778 | 426 | .835 | [.817, .853] | .003 | YES |
| pts 15-20 | 1,086 | 379 | .889 | [.865, .910] | .003 | YES |
| pts >=20 | 26 | 23 | .808 | [.640, .933] | .892 | TOO THIN |
| rebounds | 1,816 | 432 | .798 | [.778, .817] | .892 | NO (lower .7778) |
| assists | 837 | 384 | .860 | [.837, .884] | .003 | YES |
| 3PM | 147 | 123 | .844 | [.782, .903] | .253 | YES (barely; Holm n.s.) |
| pts <10 (control) | 1,565 | 419 | .755 | [.733, .777] | — | NO |

LIVE_clean (sensitivity) agrees with LIVE_pre24 on the points buckets; assists still passes (.828 [.801, .855]); 3PM misses (.837 [.773, .898]); reb same miss as pre24.

Kalshi-rung-only, LIVE_shipped:
| Bucket | n | games | hit | game CI | Holm p | pass? |
|---|---|---|---|---|---|---|
| pts 10-15 | 300 | 227 | .793 | [.741, .839] | 1.00 | NO |
| pts 15-20 | 118 | 105 | .788 | [.718, .860] | 1.00 | NO |
| pts >=20 | 188 | 157 | .840 | [.786, .891] | .286 | YES (barely) |
| rebounds | 906 | 381 | .815 | [.790, .840] | .370 | YES |
| assists | 317 | 242 | .839 | [.798, .877] | .140 | YES |
| 3PM | 183 | 147 | .880 | [.832, .922] | .006 | YES |
| pts <10 (control) | 551 | 314 | .764 | [.728, .800] | — | NO |

LIVE_pre24 rungs: pts 10-15 .865 [.792, .925] n 104 YES; pts 15-20 .876 [.844, .905] n 410 YES; pts>=20 TOO THIN n 10; reb .756 [.723, .789] NO; ast .817 [.776, .858] NO; 3PM .844 [.777, .900] NO (lower .777). Formal family still PASSES on the two points cells. Rebounds rungs flip sign vs shipped.

## Secondary: TRAIN-only map on TEST (LIVE_pre24 isotonic, primary map)
Fit on TRAIN raw p in [.60, .95] per bucket; frozen; applied to TEST. "Holds" = |gap| <= 1.5pp or CI contains 0, on TEST legs with mapped p>=.80.

| Bucket | train n | mapped p>=.80 n | hit | mean mapped p | gap | CI | holds? | promoted from .75-.80 (n, hit, CI) |
|---|---|---|---|---|---|---|---|---|
| pts 10-15 | 11,606 | 6,884 | .870 | .877 | +0.73 | [-0.72, 2.14] | YES | 1,778, .835 [.818, .853] (all of them) |
| pts 15-20 | 4,611 | 2,755 | .874 | .850 | -2.36 | [-4.16, -0.55] | NO (still under) | 1,086, .889 [.867, .911] (all) |
| pts >=20 | 3,025 | 1,428 | .848 | .848 | +0.01 | [-2.75, 2.80] | YES | 26, .808 [.630, .936] (thin) |
| reb | 14,420 | 18,264 | .913 | .925 | +1.19 | [0.65, 1.72] | YES (by \|gap\|<=1.5; CI excludes 0) | 1,816, .798 [.779, .817] (all) |
| ast | 8,068 | 9,073 | .923 | .921 | -0.19 | [-0.90, 0.55] | YES | 837, .860 [.837, .885] (all) |
| 3PM | 1,956 | 1,752 | .907 | .905 | -0.20 | [-1.58, 1.21] | YES | 82 of 147, .890 [.810, .952] |
| pts <10 (control) | 12,233 | 9,026 | .882 | .906 | +2.39 | [1.27, 3.53] | NO | 426, .782 [.743, .822] |

Platt (sensitivity) tells the same story; reb Platt is cleaner (+0.35 [-0.18, 0.88]); pts<10 Platt holds (+1.10 [0.02, 2.22]) and promotes nobody, demotes 94. Rung isotonic: pts 15-20 still miscalibrated (-3.22); pts>=20 miscalibrated (+6.05, n 187, map saturates at 1.0); reb holds by the 1.5pp clause but CI excludes 0; promoted reb rungs hit only .763 [.717, .808]. LIVE_shipped isotonic (leaky sensitivity) is close to LIVE_pre24; it promotes 0 control legs and demotes 504 raw p>=.80 control legs (hit .790).

## Slate-equivalent (TEST: 143 dates, 432 games)
Raw LIVE_shipped .75-.80 candidates per date / per 10-game slate: pts 10-15 14.0 / 46.5; pts 15-20 6.4 / 21.1; pts>=20 1.7 / 5.6; reb 14.2 / 47.0; ast 5.6 / 18.5; 3PM 1.3 / 4.2; control 10.9 / 36.1 (do not admit). Because the underconfident maps lift nearly every raw .75-.80 leg, "promoted per slate" equals the raw pool except 3PM (0.57 / date) and the control.

## V-239a NHL
No replica exists. There is no 2023-26 NHL contracts/quotes holdout with pregame mu, a main-line book anchor, and a 2024-25 / 2025-26 split analogous to floor_path_rescore_2026-12-04. floor_cal has nhl:shots_on_goal and nhl:points artifacts only. Skipped; no half-replica invented.

## Recommendation (paper; forward-log candidate only)
Do not change live selection, floors, or reported Model %. Do not admit .75-.80 legs on a pooled rule.

Forward-log candidate (sealed, one look, after enough NBA nights to power the same CIs): record raw live Model % in [.75, .80), bucket, Kalshi rung flag, and the outcome, for **assists** and **3PM** only. Those two clear the pass rule on all-alts and on rungs under LIVE_shipped, with assists the stronger of the two (all-alts Holm p=.003, n=798, 363 games; rungs n=317, CI lower .798, Holm n.s.). 3PM is smaller (n=183) but the CI is well above .78 and it is already rung-only.

Do **not** log points main<10 (control fails). Do **not** log points main 10-15 or 15-20 as a Kalshi-rung admit (rung CIs miss .78). Off-rung points 15-20 looks good in the replica (.866 [.840, .892]) but is not a live Kalshi product. Rebounds is too sensitive to the constant set and to the rung cut (LIVE_pre24 all-alts and LIVE_pre24 rungs both miss). pts>=20 was never a clean underconfident p>=.80 cell.

If a later sealed look on assists+3PM still has CI lower >=.78, then — and only then — a paper proposal to admit those .75-.80 legs, quoting a TRAIN-map or a flat +3–5pp label rather than the raw .77, would be in order. Until that look, this PASS is a historical description of the replica, not a production change. Confidence: **high** that the control fails and that LIVE_shipped all-alts underconfident buckets clear .78 in 2025-26; **moderate** that assists and 3PM would do the same on live Kalshi rungs; **low** that points 10-20 rungs would; **low-to-moderate** that any of this is exactly the live Runtime (replica gap, counter 3).

Look 1 of this question. No variants were added to the pre-registered cells after seeing results.
