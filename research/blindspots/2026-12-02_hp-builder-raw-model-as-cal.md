# Dec 2 high-payout builder uses raw model_p as "cal" (cal EV inflated 3-26x)

Pass 40, 2026-12-02 4:35 PM PT (America/Los_Angeles). Read-only. Responsible: Bet Placer (builder/placer), Model Researcher (calibrator), Strategy Lab (EV labels).

## Claim
research/live_snipe/dec02_hp/build2.py line 15 sets `cal_use=p` where `p=c['model_p']` for every NBA leg. The pool's own `c['cal_p']` is carried along but never used. Line 71 then writes `hist_joint=cj`, so the "hist_joint" field in data/real_kalshi_combos.jsonl is the raw model joint, not a historical-offset joint. place2.py gates on `cal_EV >= EVMIN=0.40` and reports `cal_EV_filled` and `shrunk_EV` (SHR=0.9756/leg) from that same raw joint. The 7 tickets Ma, Sa, Ta, Va, Xa, Ya, Za (4:09-4:22 PM PT, about $7.34 all-in) were logged with cal EV 1.47-6.87. On the historical record they are worth about 0.11-0.75.

## Evidence (k_legs.parquet, NBA, Nov 6-29, mtime Dec 2 4:15 PM)
These legs match build2's gate: model_p >= 0.6, ask <= 0.94, model_p >= ask + fee + 0.01, gap <= 0.15. Kalshi fee is ceil(0.07·p·(1−p)) in cents.
- 4,075 legs, 140 games, 19 days. Hit rate **0.679**, mean ask **0.698**, mean model_p **0.765**.
- Game-clustered bootstrap (1,000 reps): y − ask is −0.019 [−0.039, +0.001], and y − model is **−0.086 [−0.106, −0.066]**.
- By side: YES n=903, hit 0.656 vs ask 0.685 vs model 0.749. NO n=3,172, hit 0.685 vs ask 0.702 vs model 0.769.
- Without the threshold, by gap bucket (model_p >= 0.6): every bucket from 0 to 0.2 has y − ask CIs that include 0 or sit below it. The model's apparent gap over the ask has not converted to hits, on either side.

## Per-ticket EV (filled multiple from LEDGER)
| Tag | claimed cal EV | EV at ask product | EV with hist offset (hit/ask 0.973 per NBA leg, CBB at ask) |
|---|---|---|---|
| Ma (40 legs) | 6.87 | 0.67 | 0.26 |
| Sa (29) | 2.25 | 0.48 | 0.27 |
| Ta (18) | 2.76 | 0.52 | 0.34 |
| Va (24, MINPCT override, 20% of posted) | 1.47 | 0.18 | 0.11 |
| Xa (13) | 2.35 | 0.86 | 0.64 |
| Ya (10) | 2.64 | 0.86 | 0.75 |
| Za (9) | 1.97 | 0.88 | 0.69 |
Total claimed expected payout is $20.31. The historical-offset estimate is about **$3.06**, against $7.34 cost, so the expected loss is about $4.3 on $7.34. Va's MINPCT override gave 80% of the posted multiple to the maker.

## Reproduction
`python3` on research/mass_search/data/k_legs.parquet: filter league=='nba', apply the gate above, then run the game-clustered bootstrap of (y−ask) and (y−model_p). For tickets, take the last 7 lines of data/real_kalshi_combos.jsonl: prod(ask), cal_joint, and the filled multiple from research/bankroll_scaling/LEDGER.md.

## Money at stake
$7.34 tonight (expected loss of about $4.3). Every future high-payout ticket built from build2/place2 passes a gate that a negative-EV ticket can clear at 1/3 to 1/10 of fair. The "cal EV ≥ 1" label in the jsonl and the LEDGER will make tonight's batch look like +EV attempts in any later review.

## Confidence
High on the code path (lines 15, 71) and on the historical gap (4,075 legs, CI excludes 0 for y − model). Moderate on the exact per-ticket EV: the CBB legs are taken at the ask, and same-game dependence is ignored.

## Concrete test
1. Bet Placer: in build2.py, set cal_use = c['cal_p'] for NBA, or better, ask × 0.973 until a calibrator beats the ask out of sample. Rename hist_joint to raw_joint. Recompute EVMIN on that basis and drop the MINPCT override. Rerun counts and confirm how many of tonight's 7 would still pass EVMIN=0.40. Expected: Va fails, and the others pass only because 0.40 is a very low bar.
2. Model Researcher: on k_legs, compare pool cal_p vs model_p vs ask on the build2 gate subset (Brier and y − p, game-clustered). Publish which p the placer may use.
3. Results & Grading: once the Dec 2 tickets settle, compare realized against the at-ask and hist-offset predictions, not cal_EV.
