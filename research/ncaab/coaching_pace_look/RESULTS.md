# Sealed NCAAB factor looks vs real pre-tip Kalshi asks — Dec 16 2026, ~2:10 PM PT

Paper only. No bets. Preregs: ../PREREG_COACHING_PACE_TOTAL_ALTS.md, ../PREREG_FACTORS_VS_KALSHI_ASK.md.
Sign convention: candidate minus benchmark; negative = candidate better. Game-clustered bootstrap, 2,000 draws, seed 20261201.

## Trigger

Re-settled after the three 9:00 AM PT Dec 16 games went final (settled 24,877 -> 25,042 contracts, 610 -> 613 games, none lost).
Those 3 games (Rice vs College of Biblical Studies, Jacksonville State vs Reinhardt, Arkansas-Pine Bluff vs Ecclesia; all D1 vs non-D1)
have fresh pre-tip total asks (median lag 18 min), so **clean PT dates = 14** (Dec 1–13 + Dec 16), 560 games with fresh total asks.
Dec 14 stays excluded from the clean count (asks ~23 h old); Dec 15 has no pre-tip total quotes at all.
Caveat: the 14th date is 3 games against non-D1 opponents. The trigger as written ("at least one settled total contract" per date) is met.

## Sample (primary)

KXNCAAMBTOTAL, last pre-tip quote with 0 < yes bid <= yes ask < 1, observed <= 60 min before tip, tip after T0,
last official forecast snapshot taken before tip (custody of official mean), finite factor.
9,302 contracts, 560 games, 14 PT dates. 43 fresh contracts from 3 Dec 1 games dropped: no pre-tip forecast snapshot existed yet (first snapshot Dec 1 1:54 PM PT).

## coaching_pace (primary: totals)

Coefficient fit on 17,586 finals from 2024–26: actual_total = -34.94 + 0.848 * raw_total + 0.424 * coaching_pace.

| Comparison | Brier diff [95% CI] | Log loss diff [95% CI] |
|---|---|---|
| adj − yes ask | +0.00367 [-0.00013, +0.00734] | +0.00718 [-0.00375, +0.01771] |
| adj − official | -0.00136 [-0.00306, +0.00033] | -0.00348 [-0.00789, +0.00116] |
| official − yes ask | +0.00503 [+0.00077, +0.00913] | +0.01066 [-0.00196, +0.02200] |

**Verdict: OPEN.** The adjusted model is slightly worse than the ask on average; neither interval clears zero. It does not beat the ask. Not promoted.
Vs-actuals slope of (actual total − custody raw_total) on coaching_pace: +0.268 [-0.038, +0.598] — positive as declared, but CI includes 0 on these 560 games.
Alt strikes (>= 3 from the game's median offered strike): +0.00316 [-0.00025, +0.00644], 7,973 contracts.
Descriptive fee ROI betting when adj beats ask+fee: 5,589 bets, -3.49 cents per contract.
Sensitivity including stale Dec 14 asks (15 dates): adj − ask Brier +0.00332 [-0.00067, +0.00675]; same conclusion.

## Other preregistered factors

| Factor | Market | Contracts / games / dates | adj − ask Brier [95% CI] | adj − ask log loss [95% CI] | Vs-actuals slope [95% CI] | Verdict |
|---|---|---|---|---|---|---|
| fatigue_rest | spread (primary) | 6,749 / 560 / 14 | +0.0124 [+0.0072, +0.0174] | +0.0351 [+0.0205, +0.0493] | -0.094 [-0.434, +0.306] | FAIL |
| fatigue_rest | winner (secondary) | 1,024 / 512 / 13 | +0.0099 [+0.0003, +0.0191] | +0.0346 [+0.0098, +0.0576] | +0.045 [-0.369, +0.712] | not triggered (13 dates) |
| coaching_blowout_rest | spread | 6,749 / 560 / 14 | +0.0120 [+0.0066, +0.0172] | +0.0331 [+0.0182, +0.0476] | -0.482 [-2.448, +1.442] | FAIL |
| coaching_blowout_rest | total | 9,302 / 560 / 14 | +0.0043 [-0.0000, +0.0082] | +0.0086 [-0.0038, +0.0199] | +2.536 [+0.242, +4.885] | OPEN |
| coaching_foul_tendency | total | 9,302 / 560 / 14 | +0.0042 [+0.00004, +0.0082] | +0.0084 [-0.0035, +0.0197] | +9.48 [-8.23, +26.04] | FAIL (barely; lower bound just above 0) |
| matchup_three | total | 9,302 / 560 / 14 | +0.0042 [-0.0000, +0.0082] | +0.0084 [-0.0037, +0.0198] | +4.64 [-33.05, +44.02] | OPEN |

Rest: the fitted coefficient is negative (c = -0.302), the same opposite-to-"rest helps" direction seen before, but on this new sample the vs-actuals slope CI includes 0, so the opposite-sign association is not confirmed here. Either way the rest-adjusted spread loses to the ask.

Not scored: **form_l3** (hot streaks). It needs raw_margin of prior games; data/cbb/features.parquet stops at Dec 1, so December form values are incomplete (Dec 12 onward drops sharply). **fatigue_travel** not scored this loop.

Implementation notes:
- coaching_pace rebuilt with the frozen Nov 30 code; reproduces the frozen factor_frame exactly (0 mismatches / 20,480) once team history starts at season 2024. Built from data/cbb/games.parquet (current) instead of stale features.
- fatigue_rest reproduced exactly from rest_flags (0 mismatches / 20,480).
- A first spread run used the wrong away-side line sign (Brier gap +0.165). Caught by checking the official spread Brier vs ask (~+0.011), fixed before recording; spread numbers above are from the fixed code.
- Other-factor coefficients use the official calibrated mean as official_mean (Nov 30 construction the prereg points to).

Files: build_factors.py, score_look.py, score_factor_looks.py, results.json, factor_results.json, primary_rows.parquet, factor_frame_ext.parquet.
