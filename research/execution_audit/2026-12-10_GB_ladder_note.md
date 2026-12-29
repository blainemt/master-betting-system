# GB ladder wave, slate 2026-12-10: execution notes (Market Scout, Dec 10 2026 ~6:10 PM PT)

Source: data/real_kalshi_combos.jsonl rows tagged GB50/GB100/GB250/GB500/GB1000 (receipt only, placer jsonl row missing), graded by research/execution_audit/execution_audit.py. All 5 are real (paper=False), NBA player-prop legs only (PTS/REB/AST/3PT), 39-71 legs, placed 3:54-3:59 PM PT, staked $10.99 all-in incl. DEC10B. All unsettled at audit time.

Verified: posted_mult in each receipt equals 1/product of the logged side_ask on every leg (0 legs missing), so fair(a) is the real side-ask product.

| tag | legs | stake $ | posted x | all-in x | fill/fair(a) | vs 0.85 |
|---|---|---|---|---|---|---|
| GB50 | 47 | 1.04 | 56.39 | 58.47 | 1.037 | pass (filled better than the ask product) |
| GB100 | 39 | 1.05 | 113.36 | 95.42 | 0.842 | miss by 0.008 |
| GB250 | 53 | 3.58 | 282.62 | 282.38 | 0.999 | pass |
| GB500 | 71 | 2.29 | 595.12 | 452.58 | 0.760 | miss |
| GB1000 | 61 | 1.97 | 1158.89 | 1038.45 | 0.896 | pass |

Findings:
1. Makers quoted at or through the leg-ask product on 2 of 5 long NBA-prop combos (GB50, GB250). Pre-rule, >=1000x tickets had median 0.436 (n 33). Post-rule n is now 7 (one wave cluster for GB), too few for a floor; no CI-based recommendation yet.
2. GB500 (71 legs) filled at 0.760, below Bet Placer's 0.85 requote target. With only n=1 at 71 legs, leg count vs cut is not established; it feeds agenda item 3 (maker cut by leg count).
3. Fees were 6.5% of stake on every GB ticket, matching the formula within $0.0002.
4. Logging gap: the GB receipts lack chosen_quote.created_ts, no_contracts_fp and order.initial_count_fp, so quote age and percent of posted size filled cannot be graded. Bet Placer should log them.
5. Audit fix: the wave key now collapses the per-ticket GB receipt sources into one wave (they are one placement session). Before the fix the wave-clustered CI counted 5 waves where there was really 1, which made it too narrow.

Next: grade the legs and do the win/loss analysis once DEC10B and the GB tickets settle (tonight's NBA slate).
