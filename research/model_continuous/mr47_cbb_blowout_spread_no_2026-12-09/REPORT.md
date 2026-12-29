# MR-47 REPORT — CBB blowout favorite-margin NO rungs vs the Kalshi ladder (IDEA-333 + R&G be72a0860)
Dec 9 2026 ~9:15 PM PT. Paper only. PREREG committed before scoring (git log: "MR-47 PREREG"). Scripts run_mr47.py (history), run_mr47_F.py (forward), run_mr47_R.py (placed legs); outputs merged into results.json (scripts write results_H/F/R.json, merged after the run). Game-clustered bootstrap, B=2000, seed 20261203. Nothing changed live, nothing promoted.

## Bottom line
- **MARQ50 does not look like a systematic model-above-ladder error. By my registered rule the answer is "not systematic".** On 51 blowout NO legs in 45 games (Dec 4/8/9 pools), the live p_cal (anchored) is BELOW the ladder fit by 7.0pp [-9.3, -4.9] on average, and above it in only 24% of games.
- **But the one place the model sits above the ladder is exactly where MARQ50 sat**: the top reliability bucket (pre-anchor p_cal .957). There, anchored p is +1.5pp above the ladder [+0.7, +2.3], above in 12 of 14 games (86%). That is post-hoc (not registered), n=16 legs / 14 games, so low confidence.
- **Structural cause, moderate confidence:** the anchor's spread sd is 11.17 (fit on all spreads, mostly |S|<15). Residual sd really is wider for big favorites (about 12.3-12.8 at |S|>=20 vs 11.1 below 15), and Kalshi ladders on big spreads are fitted at sd about 11.6 median, 13.4 for MARQ. Too-narrow sd inflates far NO rungs by about 1-2pp. That is a small, one-directional bias, not a 4-point miss.
- MARQ50 itself: ask .89, mid .87, ladder .886, anchored model .929. The market also priced it at about an 11-13% loss. A loss was a normal outcome of the price, not evidence that the model was wrong.

## Counterarguments first
1. A narrower sd than the ladder's must put more NO probability on a far rung by construction. A positive gap is therefore not evidence of cost. I did not find a cost.
2. n is small: 45 games, 7 misses on F1, 2 misses on the top bucket (MARQ50 and WVU23). Hit rate CIs are +/-9 to +/-17pp. I cannot separate a 1.5pp model bias from noise on realized outcomes.
3. The ladder fit uses the rung's own price and the Dec 2026 ladder sd (12.5) is fitted on the same Dec window as the legs (contaminated). Leave-own-rung-out for MARQ gives .889 vs .8856, so the self-reference effect is small.
4. 228 pool NO-spread legs had no DK spread on the leg, so the registered cohort F1 is only the legs with a book spread. A supplementary cohort with the ladder-fit line as S (70 legs / 61 games) gives the same pattern (anchored minus ladder -6.8pp [-8.8, -4.9]). Dec 5-7 have no pool file.
5. The registered sd test "NTR beats N112 in both 2026 and 2027" FAILED (see H3), so I am not proposing a bucketed sd. The pooled result is directionally the same as MR-45 and I treat that as two looks at one question, not two independent confirmations.

## Q3 (spread vs totals)
Confirmed. The leg is KXNCAAMBSPREAD, handled by the SPREAD branch of research/cbb/market_anchor.py (w=0.00, sd 11.1734, centred on the Kalshi-implied line, else DK). MR-40's rejected totals-tail test is a different market and does not apply.

## Q1 verification of numbers
- MARQ50 live fields reproduce from the committed pool: raw model_p .9840, p_cal pre-anchor .9571, anchored .9291 (my in-memory market_anchor.apply gives the same), ask .89, bid .85, DK spread -32.5, rung 49.5 (c = 17.0), margin 51, y_NO = 0.
- The ladder-fit claim (.878-.883) is **only partly reproducible**. The Exp 251 fit on the dec09 14:13 PT pool snapshot gives S 33.41, sd 13.38, P(NO 49.5) **.8856** (.889 with the own rung removed). Fits on 21 tracker states from Dec 8 9 PM to Dec 9 4:09 PM PT give **.880 to .898** (late: 3:00 PM .8824, 3:11 PM .8816, 4:00 PM .8803, 4:09 PM .8824). So .878-.883 matches the late-afternoon fits only; the earlier fits and the pool fit are higher (.885-.898). Either way, the ladder said about 89% NO (about 11% loss).
- Where the .929 came from: line about 33.1, sd 11.17 gives Phi(16.4/11.17)=.929. The same line with the ladder's sd 13.38 gives about .886. The gap on MARQ50 is almost entirely the sd (sd 11.17 vs 13.4), not the centre.

## Q1 forward cohort (Dec 4/8/9 pools; finals only; one latest snapshot per game)
Registered F1 = favorite-rung NO legs with rung minus DK spread >= 15. 51 legs, 45 games, 7 misses in 6 games (y_NO hit .863). No Dec 3 pool legs survived the filters (legs by pool: dec04 16, dec08 29, dec09 19 in the registered cohort before ladder filtering); 28 candidates were dropped for unfinished games.

| cohort | legs / games | hit | mean p_pre | mean p_anch | mean ladder | mean mid | mean ask | anch - ladder (CI) | share games >0 |
|---|---|---|---|---|---|---|---|---|---|
| F1 (registered) | 51 / 45 | .863 | .868 | .863 | .926 | .924 | .938 | -6.98pp [-9.26, -4.86] | .244 |
| F1 minus MARQ50 | 50 / 44 | .880 | .866 | .861 | .927 | .925 | .939 | -7.24pp [-9.47, -5.10] | .227 |
| F1, c>=17 | 36 / 34 | .833 | .869 | .865 | .932 | .930 | .944 | -7.07pp [-9.71, -4.57] | .265 |
| F2 (X>=39.5) | 27 / 10 | .852 | .811 | .797 | .841 | .836 | .847 | -3.15pp [-7.92, +1.12] | .400 |
| EXPL: F1 with p_anch>=.85 | 37 / 32 | .919 | .906 | .899 | .925 | .922 | .936 | -2.98pp [-4.31, -1.61] | .344 |
| EXPL: F1 top bucket p_pre>=.95 | 16 / 14 | .875 | .957 | .941 | .923 | .916 | .931 | **+1.50pp [+0.72, +2.30]** | .857 |
| EXPL: F1 with p_pre<.95 | 35 / 34 | .857 | .827 | .827 | .927 | .928 | .942 | -10.1pp [-12.2, -8.1] | 0 |
| EXPL: F1 + fit-line legs | 70 / 61 | .900 | .876 | .871 | .934 | .932 | .946 | -6.83pp [-8.82, -4.93] | .197 |

- Shortfall (mean p minus hit) for F1: anchored -1.0pp [-9.7, +9.0]; ladder +6.0pp [-2.9, +16.9]; ask +7.2pp [-1.6, +18.1]. All CIs include 0. The market was more optimistic than the model on these legs, and realized came in below the market, not the model. Brier(anchored) minus Brier(ladder) -0.0096 [-0.039, +0.015]: no difference. For the p_anch>=.85 subset it is +0.0074 [+0.0014, +0.0138] (model worse than ladder, exploratory).
- Decomposition of the anchored-minus-ladder gap on F1: the sd part is +1.09pp [+0.76, +1.45] everywhere (sd 11.17 vs ladder median 11.59); the rest (-8.1pp) is the reliability table: raw model p maps to .627/.681/.734/.792/.866 buckets, mostly well below the ladder. In other words the model is usually the more cautious one on blowout NO legs and is only above the ladder when it is at its .957 ceiling.
- Registered SYSTEMATIC test: (i) mean gap CI lower bound > 0 on F1: FAIL (-9.3). Call = **not systematic**. For the post-hoc top bucket (i) and (ii) hold, (iii) realized shortfall CI [-6.3, +29.8]pp fails; label = "structural gap, cost not proven", n too small.
- Inference, not tested: the DEC09A pick rationale for MARQ50 was "p within [ask-.03, ask+.05)", and only top-bucket legs have p_anch near these asks (.89-.95), so the builder is likely to prefer exactly these legs.

## Q2 residual sd by |pregame spread| (history, closing spread, games with finals)
Residual R = favorite margin minus close. n / mean / sd per bucket:

| bucket | 2024 | 2025 | 2026 | 2027 (partial) | pooled (sd CI) |
|---|---|---|---|---|---|
| <10 | 3934 / -0.40 / 11.03 | 4141 / -0.25 / 11.14 | 4034 / -0.46 / 11.11 | 959 / -1.46 / 11.13 | 13068 / -0.45 / 11.10 [10.96, 11.24] |
| 10-15 | 820 / +0.55 / 11.19 | 844 / +0.01 / 10.63 | 810 / +0.07 / 11.16 | 212 / -0.04 / 12.21 | 2686 / +0.19 / 11.09 [10.76, 11.40] |
| 15-20 | 374 / +0.51 / 11.94 | 370 / +0.35 / 11.10 | 373 / -0.20 / 11.30 | 152 / +0.65 / 12.50 | 1269 / +0.27 / 11.57 [11.09, 12.02] |
| 20-25 | 177 / +0.62 / 12.35 | 193 / +0.31 / 12.48 | 214 / -0.63 / 11.98 | 111 / +1.51 / 12.57 | 695 / +0.29 / 12.30 [11.71, 12.91] |
| 25-30 | 74 / +2.74 / 10.76 | 114 / +0.22 / 12.74 | 130 / +0.62 / 13.15 | 108 / +1.61 / 11.58 | 426 / +1.13 / 12.25 [11.47, 13.01] |
| 30+ | 60 / -0.15 / 11.12 | 100 / +1.58 / 13.65 | 153 / +0.04 / 12.54 | 142 / -1.27 / 13.01 | 455 / -0.06 / 12.77 [11.88, 13.61] |

- Does sd grow with |S|? **Yes, modestly (all three registered conditions hold).** sd(|S|>=25)/sd(|S|<15) = 1.129 [1.075, 1.181] pooled (15,754 vs 881 games); by season 0.992 [0.853, 1.12], 1.191 [1.057, 1.307], 1.152 [1.064, 1.231], 1.100 [1.002, 1.208] (3 of 4 above 1; 2024 is the exception). OLS slope of R^2 on S pooled +1.15 [+0.77, +1.57] per point, positive CI in every season. The growth is 11.1 to about 12.3 by |S|~20 then roughly flat (30+: 12.77 [11.88, 13.61], ratio vs <10 1.15 [1.065, 1.23]). There is no sign of a jump at |S|>=30 beyond that.
- Mean residual is about 0 except +1.1 at 25-30 (favorites cover slightly more).
- Hit rate of far NO rungs vs Normal (holdout 2026+2027), legs X = floor(S+c)+.5 for c in {15,18,21,24}: hit minus mean predicted probability (negative = model overconfident). Train sds: NTR 11.96 (S>=15), bucketed NTRB 11.53 / 12.39 / 12.38; ladder 12.5.

| holdout set | games / legs | hit | N112 (sd 11.2) | NTR (11.96) | NLAD (12.5) |
|---|---|---|---|---|---|
| S>=15, c-grid | 1,383 / 5,532 | .934 | -1.85pp [-2.95, -0.80] | -0.80pp [-1.90, +0.25] | -0.02pp [-1.12, +1.03] |
| S 15-25 | 850 / 3,400 | .936 | -1.64pp [-3.06, -0.35] | -0.59pp [-2.0, +0.7] | +0.19pp [-1.23, +1.48] |
| S>=25 | 533 / 2,132 | .931 | -2.17pp [-4.10, -0.44] | -1.12pp [-3.04, +0.62] | -0.34pp [-2.27, +1.39] |
| S>=30 | 295 / 1,180 | .928 | -2.44pp [-5.06, +0.02] | -1.38pp [-4.01, +1.08] | -0.61pp [-3.23, +1.85] |
| absolute rungs 39.5/44.5/49.5, S>=25, X-S>=10 | 482 / 1,121 | .890 | -2.07pp [-4.48, +0.50] | -0.74pp [-3.15, +1.85] | +0.20pp [-2.21, +2.80] |

- So sd 11.2 (and the anchor's 11.17) is about 1.8-2.4pp overconfident on far NO rungs; sd 12-12.5 is calibrated. Season split is unstable: absolute-rung gap for N112 is -4.1pp [-8.0, -0.3] in 2026 but +0.2pp [-3.1, +3.3] in 2027.
- Log loss, holdout S>=15, vs N112 (negative = better): NTR -0.0031 [-0.0056, -0.0007]; NLAD -0.0036 [-0.0078, +0.0002]; NTRB -0.0032 [-0.0063, -0.0003]. By season NTR: 2026 -0.0017 [-0.0046, +0.0012], 2027 -0.0054 [-0.0100, -0.0007]. NTRB vs NTR -0.0001 [-0.0014, +0.0012] (no gain from per-bucket sd). **Registered promotion-candidate rule (both seasons' CI upper < 0 and NTRB beats NTR) FAILS. No change proposed.** Even if adopted it would lower far-rung NO p by about 1-3pp, not 4pp+.
- Stated contamination: NLAD 12.5 uses Dec 2026 ladders, which overlap the 2027 holdout; train-only NTR is the clean number.

## Real placed legs and R&G's "at most one 40+ NO per ticket"
- Placed KXNCAAMBSPREAD NO leg instances (graded): 310 on 51 tickets, 162 unique markets. X>=39.5: 48 instances / 25 unique markets / 18 games, hit .917 (4 misses = 2 unique markets), ROI at ask +0.5% [-16.6, +13.6] (game-clustered). X<39.5: 248 / 123 markets / 67 games, hit .907, ROI -1.4% [-8.0, +4.4]. p_cal minus hit on 40+ legs -0.2pp [-13.6, +17.9]. Not distinguishable from zero.
- 20 tickets carried 40+ NO legs; 11 carried two or more, always from different games. 4 of those 20 had a 40+ miss (1 miss each, including DEC09A).
- Cross-game dependence in history (|S|>=25 games, failure = favorite wins by 40+, same-day pair count vs a permutation null): pooled 280 observed vs 282.9 expected, p .52. 2024 alone is high (30 vs 12.9, p .008), 2025-27 are at or below null (p .87 / .40 / .69). No replicated same-day clustering.
- Answer: **no evidence a one-per-ticket cap helps.** Failures look independent across games, so a cap just removes legs (payout multiple and diversification) without removing correlated risk. Same-game nested rungs are perfectly dependent and are a separate issue (one per game already holds on the 11 multi tickets). Confidence: moderate on independence (history, 1,000+ games), low on placed-leg EV (25 unique markets).

## Call and confidence
- MARQ50 = one low-probability loss (~11%) at a fairly priced leg; the spread model is not systematically above the ladder on blowout NO legs (45 games, high-ish confidence on the sign of the average, which is negative, low on anything about the top bucket).
- The real, repeatable defect is small: the anchor's sd 11.17 is too narrow for |S|>=15, about 2pp overconfident on far NO rungs. History (moderate confidence) supports a wider sd at S>=15 (about 12), but my own both-seasons rule failed, same as MR-45, so no promotion. If Strategy Lab wants it, the candidate is "anchor spread sd = 12.0 for |S|>=15, else 11.17", to be forward-tested on Dec 10-22 legs (roughly 150-200 games with S>=15 expected, my estimate from 513 such games in 2027 through Dec 9), not applied now.
- Open limits: Dec 5-7 pools missing, DK spread absent on two thirds of candidate legs, ladder sd contaminated for Dec 2026, top-bucket result post-hoc.
