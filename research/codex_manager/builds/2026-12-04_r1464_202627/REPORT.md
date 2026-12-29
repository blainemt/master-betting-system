# Frozen R1464 candidate vs 2026-27 DK closes — scored look

Paper only. Look registered before scoring in `research/codex_manager/look_ledger/NBA_GAMEWIN_R1464_202627_LOOK.jsonl`. Sample id `NBA-R1464-2026-27-DK-CLOSE-HOME-WIN`. Family `nba|game_winner|elo_form_rest_travel_oppadj` is **CLOSED** after this look. No promotion, no bets, no live DB writes.

## Integrity

Walk-forward Elo on the historical archive through 2026-04-12 matches the frozen R1464 predictions one-to-one (3,186 games, label mismatch 0, Elo max abs difference 1.1e-16). Features are the frozen R1464 set (Elo, 10-game unadjusted form, rest, back-to-back, travel, missing flags, neutral, plus opponent-adjusted 20-game form). Coefficients were refit only on earlier dates. One 2026-27 Mexico City neutral (DEN vs IND, 2026-11-07) was scored after flipping the candidate/Elo/label to the scheduled (listed) home, because the frozen constructor orients neutrals toward the alphabetically first team.

The de-vigged DK close on this sample reproduces Blindspots' benchmark exactly: **n=310**, log loss **0.59929**, Brier **0.20728**.

## Scores (n=310, dates 2026-10-21 to 2026-12-02)

| model | log loss | Brier |
|---|---:|---:|
| Frozen R1464 candidate | 0.62336 | 0.21801 |
| Elo | 0.64255 | 0.22588 |
| De-vigged DK close | **0.59929** | **0.20728** |

Primary comparisons, 10,000 game-clustered bootstrap, seed 202627, Holm over 2 tests, Bonferroni simultaneous 95% intervals:

| comparison | LL difference | simultaneous 95% CI | Holm p |
|---|---:|---|---:|
| Candidate minus Elo | −0.01919 | [−0.04268, +0.00503] | 0.142 |
| Candidate minus DK close | **+0.02407** | [−0.00491, +0.05440] | 0.142 |

The candidate is descriptively better than Elo and worse than the DK close. Both CIs include 0. The preregistered pass bar was candidate minus DK log loss < 0 with the CI excluding 0 after Holm: **FAIL**. **No promotion.**

Descriptive Brier: candidate minus Elo −0.00787 (CI includes 0); candidate minus DK +0.01072 (CI includes 0). Where |candidate − DK| ≥ 5 pp (184 games), the candidate's preferred side hit 60.9%. Both-side calibration (descriptive): 70–80% mean p 0.748 vs hit 0.605 (n=81); 80–90% mean p 0.853 vs hit 0.889 (n=54). The 70–80% bucket is poorly calibrated.

Close-timing caveat: the price-selected ESPN "close" row is usually fetched well after tip (see `close_timestamps.md`). `source_updated_at` is always null, so `fetched_at` is the only close timestamp. These are still the project's only unexposed, market-referenced NBA game-winner sample; the market comparison stands, but the lines are not proven closing prices.

## Lane status

This was the one authorized remaining look on the NBA game-winner family. The family is exhausted. Do not open another historical window or feature variant.
