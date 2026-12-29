# Floor-path rescore on the Exp 182 alt holdout — REPORT (Fri Dec 4 2026, PT). Paper only; no live code/DB touched; nothing promoted.
PREREG committed first: 62843f83d. Scripts: score.py (all pre-registered cells, ~65 s), posthoc_ksplit.py (POST-HOC, labelled), item4_idea235.py. Results: results.json, results_posthoc_ksplit.json, results_item4_idea235.json. B=2000, seed 20261203, game-clustered 95% CI unless stated.

## VERDICT (pre-registered rule, LIVE_shipped, points, own p>=.80, all legs)
**ABSORBED**: hit .8878 vs mean p .8899, gap **+0.22pp [-0.61, +1.03]** (player-clustered [-0.72, +1.12]), n=14,452. Gap <= 0.7pp and CI upper < 1.5pp. LIVE_clean (all dispersions refit on <= 2025-06-30): -0.18pp [-1.02, +0.64], n=13,060, same verdict. Matched view (S182 legs, scored by LIVE) is not overconfident either (-3.00pp, i.e. LIVE is UNDERconfident there).
**But read the counterarguments: this "absorbed" is a cancellation of two opposite errors, the top band is NOT absorbed (+2.14pp at p>=.90, Holm p=.0045), and Exp 182's legs are mostly not Kalshi rungs.** Confidence: moderate that the pooled >=.80 gap is ~0 in this replica; low that this transfers to what the live path actually quotes on Kalshi rungs; high that kalshi_alt.py itself (raw) is overconfident here (Exp 182 reproduced).

## Counterarguments first (blunt)
1. **Exp 182's holdout is mostly NOT the live path's domain.** Alt legs are any half-line 2-8 pts below the main. Kalshi NBA points rungs are 5/10/15/20/25/30/35/40 (seen in our tickets). Only 3,096 of 21,047 S182 legs (14.7%) sit on a rung. Post-hoc, on rungs: kalshi_alt raw >=.80 is +1.78pp [0.52, 3.10] (n 3,096; >=.90: +4.75 [3.00, 6.50], n 1,216); LIVE >=.80 is **-1.99pp [-3.44, -0.66]** (n 2,436, underconfident); LIVE >=.90 on rungs only 68 legs (+2.54 [-4.69, 10.51], too thin). Off-rung LIVE >=.80 is +0.66 [-0.15, 1.47] (n 12,016). So on actual rungs the live path is not the problem; kalshi_alt (raw) is.
2. **The pooled zero is two big errors cancelling.** FC (floor_cal piece) own >=.80: -1.86pp [-2.76, -1.03] (n 9,309) because live uses coef r=2 (very fat tail) for every k not in {10,15,20}; BK (book NB, size 8): +4.92pp [4.19, 5.66] (n 22,829). The 50/50 blend lands near 0 at >=.80 by luck of weights/constants. Reliability of LIVE own p: .80-.85 gap -2.37pp (n 4,399); .85-.90 +0.07 (3,840); .90-.95 +0.94 (3,338); .95+ **+3.53pp** (2,875). Changing either constant (e.g. fixing r=2, or BK size 8 -> fitted 5.7) would break the cancellation without anyone noticing.
3. **The >=.90 band IS overconfident**: LIVE_shipped +2.14pp [1.26, 3.06], n 6,213 (LIVE_clean +1.98 [1.07, 2.91], n 5,781); Holm-adjusted p=.0045 in the 9-test family. Same pre-registered rule applied at >=.90 (descriptive per PREREG) would read OVERCONFIDENT (>1.5pp, CI excludes 0). It lives entirely off-rung (off-rung >=.90 +2.13 [1.28, 3.05]). High-CV (Exp 182 global tercile HI_G) LIVE >=.80: +1.97pp [0.47, 3.47] (n 5,094), but with the #181 tier definition HI_T the LIVE cell is -3.11 [-6.35, +0.76] (n 629, thin); definitions disagree, do not lean on either.
4. **The replica is not the live path.** Differences: anchor = contracts.pkl cross-book mean de-vig (live: modal-line Pinnacle/FanDuel/etc. median); mu built from player_features.pkl (2023-24..2026-10-20) not data/raw/nba_box; live Runtime loads data/raw/nba_box on this box (113 game files seen), so live mu may use much less history than the replica (NOT tested; if so live p is noisier and the replica flatters it); no injury/minutes/spread/quote-age flags; Kalshi asks not available. book_floor math replica matched book_floor_prob exactly on a 300-leg sample (max abs err 0.0).
5. **Leakage the other way:** shipped constants were chosen with data overlapping the holdout (floor r 8->6 on 2025-12..2026-04 folds; coef r=2 fit on dates < 2026-01-01; book size 8 "2023-25"). LIVE_shipped is therefore favoured; LIVE_clean (floor r=3, coef r=2/4/4/4, book size 5.7/19/21/15 refit on <= 2025-06-30) is the leakage check and says the same thing at >=.80 (-0.18pp) and slightly worse on matched (-4.2).
6. **Our own Dec 1-3 legs point the other way again** (see item 4): NBA points cal>=.80 hit .892 vs cal_cap .861 (n 65, 13 games, 3 nights, TOO SHORT).
7. **No alt-line market prices exist** (contracts.pkl is main lines only), so the ask/market_p anchor cannot be scored on these legs. Main-line anchor check (descriptive): market_p mean .4983 vs over-hit .487, n 6,591, Brier .2494 (about 1pp rich on the over, nothing like the tail effect). The only ask comparison available is item 4.
8. The decision rule judges one pooled number; it is blind to the opposite-sign bands (counterargument 2). I report the rule outcome as specified, not a softened one.

## Reproduction of Exp 182 (leg set)
S182 (kalshi_alt p>=.80, points alts d=2..8): n=21,092, 432 games, 403 players, hit .8699, mean p .8922, gap +2.23pp: **exact match** to their counts/hit/p. My game CI [1.56, 2.95] vs theirs [1.50, 2.97] (different bootstrap seed/B). LIVE/FC/BK exist for 21,047 of the 21,092 (45 legs have <3 prior games, dropped; 42,442 of 42,516 alts overall have mu).

## Key table, NBA points, 2025-26 holdout (gap = mean p - hit, pp; + = overconfident; game-clustered 95% CI)
OWN selection (each method's own p), p>=.80:
| Method | n | hit | mean p | gap | CI |
|---|---|---|---|---|---|
| LIVE_shipped (primary) | 14,452 | .8878 | .8899 | +0.22 | [-0.61, 1.03] |
| LIVE_clean | 13,060 | .8922 | .8904 | -0.18 | [-1.02, 0.64] |
| FC_shipped (floor_cal alone) | 9,309 | .9025 | .8838 | -1.86 | [-2.76, -1.03] |
| BK_shipped (book NB alone) | 22,829 | .8586 | .9077 | +4.92 | [4.19, 5.66] |
| KA_raw (kalshi_alt) | 21,092 | .8699 | .8922 | +2.23 | [1.50, 2.96] |
| KA_cut (-2pp, -3pp HI_G) | 18,414 | .8790 | .8811 | +0.22 | [-0.47, 0.96] |

OWN selection, p>=.90:
| Method | n | hit | mean p | gap | CI |
|---|---|---|---|---|---|
| LIVE_shipped | 6,213 | .9242 | .9456 | +2.14 | [1.26, 3.06] |
| LIVE_clean | 5,781 | .9253 | .9450 | +1.98 | [1.07, 2.91] |
| FC_shipped | 3,631 | .9298 | .9413 | +1.15 | [0.12, 2.14] |
| BK_shipped | 12,453 | .8962 | .9558 | +5.97 | [5.22, 6.77] |
| KA_raw | 9,378 | .9114 | .9462 | +3.48 | [2.70, 4.24] |
| KA_cut | 6,981 | .9231 | .9344 | +1.13 | [0.39, 1.93] |

MATCHED on the same S182 legs (n 21,047 for LIVE/FC/BK; 21,092 KA), p>=.80 by KA_raw: LIVE_shipped mean p .8400 vs hit .8701 = **-3.00 [-3.73, -2.28]**; LIVE_clean -4.20 [-4.95, -3.45]; FC_shipped -10.23 [-11.00, -9.43]; BK_shipped +4.22 [3.48, 4.99]; KA_raw +2.23 [1.50, 2.91]; KA_cut -0.05 [-0.76, 0.68]. Matched >=.90 (KA_raw): LIVE_shipped +0.04 [-0.76, 0.81] (n 9,354), KA_raw +3.48, KA_cut +1.12 [0.38, 1.90]. (Player-clustered CIs are in results.json and within ~0.3pp of these.)

Paired metrics on the S182 legs with all methods (n 21,047, 432 games; difference = first minus second, negative = first better; game-clustered):
| Pair | log loss diff | Brier diff |
|---|---|---|
| LIVE_shipped - KA_raw | +0.0075 [+0.0032, +0.0120] (LIVE worse) | +0.0033 [+0.0022, +0.0045] |
| LIVE_shipped - KA_cut | +0.0132 [+0.0098, +0.0167] (LIVE worse) | +0.0039 [+0.0029, +0.0048] |
| KA_cut - KA_raw | -0.0057 [-0.0080, -0.0036] | -0.0006 [-0.0009, -0.0002] |
| LIVE_shipped - FC_shipped | -0.0354 [-0.0399, -0.0311] | -0.0150 [-0.0165, -0.0135] |
| LIVE_shipped - BK_shipped | -0.0143 [-0.0210, -0.0076] | +0.0011 [-0.0001, +0.0025] |
| LIVE_clean - KA_raw | +0.0113 [+0.0066, +0.0161] | +0.0049 [+0.0034, +0.0062] |
Absolute log loss on these legs: LIVE .3911, KA_raw .3836, KA_cut .3779, FC .4266, BK .4054. Caveat: the legs are chosen by KA_raw p>=.80, which favours KA; LIVE's loss is mostly under-confidence (-3pp). Flat-cut kalshi_alt is best on both metrics here.

Secondary (descriptive + in Holm family), LIVE_shipped own p>=.80: rebounds -2.67pp [-3.11, -2.22] (n 14,635); assists -3.94 [-4.57, -3.29] (n 7,345); 3PM -3.82 [-5.14, -2.41] (n 1,558). All UNDERconfident (hit above p); LIVE_clean -1.39 / -2.88 / -1.50. kalshi_alt raw on the same: +0.92 / +0.16 / +0.29 (Exp 182). So the secondary families show no overconfidence in the live path.

Holm (9 tests, two-sided game bootstrap; floor of p is 1/2001): significant after Holm (p_holm .0045): LIVE own>=.90 points (+2.14), matched >=.80 points (-3.00), reb, ast, 3PM own>=.80 (all under). NOT significant: LIVE own>=.80 points (p_holm 1.0), own>=.80 HI_T (p_holm .42), own>=.90 HI_T (1.0), matched >=.90 (1.0).

## What I would do with this (candidates only; nothing promoted)
- Rule outcome: the live floor path at pooled p>=.80 does NOT show the Exp 182 problem; the documented overstatement is in models/lab/kalshi_alt.py (raw) and a flat -2pp/-3pp cut or dud mixture fixes it at >=.80 (still +1.13pp at >=.90). Do not refit floor_cal on this alt set.
- Forward-test candidates (log only, no live change): (a) live p vs outcome for NBA points rungs at LIVE p>=.90 (currently only 68 holdout legs on rungs, so the rung-level >=.90 behaviour is unknown); (b) a -2pp haircut on LIVE p>=.90 off-rung/alt-line legs if any are ever used (+2.1pp [1.3, 3.1]). Both are post-hoc suggestions from this round, not pre-registered tests.
- Fragility flag for whoever touches constants: coef r=2 and book size 8 offset each other (counterargument 2). A refit of either alone changes live behaviour materially.
- Not tested: whether the live Runtime on this box has enough box-score history (see counterargument 4). Worth a one-line check by whoever owns it.

## Item 4: IDEA-235 (descriptive only; graded_complete legs; Dec 1-3 only, since graded_complete rows exist for no earlier night)
54 graded_complete tickets, 808 unique legs (2 not finalized/yes-no dropped). All legs: hit .823 vs cal_cap .797 (+2.63pp), raw cal_use .807 (+1.57pp), ask .812 (+1.08pp). Game-clustered CI: vs cap [-0.89, +5.74]; vs cal [-1.94, +4.86]; vs ask [-2.21, +4.40]; all include 0. Date-clustered CI (3 dates, not a real CI): vs cap [+2.14, +4.08]. So IDEA-235 "cal_cap biased low" is within noise at game level and the ask is nearly unbiased overall (+1.08pp). TOO SHORT (3 nights); our selected legs.
By ask band (hit minus cap / cal / ask, pp): <.85: +2.87 / +1.05 / +2.06 (n 395); .85-.90: +1.62 / +1.16 / -0.25 (n 202); .90+: +3.15 / +2.93 / +0.52 (n 211); game CIs all include 0.
By family (n>=100; hit; hit-cap / hit-cal / hit-ask pp; game CI vs cap): NCAAB n 206 .835, +1.67/+0.41/-0.36 [-6.77, 9.06]; NHL points n 183 .825, +5.28/+5.27/+3.11 [-3.17, 12.45]; NBA assists n 107 .822, +6.49/+5.81/+5.58 [0.79, 12.93]; NBA 3PM n 107 .869, +6.89/+5.29/+5.89 [3.57, 10.20]; NBA rebounds n 106 .783, -4.44/-5.68/-5.73 [-15.0, 4.52]; NBA points n 99 .788, -1.46/-3.72/-2.44 [-9.35, 5.30]. Only 3PM (and assists vs cap) exclude 0 at game level, 13-15 games in total. Per family-band cells are in results_item4_idea235.json (many n<30, e.g. NHL points ask .90+ n 18 all hit, rebounds <.85 n 39 hit .564; do not read these).
NBA points cal_use>=.80 (the Exp 182 comparison): n 65, hit .892 vs cap .861 (+3.13pp [-5.32, +9.53]) = under-confident here, opposite sign to the holdout; TOO SHORT.

## Look ledger / hygiene
This is look 1 of the live-path rescore. The k-split/ladder-rung and HI_G views are post-hoc and labelled; no variants were added to the pre-registered cells. posthoc_ksplit.py reads /tmp/floor_rescore_points_legs.pkl written by score.py (rerun score.py to regenerate).
