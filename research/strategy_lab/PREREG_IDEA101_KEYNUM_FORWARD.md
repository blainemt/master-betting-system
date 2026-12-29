# PREREG (SL adoption) — IDEA-101 key-number mass vs the Kalshi NFL alt ladder, forward only (PAPER / RESEARCH ONLY)
Frozen 2026-12-01 ~03:18 PT (commit a98caf653, 03:19 PT) by Strategy Lab. Spec = Test 1 of research/ideas/region_beta_2026-12-01/PREREG_SL.md (Ideas Bot,
commit be5951931, 2026-12-01 03:06 PT), adopted UNCHANGED, with the default tilt (split each 2021-25 exact-margin frequency between the
teams in proportion to the pre-tip Kalshi moneyline yes-ask win probability; frequencies frozen: |m| = 1..8 -> 67, 72, 199, 69, 59, 93,
105, 59 of 1,359; independently re-counted exactly in Exp 64). Opened under the registry policy (6 closed today, this is the 2nd opened).

## Data source and stamp (SL's choice, fixed now)
- data/master.db table quotes (sqlite mode=ro, PRAGMA query_only=ON), book 'Kalshi', league nfl, markets SPREAD (primary) and
  TOTAL (secondary, descriptive), ML (tilt). Rows must carry the `ask` field (older price-only rows are not used).
- Per game: the latest SPREAD stamp (fetched_at) that is >= 15 min and <= 120 min before ESPN events.start_utc; ML and TOTAL from the
  same or the latest earlier stamp within 120 min. A game without such a stamp, or missing a gap's two rungs, is dropped (no interpolation).
- Only games starting after 2026-12-01 03:06 PT. Slate = NFL week. No 2026 or Nov 28-29 data is used to fit anything.
- That recorder is not Strategy Lab's and SL will not start one. If the master.db NFL Kalshi capture stops for 2 consecutive NFL weeks,
  or < 6 qualifying slates exist by 2027-10-31, this closes as CLOSED-NO-DATA.

## Metric, look, decision
As in the Ideas spec: log loss and Brier of the key-number-aware discrete model vs the raw Kalshi yes-ask (+ fee 0.07·p·(1−p) on the
ask) on each listed "wins by over X.5" contract, game-clustered CI (2,000 draws, seed 101); gaps 3, 6, 7, 8 reported separately.
ONE look at the first date with >= 6 qualifying slates; before that only counts (games, slates, rung coverage) may be run, no outcomes.
IDEA-56: print date_min, date_max, n_days, n_games; n_days < 14 -> TOO SHORT. Capture rate at freeze: 22 of 38 ask-field games
(58%) had a qualifying stamp (median 34 min pre-kick), so 6 slates is expected around 2026 week 18 at the earliest.
Counterargument: Kalshi already bumps 3 and 7 (CHI-DET snapshot); ~3-5 qualifying games per week makes the CI wide; expect INCONCLUSIVE.
