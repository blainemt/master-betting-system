# SL-2 (Ideas Bot run 36): IDEA-118, open 0.85+ YES vs opposite NO — DESCRIPTIVE (2026-12-01, ~12:13–12:20 PT)
No new prereg. Paper / read-only, no network. Horizon = Exp 78/80 `open` (first post-open hourly candle), volume > 0. Nov 28–29 shown separately, unused.
Cohort = markets with yes_ask ≥ 0.85 at open. YES a = yes_ask; opposite NO a = 1 − yes_bid, same tickers. r = (y − a − 0.07a(1−a))·100.
Game- and day-clustered bootstrap B 2000 (seeds 118 / 1181). Win = opposite-side r CI lower > 0 under both clusterings.
Caveat, set before looking: open quotes may be stale first prints (Exp 80: NCAAMB GAME open YES ask 0.941 vs last 0.729). Volume > 0 does not establish fillability in size. A statistical win would not be a tradable edge without executability evidence.

## Pooled (all 6 series, excl. barred)
n 789 markets, 654 games, 132 days (2025-11-04..2026-11-27). Not TOO SHORT.
- **YES (ask ≥ 0.85):** hit 0.781 vs ask 0.949 (signal −16.84 pp). **r −17.17 [game −19.79, −14.67; day −21.98, −12.42].**
- **Opposite NO:** hit 0.219 vs ask 0.507 (signal −28.78 pp). **r −29.49 [game −32.26, −26.68; day −34.93, −24.62].**
- **Ask–bid width at open:** mean 0.456, median 0.49, p25 0.06, p75 0.84 (range 0.01–0.96).
- **Win rule: not met** (opposite CI lower is far below 0). **Both sides lose** (every r CI upper < 0). This folds into IDEA-64 (never touch the open).
The favorite is still usually right (78% hits); the damage is the 46¢ mean width. Fading at 1 − yes_bid costs 51¢ for a 22% shot.

## Per series (excl. barred)

| Series | n (games, days) | YES r [game CI] | NO r [game CI] | Width mean / med | Both lose? |
|---|---|---|---|---|---|
| NCAAMB GAME | 576 (509, 116, 2025-11-04..2026-11-27) | −17.50 [−20.33, −14.61]; day [−23.36, −11.61] | −29.98 [−32.93, −26.86]; day [−35.89, −24.77] | 0.465 / 0.63 | yes |
| NCAAMB SPREAD | 56 (46, 16, 2025-11-04..2026-11-21) | −13.40 [−23.17, −4.99]; day [−24.77, −6.43] | −10.32 [−18.20, −1.28]; day [−21.63, −4.78] | 0.228 / 0.12 | yes |
| NCAAMB TOTAL | 83 (59, 15, 2025-11-18..2026-11-27) | −10.75 [−19.07, −2.84]; day [−15.62, −6.61] | −25.00 [−36.02, −13.84]; day [−38.84, −10.74] | 0.346 / 0.22 | yes |
| NCAAF GAME | 49 (47, 12, TOO SHORT, 2026-09-05..2026-11-21) | −22.10 [−33.96, −10.65]; day [−30.52, −5.91] | −52.22 [−64.70, −39.75]; day [−65.71, −45.16] | 0.733 / 0.84 | yes |
| NCAAF SPREAD | 14 (14, 10, TOO SHORT, 2026-08-27..2026-11-13) | −29.70 [−57.54, −7.26]; day [−61.43, +4.28] | −29.21 [−51.25, −6.46]; day [−56.19, −5.70] | 0.575 / 0.65 | no* |
| NCAAF TOTAL | 11 (9, 6, TOO SHORT, 2026-09-05..2026-11-21) | −29.65 [−59.39, −3.42]; day [−58.97, −4.15] | −34.06 [−54.63, −5.68]; day [−53.86, −4.93] | 0.625 / 0.78 | yes |

\*NCAAF SPREAD YES day CI upper is +4.28, so it does not meet the strict “both CIs fully below 0” flag; game CI and both NO CIs are fully negative, n = 14, TOO SHORT. Point estimates still lose ~30 pts on each side.

Barred Nov 28 only: n 3, YES r −56.66, NO r −0.90, width 0.55. Shown only.

**Verdict:** no win. Both sides of the open 0.85+ quote lose after fees; the opposite NO is worse, not a fade. Folds into IDEA-64 (never touch the open). Even if one side had won, fillability at the open quote is not established. Confidence high on the pooled result (789 sides, 132 days); the three NCAAF cells are TOO SHORT but point the same way.
