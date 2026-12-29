# Weekly scorecard — week of Mon Oct 19 – Sun Oct 25, 2026 (due Mon Oct 26; written late on Wed Oct 28 08:55 PT)

Coverage caveat: the app's scheduler thread died on Oct 22 at ~10:30 PT (master.db lock in its error logger) and the box was suspended from Oct 22 10:32 PT until Oct 28 02:04 PT, except for 5 minutes on Oct 25 at 20:08 PT. So the only pregame captures, lists and picks are from the Oct 21–22 slates. Oct 23–27 have no frozen picks or lists to grade.

**Official frozen v1 lists (W-L, voids excluded)**
| List | Oct 21 | Oct 22 |
|---|---|---|
| Alt 50 (all) | 45-5 (90%) | — |
| Legacy Top 50 | 36-13 | — |
| All 100 NBA | 65-13 | 8-2 |
| All 100 NHL | 11-7 | 32-18 |
| Props 50 NBA | 22-8 | 5-1 |
| Props 50 NHL | 6-5 | 17-13 |

**Real money (from the Oct 22 settlement check; nothing was placed after Oct 21)**
- Kalshi: 7 combos on Oct 21. 1 won (exp2, $30.74 back) and 6 lost. Balance was <redacted> on Oct 22.
- Dabble: 3 sixteen-leg Hedge unders went 12/16, 11/16 and 12/16. The payout table is unknown, so they are still not settled in the app.

**Paper tickets (app-suggested Dabble parlays):** 135 graded. $675 paper staked, $242 returned (−64%). All-in went 5 for 64 and Hedge went 30 for 69 (9 profit, 21 partial return).

**Our model's calibration** (see model_calibration.md): NBA is overconfident at the top. Model-logged NBA picks in the 80–90% bucket: N=87, predicted 83.4%, hit 50.6% (Wilson 40–61%). NBA prop forecasts 80–90%: N=99, hit 62.6%. The 50–70% buckets are slightly underconfident. NHL is close to calibrated (Platt slope 0.89, vs 0.29 for NBA).

**CLV** (real book closes, 3,411 unique pregame legs, 28 games): mean +0.18 pts (95% CI +0.07 to +0.30). Picks where the model leaned at least 10 points toward the selection: +0.74 pts (CI +0.24 to +1.31). That move is far smaller than the vig or the Dabble break-even.

**Model versions:** v2 (promoted Oct 22 on one eval day) was demoted to v1 on Oct 28. Out of sample it was no better (details in daily_log.md). An auto-promoted "v3" was rolled back.

**Paper angles:**
- gap_scan: N=278, ROI +10.5%, CI −2.5% to +26%. Not significant.
- nhl_sog_early: ROI −25%, CI −45% to −6%. Significantly negative.
- pinnacle_vs_dabble: stopped. Hit rate 68% against an ~80% per-leg break-even.
- Spread v1 forward: 7-7, NOT-YET.
- Research R4: no survivors.
