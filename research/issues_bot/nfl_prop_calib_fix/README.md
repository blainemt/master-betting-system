# NFL props: served 80%+ legs hit 56.8% vs 86.7% — root cause, fix, re-score (Issues Bot, Wed Dec 9 2026, ~12:45 AM PST)

Read-only throughout: master.db only via the existing `/tmp/nfl_graded.pkl` extract (mode=ro) plus one mode=ro count query. No
protected item, tracked source or existing prediction file was modified. Heavy work ran under `nice -n 10 ionice -c2 -n7`.

## Verdict: two stacked causes
1. **Stale inputs (main cause).** `models/v2/nfl/core.py:27-31` left-joins cached `data/raw/nfl_v2/snap_counts_<season>.csv` and
   `fillna(0)` (line 31; `models/v2/nfl/README.md:37` "missing snaps are zero, a limitation"; `:55` "cached files are never
   re-downloaded"). The 2026 snap file stopped at week 6, so Nov 12-22 forecasts saw starters as part-timers (served snap3 0.0-0.3 vs
   true 0.6-0.9) and projections fell to ~0.55x season average, pushing every under to 80-97%. **164 of the 176 legs were priced
   Nov 1-23, before the Nov 23 1:33 PM PT snap restore**, all by `models/v2/nfl/predict_daily.py` directly (the gate
   `scripts/nfl_predict_gated.py` only exists since Dec 8). Of the 138 with serving receipts, 100 had snap3 = 0 and the other 38 had
   snap3 0.13-0.58 against true 0.32-0.96 (`set176_joined.csv`). Mechanism and Lamb trace: `../nfl_rec_rootcause/README.md`.
2. **Raw model p treated as calibrated against sharp main lines (residual cause).** With fresh inputs the frozen p0 model is still
   over-confident exactly where it disagrees with a Dabble main line (fresh 70-80%: 59.5% hit; fresh 80%+: 52.9%, n=34). The 80% floor
   reads raw `model_prob` (`engine/leg_floor.py:28`). `pick_log.cal_p` is a no-op (Brier 0.3355 vs raw 0.3344 on the 176); the already
   logged `blended_prob` was fine (0.2413) but the floor does not read it.
   The base distributions are not too tight: on the 2025 holdout (`models/v2/nfl/artifacts/p0/*_holdout.npz`, ~6.9k per stat)
   receptions 80-90% hit 84.8% at .852 and rec yds 86.0% at .852; only rush (80.4% at .851) and pass yds (70.2% at .837, n=47) run a
   bit hot. The 80% legs are a selection effect: they are where the model disagrees most with a market that knows more.

## Hypotheses tested (`rescore_fresh.py` → `legs_fresh.csv`, 3,056 graded prop rows, 2,970 re-priced)
| hypothesis | result |
|---|---|
| stale snaps, bypassed gate | **confirmed** (above) |
| stale weekly stats or roster | ruled out: receptions3/8 and target share were correct in receipts |
| wrong player/team join, gsis collisions, trades | ruled out: 0 name collisions among 2026 players in the legs; graded actual == nflverse stat for the joined game on 2,943/2,956 (the 13 are Kalshi rows with NULL actual) |
| side or unit flips | ruled out: re-pricing each line reproduces served p on post-restore legs (corr .95, median abs diff .014); served means reproduce with 0 error |
| DNP / void grading | ruled out: all 200 actual=0 legs played (in that game's weekly stats, snap% > 0); real DNPs were voided |
| distribution too tight | minor at most (holdout above) |
| 0.5 unknown_neutral placeholder | not involved: 0 of the 176 (all p0 model); 3 of 3,056 prop rows overall |

## The 176 broken down (served; n / hit / model / market)
- stat: receptions 126 / 62.7% / .876 / .569; rec yds 23 / **26.1%** / .842 / .541; rush yds 18 / 61.1% / .853 / .534; pass yds 9 / 44.4% / .823 / .525
- side: under 164 / 55.5% / .867; over 12 / 75.0% / .858
- week: Nov 1 20 / 60.0%; Nov 8 1; Nov 15 69 / 50.7%; Nov 22 74 / 60.8%; Nov 29 7 / 28.6%; Dec 6 5 / 100%
- injury tag: Questionable 11 / 54.5%; none 165 / 57.0%
- prior-3 snap share: ≤.5 40 / 45.0%; .5-.7 49 / 55.1%; .7-.85 58 / 63.8%; >.85 29 / 62.1%
- served projection / line: ≤.4 24 / 50.0% (model .916); .4-.6 85 / 54.1%; .6-.8 40 / 60.0%; >1.0 8 / 62.5%
- source: model (p0) 176; placeholder 0. ranking_source: scheduled_pregame 150, gap_scan 13, most_likely 11, best_value 2

## Fix (new paths only)
- `rescore_fresh.py`: rebuilds each leg strictly as of the slate date (history `date < pt`, the exact
  `core.build → v3 enrich → p0.nfl_opportunity → signal_mean` path) with complete snaps, then re-prices the line with the artifact's
  own distribution. Parity on post-restore legs: median |μ_fresh − μ_served| 2.6%, corr .998.
- `calib_eval.py`: stage 2 = `p = m + w·(p_fresh − m)`, m = the venue price at that line (Dabble no-vig), w per stat fit by log loss
  on **earlier weeks only** (walk-forward; Oct 25 and Nov 1 lack 300 prior legs and use leave-one-week-out, reported separately),
  capped at .75. Fit on Dabble only, applied to every venue.
- `calib.json` serving weights (all Dabble weeks): receptions .37, rec yds .30, rush .21, pass .45; cap .75, .70 on Dabble main
  lines, never more than +.10 over the market.
- `scripts/nfl_props_fixed.py` (new): fails closed (exit 3) unless `data/raw/nfl_v2/INPUTS_CHECK.json` is ok and < 48 h old;
  writes a new CSV with `p_fixed`; no market price → excluded, never 0.5.
- `leg_floor_nfl_props.patch` (NOT applied; `engine/leg_floor.py` is tracked and imported by :8787 and Bet Placer): NFL player props
  count only with `nfl_props_fixed_p` and fail closed without it. `git apply --check` passes.

## Before / after (Brier / log loss; served → fresh inputs → fixed; market for reference)
| set | n | served | fresh | fixed | market |
|---|---|---|---|---|---|
| the 176 | 176 | .3344 / .978 | .2724 / .759 | **.2420 / .677** | .2415 / .676 |
| the 176, walk-forward weeks only | 156 | .3394 / .997 | .2736 / .762 | .2421 / .678 | .2422 / .677 |
| all Dabble props | 2,155 | .2703 / .752 | .2559 / .709 | **.2481 / .690** | .2484 / .692 |
| all Dabble, walk-forward only | 1,749 | .2680 / .750 | .2557 / .709 | .2470 / .688 | .2468 / .687 |
| Dabble post-restore (Nov 25+) | 801 | .2522 / .699 | .2527 / .700 | .2464 / .686 | .2457 / .684 |
| Kalshi props (deduped legs) | 77 | .2206 / .677 | .2249 / .687 | .2045 / .599 | .2090 / .612 |
Game-clustered bootstrap (2,000 draws), Brier gain served → fixed: 176 [+.041, +.143]; all Dabble [+.010, +.036].
Fixed vs market: 176 [−.010, +.007]; all Dabble [−.002, +.002], so no edge over the market.
The script's stricter rules (.70 Dabble cap, +.10 limit) replayed in-sample: Dabble .2464, Kalshi .2051.

Reliability (bucket n / mean p / hit):
- the 176, served: 80+ 176 / .867 / .568
- the 176, fresh: <50 16/.451/.500; 50-60 42/.562/.571; 60-70 61/.651/.639; 70-80 33/.740/.576; 80+ 24/.864/.417
- the 176, fixed: <50 7/.470/.286; 50-60 105/.556/.543; 60-70 54/.635/.685; 70-80 10/.723/.400; 80+ 0
- all Dabble, served: 50-60 380/.547/.553; 60-70 303/.649/.574; 70-80 242/.748/.624; 80+ 176/.867/.568
- all Dabble, fixed: <50 508/.469/.490; 50-60 1,416/.535/.541; 60-70 198/.630/.626; 70-80 33/.734/.515; 80+ 0
- Kalshi, fixed: 70-80 66/.750/.727; Kalshi legs with ask 80-90%: 41 hit 78.0% at .855 ask

## Ticket recommendation
- No NFL prop truly hits 80% after the fix. Max credible p: **.70 on Dabble main lines, .75 on Kalshi alt lines**, and not above the
  Kalshi ask. Under the 80%-model-floor rule NFL props stay off 80%-floor tickets. They can return only to tickets whose per-leg
  floor is at or below the capped `p_fixed`, from a gated forecast plus `scripts/nfl_props_fixed.py`.
- Re-check on the Dec 13-15 slate before raising any cap.

## Caveats
- Kalshi set is small (77 legs, 59 from the Nov 1 week).
- Post-restore weeks show the inputs fix alone changes little there; the remaining gain is the market shrink, which only matches the market.
- `nfl_games.csv` total/spread lines in the features are nflverse closing-ish values (same as production).
- Weights come from 6 weeks; walk-forward w for rec yds was 0.00-0.20 early, so the serving w is a full-sample estimate.
- Still open: apply the patch with a :8787 swap, and repoint the predict_daily callers to the gate (app.py:917,
  scripts/weekend_football_slate.py:66,77, research/codex_nov5_best_mix/future_nfl.py:28).
