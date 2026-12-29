# MR-45 REPORT — skewed CBB margin model at |S| >= 15 (IDEA-315, scout #250). Paper only.
PREREG commit 7f150211e (before any fit/score). Scripts: run_mr45.py (prereg scorer), extra_oracle_skew.py and extra_sd_widen.py (exploratory, labeled). Numbers: results.json, extra_*.json.

## Verdict: KILL the skew model (confidence: high on the history result, moderate on the Kalshi sample). Do not change production p.
The right skew exists in the data, but a skew model does not beat a symmetric Normal with a fitted wider sd out of sample, and even a skew fitted on the holdout itself adds nothing measurable. The practical fix for the dog-cushion over-pricing is a wider symmetric sd at |S| >= 15, not a skewed shape.

## Counterarguments first
1. Skew is weak and unstable. Train (2024+2025 labels) residual skew at |S|>=15 was +0.28 (n 1,462). Holdout skew +0.136 [+0.016, +0.264] (2026: +0.109 [-0.034, +0.240], n 870; 2027: +0.170 [-0.067, +0.390], n 510). Holdout mean residual is +0.075, not train's +0.59, so the train skew-normal (shape 1.51, which implies a +0.59 mean shift) pushes fav-side cushion probabilities the wrong way: at c=18 predicted .951 vs observed .931 (pooled holdout fav side), while a symmetric NFIT says .934.
2. A wider symmetric sd explains the dog-cushion miss and the fav-side miss together. Observed pooled holdout hit rates for N112 over-predict BOTH sides (fav c=18: .946 pred, .931 obs; dog c=18: .946 pred, .929 obs). Skew can only fix one side at a time.
3. Ceiling check (exploratory, not preregistered): fitting a skew-normal on the holdout |S|>=15 residuals themselves and scoring in-sample vs an in-sample Normal gains only -0.00008 log loss (2026 [-0.0003, +0.0002]; 2027 [-0.0006, +0.0005]; pooled -0.00007 [-0.0003, +0.0002]). There is nothing for a skew to capture beyond mean and sd.
4. My power is limited: CIs on skew-minus-Normal are about +/-0.002 log loss. That is fine for the "no gain" call because the in-sample ceiling above is 25x smaller than that.

## Setup (as preregistered)
Data: games.parquet finals joined to closing_lines.parquet (one explicit_close row per game). Fit seasons 2024, 2025 (end-year labels = 2023-24, 2024-25). Holdout: 2026 (2025-26 season, 870 games at |S|>=15) and 2027 (2026-27 through Dec 9, 510 games). 16 legs per game (8 cushions c = 8..22 x fav and dog side), log loss with continuity correction. Game-clustered bootstrap 2000 draws, seed 20261203. Train fits at |S|>=15: Normal sd (RMS) 11.957, mean +0.59, skew-normal loc -10.06 scale 16.00 shape 1.51.
Best eligible Normal at |S|>=15 (lowest pooled holdout loss) = NFIT (sd 11.96, mean 0).

## Holdout log loss, |S| >= 15, primary metric (mean over 16 legs per game)
| model | 2026 | 2027 | pooled |
|---|---|---|---|
| N112 (sd 11.2) | .3511 | .3577 | .3536 |
| NFIT (train sd 11.96) | .3496 | .3557 | .3519 |
| NFITMU | .3502 | .3553 | .3521 |
| N286 (Nov-Dec 11.66) | .3499 | .3562 | .3522 |
| N125 (market sd 12.5) | .3498 | .3556 | .3520 |
| SKN skew-normal | .3510 | .3558 | .3527 |
| EMP empirical (KDE) | .3512 | .3556 | .3528 |
| NORACLE (holdout-fitted Normal, informational) | .3496 | .3555 | .3518 |

## Skew minus baseline (negative = skew better), mean log loss per leg [95% CI], game-clustered
Pooled holdout, |S|>=15, primary (both sides):
- SKN - NFIT (best Normal): +0.0009 [-0.0007, +0.0025], p .30. EMP - NFIT: +0.0009 [-0.0009, +0.0027], p .30.
- SKN - N125 (market sd): +0.0008 [-0.0011, +0.0028]. EMP - N125: +0.0008 [-0.0010, +0.0028].
- SKN - N286 (IDEA-286): +0.0005 [-0.0012, +0.0022]. EMP - N286: +0.0006 [-0.0014, +0.0025].
- SKN - N112 (sd 11.2): -0.0008 [-0.0027, +0.0011]. EMP - N112: -0.0007 [-0.0031, +0.0015].
- SKN - NORACLE: +0.0010 [-0.0006, +0.0026].
By season label (SKN - NFIT / EMP - NFIT): 2026 +0.0013 [-0.0007, +0.0034] / +0.0016 [-0.0006, +0.0037]; 2027 +0.0001 [-0.0026, +0.0028] / -0.0002 [-0.0032, +0.0028].
Dog side only (scout's claim), pooled: SKN - NFIT -0.0001 [-0.0018, +0.0016]; EMP - NFIT +0.0006 [-0.0020, +0.0031]; SKN - N112 -0.0023 [-0.0061, +0.0015]. Per-cushion dog cells c=8..22: all CIs contain 0 (SKN - NFIT point estimates -0.0008 to +0.0003).
Margin-residual log loss, pooled: SKN - NFIT +0.0022 [-0.0050, +0.0094]; EMP - NFIT +0.0052 [-0.0034, +0.0145].
Legs where NFIT p >= .80 (16,560 legs): SKN +0.0009 [-0.0010, +0.0030]; EMP +0.0010 [-0.0011, +0.0032].
P1 (history) result: FAIL. Point estimates are positive (worse) vs every eligible Normal except sd 11.2, no CI upper < 0, and 2026 alone is worse.
Other buckets (context only): |S| [8,15) EMP - NFITMU -0.0003 [-0.0005, +0.0000] both-sides, dog side -0.0005 [-0.0009, -0.0000]; [0,8) EMP 2027 -0.0004 [-0.0008, -0.0001]. These are ~0.0003-0.0005, one of many cuts with no Holm adjustment, and not what the idea asked about. Not a finding.

## Symmetric wider sd (exploratory, same code, not preregistered) - the thing that actually helps
Pooled holdout |S|>=15, minus N112: NFIT (sd 11.96) -0.0017 [-0.0030, -0.0003]; N286 -0.0013 [-0.0021, -0.0005]; N125 -0.0016 [-0.0038, +0.0006]. Dog side NFIT -0.0022 [-0.0043, -0.0001]. By season: 2026 NFIT -0.0015 [-0.0032, +0.0002]; 2027 -0.0020 [-0.0043, +0.0002]. So the scout's holdout dog-cushion over-pricing is largely a too-narrow sd, and the holdout composition matters little: both 2026 and 2027 point the same way, 2027 more strongly (sd 12.48 vs 11.96).
Caveat on baselines: N286's 11.66 and N125's 12.5 were fitted partly on holdout-period data (disclosed in PREREG), so they are mildly flattered; NFIT is train-only (2024-25), which makes it the clean baseline.

## Kalshi price comparison (P2)
Legs: forward_tracker log, ncaab spread, latest pre-tip row per (ticker, side) with lead <= 3h and a two-sided quote; outcomes from results.jsonl. 1,601 resolved legs matched to games after skipping 175 with no game/close match and 14 unresolved; 21 more had a Kalshi result that disagreed with my score-derived outcome (1.3%, probably ties/team-code parsing) and were dropped. Dec 3-9 2026 only (7 days, all 2027-label games), tracker-selected legs (>= .80 floor), not a random sample. The close S is later and sharper than what Kalshi had up to 3h out, which favors the models.
|S| >= 15: 381 legs, 48 games (251 NO legs, 130 YES, 11 on dog-team rungs). Mean log loss: Kalshi ask .3591, mid .3527, N112 .3520, NFIT .3498, N125 .3495, SKN .3433, EMP .3426.
- SKN - Kalshi mid: -0.0094 [-0.0179, -0.0015]; SKN - ask: -0.0158 [-0.0339, -0.0007]. EMP - mid: -0.0101 [-0.0203, -0.0015]; EMP - ask: -0.0166 [-0.0380, +0.0013].
- But SKN - NFIT (best Normal): -0.0065 [-0.0159, +0.0018], and the Normals alone do not beat the mid: NFIT - mid -0.0029 [-0.0129, +0.0091]; N125 - mid -0.0032 [-0.0124, +0.0058].
- All spread legs (1,580 legs, 238 games): SKN - mid -0.0023 [-0.0056, +0.0012]; SKN - ask -0.0029 [-0.0082, +0.0020].
Read: P2 passes narrowly on the 48-game, 7-day sample, but P1 fails, and the same skew fit shows no gain over NFIT on the 510 holdout games of the same 2027 season (+0.0001). Log loss on tracker-selected high-ask legs with a handful of clusters is a noisy basis; the skew's margin over the best Normal on these legs is not significant. I do not trust it, and the preregistered rule requires P1 to promote. Confidence that the Kalshi edge is real: low.

## Disclosures / deviations
- First run's skew-normal optimizer stuck at shape 0 in the |S|<15 buckets and in one exploratory pooled oracle fit; I fixed the fit (scipy skewnorm.fit plus Nelder-Mead refinement, as the PREREG says) and reran everything. The |S|>=15 train fit (primary) was identical in both runs; the buggy run is kept as results_run1_optimizer_bug.json. No pass/fail changes.
- Scout #250's holdout figures and Exp 251's sd 12.5 were seen before the PREREG (disclosed there).
- Tie handling: continuity correction on integer margins; spreads at integer values give pushes that the correction treats as half-mass, which is the same for all models.
- No live changes, no daemons/DBs touched, no paid pulls.

## Next (not built)
- If anyone wants the improvement: widen the production CBB margin sd at |S| >= 15 to about 12.0 (train-only NFIT; 12.5 is the market-implied number). That is a sd change to the existing IDEA-286/292 line, not a new distribution. It still has to be compared against the Kalshi price on forward legs; Normal baselines did not significantly beat the mid above.
- Forward shadow of SKN is NOT recommended. If wanted anyway, the Exp 247/251 forward ledgers already carry the Normal shadow; the skew would need >= 150 |S|>=15 legs over >= 40 games beyond Dec 9.
