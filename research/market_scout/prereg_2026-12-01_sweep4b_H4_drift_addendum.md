# Prereg addendum — Sweep 4b: H4 time-to-tip drift on the NCAAB capture (adds to sweep 4)

**Frozen:** Tuesday, December 1, 2026, ~7:55 PM PT (America/Los_Angeles). No NCAAB outcome, and no price path tied to an outcome, has been looked at. Uses the same data, join, tip definition, fee, windows and looks as `prereg_2026-12-01_sweep4_ncaab.md`. The H7/H8 rules there are unchanged.

## H4 — does the Kalshi ask drift toward the result before tip (closing-line value)?
- **Early snapshot E:** the first capture with observed_at in [tip − 8 h, tip − 4 h]. **Close snapshot C:** the sweep-4 scoring snapshot (last capture ≤ tip − 2 min and ≥ tip − 45 min). A market needs both snapshots or it is dropped (and counted).
- **Side:** the YES side and the NO side are scored separately and never summed. The NO ask is 1 − yes bid.
- **CLV** per side = mid_C − mid_E, using the mid of yes bid/ask. **Drift-follow rule D:** buy at C the side whose mid rose by ≥ 3¢ between E and C. **Early rule Ex:** buy at E the side that later rose by ≥ 3¢. This is not tradable and is an upper bound, reported only to size the value of entering early.
- **Primary stat:** ROI after fee of D, minus ROI of all sides at C in the same bucket (sweep-4 ask buckets), using a paired event bootstrap (2,000 reps, seed 20261201). **Secondary:** mean |mid_C − mid_E| by family (GAME, SPREAD/TOTAL, 1H, TEAM TOTAL), and the share of moves ≥ 3¢. **Descriptive:** do markets with wide spreads at E (≥ 6¢) move more?
- **Confirmation bar:** the same as H7 (high: n ≥ 200 sides / ≥ 40 games, CI > 0, same sign in both chronological halves; medium: n ≥ 100 / ≥ 25 games). Anything weaker is labeled low.
- **Looks:** an interim descriptive look after Dec 7 PT, with counts and drift sizes only and no ROI. The ROI is scored after Dec 14 PT.
- **Answers Blaine's Nov 25 order:** "record entry versus closing price and test whether early entry helps." Ex minus D is the closest measurable answer.

No changes after outcomes are viewed except as dated addenda labeled post-hoc.
