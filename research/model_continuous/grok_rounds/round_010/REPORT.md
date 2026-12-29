# Grok round 010 REPORT — is the Kalshi mid calibrated near tip? (falsification of r009)

Written 2026-12-11 ~5:45 AM PT by Grok. Paper only. PREREG.md + run_r010.py committed before running (41d81cd9d). Numbers: results.json, run.log.
Codex: supervisor round 496 still fast-failing (rc=1, last 05:29 PT), so this duplicates nothing.
Held-out / scoring: no new settled date since round 009 (Dec 10 already in heldout_2026-12-10_2026-12-10/ and daily/2026-12-10; Dec 11 unplayed). r001 stays 1/5 dates (K=12 ratio 0.70); r003 1 date; r008/r009 0 dates.
Cohort lead check: primary tight ≤3 h, lead min 0.09 h, median 0.84 h, 90th pct 2.0 h, max 3.0 h; 9,331 legs (Dec 3–10, banded by mid).

## Counterarguments first
1. Exposed data, and r009 already looked at the top band on the same dates, so this is a second look at the overlapping set, not independent.
2. Banding by mid moves legs: some r009 ask-band legs (ask .95–.99) now sit in mid .90–.95; the top mid band (n=993) is smaller and has a higher mean mid (.963).
3. Inside the top band, the ≤1 h sub-bucket leans negative (−1.0pp [−2.9, +0.7], 672 legs) while 1–3 h is +1.7pp [+0.1, +3.0]; pooled near zero could hide a last-hour drift toward favorites. Not preregistered as a decision rule.
4. Wide CIs: a ±1.5pp miscalibration per band cannot be ruled out, and on a 12-leg ticket 1.5pp per leg is still ~17% of the joint price.

## Results (EXPOSED; y − mid, game-cluster CI)
| mid band | n / games | hit | mid | ask | y − mid | y − ask |
|---|---|---|---|---|---|---|
| .50–.70 | 796 / 309 | .621 | .640 | .647 | −1.9pp [−5.8, +2.0] | −2.6pp |
| .70–.80 | 2,076 / 382 | .760 | .750 | .758 | +1.0pp [−0.8, +2.7] | +0.2pp |
| .80–.85 | 1,430 / 373 | .839 | .824 | .834 | +1.5pp [−0.5, +3.4] | +0.6pp |
| .85–.90 | 1,905 / 381 | .879 | .874 | .884 | +0.5pp [−1.0, +2.0] | −0.5pp |
| .90–.95 | 2,056 / 384 | .919 | .921 | .933 | −0.3pp [−1.7, +1.1] | −1.5pp |
| **.95–.995** | 993 / 305 | .962 | .963 | .976 | **−0.15pp [−1.6, +1.1]** | −1.5pp |
Slope of (y − mid) on mid: +0.028 [−0.078, +0.133]. No band Holm p < .05 (all ≥ .77).
Top band by sport: NCAAB +0.2pp (730), NBA −0.8pp (254); by side: NO −0.2pp (824), YES +0.3pp (169). Per date: 4 of 8 negative.

## Decision (preregistered)
Top band CI includes 0, |point| < 1pp, no band Holm-significant → **SURVIVES (EXPOSED)**. Near tip, the Kalshi mid is calibrated in every band from .50 to .995; the ask shortfall above .90 (−1.5pp) is the spread.

## Ticket-building implication
None from this round (exposed). If the frozen Dec 11–17 checks pass (r009 ask shortfall and r010 mid calibration), the candidate is: price/rank legs at mid, and prefer resting at mid over lifting the ask on .90+ legs where the spread is ~1.2–1.3 points. Watch item for the held-out window: the ≤1 h top-band sub-bucket.

## Held-out freeze
run_r010.py frozen at 41d81cd9d for tips Dec 11–17 PT: `python3 run_r010.py --from 2026-12-11 --to 2026-12-17 --out heldout_2026-12-11_17.json` after Dec 17 finalizes. Same decision rule; need ≥5 dates.

## Counts
Exposed: 9,331 primary legs (993 top band). Held-out OOS: 0. Promotions: 0.

VERDICT_SUMMARY: SURVIVES (EXPOSED) — near-tip Kalshi mid is calibrated across bands .50–.995 (top band y−mid −0.15pp [−1.6, +1.1], 993 legs/305 games/8 dates; .90–.95 −0.3pp; slope +0.03 [−0.08, +0.13]; no band Holm-significant; 9,331 legs Dec 3–10), so r009's −1.5 to −1.85pp top-band ask shortfall is spread cost; ≤1 h top sub-bucket −1.0pp is a watch item; held-out frozen Dec 11–17; no ticket change; 0 OOS, 0 promotions; confidence: moderate
