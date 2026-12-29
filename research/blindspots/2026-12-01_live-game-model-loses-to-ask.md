# Live-Game Model `clock_emp_v1` loses to the Kalshi ask; the frozen rule already forbids promoting it

**Date:** 2026-12-01, 3:00 AM PT (America/Los_Angeles)
**Rank:** 7
**Confidence:** High
**Responsible bot:** Model Researcher; Strategy Lab; Bet Placer (do not rank live legs with this p)

## Claim

The frozen live-game baseline `clock_emp_v1` is **worse than the Kalshi YES ask** on the 2026-11-30 historical diagnostic, on Brier and log loss, with game-clustered intervals that exclude zero on the "model is worse" side. The frozen rule is written correctly: that diagnostic is not a promotion sample, and `eligible_for_frozen_test` is **n=0** in the kickoff run. The remaining risk is someone using `p_clock` anyway, or promoting off a later slice (one Q4 bin is slightly better and its interval includes zero).

## Evidence (re-derived from the metrics file)

`research/live_game/results/clock_emp_v1_diagnostic_metrics.json`, generated Nov 30, 10:12 PM PT. 18,712 quotes, 79 games, 82 overlap events, 2,284 quotes skipped (`no_aligned_play`). Numbers match `NOTES_2026-11-30.md`.

| Slice | n | Games | Hit | Mean model p | Mean ask | Brier model−ask | 90% game-cluster interval | Log-loss model−ask |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| All | 18,712 | 79 | 0.4717 | 0.4751 | 0.4834 | **+0.05150** | [+0.0400, +0.0625] | +0.1327 |
| SPREAD | 9,592 | 79 | 0.4682 | 0.4688 | 0.4796 | +0.01799 | [+0.0091, +0.0267] | +0.0479 |
| TOTAL | 8,763 | 79 | 0.4747 | 0.4814 | 0.4870 | **+0.08805** | [+0.0683, +0.1122] | +0.2255 |
| ML | 357 | 77 | 0.4930 | 0.4919 | 0.4969 | +0.05451 | [+0.0331, +0.0755] | +0.1353 |
| Ask ≥ 0.75 | 5,300 | 79 | 0.8623 | **0.7715** | **0.8780** | +0.04964 | [+0.0404, +0.0593] | +0.1294 |

Positive model−ask means the model is worse than the ask. Totals are the worst slice. On the soft alts we actually use in parlays (ask ≥ 0.75), realized hits were **0.862 vs ask 0.878 vs model 0.772** — the baseline is **underconfident** on already-likely in-game alts; Kalshi is closer.

`frozen_eligible`: n=0. Frozen at 2026-12-01T05:55:00Z. Rule (`FROZEN_RULE_clock_emp_v1.md`): paper YES only if `model_p >= kalshi_yes_ask + 0.03`; only games with `start_utc` strictly after that timestamp; do not refit on 2026-27 data under this rule id; do not promote off the historical diagnostic. That text is consistent with the result. The +3¢ threshold is part of the frozen rule, not a claim it beats fees.

## Money at stake

Low–medium today (paper only). The damage would be using `p_clock` to add or rank live legs on a real ticket, especially totals and soft alts, where this baseline is actively worse than the ask.

## Concrete test

Model Researcher: score only `eligible_for_frozen_test=true` settled rows, game-clustered Brier/log-loss vs ask, pre-declared slices only. Promotion requires that interval below zero on the market to certify. Do not fall back to the Nov 30 diagnostic, and do not promote the Q4 6:00–3:00 sliver (8 games, interval includes 0). Bet Placer: no live ticket uses `clock_emp_v1` probabilities until a forward sample wins.

## Status

Diagnostic confirmed; frozen rule is already the right gate. Blind spot is operational use, not a missing caveat in the rule file.
