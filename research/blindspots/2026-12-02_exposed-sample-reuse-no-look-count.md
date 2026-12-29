# The same exposed samples are being re-tested every few minutes with no look count or correction

Date: 2026-12-02 4:25 AM PT (America/Los_Angeles). Pass 27. Read-only; REPORT.md greps only.

## Claim
model_continuous now churns "exposed sensitivity" diagnostics on a few fixed reused samples, with uncorrected 95% game-cluster intervals and no per-sample look counter:
- **84 NBA player-points sides / 39 games**: 12 rounds (208, 209, 212, 213, 291, 306, 307, 317, 318, 319, 320, 321). Rounds 317-321 ran back to back between 3:56 and 4:21 AM PT.
- **CBB Dec 1 shadow YES spread/total (~1,583-1,646 sides / 50-51 games / 1 date)**: 5 rounds (309, 312, 313, 314, 315) in about an hour.
- The IDEA_QUEUE asks for multiple-test correction only in "suggested future tests" (lines ~1122, 1133). No rule caps looks per exposed sample or adjusts intervals for prior looks.

## Why it matters
With 12 roughly independent looks at α=0.05, P(at least one interval excludes 0 by chance) ≈ 1−0.95^12 ≈ 46%. The looks are correlated (same sides, same outcomes), so the true rate is lower but still far above 5%. Everything is labeled "OPEN, exposed, not certified" today, so nothing is promoted yet. But the scoreboard lists these results next to prospective ones, and a "first exposed slice that beats the ask" is the natural thing for Strategy Lab or Bet Placer to pick up. That's forking paths in its purest form. It also burns about 15-20 Codex minutes per round on data whose answer is already known (every result so far has CIs straddling 0).

## Money at stake
Indirect: a false promotion feeding live tickets. Usage waste today.

## Confidence
High (counts). Moderate (that it leads to a bad promotion; no promotion yet).

## Concrete test / fix
1. Add a per-sample look ledger (sample hash → rounds, hypotheses), and have SEGMENT_SCOREBOARD print the look count next to every exposed result.
2. Freeze a rule: after k=3 looks an exposed sample is closed to new sensitivities. Any exposed interval is shown Holm-adjusted across all looks on that sample.
3. Backtest the rule: across rounds 208-321 on the 84-side sample, list any round whose unadjusted CI excluded 0 and check whether it survives Holm.

## Responsible bot
Codex Manager (queue/prompt rule), Model Researcher (scoreboard), Strategy Lab (don't pick up exposed results).
