# MR-54 REPORT: phase-dependent shrink of CBB mean_margin toward the closing spread
Paper only. PREREG.md committed (4f34f43f1) before any outcome number. Numbers below are copied from results.json (run.py) and checked by verify.py (verify_output.txt). 95% CIs are date-clustered bootstrap (B 2000, seed 20261210).

## Verdict: DROP (rule fails on R3). Confidence: high that the rule fails; high that the "gain" is just the market replacing the model.
| rule | result | pass |
|---|---|---|
| R1 S_phase beats M0 on all-game log loss by >= 0.001, both seasons | 2025 +0.0197, 2026 +0.0265 | yes |
| R2 pooled CI lower bound > 0 | +0.0231 [+0.0192, +0.0269] | yes |
| R3 Jan-Mar: S_phase beats S_global, both seasons | 2025 +0.0004 [-0.0002, +0.0009]; 2026 -0.0002 [-0.0009, +0.0005] | NO |
| R4 Jan-Mar favorite gap moves toward 0 under S_phase, both seasons | 2025 -4.6 -> +2.4 pp (closer in absolute terms); 2026 -7.0 -> +0.1 pp | yes |
| R5 Nov-Dec not worse than M0 by > 0.001 | 2025 +0.0249, 2026 +0.0301 (better) | yes |

## Counterarguments first (against my own verdict and against the idea)
1. The idea as posed ("phase-dependent shrinkage") is nearly vacuous because the fitted weights are close to 1: the best blend is almost entirely the closing spread. All improvements come from using the market margin, not from phase. S_phase and S_global differ by 0.0002 log loss pooled [-0.0001, +0.0005].
2. The Jan-Mar favorite gap "fix" is not evidence of a phase-specific scale error being corrected: with w ~0.84-0.93 the output is mostly the market, and the market is calibrated there (MR-52). It would look the same for any model.
3. The rule's R4 passes in a way that overshoots: S_phase makes Nov-Dec model favorites UNDERconfident (+2.9 pp [+2.0, +3.7] pooled vs +1.5 under M0) and 2025 Jan-Mar +2.4 pp. The cause is the unchanged sd_margin (about 13.7 in Nov-Dec) now wrapped around a market-accurate mean (market residual sd ~11.6). The secondary S_phase_sd (k about 0.80-0.84 fitted) fixes this: Nov-Dec gap +0.7 pp, Jan-Mar -0.3 pp, and gains larger (+0.0243 pooled all games vs +0.0231). That is a dispersion fix, again not a phase-shrink effect.
4. I ran the closing spread, which is not available at forecast time. Any live version needs a pre-tip spread feed, and the 2027 spreads in closing_lines were all captured after tip.
5. LOSO with two seasons means each fold uses one training season; fitted w have no CIs. Nov-Dec w is 1.0 at the clip bound in both folds (the 1.0 is partly a boundary result; MSE fit also 1.0). Spread coverage in Nov-Dec is only 79-81% (Jan-Mar 99.7%): shrink is applied to the covered games only, the rest is unchanged M0, and the missing ones are mostly mismatches.
6. The rule had five conditions; I added R2 and R5 myself in the prereg. Under the user's original rule shape (R1, R3, R4) it also fails because of R3.

## Data
12,592 games (2025: 6,292; 2026: 6,300). Spread coverage 91.6% / 90.7%; by phase: Nov-Dec 80.7% / 79.1%, Jan-Mar 99.6% / 99.7%. Valid power close: 11,171; with both spread and valid ML (set C): 11,145. Phase n: 2025 Nov-Dec 2,675, Jan-Mar 3,600, other 17; 2026 Nov-Dec 2,746, Jan-Mar 3,541, other 13. Sign verified: corr(mean_margin, -home_spread) = +0.908. p_home_win vs Normal(mean_margin/sd_margin): max difference 0.0071 (M0 is p_home_win; the plain-normal M0n is 0.0009 [0.0005, 0.0012] log loss better in all games, so a small part of any arm's "gain" at w near 0 would be the normal form; here it is negligible next to +0.023).

## Fitted weights (LOSO; test season uses the other season's fit)
| test season (fit on) | w_global | w Nov-Dec | w Jan-Mar | secondary: MSE w ND / JM | w+k (ND) | w+k (JM) |
|---|---|---|---|---|---|---|
| 2025 (fit 2026) | 1.000 | 1.000 | 0.931 | 1.000 / 1.000 | 1.00, 0.80 | 0.98, 0.96 |
| 2026 (fit 2025) | 0.930 | 1.000 | 0.840 | 1.000 / 0.940 | 0.96, 0.84 | 1.00, 0.82 |
Frozen LOSO-average (for 2027): w_ND 1.000, w_JM 0.886, w_global 0.965. Log-loss fit and MSE fit agree except Jan-Mar 2026-fold (0.84 vs 0.94). The exploratory regression slopes of 0.72-0.79 in Jan-Mar do not translate to weights near 0.25 because the market is much more accurate than the model, and it is the market that carries nearly all the information.

## Primary scoring: log loss gains vs M0 (positive = better), all games, home-win outcome
| group | n | M0 log loss | S_global | S_phase | S_global - S_phase |
|---|---|---|---|---|---|
| Nov-Dec 2025 | 2,675 | 0.4073 | +0.0249 [+0.0172,+0.0324] | +0.0249 [+0.0172,+0.0324] | +0.0000 |
| Nov-Dec 2026 | 2,746 | 0.3884 | +0.0295 [+0.0218,+0.0368] | +0.0301 [+0.0218,+0.0378] | +0.0006 [+0.0000,+0.0011] |
| Jan-Mar 2025 | 3,600 | 0.5631 | +0.0152 [+0.0072,+0.0246] | +0.0156 [+0.0080,+0.0244] | +0.0004 [-0.0002,+0.0009] |
| Jan-Mar 2026 | 3,541 | 0.5945 | +0.0240 [+0.0164,+0.0314] | +0.0238 [+0.0168,+0.0305] | -0.0002 [-0.0009,+0.0005] |
| all 2025 | 6,292 | 0.4971 | +0.0194 | +0.0197 [+0.0144,+0.0258] | +0.0002 [-0.0001,+0.0005] |
| all 2026 | 6,300 | 0.5046 | +0.0264 | +0.0265 [+0.0215,+0.0319] | +0.0001 [-0.0003,+0.0006] |
| all pooled | 12,592 | 0.5009 | +0.0229 [+0.0189,+0.0269] | +0.0231 [+0.0192,+0.0269] | +0.0002 [-0.0001,+0.0005] |
Brier gain S_phase vs M0 pooled all games: +0.0080 [+0.0067, +0.0093]; Jan-Mar +0.0067 [+0.0050, +0.0084]; Nov-Dec +0.0096 [+0.0077, +0.0116]. Secondary arms pooled all games: S_phase_mse +0.0230, S_phase_sd +0.0243 [+0.0203, +0.0285], S_ml_phase +0.0259 [+0.0217, +0.0299] (shrinking toward the power-de-vig margin does best, since that is the best single predictor).

## Margin RMSE (games with a spread, pooled)
M0 12.07 (Nov-Dec 12.79, Jan-Mar 11.62), market spread 11.22 (11.61, 10.98), S_global 11.23, S_phase 11.23 (Jan-Mar 10.995 vs market 10.98), S_phase_mse 11.22. In 2026 Jan-Mar S_phase RMSE 11.019 is slightly worse than the market alone (10.986).

## Favorite reliability (M0-defined favorites p >= 0.75, same games for all arms; hit - p, pp)
| group | n | M0 | S_global | S_phase | S_phase_sd (sec.) |
|---|---|---|---|---|---|
| Nov-Dec pooled | 3,276 | +1.5 [+0.2,+2.6] | +2.8 [+1.9,+3.7] | +2.9 [+2.0,+3.7] | +0.7 [-0.3,+1.5] |
| Jan-Mar 2025 | 1,673 | -4.6 [-7.0,-2.2] | +3.0 [+0.7,+5.3] | +2.4 [+0.1,+4.7] | +2.0 [-0.3,+4.3] |
| Jan-Mar 2026 | 1,730 | -7.0 [-8.7,-5.3] | +1.0 [-0.8,+2.7] | +0.1 [-1.6,+1.8] | -2.4 [-4.2,-0.6] |
| Jan-Mar pooled | 3,403 | -5.8 [-7.3,-4.4] | +1.9 [+0.5,+3.3] | +1.2 [-0.2,+2.6] | -0.3 [-1.8,+1.1] |
| all phases pooled | 6,681 | -2.2 [-3.4,-1.1] | +2.4 [+1.5,+3.2] | +2.0 [+1.2,+2.9] | +0.2 [-0.7,+1.1] |
Robustness (each arm picks its own favorites): sample shrinks to 66-70% of M0's in Jan-Mar (2,365 for S_phase, 2,247 for S_global, vs 3,403) because the market is less extreme than the model there, and the Jan-Mar gap is +1.7 pp (S_phase), +2.5 (S_global). On the complete-case favorites (spread and ML valid), power close gap is -0.3 [-1.8, +1.0] in Jan-Mar and -0.4 [-1.9, +1.0] in Nov-Dec.

## Versus the market (set C, 11,145 games; positive = market power close better)
| group | M0 - close | S_phase - close | S_phase - close (Brier) | spread-implied with MR-52 sd table - S_phase |
|---|---|---|---|---|
| Nov-Dec pooled | +0.0432 [+0.0332,+0.0532] | +0.0080 [+0.0032,+0.0129] | +0.0019 [+0.0006,+0.0031] | S_sp better by 0.0068 [0.0037,0.0103] |
| Jan-Mar pooled | +0.0215 [+0.0163,+0.0262] | +0.0016 [+0.0001,+0.0030] | +0.0005 [-0.0000,+0.0009] | better by 0.0010 [0.0003,0.0017] |
| all pooled | +0.0293 [+0.0245,+0.0344] | +0.0039 [+0.0020,+0.0059] | +0.0010 [+0.0005,+0.0015] | better by 0.0031 [0.0019,0.0044] |
S_phase does NOT beat the power close (it is worse, significantly in Nov-Dec and in pooled log loss). As expected, no edge vs market. The plain spread-implied normal with MR-52's narrower sd beats S_phase, which again says the remaining model contribution mostly hurts or is neutral, and the best "shrink" is to the market with the market's sd.

## 2027 descriptive (frozen LOSO-average weights; no rule)
478 finals of 479 pre-tip non-dry forecasts (Dec 1-9, 9 tip dates, latest pre-tip per game; travel-model mean_margin). Spread exists for 399 (83%); valid ML 373; the spread comes from closing_lines (DraftKings close), timestamped after tip for all of them, so it is the captured close, not a verified pre-tip line. Kalshi spread-ladder implied margins were not used (skipped). Frozen w_ND = 1.000 (shrink = replace by the market), w_global 0.965.
- All-game log loss: M0 0.4468; S_phase gain +0.0390 [+0.0154, +0.0608]; S_global +0.0388; S_global - S_phase +0.0002 [-0.0005, +0.0009]. Brier gain +0.0120 [+0.0031, +0.0210]. On the 399 games with a spread: +0.0467 [+0.0203, +0.0747].
- M0 favorites (287, p >= 0.75): hit 87.8% vs model p 91.7%, gap -3.9 pp [-6.8, -0.7]. Under S_phase 87.8 vs 87.8: +0.04 pp [-2.6, +2.6]; on the 208 favorites with a spread: M0 -5.7 pp [-9.3, -1.5] -> S_phase -0.3 pp [-3.6, +3.3]. On the 182 with spread and valid ML: M0 -6.7 [-10.8, -2.1], S_phase -0.4 [-4.9, +3.7], power close -2.0 [-6.6, +2.2].
- S_phase vs power close (373 games): log loss 0.5205 vs 0.5198, Brier 0.1777 vs 0.1773, no difference.
Interpretation: the 2027 shortfall is consistent with the model's extreme favorites being too extreme in this sample, and the market handles those games; but that is the market, not a phase effect, nine dates, one forecast version, and the CI of the gap is wide.

## Independent second computation (verify.py, plain python, math.erf, golden-section fit, bootstrap seed 7 B 4000)
Fitted weights agree within 2e-3 (grid step 0.001 vs continuous fit; e.g. Jan-Mar 2025 0.931 vs 0.9313). Nov-Dec, all-game and pooled log-loss gains agree to 1e-6; cells that depend on Jan-Mar fitted w differ only at the grid resolution (log loss differences up to 1.3e-6, favorite gap up to 2.2e-4 pp-fraction), flagged "False" by its overly tight 1e-6 tolerance but not changing any rule outcome. 2027 numbers agree to 1e-7. Its bootstrap CIs match run.py within a few thousandths. Both computations were made by me, and the second shares the definitions with the first, so it checks code only, not definitions.

## What this means
No phase-specific shrink is warranted: the optimal weight toward the close is near 1 in both phases, and the phase differences in w (1.0 vs 0.84-0.93) are worth 0.0002 log loss. The Jan-Mar overconfidence in MR-52 is a statement that the model's mean is worse than the close; using the close instead removes it, as does any market-based approach. This is not a model improvement by itself and gives no edge against the market (S_phase still loses to the power close). Nothing promoted.
