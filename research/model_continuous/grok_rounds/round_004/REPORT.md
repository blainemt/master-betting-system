# Grok round 004 REPORT — is round 003's CBB-overs shortfall just a date effect?

Written 2026-12-10 ~5:35 AM PT by Grok. Paper only. PREREG.md + run_r004.py committed (c66341240) before running. Numbers: results.json. Cohort = round 003 primary exactly (2,054 legs, lead tip−logged_at median 0.84 h, 90th pct 2.79 h, max kept 3 h; 143 stale legs >3 h held aside). Held-out r001 check: not scoreable yet (Dec 10 games not played). score_day: no settled date without a daily/ folder (Dec 9 already scored; Dec 10 pending). Codex: still out (no codex exec running); no duplication with MR-51/52 or Nightly deep (those were CBB ML/travel/calibration).

## Counterarguments first
1. **Seven dates is a tiny sample for a date-clustered bootstrap**; the percentile CI over 7 resampled dates is unreliable and likely too narrow. The rule passing is not strong evidence.
2. YES and NO legs on one strike mirror each other, so D (and the paired g) count one fact — "games went under" — twice.
3. **The stale set goes the other way**: on legs last logged >3 h before tip, YES ran +11.2pp vs ask (66 YES / 77 NO legs, D +8.5pp). It's small and its timing doesn't match, but it's an opposite-sign replication that can't be ignored.
4. Two dates (Dec 3, Dec 7) went clearly the other way on the within-game contrast (+2.6pp, +12.6pp). Exposed data, a selected tracker universe, and the last snapshot is not the placement quote.

## Results (EXPOSED, Dec 3–9)
| quantity | estimate | 95% CI (date-clustered unless noted) |
|---|---|---|
| Q1 overs y−ask | −4.8pp | [−7.8, −0.8] |
| D = YES − NO | −8.0pp | [−12.7, −1.2] |
| Q3 within-game paired g (270 games, game-clustered) | −7.0pp | [−12.4, −1.5]; 5/7 dates negative |
| Leave-one-date-out D (min / max) | −6.1 (drop Dec 8) / −9.2 (drop Dec 3) | all 7 < 0 |
| Leave-one-date-out overs | −3.7 to −5.9 | all 7 < 0 |
| Overs hit − ask by date | Dec 3 +5.7, Dec 4 −11.5, Dec 5 −5.3, Dec 6 −2.4, Dec 7 +3.4, Dec 8 −11.0, Dec 9 −4.8 | 5/7 below |

## Decision (preregistered)
The date-clustered D CI is entirely below 0 and all 7 leave-one-date-out D values are below 0, so **SURVIVES** (it is not driven by any single date). Because of counterarguments 1 and 3, it is still not established. Ticket building does not change. Only round 003's frozen Dec 10–16 held-out can change it (scoreable around Dec 15–17).

## Counts
Exposed: 2,054 primary legs (+143 stale descriptive), 270 paired games, 7 dates. Held-out OOS: 0. Promotions: 0.

VERDICT_SUMMARY: SURVIVES (EXPOSED, date-level) — CBB overs −4.8pp vs ask (date-CI [−7.8, −0.8]), YES−NO −8.0pp [−12.7, −1.2], every leave-one-date-out D < 0 (−6.1 to −9.2), within-game paired −7.0pp [−12.4, −1.5]; but there are only 7 dates and the >3 h stale set reverses (+11pp, 66 legs); held-out Dec 10–16 is still the gate; 0 OOS, 0 promotions; confidence: low-to-moderate
