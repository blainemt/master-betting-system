# SL-2 (Ideas Bot run 34): IDEA-111 / 112 / 114, all DESCRIPTIVE or EXPLORATORY (2026-12-01, ~08:20–08:55 PT)
No new prereg. No frozen prereg edited. Paper and read-only; public Kalshi and ESPN GETs only. Nov 28–29 shown separately and never used.
Signal = hit − ask; beats-the-price = r = (y − a − 0.07a(1−a))·100. Game-clustered bootstrap, B 2000.

## IDEA-111: were game-line legs bought too early? (exp77_idea111_timing.py / exp77_idea111_results.json / exp77_idea111_legs.json)
- Legs: Exp 73 legs that were priced and binary (1,138). 1,053 were scored: 81 had no ESPN kickoff match, 4 had no last pregame hourly ask.
- Fill ask = Exp 73's 1-min candle proxy. Close = last hourly candle ending at or before kickoff. CLV (fee-adjusted) = all-in close − all-in fill.
- 5–50x GAME-LINE, pregame fills only: n 322, 207 games, 30 days (2025-11-26..2026-11-15).
  - **CLV −0.20 [−0.55, +0.16]**: we paid about the closing price.
  - Signal: hit − fill −3.05 pp; hit − close −2.84 pp.
  - **r −4.26 [−11.19, +2.23]**.
- Control, 5–50x PLAYER-PROP, pregame: n 481, 55 games, 11 days (TOO SHORT). CLV +0.55 [+0.06, +1.13]; r −0.87 [−4.18, +2.37].
- 5–50x game lines by lead time:
  | Lead | n | days | CLV | r [95% CI] | hit − close |
  |---|---|---|---|---|---|
  | <1h | 31 | 11 | −0.03 | −6.36 [−20.84, +12.44] | — |
  | 1–6h | 143 | 20 | +0.34 | −1.00 [−9.32, +6.58] | — |
  | >6h | 148 | 13 (TOO SHORT) | −0.77 [−1.25, −0.26] | −6.97 [−19.29, +3.50] | −4.93 pp |
- In-play: 39 legs were filled after the ESPN kickoff (CLV −11.8, not a closing-line comparison). This is reported, but it's also why the all-legs CLV reads −1.46.
- By CLV sign (5–50x game lines, all fills): CLV>0 r −4.14 (n 97); CLV=0 −0.37 (137); CLV<0 −8.29 (127). All CIs cross 0.
  Within each type the CLV<0 legs are the ones the market moved against.
- **Verdict:** buying early is not the cause through price. Pregame game-line legs were bought at about the close (−0.2 pts), and they also missed the close (−2.8 pp).
  The >6h bucket loses the most, but that loss is outcomes against the closing price, not price drift. The CI is wide and only 13 days (TOO SHORT).
  Not a candidate for a timing rule. If one were wanted, a forward freeze would need: a fill-time ask stored on every game-line leg, and the ESPN kickoff
  plus close candle captured at grading. Primary metric: r split by lead >6h vs ≤6h; ≥14 days and ≥100 legs per arm; one look.
  It would also need a closure in PREREG_REGISTRY first (no surplus left). Confidence moderate that price timing is not the driver; low on the >6h outcome gap.

## IDEA-112: NCAAMB totals timing, paired t6 vs last (exp78_idea112_paired.py / exp78_idea112_results.json)
- Same KXNCAAMBTOTAL market and side, valid at both horizons, volume > 0 at each. d = r(t6) − r(last).
  Outcomes cancel, so d is a pure price drift. Win = CI upper < 0.
- **All price bands: n 2,964 sides, 841 games, 46 days (2025-11-04..2026-11-27). d −0.22 [−0.29, −0.13], width 0.15. WIN by the rule.**
  r(t6) −2.54 vs r(last) −2.33. Signal: hit 0.500 vs ask 0.509 (t6) and 0.507 (last).
- Exp 75 cell (t6 ask 0.07–0.15): only **32 sides, 25 games, 10 days (TOO SHORT)**. d −0.59 [−1.09, −0.17], width 0.92.
  r(t6) −8.52 vs r(last) −7.93.
- By t6 band: 0.15–0.50 −0.03 [−0.18, +0.16]; 0.50–0.85 −0.30 [−0.42, −0.19]; ≥0.85 −1.43 [−3.43, −0.10] (n 57).
- With no volume filter (stale quotes allowed): 38,790 sides, d −1.57 [−1.78, −1.37]; ≥0.85 band −4.48. Mostly wide early spreads.
- **Verdict:** the paired rule is met. The last pregame candle is never worse than t6, but by only about 0.2 pts on traded quotes.
  Exp 75's −5.91 vs −2.48 gap was mainly different samples (t6 7–15c had 166 sides, only 32 of them pair). Confidence high on direction, small in size.

## IDEA-114: exploratory secondary for IDEA-105 (exp79_idea114_secondary.py / exp79_idea114_count.json)
- New script, separate from the frozen prereg and from exp68. It checks exp68's sha256 against the frozen copy (0a643265b), then runs exp68's cohort section and its
  outcome function res() verbatim. Split: game line at 0.50–0.85 ('GL-MID') vs everything else.
  - count: no outcomes.
  - score: refuses until exp68_idea105_score.json exists, and refuses a second run. It writes only exp79_idea114_secondary.json and is labelled EXPLORATORY / UNREGISTERED.
  - Not run on any outcomes.
- The IDEA-105 grader is exp68 (it borrows only Exp 56's r formula). exp56 is an NBA/NHL prop-only grader and cannot emit a game-line split.
  exp68 itself would need a code edit to emit it, which is an amendment, so the split lives in exp79 instead. exp68 and its output stay untouched.
- **Feasibility problem:** IDEA-105 uses stored fill asks only. Since 2026-11-01 just 7 of 429 game-line legs carry one, all at 0.91–0.97.
  A back-dated count-only dry run from Nov 20 put all 266 asked legs in 'REST'.
  As things stand, GL-MID will be empty, and IDEA-105's own game-line arm (needs ≥ 30 asked legs) may never trigger.
  Fix: store the fill ask on game-line legs. That's a ticket-logging change, outside SL scope.
