# MR-50 REPORT — does early December run under the CBB close every season? (IDEA-338)
Paper only. Prereg committed first (bd2b1c3cf); script run_mr50.py, numbers in results.json. Dec 1-9 means were re-derived independently with a separate pandas pass and match.

## Counterarguments first
1. **The "early December runs low" premise is false in the past.** Dec 1-9 actual minus close was POSITIVE in all three past seasons (2024 +0.62, 2025 +0.91, 2026 +0.80), not negative. This year's -1.42 is the outlier, not a seasonal pattern.
2. **One December week is noise.** 2027 Dec 1-9 daily means swing from -6.7 to +9.2 (days of 14-113 games); dropping Dec 4 and Dec 8 leaves -0.51 (n=338), matching the scout's -0.52. The date-clustered CI on -1.42 is [-3.05, +0.42], which includes zero.
3. **Level, not calendar.** In past seasons the close sat BELOW actual totals all year (season means +0.94, +0.66, +0.58; DraftKings-only 2026 rows +0.56). In 2026-27 that is gone (-0.15 so far; Nov +0.25, Dec 1-9 -1.42). A week term can't capture this; it is a season-level shift, and it is the reason Ideas' over/under side bias showed up.
4. **Book differences:** ESPN BET 2024-25, mostly DraftKings in 2026, DraftKings 2027. Season and book are confounded, but 2026 DraftKings-only (4,757 games, +0.56) looks like 2026 ESPN BET (978, +0.59), so the book switch does not explain the 2027 drop.
5. **Not a test of our model's mean_total.** This tests the close only. No past-season Kalshi total legs/mids exist (Kalshi history starts Nov 2026), so there is no leg-level or Kalshi-mid comparison.

## Data
Joined 18,657 close rows to games.parquet; 18,642 used (15 dropped for missing close total; no non-final games among joined rows). Seasons with closes: 2024 5,444; 2025 5,762; 2026 5,735; 2027 1,701 (to Dec 9). 2023 has none. One close per game, lowest priority. Books: 2024 ESPN BET 5,055, Caesars NJ 366, Caesars CO 13, Unibet 7, accuscore 2, PointsBet 1; 2025 ESPN BET 5,762; 2026 DraftKings 4,757 + ESPN BET 978; 2027 DraftKings 1,701. OT share 5.1-6.0% per season (actual includes OT; OT pushes actual above close by construction: non-OT D1 means are about 0.9 lower in every season incl. 2027, so OT explains about 0.9 of the positive level but not the 2027 shift; all comparisons here use full scores)).

## Dec 1-9 actual minus close (mean points; date-clustered 95% CI)
| season | n | mean | CI | other-bin mean | D1 − other |
|---|---|---|---|---|---|
| 2024 (ESPN BET) | 362 | +0.62 | [-0.38, +1.85] | +0.96 | -0.34 |
| 2025 (ESPN BET) | 324 | +0.91 | [-0.88, +2.78] | +0.64 | +0.27 |
| 2026 (DK+ESPN) | 329 | +0.80 | [-2.03, +2.09] | +0.56 | +0.24 |
| pooled 2024-26 | 1,015 | +0.77 | [-0.19, +1.65] | | |
| 2027 (DK, partial) | 399 | -1.42 | [-3.05, +0.42] | +0.25 (Nov, n=1,302) | -1.67 |
Other bins (pooled 2024-26): Nov 1-14 +1.16, Nov 15-30 +0.20, Dec 10-31 +1.22 [+0.60, +1.83], Jan +0.53, Feb +0.71, Mar-Apr +0.94. No consistent week-of-season shape; the only per-season pattern is that Dec 10-31 is higher than Dec 1-9 in all three seasons, the opposite of a December dip.

## Held-out test (leave-one-season-out 2024-26; per-game negative log density, nats; improvement = old − new, positive = new better; date-clustered CI)
| comparison | pooled (n=16,941) | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| A0 close vs A2 week term | +0.00086 [+0.00013, +0.00161] | +0.00106 | +0.00087 | +0.00066 |
| A1 close+global shift vs A2 week term | -0.00002 [-0.00033, +0.00025] | -0.00035 | +0.00006 | +0.00021 |
| A0 vs A1 (global shift only) | +0.00088 [+0.00021, +0.00155] | +0.00142 | +0.00081 | +0.00045 |
CRPS A0 − A2 pooled -0.0001 [-0.0072, +0.0068] (nothing). Held-out D1 games only (n=1,015): A0−A2 +0.00118 [-0.00147, +0.00358].
**All of the gain is the global +0.6 to +0.8 point shift; the week term adds nothing beyond it.** Fitted offsets are nearly flat (about +0.5 to +1.2 by bin).
Forward check on 2027 (fit 2024-26, n=1,701, labelled not independent): A0−A2 -0.00302 [-0.00565, -0.00035], A1−A2 -0.00166 [-0.00274, -0.00068]; excluding D1 games (n=1,302) A0−A2 -0.00243 [-0.00585, +0.00055]. Shifting the close up by the old offsets makes 2027 worse; this is a level problem in the new season, not a December one.

## Decision (prereg rule)
(1) pooled A0−A2 ≥ 0.001: **no** (0.00086). (2) A1−A2 ≥ 0.001: **no** (-0.00002). (3) A2 beats A0 in ≥2 of 3 seasons: yes (3 of 3, but driven by the global shift). **DROP the week-of-season term.** The CI lower bound for A0−A2 is above 0, but only because of the level shift, which does not carry into 2027.

## What this means for Ideas' questions
- Do not add a calendar term. Early December is not reliably under the close; it was over in 2024-26.
- The thing that changed is the season level: close-vs-actual went from about +0.6 to +0.9 to about -0.1 (and to -1.4 in Dec 1-9). Whether the 2027 books simply got better at totals, or this is early-season noise, cannot be resolved with 1,701 games; sd of the mean over a year of dates is about ±0.4 in the past seasons at this n. Shrinking mean_total toward the close is the correct level of response (Exp 288 forward), not a December fix.

Confidence: high on the past-season Dec 1-9 signs and the no-calendar-term result (3 seasons, n≈16.9k held-out, flat offsets); moderate that the 2027 level shift is real (about 1,700 games, one season, one book); low on any statement about our model's total, which this test did not touch.

VERDICT_SUMMARY: MR-50 DROP the week-of-season term. Dec 1-9 actual minus close was +0.62/+0.91/+0.80 in 2024/25/26 (positive, not low), vs -1.42 [-3.05,+0.42] in 2027 (-0.51 without Dec 4/8). Held-out LOSO log density: week term vs close +0.00086 [+0.00013,+0.00161] but all from a global +0.7 shift (week term vs shift -0.00002 [-0.00033,+0.00025]); on 2027 it hurts (-0.0030 [-0.0057,-0.0004]). Moderate-high confidence; no calendar effect, a season-level close shift instead.
