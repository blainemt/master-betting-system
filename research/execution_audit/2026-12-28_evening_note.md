# Execution audit note, Dec 28 2026 evening pass (~8:00 PM PT)

Source: data/real_kalshi_combos.jsonl rows 2295-2364 (+20 combo_fill rows from research/live_snipe/fast_parlay_placer.py, slate 2026-12-28). Re-ran research/execution_audit/execution_audit.py --date 2026-12-28 (slate now n=30: median fill/fair 0.38, 2/30 >= 0.85, $149.09 staked, $85.55 EV given up; 19 settled, 0 won, P&L -$94.57 so far).

## The two new waves (n=20, $99.52 staked)
- D28_PM_* (5 tickets, 3:33 PM PT, 33-82 legs): fill/fair 0.260-0.612.
- D28_EVE_85_* / 90A_* / 90B_* (15 tickets, 5:31-5:32 PM PT, 36-91 legs): fill/fair 0.128-0.641.
- Median fill/fair 0.277; 0/20 >= 0.85 (Bet Placer requote target); 19/20 below the prebet absolute floor 0.60.
- Expected value given up vs posted ask product: $67.16 of $99.52 staked (67%).
- Fees 6.2-6.5% of stake; execution slippage vs maker quote 0; 100% of posted size filled; quote age 7.6-10.8 s. The loss is entirely the maker haircut, not execution.

## Guardrail failure (actionable)
All 20 rows carry prebet_audit_verdict = BLOCK with placement_audit_flags "receipt_fill_to_fair_below_absolute_floor (x < 0.60)" (19/20; the 20th D28_PM_50X 0.612 has none), and 18/20 have allow_under_target = True. The tickets were placed anyway. The prebet audit is advisory to fast_parlay_placer.py; nothing stops a BLOCK.

Worst examples (posted x -> filled all-in x): EVE_90A_1000X 735 -> 94 (0.128), EVE_90A_500X 380 -> 55 (0.145), EVE_90B_1000X 614 -> 99.5 (0.162), EVE_90B_100X 131 -> 23 (0.174), EVE_85_100X 121 -> 23 (0.194). The 1000X-tagged evening tickets paid ~95-99x.

## Recommended fix (test forward, not retro-fit)
1. fast_parlay_placer.py must treat prebet_audit_verdict BLOCK as a hard stop: requote or skip, never place. allow_under_target must not override the 0.60 absolute floor.
2. Keep the cumulative recommendation unchanged (no statistically qualified floor yet: post-rule n=245, bucket bar n>=147 with >=8 waves not met per bucket), but the descriptive evidence is consistent with 0.85 below 100x and 0.70 for 100-1000x posted; >=1000x posted fills median 0.252 (n=63, 27 waves, 0 wins).
3. Forward check: for the next 3 slates, count placed tickets with verdict BLOCK. Pass = 0.

Confidence: high that value was given up (deterministic from posted vs filled price, n=20, 0 slip). Outcome P&L not judged here (most EVE tickets unsettled).
