# Prereg — H12 (forward holdout): NFL alt-spread YES at the ask, mid + F1 buckets

**Frozen:** Wednesday, December 2, 2026, ~12:00 PM PT (America/Los_Angeles). Forward only: NFL games kicking off **on or after Thursday, December 3, 2026** (no forward-window quote or outcome has been looked at). Origin: sweep 1 (`sweep1_codex_H1H2_2026-12-01.md` §"Slice-hunting caveat"): NFL alt spread mid [0.40,0.60) +20.4% [+0.3, +40.6], n=281 sides / 73 events; F1 [0.60,0.80) +18.5% (Medium). 1 positive of 135 slices = consistent with chance, so it was NOT promoted. Sweep-1 data are not reused for scoring. Nothing may be bet on this until this test passes.

## Definitions (identical to `prereg_2026-12-01_sweep1.md` unless stated)
- Markets: Kalshi NFL spread markets whose line is **alt** under the sweep-1 rule (main = line quoted by the most non-Kalshi books within ±15 min of the Kalshi snapshot; ties → closest to 50/50; "main unknown" excluded).
- Snapshot: last pregame Kalshi quote ≥ 2 min before kickoff; price = **yes ask** at that quote (never mid). Data: read-only copy / `mode=ro` index-led reads of master.db quotes, as sweep 1 Job A (heavy extraction via Codex Manager job spec).
- Buckets: mid [0.40,0.60), F1 [0.60,0.80) on the yes ask.
- Fee: 1-contract `ceil_to_cent(0.07·P·(1−P))`; also report C=100 unrounded. cost = ask + fee; payout $1 on YES win; scalar/void settlements excluded and counted.
- Settlement: public Kalshi `GET /markets` (no auth, no orders).

## Hypothesis and test (one primary test, no slicing)
- **H12 primary:** pooled ROI after fee of all YES sides in mid ∪ F1 > 0.
- CI: 95% game-clustered bootstrap (2,000 reps, seed 20261203). Report mid and F1 separately as secondary (descriptive only), plus hit rate vs mean break-even.
- **high** = ≥ 60 games, CI lower > 0, same sign in both chronological halves; **medium** = ≥ 30 games and CI lower > 0; else **low**. Positive edge is claimed only at medium/high. If the point estimate is ≤ 0, the sweep-1 slice is declared noise and added to NEGATIVE_RESULTS.md.

## Window and scoring date
Games kicking off Dec 3, 2026 through the end of the NFL regular season (last regular-season game). First score on or after the Tuesday after the last regular-season game; an interim count-only check (games and sides, no ROI) is allowed after Monday, December 21, 2026 PT.

## Known limits
Alt-spread sides within one game move together (hence game clustering); Kalshi snapshot cadence may leave the last pregame quote stale; ask only, no depth.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.
