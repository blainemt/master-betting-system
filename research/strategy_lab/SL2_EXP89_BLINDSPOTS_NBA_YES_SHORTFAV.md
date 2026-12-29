# Exp 89 — Blindspots NBA YES 0.85-0.97 hit-ask (2026-12-01 ~16:30 PT)

Paper, read-only. Finding 42d05a93d. No builder change. No new prereg (8 open, none honestly closable). Exploratory unregistered forward-look plan. OOS they asked for is **not yet scoreable**.

## New vs already known
Exp 87 already showed, on public S−2h candles, 2026-11-06..11-27 (21 days, 158 NBA games), that NBA 0.87-0.99 YES+NO sides lose to the ask after fees: r −2.12 [−2.68, −1.55], signal −1.66. PRA was already the worst cell. What is new is the paper-trial model-covered YES-only 0.85-0.97 population, the raw hit-ask lead metric, the band split they want, and an OOS on Nov 29+ / Dec 1 — which does not exist yet.

## Inventory
- Paper trial paused on purpose Nov 29.
- 19 `leg_grades` files: Nov 6 and Nov 10-28. Nov 29 dir exists but has no `leg_grades_*.json.gz`. Nov 30 and Dec 1: no day dirs.
- exp43_cache ends 2026-11-30. T1a/T2a/T3a still open. No Dec 1 slate prop settlements.
- Forward data: same-schema leg grades for dates ≥ 2026-11-29 and/or Dec 1+ settled NBA YES 0.85-0.97 legs (including T1a/T2a/T3a once finalized). One look at n_days ≥ 14. If the trial stays paused, public S−2h candles + settlements from 2026-12-01 are a different population, not a literal OOS of their pass. Nov 29 is barred for the verdict.

## Reproduction (their Nov 6-28 in-sample; descriptive; not a new look)
Points match exactly: 1,450 legs, 130 games, 18 days, hit 85.31%, ask 87.44%, signal −2.13 pp. Our CI [−4.15, −0.39] vs theirs [−4.07, −0.26]. Fee-adj r −2.90 [−4.92, −1.16]. PRA −8.33. Band 0.95-0.97 is empty here.
Nov 6-27 only: n 1,404, 125 games, 17 days, signal −2.19 [−4.15, −0.35], r −2.96 [−4.92, −1.12]. Nov 28: n 46, 5 games, 1 day, TOO SHORT.

## Public-candle comparison (NBA YES 0.85-0.97, Nov 6-27)
n 3,459, 158 games, 21 days; signal −1.33 [−2.45, −0.24]; r −1.95 [−3.07, −0.86]. Same direction, smaller gap.
