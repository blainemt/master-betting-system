# MR-53 REPORT — forward check of the MR-51 rolling night residual on live 2027 CBB shadow forecasts (paper only)
Run Dec 10 2026 ~8:30 AM PT, plain python3. PREREG committed first (b5738ff57). Files: run_mr53.py, second_mr53.py, results.json, second_results.json, game_level.csv.

## Verdict against the prereg rule: FORWARD SUPPORT (point-only, NOT CI-backed). Confidence: LOW.
M2_7 (frozen k = 0.6365 = average of the two MR-51 LOSO fits) improved per-game NLL vs M0 by **+0.00321 nats [−0.00389, +0.00862]** (478 games, 9 nights). The point clears the ≥ +0.001 bar; the CI includes zero by a wide margin. vs M1 (season shift s = −0.243): **+0.00151 [−0.00398, +0.00559]**.

## Counterarguments first (why the pass should not be trusted)
1. **It is mostly a level shift, not night-to-night persistence.** The 2027 residual (actual − mean_total) averaged −2.04 pts (night-boot 95% [−3.88, +0.22]); the trailing mean was negative on every night with history (−0.03 to −2.42), so k·x just lowered the forecast by ~0.9 pts on average, which happened to be the right side. The nightly means do not persist: lag-1 correlation of the 9 nightly mean residuals is −0.21 (8 pairs, meaningless statistically, but the sign is the opposite of what the idea needs). In-sample oracle s = −2.13 (M1 oracle) beats M2_7 oracle (M2_7 vs M1 oracle-in-sample −0.0041), i.e. a flat shift does better than the rolling term.
2. **Sensitivity to the coefficient choice flips the M1 comparison.** M2_7 vs M0: +0.00339 (2025-fit k=0.708) and +0.00299 (2026-fit k=0.565), both positive. But M2_7 vs M1 is +0.00513 with the 2025-fit (whose s = +0.22 is the wrong sign for 2027) and **−0.00138** [−0.0048, +0.0007] with the 2026-fit (s = −0.71, right sign). So "beats M1" depends on which season's shift you assume; the gain vs M0 mostly reproduces what a correct-signed shift gives (M1 with 2026 s: +0.00437 vs M0, more than M2_7).
3. **Concentrated in two nights.** Per-night sum of NLL gain: Dec 5 +1.16 (121 games) and Dec 8 +1.10 (56 games); the other seven nights net −0.73 in total (total +1.53 over 478 games); 5 of 9 nights positive. Those were the two large negative-residual nights (−4.2, −5.8 pts), following slightly negative trailing means. Remove them and the result is negative.
4. The live model refits its ratings on 2027 results, so its later forecasts already absorb earlier misses; and 9 nights is a single path. Low power: CI half-width ≈ 0.006 vs threshold 0.001.
5. Decision-rule caveat: the ≥0.001 point rule was set by request and is not significance; a null effect would pass it about half the time.

## Sample and selection
- Forecasts: non-dry-run, pacific_date Dec 1–9, observed_at strictly before start_utc, latest per game. 12,290 non-dry rows → 12,287 pre-tip → **479 games**; **478 had several eligible rows** (up to 32 each); 0 games lacked a pre-tip non-dry forecast; night (computed from start_utc in LA) matched pacific_date for all.
- Finals from the 15 ESPN scoreboards (deduped by event id, completed only): 478 scored; 1 game excluded (STATUS_CANCELED). **478 games, 9 nights** (Dec 1–9). Dec 1 has no history (x = 0, term off); Dec 2–9 have ≥30 prior games in window.
- mean_total (travel model, = the track's model_id) is primary; v2_mean_total descriptive.

## Primary results (frozen average coefficients s = −0.2427, k2_7 = 0.6365, k3_7 = 0.5863; nights bootstrap B=2000 seed 20261210)
| Comparison | NLL gain (nats/game) | 95% CI |
|---|---|---|
| M2_7 vs M0 | +0.00321 | [−0.00389, +0.00862] |
| M2_7 vs M1 | +0.00151 | [−0.00398, +0.00559] |
| M1 vs M0 (shift only) | +0.00169 | [−0.00023, +0.00327] |
| M3_7 vs M0 / vs M1 | +0.00359 / +0.00189 | [−0.00357, +0.00909] / [−0.00369, +0.00597] |
| CRPS M2_7 vs M0 | +0.0343 | [−0.0356, +0.0839] |
History-games-only (n = 413): M2_7 vs M0 +0.00371 [−0.00441, +0.00974]. Mean NLL M0 4.2707, M2_7 4.2675.
Sensitivity (each LOSO set): 2025-fit M2_7 vs M0 +0.00339 [−0.0046, +0.0094], vs M1 +0.00513; 2026-fit M2_7 vs M0 +0.00299 [−0.0033, +0.0078], vs M1 −0.00138. v2_mean_total with the same coefficients: M2_7 vs M0 +0.00412 [−0.0039, +0.0103] (descriptive; coefficients not fit on that series).
Oracle (in-sample on 2027, NOT counted): k2_7 = 1.04, s = −2.13; M2_7 vs M0 +0.00378; M1 vs M0 +0.00787 [−0.0090, +0.0217].

## Mean (actual − mean_total) by night, 2027
| Night | n | mean e | trailing x used | M2_7 NLL gain (sum) |
|---|---|---|---|---|
| Dec 1 | 65 | −0.72 | none | 0 |
| Dec 2 | 71 | −0.84 | −0.72 | +0.09 |
| Dec 3 | 29 | +3.49 | −0.78 | −0.19 |
| Dec 4 | 21 | −9.52 | −0.03 | +0.01 |
| Dec 5 | 121 | −4.23 | −1.10 | +1.16 |
| Dec 6 | 41 | +1.20 | −2.33 | −0.37 |
| Dec 7 | 20 | +3.67 | −1.92 | −0.37 |
| Dec 8 | 56 | −5.76 | −1.61 | +1.10 |
| Dec 9 | 54 | −1.07 | −2.42 | +0.10 |
Overall −2.04 pts (game sd 17.2). Compared with MR-51 past seasons (whole-season mean e +0.22 in 2025, −0.71 in 2026), the 2027 early-December level is lower and the nightly swings are large but alternate in sign rather than persist.

## Close arm
No sportsbook close exists in the shadow files. Kalshi-implied median total (last pre-tip total ladder, interpolated at mid = 0.5) exists for 368 games: mean actual − Kalshi median −1.16; Kalshi median sits 1.72 pts below mean_total on average. Kalshi-median NLL 4.2011 vs M0 4.2435 vs M2_7 4.2372 on that subset: M0 − Kalshi = +0.0424 [+0.0176, +0.0785], M2_7 − Kalshi = +0.0361 [+0.0131, +0.0680] (positive = Kalshi better). So M2_7 closes about 15% of the gap to the Kalshi proxy; the market proxy already prices the lower level. Thin-market proxy, not a book close.

## Independent second computation
second_mr53.py (pure-python loops, math.log, own selection/join/bootstrap): n = 478 / 9 nights; M2_7 vs M0 +0.0032086 [−0.0038937, +0.0086202], vs M1 +0.0015140 [−0.0039782, +0.0055932]; max |diff| vs primary 4e−18 (points) and 1e−17 (CIs).

## Bottom line
Per the preregistered rule: FORWARD SUPPORT, point-only. Evidence quality: low confidence. The gain is explained by the 2027 early-December level being ~2 pts under the model, which the term (negative-valued trailing mean) partially captured by chance of sign; the nightly pattern shows no persistence and a flat shift fit hindsight would be better. No promotion; any promotion needs a fresh prereg on more nights (suggest re-look after ≥25 nights, and with a rule that also requires beating M1 using the pre-2027 shift only). Coverage caveat: live feed only; read-only inputs untouched.
