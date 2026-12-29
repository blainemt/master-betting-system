# Exp 166 exploratory frozen forward spec: do Kalshi CBB spread / moneyline / total legs hit at or above the ask?
Not a formal registry prereg (8 formal preregs are already open). Written Dec 3 2026 after the retrospective in exp166_cbb_ask_check.py / exp166_cbb_ask_check_results.json, which is used only to set n and to describe the historical picture. The official look is a future sample that has not been scored. SHA in exp166_FORWARD_SPEC_SHA256.txt. Paper/offline.

## Hypothesis (one test per market type)
H0: hit rate >= ask (shortfall no worse than 1 percentage point, see the pass rule).
H1: hit rate is below the ask.
Market types, scored separately: spread (KXNCAAMBSPREAD), moneyline / GAME (KXNCAAMBGAME), totals (KXNCAAMBTOTAL) as a control. Totals are a control for the *model-reliability* claim (reliability.csv regular-season totals look calibrated); they are not assumed calibrated at the Kalshi ask (the retrospective found they were not).

## Official sample (one look, then stop)
Source: research/strategy_lab/chalk_capture/ (already running: snap of open 0.88-0.995 sides, daily settle, no daemon changes required). This is an existing process; no new capture is needed.
Universe, all of the following:
- sport CBB, mtype in {SPREAD, GAME, TOTAL}
- binary settled result (yes/no only; scalar/DNP dropped and counted)
- snapshot nearest to 5 hours before occurrence (same default as capture.py report)
- side-specific snap ask (capture already stores the ask of that side; do not use a YES quote on a NO side)
- two-sided book: 0 < bid, ask < 1, ask - bid <= 0.05
- ask >= 0.80
- one row per (ticker, side)

Official window starts 2026-12-04 PT (first date after this file is hashed that was not examined here). Dec 2-3 chalk snaps and settles were already joined in the Exp 166 retrospective and are excluded from the official n. Nov 28-29, if any such rows appear, are shown separately and not used for the pass/fail call. The 62 Dec 3 placed CBB legs live in research/forward_checks/cbb_at_ask_tracker.py (Results & Grading, v2 ask rule, target n=200 pooled); that is a parallel *selected-ticket* check and is not mixed into this official n.

## Fixed n (one look per market type, no peeking before)
Look at market type T on the first PT date when T has, in the official window:
- n_days >= 14 distinct PT occurrence dates, AND
- n_legs >= 100, AND
- for moneyline only, n_legs >= 400 (see power).
Power (day-clustered, 80%, to detect a 3 / 4 / 5 pt hit-minus-ask shortfall), taken from the retrospective primary window (2026-11-01 to 2026-11-27, tight books, ask >= 0.80, early+regular, 27 / 26 / 27 days):
- spread: sigma_day 0.028, ~4 / 3 / 2 days, ~891 / 669 / 446 legs. The 14-day floor binds.
- moneyline: sigma_day 0.062, ~19 / 11 / 7 days, ~665 / 385 / 245 legs. 14 days and 400 legs powers a 4 pt gap; a 3 pt gap needs about 19 days or 665 legs and is labeled UNDERPOWERED if the look is taken at 14/400 without that.
- totals: sigma_day 0.033, ~6 / 4 / 2 days, ~1446 / 964 / 482 legs. The 14-day floor binds; chalk volume (hundreds of total legs per day) will clear the leg counts.
If a type has not reached n by 21 official days, report TOO THIN and do not call pass/fail. Do not look at running totals of hit-minus-ask before the look date. IDEA-56: n_days < 14 is TOO SHORT (this is already in the n rule).

## Statistic and pass/fail
d = hit rate minus mean ask. CI: day-clustered bootstrap, B = 4000, seed 166, percentile. Print date_min, date_max, n_days, n_games, n_legs, too_short, mean ask, hit, d, 95% CI, one-sided 90% lower bound (10th percentile), one-sided 90% upper bound (90th percentile), and fee-adjusted return per $1 contract r = y - a - 0.07 a (1-a) with a 95% day-clustered CI.
- PASS (cannot reject "hits at or above the ask" at this tolerance): lower one-sided 90% bound of d >= -0.01.
- SHORTFALL CONFIRMED: upper one-sided 90% bound of d < 0.
- INCONCLUSIVE: neither (includes 0, or the lower bound is below -0.01 and the upper bound is not below 0).
A PASS is not a licence to size up; a SHORTFALL is not a construction-gate instruction (that call stays with Bet Placer / Risk). Fee-adjusted r is descriptive; the official call is on d.

## Gradeable without a new process?
Yes. chalk_capture already snaps and settles CBB GAME, SPREAD and TOTAL. After the Dec 3 capture.py join fix, the daily report runs. The official look is a slice of those files with the filters above (spread cap, ask >= 0.80, start date, day-clustered rule). The R&G placed-leg tracker is a second, thinner stream (v2 ask_of, starts Dec 3, 62 legs pending, n-target 200 pooled) and can be reported alongside, not combined.

## Counting
Three planned forward tests (spread, ML, totals) count toward non-grid m: 251 -> 254. The retrospective is exploratory (it set n) and is not an extra formal test. Grid m unchanged.
